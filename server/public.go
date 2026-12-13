package main

// The server on a public name (user 2026-12-04: "lets go with duckdns and letsencrypt ... bundled with golang service so
// service does this automatically"). With FEEDER_DOMAIN set (<name>.duckdns.org) the server itself
//   - keeps the name on the home line's dynamic IP: a DuckDNS update every DuckEvery (DuckDNS takes the address the
//     request comes from), logged only when the answer changes;
//   - holds a Let's Encrypt certificate for that name: DNS-01 through DuckDNS's TXT record (no port 80 or 443 needed),
//     asked at the start when there is none, renewed when less than RenewBefore is left (checked every RenewEvery),
//     kept in FEEDER_ACME_DIR (account key, certificate, key; 600);
//   - serves the app on its own TLS port, FEEDER_PUBLIC_ADDR (8445; servePublic), with that certificate: the only port
//     the router forwards (internet 443 -> 8445, so the address is https://<name>/), only for phones on the
//     allowlist, by each phone's own key (auth.go); no plain HTTP port. The boards keep their mTLS port 8444 on the
//     LAN (user 2026-12-04: the board stays on the Pi's private address; not forwarded).
// Without FEEDER_DOMAIN: as before, the boards' mTLS on 8444 and the app on plain HTTP 8093 (the bench, the LAN, a
// mock server).
// The DuckDNS token is a secret: from the env file (600, server/deploy.sh), never logged (the update URL carries it,
// so no URL of these requests is ever printed).

import (
	"context"
	"crypto"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"golang.org/x/crypto/acme"
)

const (
	DuckSuffix  = ".duckdns.org"
	DuckEvery   = 5 * time.Minute     // the IP update: DuckDNS's own advice; a changed IP is wrong at most this long
	RenewBefore = 30 * 24 * time.Hour // Let's Encrypt's certificates last 90 days; renewed with 30 left
	RenewEvery  = 12 * time.Hour
	RetryAfter  = time.Hour            // a failed certificate request tried again (Let's Encrypt limits failures)
	TxtWait     = 3 * time.Minute      // the TXT record seen at DuckDNS's name servers, at most
	AcmeDir     = Data + "/acme"       // FEEDER_ACME_DIR
	DuckNS      = "ns1.duckdns.org:53" // asked directly: no resolver cache between the TXT set and the check
	PubAddr     = ":8445"              // FEEDER_PUBLIC_ADDR: the app's TLS port (the router: internet 443 -> here)
)

var (
	duckURL  = "https://www.duckdns.org/update" // tests: an httptest server
	acmeDir  = AcmeDir
	pubCert  *tls.Certificate // the certificate served; nil until the first one is there
	pubMu    sync.RWMutex
	duckLast string // the last update answer, so a repeat is not logged
)

// duck: one DuckDNS update; ip empty = the address the request comes from; txt set (clear false) or cleared (clear
// true). DuckDNS answers "OK" or "KO" (verbose adds lines after it).
func duck(sub, token string, values url.Values) (string, error) {
	q := url.Values{"domains": {sub}, "token": {token}, "verbose": {"true"}}
	for k, v := range values {
		q[k] = v
	}
	c := http.Client{Timeout: 20 * time.Second}
	r, err := c.Get(duckURL + "?" + q.Encode())
	if err != nil {
		var ue *url.Error
		if errors.As(err, &ue) { // the error text would carry the URL with the token
			err = ue.Err
		}
		return "", fmt.Errorf("duckdns: %v", err)
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(io.LimitReader(r.Body, 1024))
	ans := strings.TrimSpace(string(b))
	if r.StatusCode != 200 || !strings.HasPrefix(ans, "OK") {
		return ans, fmt.Errorf("duckdns: answer %d %q (wrong token or name?)", r.StatusCode, strings.SplitN(ans, "\n", 2)[0])
	}
	return ans, nil
}

// keepDuck: the IP update now and every DuckEvery; logs the first answer and every change (verbose: OK, the IPv4,
// the IPv6, UPDATED|NOCHANGE), and every failure
func keepDuck(sub, token string, every time.Duration) {
	for {
		ans, err := duck(sub, token, url.Values{"ip": {""}})
		if err != nil {
			log.Printf("public: %v", err)
		} else if f := strings.Fields(ans); len(f) >= 2 && f[1] != duckLast {
			duckLast = f[1]
			log.Printf("public: %s%s -> %s", sub, DuckSuffix, f[1])
		}
		time.Sleep(every)
	}
}

// needRenew: no certificate, or less than RenewBefore left
func needRenew(c *tls.Certificate, now time.Time) bool {
	if c == nil || c.Leaf == nil {
		return true
	}
	return c.Leaf.NotAfter.Sub(now) < RenewBefore
}

func loadPubCert() (*tls.Certificate, error) {
	c, err := tls.LoadX509KeyPair(filepath.Join(acmeDir, "cert.pem"), filepath.Join(acmeDir, "key.pem"))
	if err != nil {
		return nil, err
	}
	if c.Leaf == nil {
		if c.Leaf, err = x509.ParseCertificate(c.Certificate[0]); err != nil {
			return nil, err
		}
	}
	return &c, nil
}

// writeFile600: written to a temporary file, then renamed (a crash leaves the old one whole)
func writeFile600(name string, b []byte) error {
	tmp := name + ".new"
	if err := os.WriteFile(tmp, b, 0o600); err != nil {
		return err
	}
	return os.Rename(tmp, name)
}

// accountKey: the ACME account's key, made once and kept
func accountKey() (crypto.Signer, error) {
	name := filepath.Join(acmeDir, "account.key")
	if b, err := os.ReadFile(name); err == nil {
		blk, _ := pem.Decode(b)
		if blk == nil {
			return nil, fmt.Errorf("%s: no PEM", name)
		}
		return x509.ParseECPrivateKey(blk.Bytes)
	}
	k, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return nil, err
	}
	der, err := x509.MarshalECPrivateKey(k)
	if err != nil {
		return nil, err
	}
	return k, writeFile600(name, pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: der}))
}

// txtSeen: the TXT value answered by DuckDNS's own name server (Let's Encrypt asks it, not a cache)
func txtSeen(ctx context.Context, name, want string) bool {
	r := &net.Resolver{PreferGo: true, Dial: func(ctx context.Context, network, _ string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, network, DuckNS)
	}}
	got, err := r.LookupTXT(ctx, name)
	if err != nil {
		return false
	}
	for _, v := range got {
		if v == want {
			return true
		}
	}
	return false
}

// obtain: one certificate for domain from the ACME server at dirURL, by DNS-01 through DuckDNS's TXT record; written
// to acmeDir and returned
func obtain(ctx context.Context, domain, sub, token, dirURL, email string) (*tls.Certificate, error) {
	key, err := accountKey()
	if err != nil {
		return nil, fmt.Errorf("account key: %v", err)
	}
	c := &acme.Client{Key: key, DirectoryURL: dirURL}
	acct := &acme.Account{}
	if email != "" {
		acct.Contact = []string{"mailto:" + email}
	}
	if _, err := c.Register(ctx, acct, acme.AcceptTOS); err != nil && !errors.Is(err, acme.ErrAccountAlreadyExists) {
		return nil, fmt.Errorf("register: %v", err)
	}
	o, err := c.AuthorizeOrder(ctx, acme.DomainIDs(domain))
	if err != nil {
		return nil, fmt.Errorf("order: %v", err)
	}
	for _, u := range o.AuthzURLs {
		z, err := c.GetAuthorization(ctx, u)
		if err != nil {
			return nil, fmt.Errorf("authorization: %v", err)
		}
		if z.Status == acme.StatusValid {
			continue
		}
		var ch *acme.Challenge
		for _, x := range z.Challenges {
			if x.Type == "dns-01" {
				ch = x
			}
		}
		if ch == nil {
			return nil, errors.New("no dns-01 challenge offered")
		}
		val, err := c.DNS01ChallengeRecord(ch.Token)
		if err != nil {
			return nil, err
		}
		if _, err := duck(sub, token, url.Values{"txt": {val}}); err != nil {
			return nil, err
		}
		defer duck(sub, token, url.Values{"txt": {"removed"}, "clear": {"true"}})
		t0 := time.Now()
		for !txtSeen(ctx, "_acme-challenge."+domain, val) {
			if time.Since(t0) > TxtWait {
				return nil, fmt.Errorf("the TXT record not seen at %s within %v", DuckNS, TxtWait)
			}
			time.Sleep(5 * time.Second)
		}
		log.Printf("public: TXT seen after %.0f s", time.Since(t0).Seconds())
		if _, err := c.Accept(ctx, ch); err != nil {
			return nil, fmt.Errorf("accept: %v", err)
		}
		if _, err := c.WaitAuthorization(ctx, z.URI); err != nil {
			return nil, fmt.Errorf("validation: %v", err)
		}
	}
	if o, err = c.WaitOrder(ctx, o.URI); err != nil {
		return nil, fmt.Errorf("order not ready: %v", err)
	}
	ck, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return nil, err
	}
	csr, err := x509.CreateCertificateRequest(rand.Reader,
		&x509.CertificateRequest{Subject: pkix.Name{CommonName: domain}, DNSNames: []string{domain}}, ck)
	if err != nil {
		return nil, err
	}
	ders, _, err := c.CreateOrderCert(ctx, o.FinalizeURL, csr, true)
	if err != nil {
		return nil, fmt.Errorf("certificate: %v", err)
	}
	var chain []byte
	for _, d := range ders {
		chain = append(chain, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: d})...)
	}
	kd, err := x509.MarshalECPrivateKey(ck)
	if err != nil {
		return nil, err
	}
	if err := writeFile600(filepath.Join(acmeDir, "key.pem"), pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: kd})); err != nil {
		return nil, err
	}
	if err := writeFile600(filepath.Join(acmeDir, "cert.pem"), chain); err != nil {
		return nil, err
	}
	return loadPubCert()
}

// keepCert: the certificate loaded, asked for when missing or near its end; checked every RenewEvery, a failure
// tried again after RetryAfter. The served one is swapped in place: no restart.
func keepCert(domain, sub, token, dirURL, email string) {
	if c, err := loadPubCert(); err == nil {
		setPubCert(c)
	}
	for {
		wait := RenewEvery
		if cur := getPubCert(); needRenew(cur, time.Now()) {
			ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
			t0 := time.Now()
			c, err := obtain(ctx, domain, sub, token, dirURL, email)
			cancel()
			if err != nil {
				log.Printf("public: no certificate for %s: %v (again in %v)", domain, err, RetryAfter)
				wait = RetryAfter
			} else {
				setPubCert(c)
				log.Printf("public: certificate for %s until %s (%.0f s)", domain, c.Leaf.NotAfter.UTC().Format(time.DateOnly),
					time.Since(t0).Seconds())
			}
		}
		time.Sleep(wait)
	}
}

func setPubCert(c *tls.Certificate) { pubMu.Lock(); pubCert = c; pubMu.Unlock() }
func getPubCert() *tls.Certificate  { pubMu.RLock(); defer pubMu.RUnlock(); return pubCert }

// servePublic: the app's own TLS port (user 2026-12-04: "you could bind two different ports one for private mtls and
// another for public"): the Let's Encrypt certificate, the only port the router forwards (internet 443 -> PubAddr);
// the boards' mTLS port stays on the LAN, unreachable from the internet. No handshake until the first certificate
// is there.
func servePublic(addr string, app http.Handler) error {
	// the phone's own key as a client certificate (auth.go): asked for, not required and not chained to any CA (each
	// phone's is self-signed; the allowlist decides); browsers are not asked (below)
	cfg := &tls.Config{MinVersion: tls.VersionTLS12, ClientAuth: tls.RequestClientCert,
		GetCertificate: func(*tls.ClientHelloInfo) (*tls.Certificate, error) {
			if c := getPubCert(); c != nil {
				return c, nil
			}
			return nil, errors.New("no certificate yet")
		}}
	// a browser (it offers h2) is not asked: Chrome on a phone with certificates installed opens Android's KeyChain
	// picker for the request and the download hung there (user 2026-12-13). The app's HttpsURLConnection speaks
	// HTTP/1.1 only, so it never offers h2 and is still asked.
	browser := cfg.Clone()
	browser.ClientAuth = tls.NoClientCert
	cfg.GetConfigForClient = func(h *tls.ClientHelloInfo) (*tls.Config, error) {
		if slices.Contains(h.SupportedProtos, "h2") {
			return browser, nil
		}
		return nil, nil
	}
	s := &http.Server{Addr: addr, Handler: app, TLSConfig: cfg, ErrorLog: log.New(os.Stderr, "public: ", log.LstdFlags)}
	return s.ListenAndServeTLS("", "")
}

// startPublic: from the environment; false when FEEDER_DOMAIN is not set (plain HTTP then)
func startPublic() (domain string, ok bool) {
	domain = strings.ToLower(strings.TrimSpace(os.Getenv("FEEDER_DOMAIN")))
	if domain == "" {
		return "", false
	}
	sub, isDuck := strings.CutSuffix(domain, DuckSuffix)
	token := os.Getenv("FEEDER_DUCKDNS_TOKEN")
	if !isDuck || sub == "" || strings.Contains(sub, ".") || token == "" {
		log.Fatalf("public: FEEDER_DOMAIN must be <name>%s and FEEDER_DUCKDNS_TOKEN set", DuckSuffix)
	}
	if v := os.Getenv("FEEDER_ACME_DIR"); v != "" {
		acmeDir = v
	}
	if err := os.MkdirAll(acmeDir, 0o700); err != nil {
		log.Fatalf("public: %v", err)
	}
	dirURL := os.Getenv("FEEDER_ACME_URL") // the staging one for trials (no rate limits worth meeting)
	if dirURL == "" {
		dirURL = acme.LetsEncryptURL
	}
	go keepDuck(sub, token, DuckEvery)
	go keepCert(domain, sub, token, dirURL, os.Getenv("FEEDER_ACME_EMAIL"))
	return domain, true
}

package main

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"testing"
	"time"
)

type TestCA struct {
	Cert *x509.Certificate
	Key  *ecdsa.PrivateKey
}

func newCA(t *testing.T, cn string) TestCA {
	t.Helper()
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	tpl := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: cn},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().AddDate(20, 0, 0), IsCA: true,
		BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign}
	der, err := x509.CreateCertificate(rand.Reader, tpl, tpl, &k.PublicKey, k)
	if err != nil {
		t.Fatal(err)
	}
	c, _ := x509.ParseCertificate(der)
	return TestCA{c, k}
}

// issue: a leaf of the CA (a server's with the name, else a board's with the ID as CN), notAfter as given
func issue(t *testing.T, ca TestCA, cn string, server bool, notAfter time.Time) tls.Certificate {
	t.Helper()
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	tpl := &x509.Certificate{SerialNumber: big.NewInt(time.Now().UnixNano()), Subject: pkix.Name{CommonName: cn},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: notAfter, KeyUsage: x509.KeyUsageDigitalSignature,
		ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}}
	if server {
		tpl.ExtKeyUsage = []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}
		tpl.DNSNames, tpl.IPAddresses = []string{cn}, []net.IP{net.IPv4(127, 0, 0, 1)}
	}
	der, err := x509.CreateCertificate(rand.Reader, tpl, ca.Cert, &k.PublicKey, ca.Key)
	if err != nil {
		t.Fatal(err)
	}
	return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: k}
}

// devServer: devRoutes behind devTLS, from files as the Pi has them
func devServer(t *testing.T, ca TestCA) *httptest.Server {
	t.Helper()
	resetState(t)
	dir := t.TempDir()
	srv := issue(t, ca, "feeder-server", true, time.Now().AddDate(20, 0, 0))
	write := func(name, typ string, b []byte) {
		if err := os.WriteFile(dir+"/"+name, pem.EncodeToMemory(&pem.Block{Type: typ, Bytes: b}), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	write("server.crt", "CERTIFICATE", srv.Certificate[0])
	kb, _ := x509.MarshalECPrivateKey(srv.PrivateKey.(*ecdsa.PrivateKey))
	write("server.key", "EC PRIVATE KEY", kb)
	write("ca.crt", "CERTIFICATE", ca.Cert.Raw)
	cfg, err := devTLS(dir)
	if err != nil {
		t.Fatal(err)
	}
	s := httptest.NewUnstartedServer(withTime(devRoutes()))
	s.TLS = cfg
	s.StartTLS()
	t.Cleanup(s.Close)
	return s
}

func devClient(ca TestCA, cert *tls.Certificate) *http.Client {
	pool := x509.NewCertPool()
	pool.AddCert(ca.Cert)
	cfg := &tls.Config{RootCAs: pool, ServerName: "feeder-server"}
	if cert != nil {
		cfg.Certificates = []tls.Certificate{*cert}
	}
	return &http.Client{Transport: &http.Transport{TLSClientConfig: cfg}, Timeout: 5 * time.Second}
}

// the boards' port: only a board certificate of the CA, only for its own ID
func TestDevicesOverMTLS(t *testing.T) {
	ca := newCA(t, "FEEDER CA")
	s := devServer(t, ca)
	mine := issue(t, ca, TestID, false, time.Now().AddDate(20, 0, 0))
	r, err := devClient(ca, &mine).PostForm(s.URL+"/v1/poll?id="+TestID, setupForm)
	if err != nil || r.StatusCode != http.StatusOK || r.Header.Get("X-Time") == "" {
		t.Fatalf("own ID: %v %v", err, r)
	}
	r.Body.Close()
	if r, err = devClient(ca, &mine).PostForm(s.URL+"/v1/poll?id=000000000001", setupForm); err != nil ||
		r.StatusCode != http.StatusForbidden {
		t.Fatalf("another ID: %v %v, want 403", err, r)
	}
	r.Body.Close()
	if r, err = devClient(ca, &mine).PostForm(s.URL+"/v1/devices/000000000001/crash", url.Values{}); err != nil ||
		r.StatusCode != http.StatusForbidden {
		t.Fatalf("another ID's crash record: %v %v, want 403", err, r)
	}
	r.Body.Close()
	if _, err = devClient(ca, nil).PostForm(s.URL+"/v1/poll?id="+TestID, setupForm); err == nil {
		t.Fatal("no client certificate: answered")
	}
	other := newCA(t, "not FEEDER")
	stranger := issue(t, other, TestID, false, time.Now().AddDate(20, 0, 0))
	if _, err = devClient(ca, &stranger).PostForm(s.URL+"/v1/poll?id="+TestID, setupForm); err == nil {
		t.Fatal("a certificate of another CA: answered")
	}
	expired := issue(t, ca, TestID, false, time.Now().Add(-time.Minute))
	if _, err = devClient(ca, &expired).PostForm(s.URL+"/v1/poll?id="+TestID, setupForm); err == nil {
		t.Fatal("an expired board certificate: answered (the server checks the dates by its own clock)")
	}
}

// the main firmware's download over mTLS: any board's certificate, the exact bytes offered (their SHA-256 is the
// answer's main_sha); 404 without a tagged image and for any other name; no certificate, no download
func TestOTADownload(t *testing.T) {
	ca := newCA(t, "FEEDER CA")
	s := devServer(t, ca)
	other := issue(t, ca, "0123456789AB", false, time.Now().AddDate(20, 0, 0)) // not the board that checked in
	get := func(c *http.Client, name string) (int, []byte) {
		r, err := c.Get(s.URL + "/v1/images/" + name)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		b, _ := io.ReadAll(r.Body)
		return r.StatusCode, b
	}
	if code, _ := get(devClient(ca, &other), "bl616_main"); code != http.StatusNotFound {
		t.Errorf("no image: %d, want 404", code)
	}
	publish(t, "no tag", time.Now().Add(-time.Hour))
	if code, _ := get(devClient(ca, &other), "bl616_main"); code != http.StatusNotFound {
		t.Errorf("an untagged image: %d, want 404", code)
	}
	b := publish(t, "feeder-build main 0.2+gabcdef0", time.Now())
	mine := issue(t, ca, TestID, false, time.Now().AddDate(20, 0, 0))
	r, err := devClient(ca, &mine).PostForm(s.URL+"/v1/poll?id="+TestID, setupForm)
	if err != nil {
		t.Fatal(err)
	}
	var ans map[string]any
	json.NewDecoder(r.Body).Decode(&ans)
	r.Body.Close()
	code, got := get(devClient(ca, &other), "bl616_main")
	if code != http.StatusOK || string(got) != string(b) {
		t.Fatalf("download: %d, %d bytes, want the %d published", code, len(got), len(b))
	}
	if sha := fmt.Sprintf("%x", sha256.Sum256(got)); ans["main_sha"] != sha || ans["main_size"] != float64(len(got)) {
		t.Errorf("offer %v: the download's sha256 %s, size %d", ans, sha, len(got))
	}
	for _, name := range []string{"bl616_full", "k230_rtt", "bl616_setup"} {
		if code, _ := get(devClient(ca, &other), name); code != http.StatusNotFound {
			t.Errorf("%s: %d, want 404", name, code)
		}
	}
	if _, err := devClient(ca, nil).Get(s.URL + "/v1/images/bl616_main"); err == nil {
		t.Error("no client certificate: the image served")
	}
}

// a feeding report over mTLS: the board's own ID only
func TestFeedOverMTLS(t *testing.T) {
	ca := newCA(t, "FEEDER CA")
	s := devServer(t, ca)
	mine := issue(t, ca, TestID, false, time.Now().AddDate(20, 0, 0))
	form := feedForm("ok", time.Now().Unix())
	r, err := devClient(ca, &mine).PostForm(s.URL+"/v1/devices/"+TestID+"/feed", form)
	if err != nil || r.StatusCode != http.StatusOK {
		t.Fatalf("own ID: %v %v", err, r)
	}
	r.Body.Close()
	other := issue(t, ca, "0123456789AB", false, time.Now().AddDate(20, 0, 0))
	if r, err = devClient(ca, &other).PostForm(s.URL+"/v1/devices/"+TestID+"/feed", form); err != nil ||
		r.StatusCode != http.StatusForbidden {
		t.Fatalf("another board's certificate: %v %v, want 403", err, r)
	}
	r.Body.Close()
}

// RecordSniffer: a client connection that notes the longest TLS record it received (the 5-byte record headers of the
// stream: type, version, length)
type RecordSniffer struct {
	net.Conn
	head    []byte
	left    int
	Longest *int
}

func (c *RecordSniffer) Read(b []byte) (int, error) {
	n, err := c.Conn.Read(b)
	for _, x := range b[:n] {
		if c.left > 0 {
			c.left--
			continue
		}
		if c.head = append(c.head, x); len(c.head) == 5 {
			c.left = int(c.head[3])<<8 | int(c.head[4])
			*c.Longest = max(*c.Longest, c.left)
			c.head = c.head[:0]
		}
	}
	return n, err
}

// the image goes out in records a board can take: its mbedTLS receive buffer holds 4096 B of plaintext, and Go would
// grow its records to 16 KB (the first OTA download on a board stopped at a 4764 B record, 2026-11-25)
func TestOTARecordsFitTheBoard(t *testing.T) {
	ca := newCA(t, "FEEDER CA")
	s := devServer(t, ca)
	b := publish(t, "feeder-build main 0.3+g1234567", time.Now())
	path := imageDir + "/bl616_main.bin"
	b = append(b, make([]byte, 300000)...)
	if err := os.WriteFile(path, b, 0o600); err != nil {
		t.Fatal(err)
	}
	mine := issue(t, ca, TestID, false, time.Now().AddDate(20, 0, 0))
	c := devClient(ca, &mine)
	longest := 0
	c.Transport.(*http.Transport).DialContext = func(ctx context.Context, network, addr string) (net.Conn, error) {
		raw, err := (&net.Dialer{}).DialContext(ctx, network, addr)
		if err != nil {
			return nil, err
		}
		return &RecordSniffer{Conn: raw, Longest: &longest}, nil
	}
	r, err := c.Get(s.URL + "/v1/images/bl616_main")
	if err != nil {
		t.Fatal(err)
	}
	got, _ := io.ReadAll(r.Body)
	r.Body.Close()
	if len(got) != len(b) {
		t.Fatalf("%d bytes, want %d", len(got), len(b))
	}
	// a record = its plaintext + the content type byte and the 16 B tag (TLS 1.3 AEAD)
	if longest == 0 || longest > RecordMax+17 {
		t.Errorf("longest record %d B, want at most %d", longest, RecordMax+17)
	}
}

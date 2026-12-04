package main

// The boards' side of the server over mTLS (SOFTWARE.md "Server"): one CA (tools/pki/feeder_pki.py, EC P-256, 20
// years) signs the server's certificate (feeder-server) and every board's (CN = its device ID). The BL616's requests -
// the check-in, its feeding reports, its crash record, the main firmware's image - are served
// only here: a client without a certificate
// of that CA gets no handshake, and a device certificate speaks only for its own ID (its CN). The server checks the
// device certificate's dates with its own clock.

import (
	"crypto/tls"
	"crypto/x509"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
)

const (
	DevAddr = ":8444"          // FEEDER_DEV_ADDR: the boards' mTLS port (8443 is taken on the Pi, SOFTWARE.md)
	TLSDir  = Data + "/tls"    // FEEDER_TLS: ca.crt, server.crt, server.key (deploy.sh copies them)
	TLSMin  = tls.VersionTLS12 // the BL616's mbedTLS: 1.2
)

// devRoutes: what a board asks for, each behind the certificate's ID check
func devRoutes() *http.ServeMux {
	m := http.NewServeMux()
	m.HandleFunc("POST /v1/poll", ownID(poll))
	m.HandleFunc("POST /v1/devices/{id}/crash", ownID(crash))
	m.HandleFunc("POST /v1/devices/{id}/feed", ownID(feed))
	m.HandleFunc("GET /v1/images/{name}", images) // the same image for every board: any device certificate
	return m
}

// ownID: the request's device ID (?id= or the path's {id}) must be the client certificate's CN: one board's key never
// reports for another
func ownID(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if id == "" {
			id = r.URL.Query().Get("id")
		}
		if cn := peerCN(r); cn == "" || cn != id {
			log.Printf("mtls: certificate %q asked for device %q: refused", cn, id)
			http.Error(w, "the certificate is not this device's", http.StatusForbidden)
			return
		}
		h(w, r)
	}
}

func peerCN(r *http.Request) string {
	if r.TLS == nil || len(r.TLS.PeerCertificates) == 0 {
		return ""
	}
	return r.TLS.PeerCertificates[0].Subject.CommonName
}

// devTLS: the server's certificate and the CA that every client certificate must chain to (verified by Go, dates by
// the server's clock)
func devTLS(dir string) (*tls.Config, error) {
	cert, err := tls.LoadX509KeyPair(filepath.Join(dir, "server.crt"), filepath.Join(dir, "server.key"))
	if err != nil {
		return nil, err
	}
	pem, err := os.ReadFile(filepath.Join(dir, "ca.crt"))
	if err != nil {
		return nil, err
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(pem) {
		return nil, fmt.Errorf("%s: no certificate", filepath.Join(dir, "ca.crt"))
	}
	return &tls.Config{Certificates: []tls.Certificate{cert}, ClientCAs: pool,
		ClientAuth: tls.RequireAndVerifyClientCert, MinVersion: TLSMin}, nil
}

// mustDevTLS: devTLS or stop (no plain fallback for the boards)
func mustDevTLS(dir string) *tls.Config {
	cfg, err := devTLS(dir)
	if err != nil {
		log.Fatalf("mtls: %v (tools/pki/feeder_pki.py, server/deploy.sh)", err)
	}
	return cfg
}

// serveDevices: the boards' own mTLS listener, when the app has its plain port (no FEEDER_DOMAIN)
func serveDevices(addr, dir string) {
	cfg := mustDevTLS(dir)
	s := &http.Server{Addr: addr, Handler: withTime(devRoutes()), TLSConfig: cfg,
		ErrorLog: log.New(os.Stderr, "mtls: ", log.LstdFlags)}
	log.Printf("mtls: boards on %s", addr)
	log.Fatal(s.ListenAndServeTLS("", ""))
}

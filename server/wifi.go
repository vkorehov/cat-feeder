package main

// wifi: the Wi-Fi change through the server and the 5-min wake mode after a failed one (DESIGN.md 8.2)

import (
	"encoding/json"
	"log"
	"net/http"
	"time"
)

const (
	WifiSaved   = 0x04           // wifi_check's state for a network joined, checked and stored
	WakeModeS   = 300            // the check-in interval after a failed Wi-Fi change: a corrected one arrives within it
	WakeModeMax = 24 * time.Hour // the wake mode ends after this at the latest
)

// WifiChange: a new network for a board, handed over at its next check-in (one: a new ask replaces it); the
// passphrase forgotten once delivered
type WifiChange struct {
	SSID      string
	PSK       string
	Asked     time.Time
	Delivered time.Time
	Result    int // the board's wifi_check state for it (wchg), 0 = none yet
}

// Pending: one thing waiting for a board's check-in, as the app lists it: a Wi-Fi change, a feeding asked from the app
type Pending struct {
	Kind  string `json:"kind"`           // "wifi", "feed" (Feed now / Feed again: one serving at its next check-in)
	SSID  string `json:"ssid,omitempty"` // the new network
	Asked int64  `json:"asked"`          // unix s
	State string `json:"state"`          // "waiting": for its next check-in; "sent": handed over, its result awaited
}

var wifiChanges = map[string]*WifiChange{}

// checkInWifi: a check-in's Wi-Fi change result (wchg), a waiting network into the answer ("wifi":{"ssid","psk"}), and
// the wake mode's shorter interval after a failed change; mu held
func checkInWifi(id string, in CheckIn, ans map[string]any) {
	c := wifiChanges[id]
	if c == nil {
		return
	}
	if !c.Delivered.IsZero() && c.Result == 0 {
		if st, ok := in.Metrics["wchg"].(int64); ok && st > 0 {
			c.Result = int(st)
			log.Printf("%s: Wi-Fi change to %q: state 0x%02x", id, c.SSID, st)
		}
	}
	if c.Delivered.IsZero() {
		ans["wifi"] = map[string]string{"ssid": c.SSID, "psk": c.PSK}
		c.Delivered, c.PSK = time.Now(), ""
	}
	if s := wakeModeS(id); s > 0 && s < ans["checkin"].(int) {
		ans["checkin"] = s
	}
}

// wakeModeS: the check-in interval after a failed Wi-Fi change (WakeModeS for at most WakeModeMax), 0 otherwise;
// only ever sooner than the board's own interval (checkInWifi); mu held
func wakeModeS(id string) int {
	if c := wifiChanges[id]; c != nil && c.Result != 0 && c.Result != WifiSaved && time.Since(c.Delivered) < WakeModeMax {
		return WakeModeS
	}
	return 0
}

// putWifi: PUT /v1/devices/{id}/wifi {"ssid","psk"}: a new network, handed over at the board's next check-in
func putWifi(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	var b struct {
		SSID string `json:"ssid"`
		PSK  string `json:"psk"`
	}
	if !idRe.MatchString(id) || json.NewDecoder(http.MaxBytesReader(w, r.Body, 512)).Decode(&b) != nil ||
		len(b.SSID) < 1 || len(b.SSID) > 32 || len(b.PSK) > 63 || (len(b.PSK) > 0 && len(b.PSK) < 8) {
		http.Error(w, "body {\"ssid\": 1-32 bytes, \"psk\": none or 8-63 bytes}", http.StatusBadRequest)
		return
	}
	mu.Lock()
	wifiChanges[id] = &WifiChange{SSID: b.SSID, PSK: b.PSK, Asked: time.Now()}
	at := nextCheckin(id)
	mu.Unlock()
	log.Printf("%s: Wi-Fi change to %q waits for its next check-in", id, b.SSID)
	reply(w, map[string]any{"pending": true, "at": at})
}

// pending: what waits for the board's check-ins: a Wi-Fi change not yet answered ("sent" once handed over), a feeding
// asked from the app and not yet handed over; mu held
func pending(id string) []Pending {
	p := []Pending{}
	if c := wifiChanges[id]; c != nil && c.Result == 0 {
		st := "waiting"
		if !c.Delivered.IsZero() {
			st = "sent"
		}
		p = append(p, Pending{Kind: "wifi", SSID: c.SSID, Asked: c.Asked.Unix(), State: st})
	}
	if feedNow[id] {
		st := "waiting" // "sent" once an answer carried it: the board's report then takes it off the list
		if feedTold[id] {
			st = "sent"
		}
		p = append(p, Pending{Kind: "feed", Asked: askedAt[id].Unix(), State: st})
	}
	return p
}

// wifiState: the board's last Wi-Fi change for the app: pending, delivered, saved, failed, "" none; mu held
func wifiState(id string) string {
	c := wifiChanges[id]
	switch {
	case c == nil:
		return ""
	case c.Delivered.IsZero():
		return "pending"
	case c.Result == 0:
		return "delivered"
	case c.Result == WifiSaved:
		return "saved"
	}
	return "failed"
}

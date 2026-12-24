package main

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
	"time"
)

const (
	TestID    = "7C3E8262B149"
	TestPhone = "0123456789abcdef"
)

// resetState: the server's state empty, its files in a temporary folder
func resetState(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	notifying.Wait() // an earlier test's pushes
	mu.Lock()
	metricFile, imageDir, crashFile, phoneFile = dir+"/metrics.jsonl", dir, dir+"/crashes.jsonl", dir+"/phones.json"
	checkinS, pinKey = CheckinS, make([]byte, 32)
	intervals, seen, phones, crashes = map[string]Intervals{}, map[string]CheckIn{}, map[string][]string{}, map[string][]Crash{}
	offered, imageMeta = map[string]string{}, map[string]Image{}
	wifiChanges = map[string]*WifiChange{}
	schedules, scheduleFile, feeds, feedFile = map[string]Schedule{}, dir+"/schedule.json", map[string][]Feed{}, dir+"/feeds.jsonl"
	restarts, restartsFile = map[string][]Restart{}, dir+"/restarts.jsonl"
	alarms, askedAt, feedNow = map[string]*Alarm{}, map[string]time.Time{}, map[string]bool{}
	feedTold = map[string]bool{}
	planned, missed, offlineSince = map[string]time.Time{}, map[string]time.Time{}, map[string]time.Time{}
	unreported, batLow = map[string]int{}, map[string]bool{}
	tokens, tokenFile, push = map[string]string{}, dir+"/tokens.json", fakePush
	noOfferFile, holdTick = dir+"/no_offer.txt", 10*time.Millisecond
	stateFile, stateSaved, started = dir+"/state.json", nil, time.Time{}
	pushMu.Lock()
	pushed = nil
	pushMu.Unlock()
	mu.Unlock()
	return dir
}

// testServer: the app's routes (appRoutes) plus the boards' check-in and image without mTLS (mtls_test.go has those
// over mTLS), behind withTime
func testServer(t *testing.T) *httptest.Server {
	t.Helper()
	resetState(t)
	mux := appRoutes()
	mux.HandleFunc("POST /v1/poll", poll)
	mux.HandleFunc("POST /v1/devices/{id}/crash", crash)
	mux.HandleFunc("POST /v1/devices/{id}/feed", feed)
	mux.HandleFunc("GET /v1/images/{name}", images)
	s := httptest.NewServer(withTime(mux))
	t.Cleanup(s.Close)
	return s
}

func checkIn(t *testing.T, s *httptest.Server, form url.Values) (map[string]any, *http.Response) {
	t.Helper()
	r, err := http.PostForm(s.URL+"/v1/poll?id="+TestID, form)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	var ans map[string]any
	if r.StatusCode == http.StatusOK {
		if err := json.NewDecoder(r.Body).Decode(&ans); err != nil {
			t.Fatalf("check-in answer: %v", err)
		}
	}
	return ans, r
}

func do(t *testing.T, method, u, body string) *http.Response {
	t.Helper()
	req, _ := http.NewRequest(method, u, strings.NewReader(body))
	r, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	r.Body.Close()
	return r
}

func put(t *testing.T, s *httptest.Server, body string) int {
	t.Helper()
	return do(t, http.MethodPut, s.URL+"/v1/devices/"+TestID+"/intervals", body).StatusCode
}

func getDevice(t *testing.T, s *httptest.Server) Device {
	t.Helper()
	r, err := http.Get(s.URL + "/v1/devices/" + TestID)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	var d Device
	if err := json.NewDecoder(r.Body).Decode(&d); err != nil {
		t.Fatal(err)
	}
	return d
}

func must(r *http.Response, err error) *http.Response {
	if err != nil {
		panic(err)
	}
	r.Body.Close()
	return r
}

var setupForm = url.Values{"ssid": {"home"}, "setup": {"0.1+g1234567"}, "main": {"none"}}

// the answer: the check-in interval and ble 0, no leak check, no offer without an image
func TestCheckinAnswerDefaults(t *testing.T) {
	s := testServer(t)
	ans, _ := checkIn(t, s, setupForm)
	if ans["checkin"] != float64(CheckinS) || ans["feed"] != float64(-1) || ans["servings"] != float64(0) {
		t.Fatalf("answer %v: want checkin %d, feed -1 (no schedule), servings 0", ans, CheckinS)
	}
	for _, k := range []string{"leakcheck", "probe_mv", "humid", "stream", "mode", "capture", "rearm", "main", "full", "ble"} {
		if _, ok := ans[k]; ok {
			t.Errorf("answer %v: %q is not the feeder's", ans, k)
		}
	}
}

// per board at runtime, 0 back to the default, out of range refused
func TestIntervalsPerDevice(t *testing.T) {
	s := testServer(t)
	if c := put(t, s, `{"checkin":60}`); c != http.StatusOK {
		t.Fatalf("PUT: %d", c)
	}
	ans, _ := checkIn(t, s, setupForm)
	if ans["checkin"] != float64(60) {
		t.Fatalf("after PUT: %v", ans)
	}
	if d := getDevice(t, s); d.Intervals.Checkin != 60 || !d.Online || d.SSID != "home" {
		t.Fatalf("device view: %+v", d)
	}
	if c := put(t, s, `{"checkin":0}`); c != http.StatusOK {
		t.Fatalf("PUT 0: %d", c)
	}
	if ans, _ = checkIn(t, s, setupForm); ans["checkin"] != float64(CheckinS) {
		t.Fatalf("0 = the default: %v", ans)
	}
	for _, bad := range []string{`{"checkin":4}`, `{"checkin":3601}`, `x`} {
		if c := put(t, s, bad); c != http.StatusBadRequest {
			t.Errorf("PUT %s: %d, want 400", bad, c)
		}
	}
	mu.Lock()
	other := deviceIntervalsLocked("0123456789AB")
	mu.Unlock()
	if other.Checkin != CheckinS {
		t.Fatalf("another board keeps the default: %+v", other)
	}
}

// every answer carries X-Time, errors too (the board's clock from any exchange)
func TestXTimeOnEveryAnswer(t *testing.T) {
	s := testServer(t)
	_, r := checkIn(t, s, setupForm)
	for _, resp := range []*http.Response{r, must(http.Get(s.URL + "/v1/devices/bad")), must(http.Get(s.URL + "/nothing"))} {
		v, err := strconv.ParseInt(resp.Header.Get("X-Time"), 10, 64)
		if err != nil || v < time.Now().Unix()-5 || v > time.Now().Unix()+5 {
			t.Errorf("%s %d: X-Time %q", resp.Request.URL.Path, resp.StatusCode, resp.Header.Get("X-Time"))
		}
	}
}

// the known metrics and the battery are kept (the device view and the history), other keys (K230, AHT20,
// probe) are dropped; the running image and slot 0's version go into the history
func TestMetricsKept(t *testing.T) {
	s := testServer(t)
	checkIn(t, s, url.Values{"ssid": {"home"}, "main": {"0.2+gabcdef0"}, "bat": {"3712"}, "chg": {"1"}, "rssi": {"-61"},
		"rst": {"0a"}, "free": {"81234"}, "probe": {"800"}, "rh": {"900"}, "job": {"changed,same"}, "kver": {"x"}})
	d := getDevice(t, s)
	if d.BatteryMV != 3712 || !d.Charging || d.Metrics["rssi"] != float64(-61) || d.Metrics["rst"] != "0a" ||
		d.Metrics["free"] != float64(81234) {
		t.Errorf("device view: %+v", d)
	}
	for _, k := range []string{"probe", "rh", "job", "kver"} {
		if _, ok := d.Metrics[k]; ok {
			t.Errorf("%q kept: %v", k, d.Metrics)
		}
	}
	b, err := os.ReadFile(metricFile)
	if err != nil {
		t.Fatal(err)
	}
	var sm Sample
	if err := json.Unmarshal(bytes.TrimSpace(b), &sm); err != nil || sm.Image != "main" || sm.Version != "0.2+gabcdef0" ||
		sm.Main != "0.2+gabcdef0" || sm.Bat != 3712 || sm.Metrics["rssi"] != float64(-61) {
		t.Errorf("history %s: %+v %v", b, sm, err)
	}
}

// online is judged by the interval the board was told at its last check-in: a shortened one is not yet in force
// (checkin 10 set on a board on 60 s showed it offline 30 s after its check-in)
func TestOnlineByToldInterval(t *testing.T) {
	s := testServer(t)
	back := func(d time.Duration) {
		mu.Lock()
		c := seen[TestID]
		c.At = time.Now().Add(-d)
		seen[TestID] = c
		mu.Unlock()
	}
	checkIn(t, s, setupForm)
	back(40 * time.Second) // 40 s ago, told 3600
	if put(t, s, `{"checkin":10}`) != http.StatusOK {
		t.Fatal("PUT")
	}
	if !getDevice(t, s).Online {
		t.Error("offline 40 s after a check-in told 3600 s, by the new 10 s not yet sent")
	}
	checkIn(t, s, setupForm) // now told 10
	back(40 * time.Second)
	if getDevice(t, s).Online {
		t.Error("online 40 s after a check-in told 10 s")
	}
}

// a new network is handed over once with its passphrase, which is then forgotten; the board's result (wchg) ends it:
// saved, or failed -> the 5-min wake mode (only ever sooner than the board's own interval)
func TestWifiChange(t *testing.T) {
	s := testServer(t)
	if r := do(t, http.MethodPut, s.URL+"/v1/devices/"+TestID+"/wifi", `{"ssid":"new","psk":"'+strings.Repeat("k", 64)+'"}`); r.StatusCode != http.StatusBadRequest {
		t.Errorf("a 64-byte passphrase: %d, want 400", r.StatusCode) // any shorter one goes (user 2026-12-04)
	}
	do(t, http.MethodPut, s.URL+"/v1/devices/"+TestID+"/wifi", `{"ssid":"new","psk":"secret123"}`)
	if d := getDevice(t, s); d.WifiChange != "pending" || len(d.Pending) != 1 || d.Pending[0].State != "waiting" {
		t.Errorf("before the check-in: %+v", d)
	}
	ans, _ := checkIn(t, s, setupForm)
	if w, _ := ans["wifi"].(map[string]any); w["ssid"] != "new" || w["psk"] != "secret123" {
		t.Errorf("pending network: %v", ans["wifi"])
	}
	mu.Lock()
	psk := wifiChanges[TestID].PSK
	mu.Unlock()
	if psk != "" {
		t.Error("the passphrase kept after delivery")
	}
	if d := getDevice(t, s); d.WifiChange != "delivered" || d.Pending[0].State != "sent" {
		t.Errorf("handed over: %+v", d)
	}
	if ans, _ = checkIn(t, s, url.Values{"main": {"none"}, "setup": {"0.1"}, "wchg": {"17"}}); ans["wifi"] != nil ||
		ans["checkin"] != float64(WakeModeS) {
		t.Errorf("a failed change: %v, want checkin %d and no network", ans, WakeModeS)
	}
	if d := getDevice(t, s); d.WifiChange != "failed" || len(d.Pending) != 0 {
		t.Errorf("failed: %+v", d)
	}
	put(t, s, `{"checkin":60}`)
	if ans, _ = checkIn(t, s, setupForm); ans["checkin"] != float64(60) {
		t.Errorf("the wake mode lengthened a 60 s interval: %v", ans)
	}
	do(t, http.MethodPut, s.URL+"/v1/devices/"+TestID+"/wifi", `{"ssid":"open"}`) // an open network: no passphrase
	checkIn(t, s, setupForm)
	if ans, _ = checkIn(t, s, url.Values{"main": {"none"}, "setup": {"0.1"}, "wchg": {"4"}}); ans["checkin"] != float64(60) {
		t.Errorf("a saved change: %v", ans)
	}
	if d := getDevice(t, s); d.WifiChange != "saved" {
		t.Errorf("saved: %+v", d)
	}
}

// the PIN as the firmware derives it; the phone it is issued to becomes a user; every phone lists the board (one that
// never set it up too); Delete takes it off for everyone: 410 at the next check-in, no next check-in time, no phone
// lists it; the users survive a restart
func TestPhonesPinAnd410(t *testing.T) {
	s := testServer(t)
	r, err := http.Get(s.URL + "/v1/devices/" + TestID + "/pin?phone=" + TestPhone)
	if err != nil {
		t.Fatal(err)
	}
	var p map[string]string
	json.NewDecoder(r.Body).Decode(&p)
	r.Body.Close()
	m := hmac.New(sha256.New, make([]byte, 32))
	m.Write([]byte("feeder-pin"))
	m.Write([]byte{0x7C, 0x3E, 0x82, 0x62, 0xB1, 0x49})
	if want := fmt.Sprintf("%06d", binary.BigEndian.Uint32(m.Sum(nil)[:4])%1000000); p["pin"] != want {
		t.Errorf("pin %q, want %s", p["pin"], want)
	}
	if r := must(http.Get(s.URL + "/v1/devices/" + TestID + "/pin?phone=XYZ")); r.StatusCode != http.StatusBadRequest {
		t.Errorf("a bad phone ID: %s", r.Status)
	}
	checkIn(t, s, setupForm)
	listed := func() []Device {
		r, err := http.Get(s.URL + "/v1/devices")
		if err != nil {
			t.Fatal(err)
		}
		var list []Device
		json.NewDecoder(r.Body).Decode(&list)
		r.Body.Close()
		return list
	}
	if list := listed(); len(list) != 1 || list[0].ID != TestID || list[0].Phones != 1 || !list[0].Online {
		t.Fatalf("the boards: %+v", list)
	}
	mu.Lock()
	phones = map[string][]string{} // a restart: read back from the file
	mu.Unlock()
	loadPhones()
	if r := do(t, http.MethodDelete, s.URL+"/v1/devices/"+TestID, ""); r.StatusCode != http.StatusOK {
		t.Fatalf("delete: %s", r.Status)
	}
	if r := do(t, http.MethodDelete, s.URL+"/v1/devices/"+TestID, ""); r.StatusCode != http.StatusNotFound {
		t.Errorf("delete twice: %s", r.Status)
	}
	if list := listed(); len(list) != 0 {
		t.Errorf("deleted, still listed: %+v", list)
	}
	if _, r := checkIn(t, s, setupForm); r.StatusCode != http.StatusGone {
		t.Errorf("no user left: %s, want 410", r.Status)
	}
	if d := getDevice(t, s); d.NextCheckin != 0 || d.Phones != 0 {
		t.Errorf("sent back to setup: %+v", d)
	}
	mu.Lock()
	pinKey = nil
	mu.Unlock()
	if r := must(http.Get(s.URL + "/v1/devices/" + TestID + "/pin")); r.StatusCode != http.StatusServiceUnavailable {
		t.Errorf("no key: %s, want 503", r.Status)
	}
}

// a crash record is kept on disk before "kept", a resend once, listed by GET .../crashes, read back after a restart
func TestCrashKept(t *testing.T) {
	s := testServer(t)
	form := url.Values{"image": {"setup"}, "ver": {"0.1+g1234567"}, "n": {"1"}, "k": {"2"}, "t": {"wifi"}, "up": {"1234"},
		"c": {"7"}, "pc": {"a0001234"}, "v": {"0"}, "ra": {"a0005678"}, "sp": {"62fc0000"}, "st": {"9"}, "bt": {"a0001234,a0005678"}}
	for range 2 {
		if r := must(http.PostForm(s.URL+"/v1/devices/"+TestID+"/crash", form)); r.StatusCode != http.StatusOK {
			t.Fatal(r.Status)
		}
	}
	mu.Lock()
	crashes = map[string][]Crash{}
	mu.Unlock()
	loadCrashes()
	r, err := http.Get(s.URL + "/v1/devices/" + TestID + "/crashes")
	if err != nil {
		t.Fatal(err)
	}
	var c []Crash
	json.NewDecoder(r.Body).Decode(&c)
	r.Body.Close()
	if len(c) != 1 || c[0].Build != "setup 0.1+g1234567" || !strings.Contains(c[0].Record, "watchdog hang in task 'wifi'") ||
		!strings.Contains(c[0].Record, "0xa0005678") {
		t.Fatalf("crashes: %+v", c)
	}
	form.Set("pc", "zz")
	if r := must(http.PostForm(s.URL+"/v1/devices/"+TestID+"/crash", form)); r.StatusCode != http.StatusBadRequest {
		t.Errorf("a bad record: %s", r.Status)
	}
}

// publish: a bl616_main.bin with the build tag of the given image and version (and a known time stamp: the server
// rereads on a change of time or size)
func publish(t *testing.T, tag string, at time.Time) []byte {
	t.Helper()
	b := []byte("\x00\x01boot2-padding " + tag + "\x00 more image bytes " + tag)
	path := filepath.Join(imageDir, "bl616_main.bin")
	if err := os.WriteFile(path, b, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.Chtimes(path, at, at); err != nil {
		t.Fatal(err)
	}
	return b
}

// the main firmware's offer (SOFTWARE.md): in any image's answer whose slot 0 holds another version, with the .bin's
// SHA-256 and size; not when equal, not without a tagged main image; a new file is read again; logged once per board
// and version
func TestOTAOffer(t *testing.T) {
	s := testServer(t)
	var logged bytes.Buffer
	log.SetOutput(&logged)
	t.Cleanup(func() { log.SetOutput(os.Stderr) })
	offers := func() int { return strings.Count(logged.String(), " offered (") }
	if ans, _ := checkIn(t, s, setupForm); ans["main"] != nil {
		t.Fatalf("no image: offered %v", ans)
	}
	at := time.Now().Add(-time.Hour)
	publish(t, "feeder-build setup 0.3", at)
	if ans, _ := checkIn(t, s, setupForm); ans["main"] != nil {
		t.Fatalf("a setup image as bl616_main.bin: offered %v", ans)
	}
	publish(t, "no tag here", at.Add(time.Second))
	if ans, _ := checkIn(t, s, setupForm); ans["main"] != nil {
		t.Fatalf("an untagged image: offered %v", ans)
	}
	b := publish(t, "feeder-build main 0.2+gabcdef0", at.Add(2*time.Second))
	sha := fmt.Sprintf("%x", sha256.Sum256(b))
	for _, form := range []url.Values{setupForm, {"setup": {"0.1"}, "main": {"0.1+g1234567"}}, {"main": {"0.1+g1234567"}}} {
		ans, _ := checkIn(t, s, form)
		if ans["main"] != "0.2+gabcdef0" || ans["main_sha"] != sha || ans["main_size"] != float64(len(b)) {
			t.Errorf("form %v: answer %v, want main 0.2+gabcdef0 sha %s size %d", form, ans, sha, len(b))
		}
	}
	if n := offers(); n != 1 {
		t.Errorf("the offer logged %d times for one board and version, want 1:\n%s", n, logged.String())
	}
	for _, form := range []url.Values{{"setup": {"0.1"}, "main": {"0.2+gabcdef0"}}, {"main": {"0.2+gabcdef0"}}} {
		if ans, _ := checkIn(t, s, form); ans["main"] != nil || ans["main_sha"] != nil || ans["main_size"] != nil {
			t.Errorf("form %v: the version it has offered: %v", form, ans)
		}
	}
	b = publish(t, "feeder-build main 0.3", at.Add(3*time.Second))
	if ans, _ := checkIn(t, s, url.Values{"main": {"0.2+gabcdef0"}}); ans["main"] != "0.3" ||
		ans["main_sha"] != fmt.Sprintf("%x", sha256.Sum256(b)) {
		t.Errorf("a newer file: %v", ans)
	}
	if n := offers(); n != 2 {
		t.Errorf("a new version: logged %d offers in all, want 2", n)
	}
}

// routes the feeder has not: leak check, thresholds, cameras, clear, capture, photos, media, video, live,
// focus, model, the K230 image, the BLE wake - no route on either port
func TestRemovedRoutes(t *testing.T) {
	resetState(t)
	for _, c := range []struct{ method, path string }{
		{"POST", "/v1/devices/" + TestID + "/check"},
		{"PUT", "/v1/devices/" + TestID + "/check-answer"},
		{"DELETE", "/v1/devices/" + TestID + "/check-answer"},
		{"PUT", "/v1/devices/" + TestID + "/thresholds"},
		{"PUT", "/v1/devices/" + TestID + "/cameras/0"},
		{"POST", "/v1/devices/" + TestID + "/capture"},
		{"POST", "/v1/devices/" + TestID + "/focus"},
		{"POST", "/v1/focus/" + TestID + "/stream"},
		{"GET", "/v1/focus/" + TestID + "/live"},
		{"POST", "/v1/focus/" + TestID + "/cmd"},
		{"GET", "/v1/focus/" + TestID + "/cmd"},
		{"GET", "/v1/media/" + TestID + "-1794081605-p1"},
		{"POST", "/v1/media/" + TestID + "-1794081605-p1"},
		{"GET", "/v1/live/" + TestID + "/index.m3u8"},
		{"GET", "/v1/devices/" + TestID + "/model"},
		{"GET", "/v1/images/k230_rtt"},
		{"GET", "/v1/images/bl616_full"},
		{"POST", "/v1/devices/" + TestID + "/wake"},
	} {
		for name, mux := range map[string]*http.ServeMux{"app": appRoutes(), "boards": devRoutes()} {
			w := httptest.NewRecorder()
			mux.ServeHTTP(w, httptest.NewRequest(c.method, c.path, nil))
			if w.Code != http.StatusNotFound {
				t.Errorf("%s port: %s %s: %d, want 404", name, c.method, c.path, w.Code)
			}
		}
	}
	// and the boards' routes are not on the app's plain port
	for _, c := range []struct{ method, path string }{{"POST", "/v1/poll?id=" + TestID},
		{"POST", "/v1/devices/" + TestID + "/crash"}, {"GET", "/v1/images/bl616_main"}, {"POST", "/v1/devices/" + TestID + "/feed"}} {
		w := httptest.NewRecorder()
		appRoutes().ServeHTTP(w, httptest.NewRequest(c.method, c.path, nil))
		if w.Code == http.StatusOK {
			t.Errorf("app port: %s %s answered", c.method, c.path)
		}
	}
}

// TestCrashMetrics: a crash record with the metrics of the call: the crash's own uptime as cup= (ms), the metrics' up=
// (s) beside it
func TestCrashMetrics(t *testing.T) {
	s := testServer(t)
	form := url.Values{"image": {"main"}, "ver": {"0.1+g1234567"}, "n": {"1"}, "k": {"2"}, "t": {"feed"}, "cup": {"1234"},
		"c": {"7"}, "pc": {"a0001234"}, "v": {"0"}, "ra": {"a0005678"}, "sp": {"62fc0000"}, "st": {"9"}, "bt": {"a0001234"},
		"bat": {"3990"}, "chg": {"1"}, "up": {"17"}, "boots": {"13"}, "rst": {"00"}, "vdd": {"3300"}}
	if r := must(http.PostForm(s.URL+"/v1/devices/"+TestID+"/crash", form)); r.StatusCode != http.StatusOK {
		t.Fatal(r.Status)
	}
	mu.Lock()
	c := crashes[TestID]
	mu.Unlock()
	if len(c) != 1 || !strings.Contains(c[0].Record, "at 1234 ms") {
		t.Fatalf("%+v", c)
	}
	if m := c[0].Metrics; m["up"] != int64(17) || m["bat"] != 3990 || m["chg"] != true || m["boots"] != int64(13) {
		t.Fatalf("metrics %v", m)
	}
}

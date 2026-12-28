// Feeder server (SOFTWARE.md "Server"): each board checks in with its
// device ID (POST /v1/poll?id=, mTLS only, mtls.go), the app asks whether a board is online (GET /v1/devices/{id}), and
// the server keeps the boards' crash records (POST /v1/devices/{id}/crash, sent at a board's first API contact after a
// crash; listed by GET /v1/devices/{id}/crashes). Presence (each board's last check-in) is kept across a restart in
// FEEDER_STATE (state.go);
// crash records are kept on disk (FEEDER_CRASHES, one JSON line each): the board clears its own copy once the server
// answered, so a restart must not lose one. The server is the one source of truth for who uses which board: a phone is
// registered as a board's user when it is issued the board's pairing PIN (GET /v1/devices/{id}/pin?phone=); every
// phone lists all the boards that have a user (GET /v1/devices: one server per place, user 2026-12-04) and keeps no
// list of its own; DELETE /v1/devices/{id} takes a board off the server for everyone: its next check-in gets 410 Gone
// and it goes back to the setup firmware.
// The users are kept on disk (FEEDER_PHONES, one JSON object). Times are UTC.
// The main firmware's OTA (SOFTWARE.md "Check-in and OTA of the main firmware"): every check-in says the running
// image (setup= or main=) and the version in slot 0 (main=, "none" when empty); when FEEDER_IMAGES holds a
// bl616_main.bin tagged "feeder-build main <v>" with another v, the answer offers it with its SHA-256 and size, and the
// setup firmware fetches it from GET /v1/images/bl616_main (mTLS). Every check-in's form carries the board's metrics:
// the last ones in GET /v1/devices/{id} ("metrics"), every one appended to FEEDER_METRICS (one JSON line per check-in).
package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	_ "time/tzdata" // the zones built in: the schedule's zone loads without the system's tzdata
)

const (
	CheckinS  = 3600                     // the check-in interval the server gives the boards (FEEDER_CHECKIN_S: shorter for tests); per board: PUT .../intervals
	Addr      = ":8093"                  // FEEDER_ADDR: the app's plain HTTP port (LAN), not opened with FEEDER_DOMAIN (public.go: one TLS port)
	Data      = "/home/pi/feeder-server" // the Pi's data folder (deploy.sh); every path below defaults into it
	Crashes   = Data + "/crashes.jsonl"  // FEEDER_CRASHES
	Phones    = Data + "/phones.json"    // FEEDER_PHONES
	Images    = Data + "/images"         // FEEDER_IMAGES: bl616_main.bin (firmware/bl616_main: make publish)
	Metrics   = Data + "/metrics.jsonl"  // FEEDER_METRICS: every check-in's metrics
	Schedules = Data + "/schedule.json"  // FEEDER_SCHEDULE: per device its feedings (feed.go)
	Feeds     = Data + "/feeds.jsonl"    // FEEDER_FEEDS: every feeding report
	Tokens    = Data + "/tokens.json"    // FEEDER_TOKENS: per phone its FCM token
	States    = Data + "/state.json"     // FEEDER_STATE: alarms, open orders, intervals, the watch (state.go)
)

type Device struct {
	ID       string `json:"id"`
	Online   bool   `json:"online"`
	LastSeen int64  `json:"last_seen_s"` // seconds since the last check-in, -1 if never seen
	// when its next check-in is due (unix s; the app shows it in the phone's time zone), 0 if never seen
	NextCheckin int64  `json:"next_checkin"`
	SSID        string `json:"ssid"`   // the network it checked in from (not secret; the passphrase never comes)
	Phones      int    `json:"phones"` // its registered users (phones)
	// the battery as its last check-in said (bat=, -1 none); charging = on USB power then (chg=1)
	BatteryMV int  `json:"battery_mv"`
	Charging  bool `json:"charging"`
	// everything else its last check-in measured (MetricKeys), by the board's keys
	Metrics map[string]any `json:"metrics"`
	// the interval its next check-in's answer gives it
	Intervals Intervals `json:"intervals"`
	// the last Wi-Fi change through the server (wifi.go): pending, delivered, saved, failed, "" none
	WifiChange string `json:"wifi_change,omitempty"`
	// what waits for its check-ins: a Wi-Fi change at most
	Pending []Pending `json:"pending"`
	// the next scheduled feeding (unix s, 0 none), the latest feeding report (by when it ran), the failed-feeding alarm
	NextFeed int64     `json:"next_feed"`
	LastFeed *Feed     `json:"last_feed"`
	Alarm    AlarmView `json:"alarm"`
	// the device's state and what the app may offer in it (deviceState): the app draws its card and enables its
	// buttons from these, it does not work them out itself
	State   string   `json:"state"`
	Actions []string `json:"actions"`
	// silence (watch.go): since when its overdue check-in is missed (unix s of its last contact, 0 none); the planned
	// feeding whose report never came (unix s, 0 none; the alarm's reason "noreport")
	OfflineSince int64 `json:"offline_since"`
	Unconfirmed  int64 `json:"unconfirmed_feed"`
	// the feedings in a row that did not feed (failed or never reported), 0 after an OK one; the battery at or under
	// BatLowMV on the cell
	MissedFeeds int  `json:"missed_feeds"`
	BatteryLow  bool `json:"battery_low"`
	// the last feeding was served, but its return never saw the home magnet (home_err HomeErrUnseen): the drive
	// slips or is blocked (user 2026-12-28, a loose top part: "report ... as mechanical error ... to the application")
	Mechanical bool `json:"mechanical"`
	// RetryMinMV while the battery under it is what holds back the next feeding after a failed one (battery.go
	// retryTooLow), else 0: the app greys Feed now / Retry and says so, with
	// battery_rest_mv, the last reading as at rest (on USB less the charger's lift, battery.go), -1 unknown
	RetryMinMV    int   `json:"retry_min_mv"`
	RestMV        int   `json:"battery_rest_mv"`
	LowRestarts   int   `json:"battery_restarts"`     // restarts on a flat battery so far
	LastRestartAt int64 `json:"last_battery_restart"` // the newest one, unix s, 0 none
}

// MetricKeys: the check-in's metrics (firmware/bl616_common/metrics.c);
// kept only these, by type
var MetricKeys = map[string]bool{ // true: an integer, false: text
	"tdie": true, "vdd": true, // 0.1 C, mV
	"up": true, "boots": true, "rst": false, "crash": true, // s, count, GLB reset bits (hex), crash record count
	"free": true, "minfree": true, "blocks": true, // BL616 heap
	"rssi": true, "ch": true, "scan": true, "join": true, "dhcp": true, "fails": true, // this check-in's Wi-Fi
	"sw": true, "usbw": true, "hbnw": true, // since the last good check-in: slot switches, USB wakes, HBN wakes
	"wchg": true, // the last Wi-Fi change through the server: its wifi_check state (wifi.go)
	// the FPU found off in running code since the boot (crash_rec.c): how often, the first find's pc (hex) and task
	"fpoff": true, "fpoffpc": false, "fpofft": false,
}

// Sample is one check-in's metrics in the history file
type Sample struct {
	Device  string         `json:"device"`
	At      string         `json:"at"`
	Image   string         `json:"image"`
	Version string         `json:"version"`
	Main    string         `json:"main"`
	Bat     int            `json:"bat"`
	Chg     bool           `json:"chg"`
	Metrics map[string]any `json:"metrics"`
}

// Crash is one board crash record, as the board's `crash` prints it
type Crash struct {
	Device  string         `json:"device"`
	Build   string         `json:"build"` // "<image> <version>": the ELF to decode with
	Count   int            `json:"count"`
	At      string         `json:"received"`
	Record  string         `json:"record"`
	Metrics map[string]any `json:"metrics,omitempty"` // the board's metrics as it sent the record (every board call carries them)
}

type CheckIn struct {
	At      time.Time
	SSID    string
	Image   string // the running firmware: "setup" or "main"
	Version string
	Main    string // the version in slot 0 ("none": empty)
	Bat     int    // mV, -1 none
	Chg     bool
	Metrics map[string]any
	Told    int // the check-in interval in this check-in's answer: the one the board keeps until its next
}

// Intervals: a board's check-in interval in seconds, the server's default where 0
type Intervals struct {
	Checkin int `json:"checkin"`
}

// Image is the main firmware on offer: its version read from its own build tag, so the file is all there is to update
type Image struct {
	Version string
	SHA     string // of the .bin: what the board writes into slot 0 and reads back
	Size    int64
	mod     time.Time
}

var (
	idRe       = regexp.MustCompile(`^[0-9A-F]{12}$`) // the BL616 chip ID: its factory MAC, 12 upper-case hex digits
	mu         sync.Mutex
	seen       = map[string]CheckIn{}
	checkinS   = CheckinS
	intervals  = map[string]Intervals{} // per board, set at runtime (PUT /v1/devices/{id}/intervals); 0 = the default
	offered    = map[string]string{}    // per board the main version last offered: logged once per board and version
	pinKey     []byte                   // the BLE pairing PIN's key, shared with the firmware (FEEDER_PIN_KEY); never in the app
	crashes    = map[string][]Crash{}   // per board; a resend (the same record text) is kept once
	crashFile  = Crashes
	metricFile = Metrics
	hexRe      = regexp.MustCompile(`^[0-9a-f]{1,8}$`)
	phoneRe    = regexp.MustCompile(`^[0-9a-f]{16}$`) // a phone: its Android ID (Settings.Secure.ANDROID_ID)
	// per board its users; a board whose last phone left stays with an empty list (410 at its check-in), one never
	// registered is absent (no 410)
	phones    = map[string][]string{}
	phoneFile = Phones
	imageDir  = Images
	imageMeta = map[string]Image{} // by file, reread when its time stamp or size changes
	tagRe     = regexp.MustCompile(`feeder-build ([a-z_]+) ([0-9A-Za-z.+-]+)`)
	verRe     = regexp.MustCompile(`^[0-9A-Za-z.+-]{1,48}$`)
)

// image: imageDir/<name>.bin with its version from its build tag (for the firmware called want: "main"), or false
// (none, or not that image: not offered, not served)
func image(name, want string) (Image, bool) {
	path := filepath.Join(imageDir, name+".bin")
	st, err := os.Stat(path)
	if err != nil {
		return Image{}, false
	}
	mu.Lock()
	im, ok := imageMeta[name]
	mu.Unlock()
	if ok && im.mod.Equal(st.ModTime()) && im.Size == st.Size() {
		return im, im.Version != ""
	}
	b, err := os.ReadFile(path)
	if err != nil {
		log.Printf("image %s: %v", path, err)
		return Image{}, false
	}
	im = Image{SHA: fmt.Sprintf("%x", sha256.Sum256(b)), Size: int64(len(b)), mod: st.ModTime()}
	if m := tagRe.FindSubmatch(b); m != nil && string(m[1]) == want {
		im.Version = string(m[2])
		log.Printf("image %s: %s %s, %d bytes, sha256 %s", path, want, im.Version, im.Size, im.SHA)
	} else {
		log.Printf("image %s: no feeder-build %s tag: not offered", path, want)
	}
	mu.Lock()
	imageMeta[name] = im
	mu.Unlock()
	return im, im.Version != ""
}

// CrashKinds as the firmware names them (crash_rec.c kind_name)
var CrashKinds = []string{"?", "exception", "watchdog hang", "assert", "stack overflow", "malloc failed", "fatal"}

func reply(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(v); err != nil {
		log.Printf("reply: %v", err)
	}
}

// metrics: the form's known metrics (MetricKeys), integers parsed; anything else is dropped. Every call of a board
// carries them (user 2026-11-26: "add all metrics to all api calls"): the check-in, a feeding's report, a crash record
func metrics(r *http.Request) map[string]any {
	m := map[string]any{}
	for k, isInt := range MetricKeys {
		v := r.PostForm.Get(k)
		if v == "" || len(v) > 64 {
			continue
		}
		if !isInt {
			m[k] = v
		} else if n, err := strconv.ParseInt(v, 10, 64); err == nil {
			m[k] = n
		}
	}
	return m
}

// callMetrics: the metrics of a board call that is not a check-in (a feeding's report, a crash record), with the battery
// (bat= mV, chg=), which the check-in keeps in fields of its own; nil when the call carried none (an older firmware)
func callMetrics(r *http.Request) map[string]any {
	m := metrics(r)
	if n, err := strconv.Atoi(r.PostForm.Get("bat")); err == nil && n >= 0 && n <= 10000 {
		m["bat"] = n
		m["chg"] = r.PostForm.Get("chg") == "1"
	}
	if len(m) == 0 {
		return nil
	}
	return m
}

// appendSample: one check-in's metrics to the history file (not synced: a sample lost in a crash is harmless)
func appendSample(s Sample) {
	f, err := os.OpenFile(metricFile, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
	if err != nil {
		log.Printf("metrics %s: %v", metricFile, err)
		return
	}
	b, _ := json.Marshal(s)
	if _, err = f.Write(append(b, '\n')); err != nil {
		log.Printf("metrics %s: %v", metricFile, err)
	}
	f.Close()
}

// poll: the check-in, POST /v1/poll?id=<id> with the form ssid=, setup= or main=<running version>, main=<slot 0's
// version or none>, bat=, chg= and the metrics. Answer {"checkin":<s>} + a Wi-Fi change (wifi.go) + the main
// firmware's offer ("main","main_sha","main_size") when the published one differs from slot 0's
func poll(w http.ResponseWriter, r *http.Request) {
	id := r.URL.Query().Get("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, 4096)
	if err := r.ParseForm(); err != nil {
		http.Error(w, "form: "+err.Error(), http.StatusBadRequest)
		return
	}
	q := r.PostForm
	in := CheckIn{At: time.Now(), SSID: q.Get("ssid"), Main: q.Get("main"), Bat: -1, Chg: q.Get("chg") == "1", Metrics: metrics(r)}
	if b, err := strconv.Atoi(q.Get("bat")); err == nil && b >= 0 && b < 10000 {
		in.Bat = b
	}
	if v := q.Get("setup"); verRe.MatchString(v) {
		in.Image, in.Version = "setup", v
	} else if verRe.MatchString(in.Main) && in.Main != "none" {
		in.Image, in.Version = "main", in.Main // the main firmware: running = slot 0's
	}
	appendSample(Sample{id, in.At.UTC().Format(time.RFC3339), in.Image, in.Version, in.Main, in.Bat, in.Chg, in.Metrics})
	// a quiet answer to a board that waits (longpoll.go) is held, then made again from the start
	wait, fseq := waitOf(r), q.Get("fseq")
	var ans map[string]any
	for pass := 0; ; pass++ {
		var gone, quiet bool
		var told string
		ans, gone, quiet, told = checkInAnswer(id, q, fseq, &in)
		if gone {
			http.Error(w, "no user: back to setup", http.StatusGone)
			return
		}
		if pass > 0 || wait == 0 || !quiet {
			break
		}
		fseq = "" // its note is logged once
		if !held(r, id, in.Main, told, wait) {
			return // the board is gone: nobody to answer
		}
	}
	reply(w, ans)
}

// checkInAnswer: one check-in taken and its answer made (gone: the 410, no user left); quiet: the answer holds nothing
// new for the board, told is what it says (toldLocked)
func checkInAnswer(id string, q url.Values, fseq string, in *CheckIn) (ans map[string]any, gone, quiet bool, told string) {
	mu.Lock()
	iv := deviceIntervalsLocked(id)
	in.Told = iv.Checkin
	if p, ok := phones[id]; ok && len(p) == 0 {
		in.Told = 0 // back to the setup firmware: no check-ins until it is set up again (no next check-in time)
		seen[id] = *in
		unwatch(id)
		mu.Unlock()
		return nil, true, false, ""
	}
	checkInSync(id, fseq, q.Get("ford"))
	if c, ok := seen[id]; ok { // the battery of this check-in decides on a retry (battery.go retryTooLow), not the last one's
		restartSeen(id, c, *in)
		c.Bat, c.Chg, c.Metrics = in.Bat, in.Chg, in.Metrics
		seen[id] = c
	}
	ans = boardAnswer(id)
	ans["wait"] = HoldS
	checkInWifi(id, *in, ans)
	checkInHold(id, q, ans)        // test only (hold.go)
	checkInHome(id, q, ans)        // test only (home.go)
	in.Told = ans["checkin"].(int) // the 5-min wake mode's own interval, when in it
	seen[id] = *in
	sendLater(append(backOnline(id), checkInBattery(id, in.Bat, in.Chg)...))
	quiet, told = quietAnswer(ans), toldLocked(id)
	mu.Unlock()
	// the main firmware on offer to any image whose slot 0 holds another version (the setup firmware fetches it,
	// the main firmware switches to setup for it)
	if im, ok := image("bl616_main", "main"); ok && im.Version != in.Main && offers(id) {
		quiet = false
		ans["main"], ans["main_sha"], ans["main_size"] = im.Version, im.SHA, im.Size
		mu.Lock()
		first := offered[id] != im.Version
		offered[id] = im.Version
		mu.Unlock()
		if first {
			log.Printf("%s: main %s -> %s offered (%s running)", id, in.Main, im.Version, in.Image)
		}
	}
	return ans, false, quiet, told
}

// images: GET /v1/images/bl616_main, the main firmware's .bin as offered (the board checks its SHA-256 against the
// check-in answer's); the same file for every board, so any device certificate
func images(w http.ResponseWriter, r *http.Request) {
	name := r.PathValue("name")
	if name != "bl616_main" {
		http.NotFound(w, r)
		return
	}
	if _, ok := image(name, "main"); !ok {
		http.NotFound(w, r)
		return
	}
	http.ServeFile(SmallWrites{w}, r, filepath.Join(imageDir, name+".bin"))
}

// RecordMax: the most plaintext one TLS record to a board may carry. The boards' mbedTLS receive buffer is 4096 B
// (firmware defconfig CONFIG_MBEDTLS_SSL_MAX_CONTENT_LEN) and Go grows its records to 16 KB with no option to limit
// them (the board cannot ask either: Go has no max_fragment_length), so a long answer is written and flushed in
// pieces: one piece, one record. Found 2026-11-25: the first OTA download stopped after 3868 B at a 4764 B record
const RecordMax = 2048

// SmallWrites: a ResponseWriter whose body goes out in pieces of RecordMax at most, each flushed
type SmallWrites struct{ http.ResponseWriter }

func (s SmallWrites) Write(b []byte) (int, error) {
	done := 0
	for len(b) > 0 {
		n := min(len(b), RecordMax)
		k, err := s.ResponseWriter.Write(b[:n])
		done += k
		if err != nil {
			return done, err
		}
		if f, ok := s.ResponseWriter.(http.Flusher); ok {
			f.Flush()
		}
		b = b[n:]
	}
	return done, nil
}

// crash: a board's crash record (firmware/bl616_common/api.c api_crash_target), answered 200 once kept: only
// then does the board clear it. Kept once per record text
func crash(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	if err := r.ParseForm(); err != nil {
		http.Error(w, "form", http.StatusBadRequest)
		return
	}
	q := r.PostForm
	hx := map[string]uint64{}
	for _, k := range []string{"c", "pc", "v", "ra", "sp"} {
		if !hexRe.MatchString(q.Get(k)) {
			http.Error(w, k+": hex", http.StatusBadRequest)
			return
		}
		hx[k], _ = strconv.ParseUint(q.Get(k), 16, 32)
	}
	n, err1 := strconv.Atoi(q.Get("n"))
	kind, err2 := strconv.Atoi(q.Get("k"))
	// the uptime at the crash (ms): "cup" since the call carries the metrics too, whose "up" is the uptime now (s);
	// "up" alone from a firmware older than that
	at, mt := q.Get("cup"), callMetrics(r)
	if at == "" {
		at = q.Get("up")
		delete(mt, "up")
	}
	up, err3 := strconv.Atoi(at)
	st, err4 := strconv.Atoi(q.Get("st"))
	if err1 != nil || err2 != nil || err3 != nil || err4 != nil || n < 1 || q.Get("image") == "" || q.Get("ver") == "" {
		http.Error(w, "n, k, up, st, image, ver", http.StatusBadRequest)
		return
	}
	if kind < 0 || kind >= len(CrashKinds) {
		kind = 0
	}
	bt := ""
	for _, a := range strings.Split(q.Get("bt"), ",") {
		if hexRe.MatchString(a) {
			v, _ := strconv.ParseUint(a, 16, 32)
			bt += fmt.Sprintf(" 0x%08x", v)
		}
	}
	build := q.Get("image") + " " + q.Get("ver")
	rec := fmt.Sprintf("crash #%d (%s): %s in task '%s' at %d ms; mcause 0x%08x mepc 0x%08x mtval 0x%08x ra 0x%08x sp 0x%08x\n",
		n, build, CrashKinds[kind], q.Get("t"), up, hx["c"], hx["pc"], hx["v"], hx["ra"], hx["sp"])
	if st != 9 {
		rec += fmt.Sprintf("crash record incomplete: the recorder stopped at stage %d\n", st)
	}
	if m := q.Get("m"); m != "" { // a fatal error's own words (crash_rec_fatal)
		rec += fmt.Sprintf("crash message: %s\n", m)
	}
	rec += "crash backtrace:" + bt + "\n"
	mu.Lock()
	defer mu.Unlock()
	// the whole text, not (build, count): the count starts at 1 again after every send, so two crashes of one build
	// can share it; a resend after a lost answer is the same text
	for _, c := range crashes[id] {
		if c.Record == rec {
			reply(w, map[string]bool{"kept": true})
			return
		}
	}
	c := Crash{id, build, n, time.Now().UTC().Format(time.RFC3339), rec, mt}
	if err := appendLine(crashFile, c); err != nil {
		log.Printf("crash from %s not stored: %v", id, err)
		http.Error(w, "not stored", http.StatusInternalServerError) // the board keeps it and sends it again
		return
	}
	crashes[id] = append(crashes[id], c)
	log.Printf("crash from %s:\n%s", id, rec)
	reply(w, map[string]bool{"kept": true})
}

func loadCrashes() {
	b, err := os.ReadFile(crashFile)
	if os.IsNotExist(err) {
		return
	}
	if err != nil {
		log.Fatalf("crash records %s: %v", crashFile, err)
	}
	for _, l := range strings.Split(string(b), "\n") {
		var c Crash
		if l == "" {
			continue
		}
		if err := json.Unmarshal([]byte(l), &c); err != nil {
			log.Fatalf("crash records %s: %v", crashFile, err)
		}
		crashes[c.Device] = append(crashes[c.Device], c)
	}
}

func deviceCrashes(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	c := append([]Crash{}, crashes[id]...)
	mu.Unlock()
	reply(w, c)
}

// deviceInfo: a board's state for the app; mu held
func deviceInfo(id string) Device {
	c, ok := seen[id]
	d := Device{ID: id, LastSeen: -1, Phones: len(phones[id]), BatteryMV: -1, RestMV: -1, Intervals: deviceIntervalsLocked(id),
		WifiChange: wifiState(id), Pending: pending(id), LastFeed: lastFeed(id), Alarm: alarmView(id),
		MissedFeeds: missedFeeds(id), BatteryLow: batLow[id], Mechanical: homeUnseen(lastFeed(id))}
	if r := restarts[id]; len(r) > 0 {
		d.LowRestarts, d.LastRestartAt = len(r), r[len(r)-1].At
	}
	if t, ok := offlineSince[id]; ok {
		d.OfflineSince = t.Unix()
	}
	if t, ok := missed[id]; ok {
		d.Unconfirmed = t.Unix()
	}
	if s := nextFeed(id, time.Now()); s >= 0 {
		d.NextFeed = time.Now().Unix() + int64(s)
	}
	if ok {
		d.LastSeen = int64(time.Since(c.At).Seconds())
		d.SSID = c.SSID
		d.BatteryMV, d.Charging = c.Bat, c.Chg
		if c.Bat >= 0 {
			d.RestMV = restMV(c.Bat, c.Chg)
		}
		d.Metrics = c.Metrics
		// three check-ins missed: offline, by the interval the board was told (a new one is taken at its next
		// check-in: a shortened one judged at once made a board on the old 60 s "offline" for a minute)
		d.Online = d.LastSeen < int64(3*c.Told)
		d.NextCheckin = nextCheckin(id)
	}
	// a feeding ordered from the app and not reported yet, or a scheduled one due and not reported yet: one is in
	// progress, no second one (user 2026-11-27: "if feeding already in progress, should disable as well")
	p, due := planned[id]
	busy, low := feedNow[id] || (due && !p.After(time.Now())), retryTooLow(id)
	if d.Online && !busy && low {
		d.RetryMinMV = RetryMinMV
	}
	d.State, d.Actions = deviceState(d, busy || low)
	return d
}

// The device's state machine for the app (user 2026-11-27: "drive UI buttons from server", "base on device state
// machine", "feed now should be disabled if feeder self-shutdown and not presence"). One state, the most important
// first, and the actions the app may offer in it:
//
//	empty        out of food (the alarm empty)                                        feed
//	stuck        a feeding failed (stall, home, nofood)                               feed, dismiss
//	short        a feeding gave less than its portion (short)                         feed, dismiss
//	offline      a check-in overdue, or a planned feeding never reported (noreport)   setup; noreport: feed, dismiss too
//	battery_low  the battery at the notice level on the cell                          feed
//	mechanical   the last feeding was served, its return never saw the magnet         feed
//	ok           checking in, nothing wrong                                           feed
//	new          never checked in                                                     -
//
// "feed" (Feed now, the card's Retry / Feed now) is offered only while the board is present at the server and no
// feeding is ordered or in progress (told and not reported yet), and after a failed feeding only with the battery at
// RetryMinMV or more at rest (battery.go retryTooLow); "setup" (Set up again) is the app's own screen.
func deviceState(d Device, noFeed bool) (string, []string) {
	state, acts := "ok", []string{"feed"}
	switch r := d.Alarm.Reason; {
	case d.Alarm.Open && r == "empty":
		state = "empty"
	case d.Alarm.Open && r == "short":
		state, acts = "short", []string{"feed", "dismiss"}
	case d.Alarm.Open && r == NoReport:
		state, acts = "offline", []string{"feed", "setup", "dismiss"} // back at the server: the feeding it missed can be given now
	case d.Alarm.Open:
		state, acts = "stuck", []string{"feed", "dismiss"}
	case d.OfflineSince > 0:
		state, acts = "offline", []string{"setup"}
	case d.BatteryLow:
		state = "battery_low"
	case d.Mechanical:
		state = "mechanical"
	case d.LastSeen < 0:
		state, acts = "new", nil
	}
	if !d.Online || noFeed {
		acts = slices.DeleteFunc(acts, func(a string) bool { return a == "feed" })
	}
	if acts == nil {
		acts = []string{}
	}
	return state, acts
}

// nextCheckin: when the board's next check-in is due (unix s) by the interval its last one was told, now when it is
// overdue, 0 if never seen or sent back to setup (no user); mu held
func nextCheckin(id string) int64 {
	c, ok := seen[id]
	if !ok || c.Told == 0 {
		return 0
	}
	return max(c.At.Add(time.Duration(c.Told)*time.Second).Unix(), time.Now().Unix())
}

// withTime: every answer carries the server's time, X-Time: <unix s>: the boards set their wall clock from whatever
// exchange came last, no NTP
func withTime(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Time", strconv.FormatInt(time.Now().Unix(), 10))
		h.ServeHTTP(w, r)
	})
}

// deviceIntervalsLocked: a board's intervals, the default filled in; mu held
func deviceIntervalsLocked(id string) Intervals {
	iv := intervals[id]
	if iv.Checkin == 0 {
		iv.Checkin = checkinS
	}
	return iv
}

// setIntervals: PUT /v1/devices/{id}/intervals {"checkin":<s>}, 0 = back to the default; the board takes it with its
// next check-in's answer. Kept in memory (a restart goes back to the default)
func setIntervals(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	var iv Intervals
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&iv); err != nil {
		http.Error(w, "body: "+err.Error(), http.StatusBadRequest)
		return
	}
	// the firmware's limits (bl616_main/presence.c CHECKIN_MIN_S / CHECKIN_MAX_S): 5 s - 1 h
	if iv.Checkin != 0 && (iv.Checkin < 5 || iv.Checkin > 3600) {
		http.Error(w, "checkin: 5-3600 s, 0 = default", http.StatusBadRequest)
		return
	}
	mu.Lock()
	intervals[id] = iv
	got := deviceIntervalsLocked(id)
	mu.Unlock()
	log.Printf("%s: check-in every %d s", id, got.Checkin)
	reply(w, got)
}

func device(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	d := deviceInfo(id)
	mu.Unlock()
	reply(w, d)
}

// saveJSON: v to path through a synced temporary file (a crash leaves the old file or the new one, never half)
func saveJSON(path string, v any) error {
	b, err := json.Marshal(v)
	if err != nil {
		return err
	}
	tmp := path + ".tmp"
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	_, err = f.Write(b)
	if err == nil {
		err = f.Sync()
	}
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err == nil {
		err = os.Rename(tmp, path)
	}
	return err
}

func loadPhones() {
	b, err := os.ReadFile(phoneFile)
	if os.IsNotExist(err) {
		return
	}
	if err == nil {
		err = json.Unmarshal(b, &phones)
	}
	if err != nil {
		log.Fatalf("users %s: %v", phoneFile, err)
	}
}

// register: the phone becomes a user of the board (the PIN was issued to it); mu held
func register(id, phone string) error {
	for _, p := range phones[id] {
		if p == phone {
			return nil
		}
	}
	phones[id] = append(phones[id], phone)
	if err := saveJSON(phoneFile, phones); err != nil {
		phones[id] = phones[id][:len(phones[id])-1]
		return err
	}
	return nil
}

// deleteDevice: DELETE /v1/devices/{id}, the app's Delete: the feeder off this server for every phone (user 2026-12-04:
// one server per place, every allowed phone sees all its feeders); its users emptied, so its next check-in gets 410
// and it goes back to the setup firmware. 404 when it is not on the server (deleted from another phone)
func deleteDevice(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	defer mu.Unlock()
	old := phones[id]
	if len(old) == 0 {
		http.Error(w, "not on this server", http.StatusNotFound)
		return
	}
	phones[id] = []string{}
	if err := saveJSON(phoneFile, phones); err != nil {
		phones[id] = old
		log.Printf("users not stored: %v", err)
		http.Error(w, "not stored", http.StatusInternalServerError)
		return
	}
	reply(w, map[string]int{"phones": 0})
}

// allDevices: GET /v1/devices, every feeder on this server with its state: the app's list on every phone (user
// 2026-12-04: a family member who never set a feeder up sees it too; who may ask at all is the allowlist, auth.go)
func allDevices(w http.ResponseWriter, r *http.Request) {
	mu.Lock()
	list := []Device{}
	for id, ps := range phones {
		if len(ps) > 0 {
			list = append(list, deviceInfo(id))
		}
	}
	mu.Unlock()
	sort.Slice(list, func(i, j int) bool { return list[i].ID < list[j].ID })
	reply(w, list)
}

// PinLabel: the HMAC's domain label, so a feeder PIN never equals another product's PIN even under the same key
const PinLabel = "feeder-pin"

// pin: the board's BLE pairing passkey, HMAC-SHA256(key, PinLabel + the 6 ID bytes), first 4 bytes big-endian mod
// 10^6, as tools/provision_pin.py derived the one stored in the board; the app asks for it right before pairing. Open
// on the LAN
func pin(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	if pinKey == nil {
		http.Error(w, "no pairing key configured", http.StatusServiceUnavailable)
		return
	}
	b, err := hex.DecodeString(id)
	if err != nil {
		http.Error(w, "id", http.StatusBadRequest)
		return
	}
	// the phone it is issued to becomes a user of the board (every setup asks for the PIN)
	if phone := r.URL.Query().Get("phone"); phone != "" {
		if !phoneRe.MatchString(phone) {
			http.Error(w, "phone: 16 hex digits", http.StatusBadRequest)
			return
		}
		mu.Lock()
		err := register(id, phone)
		mu.Unlock()
		if err != nil {
			log.Printf("user %s of %s not stored: %v", phone, id, err)
			http.Error(w, "not stored", http.StatusInternalServerError)
			return
		}
	}
	m := hmac.New(sha256.New, pinKey)
	m.Write([]byte(PinLabel))
	m.Write(b)
	reply(w, map[string]string{"pin": fmt.Sprintf("%06d", binary.BigEndian.Uint32(m.Sum(nil)[:4])%1000000)})
}

// appRoutes: the app's routes on the plain port; the boards' (check-in, crash record, OTA image) only over mTLS
// (devRoutes, mtls.go)
func appRoutes() *http.ServeMux {
	m := http.NewServeMux()
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, r *http.Request) {
		// a browser at the bare name gets the download page (user 2026-12-04); everything else the "ok" it checks
		if strings.Contains(r.Header.Get("Accept"), "text/html") {
			http.Redirect(w, r, "/app", http.StatusFound)
			return
		}
		reply(w, "ok")
	})
	m.HandleFunc("GET /v1/devices/{id}", device)
	m.HandleFunc("GET /v1/devices/{id}/pin", pin)
	m.HandleFunc("PUT /v1/devices/{id}/intervals", setIntervals)
	m.HandleFunc("PUT /v1/devices/{id}/hold", putHold) // test only (hold.go)
	m.HandleFunc("GET /v1/devices/{id}/hold", getHold)
	m.HandleFunc("PUT /v1/devices/{id}/home", putHome) // test only (home.go)
	m.HandleFunc("GET /v1/devices/{id}/home", getHome)
	m.HandleFunc("PUT /v1/devices/{id}/wifi", putWifi)
	m.HandleFunc("GET /v1/devices/{id}/crashes", deviceCrashes)
	m.HandleFunc("DELETE /v1/devices/{id}", deleteDevice)
	m.HandleFunc("GET /v1/devices", allDevices)
	m.HandleFunc("PUT /v1/phones/{phone}/token", putToken)
	m.HandleFunc("GET /v1/devices/{id}/schedule", getSchedule)
	m.HandleFunc("PUT /v1/devices/{id}/schedule", putSchedule)
	m.HandleFunc("POST /v1/devices/{id}/feed-again", feedAgain)
	m.HandleFunc("GET /v1/devices/{id}/feeds", deviceFeeds)
	m.HandleFunc("POST /v1/devices/{id}/clear", clearAlarm)
	m.HandleFunc("GET /app", appPage) // the app shared from here (app.go)
	m.HandleFunc("GET /app/feeder.apk", appAPK)
	m.HandleFunc("GET /v1/app", appVersion)
	return m
}

func main() {
	addr, devAddr, tlsDir, fcmFile := Addr, DevAddr, TLSDir, FcmKeyFile
	for _, e := range []struct {
		name string
		v    *string
	}{{"FEEDER_ADDR", &addr}, {"FEEDER_DEV_ADDR", &devAddr}, {"FEEDER_TLS", &tlsDir}, {"FEEDER_CRASHES", &crashFile},
		{"FEEDER_PHONES", &phoneFile}, {"FEEDER_IMAGES", &imageDir}, {"FEEDER_METRICS", &metricFile},
		{"FEEDER_SCHEDULE", &scheduleFile}, {"FEEDER_FEEDS", &feedFile}, {"FEEDER_RESTARTS", &restartsFile}, {"FEEDER_TOKENS", &tokenFile},
		{"FEEDER_FCM_CREDENTIALS", &fcmFile}, {"FEEDER_STATE", &stateFile}, {"FEEDER_APP", &appDir},
		{"FEEDER_ALLOWED", &allowedFile}, {"FEEDER_NO_OFFER", &noOfferFile}} {
		if v := os.Getenv(e.name); v != "" {
			*e.v = v
		}
	}
	loadCrashes()
	loadPhones()
	loadFeeds()
	loadRestarts()
	loadJSON(scheduleFile, &schedules)
	loadJSON(tokenFile, &tokens)
	loadState()
	go keepState(time.Second)
	if err := loadFcm(fcmFile); err != nil {
		log.Printf("no FCM credentials %s (%v): failed feedings are only logged, not pushed", fcmFile, err)
	}
	if c, err := strconv.Atoi(os.Getenv("FEEDER_CHECKIN_S")); err == nil && c > 0 {
		checkinS = c
	}
	if v, err := strconv.Atoi(os.Getenv("FEEDER_BAT_LOW_MV")); err == nil && v > 0 {
		BatLowMV = v
	}
	if v, err := strconv.Atoi(os.Getenv("FEEDER_BAT_LOAD_LOW_MV")); err == nil && v > 0 {
		BatLoadLowMV = v
	}
	if v, err := strconv.Atoi(os.Getenv("FEEDER_RETRY_MIN_MV")); err == nil && v > 0 {
		RetryMinMV = v
	}
	for name, d := range map[string]*time.Duration{"FEEDER_WATCH_S": &WatchEvery, "FEEDER_NOREPORT_AFTER_S": &NoReportAfter,
		"FEEDER_OFFLINE_AFTER_S": &OfflineAfter, "FEEDER_OFFLINE_SILENCE_S": &OfflineSilence} {
		if v, err := strconv.Atoi(os.Getenv(name)); err == nil && v > 0 {
			*d = time.Duration(v) * time.Second
			log.Printf("%s=%d: the watch's test timing", name, v)
		}
	}
	if k, err := hex.DecodeString(os.Getenv("FEEDER_PIN_KEY")); err == nil && len(k) == 32 {
		pinKey = k
	} else {
		log.Printf("no FEEDER_PIN_KEY (64 hex digits): /v1/devices/{id}/pin answers 503")
	}
	if _, ok := image("bl616_main", "main"); !ok {
		log.Printf("no tagged %s: no main firmware offered", filepath.Join(imageDir, "bl616_main.bin"))
	}
	go watch(WatchEvery)
	go serveDevices(devAddr, tlsDir)     // the boards: mTLS on the LAN, in both modes
	if domain, ok := startPublic(); ok { // public.go: DuckDNS + Let's Encrypt, the app on its own TLS port
		pubAddr := PubAddr
		if a := os.Getenv("FEEDER_PUBLIC_ADDR"); a != "" {
			pubAddr = a
		}
		// the bench's port (user 2026-12-13: "setup test server on different port"): the app's routes in plain HTTP
		// without a phone key, for the test runner and tools on the LAN (the router forwards only 443 -> PubAddr);
		// only when FEEDER_TEST_ADDR is set (deploy.sh: :8094)
		if a := os.Getenv("FEEDER_TEST_ADDR"); a != "" {
			log.Printf("the bench's test port %s (plain HTTP, no phone key, LAN)", a)
			go func() { log.Fatal(http.ListenAndServe(a, withTime(appRoutes()))) }()
		}
		log.Printf("the app on %s as https://%s/ (no plain HTTP but the test port)", pubAddr, domain)
		log.Fatal(servePublic(pubAddr, withTime(phoneKeyed(appRoutes()))))
	}
	log.Printf("listening on %s (plain HTTP: no FEEDER_DOMAIN)", addr)
	log.Fatal(http.ListenAndServe(addr, withTime(appRoutes())))
}

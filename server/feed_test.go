package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

var (
	pushMu sync.Mutex
	pushed []string // "<token> <type> <id> <reason> <at>"
)

func fakePush(token string, data map[string]string) error {
	pushMu.Lock()
	defer pushMu.Unlock()
	if token == "tokGone" {
		return ErrUnregistered
	}
	pushed = append(pushed, strings.Join([]string{token, data["type"], data["id"], data["reason"], data["at"]}, " "))
	return nil
}

// pushes: what was pushed so far (the pushes on their way waited for), forgotten
func pushes() []string {
	notifying.Wait()
	pushMu.Lock()
	defer pushMu.Unlock()
	p := pushed
	pushed = nil
	slices.Sort(p)
	return p
}

// withPhones: the test device's users, two with an FCM token and one without
func withPhones(t *testing.T) {
	t.Helper()
	mu.Lock()
	phones[TestID] = []string{"aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "cccccccccccccccc"}
	tokens["aaaaaaaaaaaaaaaa"], tokens["bbbbbbbbbbbbbbbb"] = "tokA", "tokB"
	mu.Unlock()
}

func feedForm(result string, at int64) url.Values {
	return url.Values{"result": {result}, "servings": {"1"}, "steps": {"4096"}, "fill_before": {"3"}, "fill_after": {"2"},
		"at": {strconv.FormatInt(at, 10)}}
}

// postFeed: a feeding report as the board sends it, its status and answer
func postFeed(t *testing.T, s *httptest.Server, form url.Values) (int, map[string]any) {
	t.Helper()
	r, err := http.PostForm(s.URL+"/v1/devices/"+TestID+"/feed", form)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	var ans map[string]any
	if r.StatusCode == http.StatusOK {
		if err := json.NewDecoder(r.Body).Decode(&ans); err != nil {
			t.Fatal(err)
		}
	}
	return r.StatusCode, ans
}

func putSched(t *testing.T, s *httptest.Server, body string) int {
	t.Helper()
	return do(t, http.MethodPut, s.URL+"/v1/devices/"+TestID+"/schedule", body).StatusCode
}

// sched: a schedule body, four times ("-" before one: off) in zone
func sched(zone string, times ...string) string {
	ts := make([]string, len(times))
	for i, x := range times {
		ts[i] = fmt.Sprintf(`{"at":%q,"on":%v}`, strings.TrimPrefix(x, "-"), !strings.HasPrefix(x, "-"))
	}
	return `{"times":[` + strings.Join(ts, ",") + `],"zone":"` + zone + `"}`
}

// setSched: a schedule straight into the state (sorted as PUT stores it)
func setSched(zone string, times ...string) {
	var sc Schedule
	json.Unmarshal([]byte(sched(zone, times...)), &sc)
	slices.SortFunc(sc.Times, func(a, b FeedTime) int { return strings.Compare(a.At, b.At) })
	mu.Lock()
	schedules[TestID] = sc
	mu.Unlock()
}

// the next feeding in the schedule's zone: later today, tomorrow once past (also exactly at it), across midnight, off
// times skipped, all off or none -> -1; a day across the EU summer-time change is 23 or 25 hours long
func TestNextFeedTimeOfDay(t *testing.T) {
	resetState(t)
	riga, _ := time.LoadLocation("Europe/Riga")
	at := func(day, hhmm string, loc *time.Location) time.Time {
		tm, err := time.ParseInLocation("2006-01-02 15:04:05", day+" "+hhmm, loc)
		if err != nil {
			t.Fatal(err)
		}
		return tm
	}
	next := func(now time.Time) int {
		mu.Lock()
		defer mu.Unlock()
		return nextFeed(TestID, now)
	}
	if s := next(time.Now()); s != -1 {
		t.Errorf("no schedule: %d", s)
	}
	setSched("UTC", "07:30", "12:00", "17:00", "-23:50")
	for _, c := range []struct {
		now  time.Time
		want int
	}{
		{at("2026-11-25", "07:00:00", time.UTC), 1800},
		{at("2026-11-25", "07:29:59", time.UTC), 1},
		{at("2026-11-25", "07:30:00", time.UTC), 4.5 * 3600},
		{at("2026-11-25", "17:00:00", time.UTC), 14.5 * 3600},               // 23:50 is off: tomorrow's 07:30
		{at("2026-11-25", "09:00:00", time.FixedZone("UTC+2", 7200)), 1800}, // 07:00 UTC, given in another zone
	} {
		if s := next(c.now); s != c.want {
			t.Errorf("UTC 07:30/12:00/17:00/(23:50 off) at %v: %d s, want %d", c.now, s, c.want)
		}
	}
	setSched("Europe/Riga", "00:10", "-06:00", "-12:00", "23:50")
	for _, c := range []struct {
		now  string
		want int
	}{{"23:40:00", 600}, {"23:55:00", 900}, {"00:05:00", 300}, {"12:00:00", 42600}} {
		if s := next(at("2026-11-25", c.now, riga)); s != c.want {
			t.Errorf("Riga 00:10/23:50 at %s: %d s, want %d", c.now, s, c.want)
		}
	}
	setSched("Europe/Riga", "07:00", "12:00", "17:00", "22:00")
	// 2026-03-29 03:00 EET -> 04:00 EEST: from 22:30 the evening before to 07:00 is 7.5 h, not 8.5
	if s := next(at("2026-03-28", "22:30:00", riga)); s != 7*3600+1800 {
		t.Errorf("across the spring change: %d s, want %d", s, 7*3600+1800)
	}
	// 2026-10-25 04:00 EEST -> 03:00 EET: 9.5 h, not 8.5
	if s := next(at("2026-10-24", "22:30:00", riga)); s != 9*3600+1800 {
		t.Errorf("across the autumn change: %d s, want %d", s, 9*3600+1800)
	}
	setSched("Europe/Riga", "-07:00", "-12:00", "-17:00", "-22:00")
	if s := next(time.Now()); s != -1 {
		t.Errorf("all off: %d", s)
	}
}

// the schedule's routes: exactly four distinct times, a zone that loads; stored sorted, kept across a restart, in
// every answer ("servings":1); all off -> -1; 404 before any
func TestScheduleRoutes(t *testing.T) {
	s := testServer(t)
	if r := must(http.Get(s.URL + "/v1/devices/" + TestID + "/schedule")); r.StatusCode != http.StatusNotFound {
		t.Errorf("no schedule: %s", r.Status)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(-1) || ans["servings"] != float64(0) {
		t.Errorf("no schedule: %v", ans)
	}
	for _, bad := range []string{
		sched("Europe/Riga", "07:00", "12:00", "17:00"),
		sched("Europe/Riga", "07:00", "12:00", "17:00", "22:00", "23:00"),
		sched("Europe/Riga", "07:00", "12:00", "17:00", "24:00"),
		sched("Europe/Riga", "7:00", "12:00", "17:00", "22:00"),
		sched("Europe/Riga", "07:00", "12:00", "17:00", "-07:00"), // an off time keeps its value: still distinct
		sched("Mars/Olympus", "07:00", "12:00", "17:00", "22:00"),
		sched("", "07:00", "12:00", "17:00", "22:00"),
		`x`} {
		if c := putSched(t, s, bad); c != http.StatusBadRequest {
			t.Errorf("%s: %d, want 400", bad, c)
		}
	}
	body := sched("Europe/Riga", "22:00", "07:00", "-17:00", "12:00")
	if c := putSched(t, s, body); c != http.StatusOK {
		t.Fatalf("PUT: %d", c)
	}
	mu.Lock()
	schedules = map[string]Schedule{} // a restart: read back from the file
	mu.Unlock()
	loadJSON(scheduleFile, &schedules)
	r, err := http.Get(s.URL + "/v1/devices/" + TestID + "/schedule")
	if err != nil {
		t.Fatal(err)
	}
	var got Schedule
	json.NewDecoder(r.Body).Decode(&got)
	r.Body.Close()
	want := Schedule{[]FeedTime{{"07:00", true, "big"}, {"12:00", true, "big"}, {"17:00", false, "big"},
		{"22:00", true, "big"}}, "Europe/Riga"} // no portion sent: big
	if !slices.Equal(got.Times, want.Times) || got.Zone != want.Zone {
		t.Fatalf("GET after a restart: %+v", got)
	}
	mu.Lock()
	next := nextFeed(TestID, time.Now())
	mu.Unlock()
	ans, _ := checkIn(t, s, setupForm)
	if f := ans["feed"].(float64); f < float64(next-2) || f > float64(next) || ans["servings"] != float64(1) {
		t.Errorf("check-in answer %v, want feed ~%d, servings 1", ans, next)
	}
	if d := getDevice(t, s); d.NextFeed < time.Now().Unix() || d.NextFeed > time.Now().Unix()+86400 {
		t.Errorf("device view next_feed %d", d.NextFeed)
	}
	putSched(t, s, sched("Europe/Riga", "-07:00", "-12:00", "-17:00", "-22:00"))
	if ans, _ = checkIn(t, s, setupForm); ans["feed"] != float64(-1) || ans["servings"] != float64(0) {
		t.Errorf("all off: %v", ans)
	}
	if d := getDevice(t, s); d.NextFeed != 0 {
		t.Errorf("all off: next_feed %d", d.NextFeed)
	}
}

// an OK feeding: stored on disk, the device's last feeding, the answer a check-in answer (the next feeding), no push
func TestFeedOK(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	putSched(t, s, sched("Europe/Riga", "06:00", "10:00", "14:00", "18:00"))
	at := time.Now().Unix() - 5
	code, ans := postFeed(t, s, feedForm("ok", at))
	if code != http.StatusOK || ans["checkin"] != float64(CheckinS) || ans["feed"].(float64) < 0 || ans["servings"] != float64(1) {
		t.Fatalf("OK feeding: %d %v", code, ans)
	}
	b, err := os.ReadFile(feedFile)
	if err != nil || !strings.Contains(string(b), `"result":"ok"`) || !strings.Contains(string(b), `"steps":4096`) {
		t.Errorf("stored: %s %v", b, err)
	}
	d := getDevice(t, s)
	if d.LastFeed == nil || d.LastFeed.Result != "ok" || d.LastFeed.At != at || d.LastFeed.FillAfter != 2 || d.Alarm.Open {
		t.Errorf("device view: %+v %+v", d.LastFeed, d.Alarm)
	}
	if p := pushes(); len(p) != 0 {
		t.Errorf("pushed for an OK feeding: %v", p)
	}
}

// every failure opens the alarm: one push to every phone with a token, the answer's check-in 15 s; a resend of the
// same report and a second failure while it is open push nothing more; an OK feeding closes it
func TestFeedFailureAlarm(t *testing.T) {
	for _, reason := range []string{"stall", "home", "empty", "battery", "nofood", "short"} {
		s := testServer(t)
		withPhones(t)
		at := time.Now().Unix() - 3
		code, ans := postFeed(t, s, feedForm(reason, at))
		if code != http.StatusOK || ans["checkin"] != float64(15) {
			t.Errorf("%s: %d %v, want checkin 15", reason, code, ans)
		}
		a := strconv.FormatInt(at, 10)
		if p := pushes(); !slices.Equal(p, []string{"tokA feed_failed " + TestID + " " + reason + " " + a,
			"tokB feed_failed " + TestID + " " + reason + " " + a}) {
			t.Errorf("%s: pushed %v", reason, p)
		}
		if code, _ = postFeed(t, s, feedForm(reason, at)); code != http.StatusOK {
			t.Errorf("%s: resend %d", reason, code)
		}
		if b, _ := os.ReadFile(feedFile); strings.Count(string(b), "\n") != 1 {
			t.Errorf("%s: the resend stored again: %s", reason, b)
		}
		if d := getDevice(t, s); !d.Alarm.Open || d.Alarm.Reason != reason || d.Alarm.Since != at || d.MissedFeeds != 1 {
			t.Errorf("%s: device view %+v, missed %d", reason, d.Alarm, d.MissedFeeds)
		}
		// the next feeding fails too: told again, the alarm shows the newest (every failed serving is told)
		postFeed(t, s, feedForm("empty", at+60))
		b := strconv.FormatInt(at+60, 10)
		if p := pushes(); !slices.Equal(p, []string{"tokA feed_failed " + TestID + " empty " + b,
			"tokB feed_failed " + TestID + " empty " + b}) {
			t.Errorf("%s: the second failure pushed %v", reason, p)
		}
		if d := getDevice(t, s); d.Alarm.Reason != "empty" || d.Alarm.Since != at+60 || d.MissedFeeds != 2 {
			t.Errorf("%s: device view after the second failure %+v, missed %d", reason, d.Alarm, d.MissedFeeds)
		}
		if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(15) {
			t.Errorf("%s: check-in while open: %v", reason, ans)
		}
		if _, ans = postFeed(t, s, feedForm("ok", at+120)); ans["checkin"] != float64(CheckinS) {
			t.Errorf("%s: an OK feeding did not close the alarm: %v", reason, ans)
		}
		if d := getDevice(t, s); d.Alarm.Open || d.MissedFeeds != 0 {
			t.Errorf("%s: after an OK feeding: open %v, missed %d", reason, d.Alarm.Open, d.MissedFeeds)
		}
	}
}

// the open alarm's back-off: 15 s the first day, 60 s the second, 300 s the third, then normal; Feed again (a request)
// starts the fast pace again; never longer than the board's own interval
func TestAlarmBackoff(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	pushes()
	opened := func(ago time.Duration) {
		mu.Lock()
		alarms[TestID].Opened = time.Now().Add(-ago)
		mu.Unlock()
	}
	for _, c := range []struct {
		ago  time.Duration
		want int
	}{{time.Hour, 15}, {25 * time.Hour, 60}, {49 * time.Hour, 300}, {73 * time.Hour, CheckinS}} {
		opened(c.ago)
		if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(c.want) {
			t.Errorf("open for %v: checkin %v, want %d", c.ago, ans["checkin"], c.want)
		}
	}
	// Feed again accepted: the alarm is closed with it (2026-11-27), the normal check-in again
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(CheckinS) || ans["alarm"] != float64(0) {
		t.Errorf("after Feed again: %v, want checkin %d and alarm 0", ans, CheckinS)
	}
	postFeed(t, s, feedForm("stall", time.Now().Unix())) // an alarm again
	put(t, s, `{"checkin":10}`)
	if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(10) {
		t.Errorf("a 10 s board lengthened by the alarm: %v", ans["checkin"])
	}
}

// Feed again: the next answer (check-in or feeding report) says "feed":0 once, one serving, with or without a schedule;
// All clear closes the alarm: the normal check-in again
func TestFeedAgainAndClear(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	if r := must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil)); r.StatusCode != http.StatusOK {
		t.Fatal(r.Status)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(0) || ans["servings"] != float64(1) {
		t.Errorf("Feed again without a schedule: %v", ans)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["portion"] != float64(Portions[PortionDefault]) {
		t.Errorf("Feed again: portion %v, want the default", ans["portion"])
	}
	// Feed now with its size (user 2026-12-04): small told until the order is done; a wrong size refused
	if r := must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again?portion=small", "", nil)); r.StatusCode != http.StatusOK {
		t.Fatal(r.Status)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(0) || ans["portion"] != float64(Portions["small"]) {
		t.Errorf("Feed now small: %v", ans)
	}
	if r := must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again?portion=huge", "", nil)); r.StatusCode != http.StatusBadRequest {
		t.Errorf("portion huge: %s, want 400", r.Status)
	}
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil)) // a retry after it: the default again
	if ans, _ := checkIn(t, s, setupForm); ans["portion"] != float64(Portions[PortionDefault]) {
		t.Errorf("Feed again after Feed now small: portion %v", ans["portion"])
	}
	// state, not an event: told again at every contact until the board's report names the order
	ans, _ := checkIn(t, s, setupForm)
	if ans["feed"] != float64(0) || ans["order"] == nil {
		t.Errorf("Feed again not told again before its report: %v", ans)
	}
	f := feedForm("ok", time.Now().Unix())
	f.Set("order", strconv.FormatInt(int64(ans["order"].(float64)), 10))
	if _, a := postFeed(t, s, f); a["feed"] != float64(-1) || a["order"] != nil {
		t.Errorf("the report with the order did not acknowledge it: %v", a)
	}
	putSched(t, s, sched("UTC", "06:00", "10:00", "14:00", "18:00"))
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	if !getDevice(t, s).Alarm.Open {
		t.Fatal("no alarm after a stall")
	}
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if getDevice(t, s).Alarm.Open {
		t.Error("Feed again accepted: the alarm still open")
	}
	// a feeding from before the order (its report late) does not acknowledge it, and its failure is an alarm again
	if _, ans := postFeed(t, s, feedForm("stall", time.Now().Unix()-60)); ans["feed"] != float64(0) || ans["servings"] != float64(1) {
		t.Errorf("Feed again in an older feeding's answer: %v", ans)
	}
	// a board that sends no order acknowledges with a feeding made after it
	if _, ans := postFeed(t, s, feedForm("ok", time.Now().Unix())); ans["feed"].(float64) <= 0 {
		t.Errorf("after the Feed again: back to the schedule: %v", ans)
	}
	if r := must(http.Post(s.URL+"/v1/devices/"+TestID+"/clear", "", nil)); r.StatusCode != http.StatusOK {
		t.Fatal(r.Status)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(CheckinS) {
		t.Errorf("after All clear: %v", ans)
	}
	if getDevice(t, s).Alarm.Open {
		t.Error("open after All clear")
	}
}

// refused: an unknown result, a missing or bad field, a time far ahead; 410 for a board whose last phone left
func TestFeedRefused(t *testing.T) {
	s := testServer(t)
	now := time.Now().Unix()
	for _, f := range []url.Values{feedForm("jammed", now), feedForm("", now), feedForm("ok", 0),
		feedForm("ok", now+3600), {"result": {"ok"}, "at": {strconv.FormatInt(now, 10)}}} {
		if code, _ := postFeed(t, s, f); code != http.StatusBadRequest {
			t.Errorf("%v: %d, want 400", f, code)
		}
	}
	if b, _ := os.ReadFile(feedFile); len(b) != 0 {
		t.Errorf("a refused report stored: %s", b)
	}
	mu.Lock()
	phones[TestID] = []string{}
	mu.Unlock()
	if code, _ := postFeed(t, s, feedForm("ok", now)); code != http.StatusGone {
		t.Errorf("no user left: %d, want 410", code)
	}
}

// an offline record (a feeding while the server was out of reach) arrives late: stored, ordered by when it ran; an
// older failure after a newer OK opens no alarm and pushes nothing
func TestFeedOffline(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	now := time.Now().Unix()
	postFeed(t, s, feedForm("ok", now))
	if code, ans := postFeed(t, s, feedForm("stall", now-3600)); code != http.StatusOK || ans["checkin"] != float64(CheckinS) {
		t.Errorf("the late record: %d %v", code, ans)
	}
	d := getDevice(t, s)
	if d.LastFeed == nil || d.LastFeed.At != now || d.LastFeed.Result != "ok" || d.Alarm.Open {
		t.Errorf("after the late record: %+v %+v", d.LastFeed, d.Alarm)
	}
	if p := pushes(); len(p) != 0 {
		t.Errorf("pushed for an old failure: %v", p)
	}
	mu.Lock()
	n := len(feeds[TestID])
	feeds = map[string][]Feed{} // a restart: read back from the file
	mu.Unlock()
	loadFeeds()
	if n != 2 || len(feeds[TestID]) != 2 || lastFeed(TestID).At != now {
		t.Errorf("stored %d, read back %+v", n, feeds[TestID])
	}
}

// the phone's FCM token: kept on disk, checked
func TestToken(t *testing.T) {
	s := testServer(t)
	if r := do(t, http.MethodPut, s.URL+"/v1/phones/"+TestPhone+"/token", `{"token":"tok1"}`); r.StatusCode != http.StatusOK {
		t.Fatal(r.Status)
	}
	if r := do(t, http.MethodPut, s.URL+"/v1/phones/"+TestPhone+"/token", `{"token":""}`); r.StatusCode != http.StatusBadRequest {
		t.Errorf("an empty token: %s", r.Status)
	}
	mu.Lock()
	tokens = map[string]string{}
	mu.Unlock()
	loadJSON(tokenFile, &tokens)
	if tokens[TestPhone] != "tok1" {
		t.Errorf("tokens after a restart: %v", tokens)
	}
}

// TestFeedMetrics: a report carries the board's metrics and the two optional values (tests/test129); the same report
// sent again with the metrics of a later moment is still the same report
func TestFeedMetrics(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	at := time.Now().Unix() - 5
	form := feedForm("empty", at)
	for k, v := range map[string]string{"home_err": "-7", "bat_min": "3412", "open_ms": "640,10000,0", "topups": "2", "tries": "3", "bat": "3650", "chg": "0", "vdd": "3301", "up": "40",
		"boots": "12", "rst": "30", "free": "245000"} {
		form.Set(k, v)
	}
	if code, _ := postFeed(t, s, form); code != http.StatusOK {
		t.Fatal(code)
	}
	form.Set("up", "95") // the resend: later metrics, the same feeding
	form.Set("bat", "3640")
	if code, _ := postFeed(t, s, form); code != http.StatusOK {
		t.Fatal(code)
	}
	mu.Lock()
	got := feeds[TestID]
	mu.Unlock()
	if len(got) != 1 {
		t.Fatalf("%d reports stored, want 1", len(got))
	}
	f := got[0]
	if f.HomeErr == nil || *f.HomeErr != -7 || f.BatMin == nil || *f.BatMin != 3412 || f.OpenMs != "640,10000,0" ||
		f.Topups == nil || *f.Topups != 2 || f.Tries == nil || *f.Tries != 3 {
		t.Fatalf("home_err %v bat_min %v open_ms %q topups %v tries %v", f.HomeErr, f.BatMin, f.OpenMs, f.Topups, f.Tries)
	}
	if f.Metrics["bat"] != 3650 || f.Metrics["up"] != int64(40) || f.Metrics["rst"] != "30" || f.Metrics["boots"] != int64(12) {
		t.Fatalf("metrics %v", f.Metrics)
	}
	plain := feedForm("ok", at+1) // without them: an older firmware's report
	if code, _ := postFeed(t, s, plain); code != http.StatusOK {
		t.Fatal(code)
	}
	mu.Lock()
	f = feeds[TestID][1]
	mu.Unlock()
	if f.HomeErr != nil || f.BatMin != nil || f.Metrics != nil || f.OpenMs != "" || f.Topups != nil {
		t.Fatalf("plain report: %+v", f)
	}
	bad := feedForm("ok", at+2)
	bad.Set("bat_min", "x")
	if code, _ := postFeed(t, s, bad); code != http.StatusBadRequest {
		t.Fatalf("bad bat_min: %d", code)
	}
	bad = feedForm("ok", at+3)
	bad.Set("open_ms", "1,x")
	if code, _ := postFeed(t, s, bad); code != http.StatusBadRequest {
		t.Fatalf("bad open_ms: %d", code)
	}
	bad = feedForm("ok", at+4)
	bad.Set("topups", "-1")
	if code, _ := postFeed(t, s, bad); code != http.StatusBadRequest {
		t.Fatalf("bad topups: %d", code)
	}
	bad = feedForm("ok", at+5)
	bad.Set("tries", "0")
	if code, _ := postFeed(t, s, bad); code != http.StatusBadRequest {
		t.Fatalf("bad tries: %d", code)
	}
}

// the app's Feed now: in the pending list until the board's next answer takes it
func TestFeedNowPending(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	if p := getDevice(t, s).Pending; len(p) != 0 {
		t.Fatalf("pending before: %+v", p)
	}
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if p := getDevice(t, s).Pending; len(p) != 1 || p[0].Kind != "feed" || p[0].State != "waiting" ||
		time.Now().Unix()-p[0].Asked > 5 {
		t.Errorf("pending after Feed now: %+v", p)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(0) {
		t.Errorf("the check-in's answer: %v", ans)
	}
	if p := getDevice(t, s).Pending; len(p) != 1 || p[0].State != "sent" {
		t.Errorf("pending after the hand-over (kept until the report): %+v", p)
	}
	postFeed(t, s, feedForm("ok", time.Now().Unix()))
	if p := getDevice(t, s).Pending; len(p) != 0 {
		t.Errorf("pending after the board's report: %+v", p)
	}
}

// the History screen's list: the newest feeding first by when it ran, n limits it
func TestDeviceFeeds(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	list := func(q string) (int, []Feed) {
		r, err := http.Get(s.URL + "/v1/devices/" + TestID + "/feeds" + q)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		var f []Feed
		if r.StatusCode == http.StatusOK {
			if err := json.NewDecoder(r.Body).Decode(&f); err != nil {
				t.Fatal(err)
			}
		}
		return r.StatusCode, f
	}
	if code, f := list(""); code != http.StatusOK || f == nil || len(f) != 0 {
		t.Errorf("no feedings yet: %d %v", code, f)
	}
	now := time.Now().Unix()
	postFeed(t, s, feedForm("ok", now-7200))
	postFeed(t, s, feedForm("empty", now-60))
	postFeed(t, s, feedForm("ok", now-3600)) // an offline record arriving late
	_, f := list("")
	if len(f) != 3 || f[0].Result != "empty" || f[1].At != now-3600 || f[2].At != now-7200 {
		t.Errorf("order: %+v", f)
	}
	if _, f := list("?n=1"); len(f) != 1 || f[0].Result != "empty" {
		t.Errorf("n=1: %+v", f)
	}
	for _, q := range []string{"?n=0", "?n=x", "?n=101"} {
		if code, _ := list(q); code != http.StatusBadRequest {
			t.Errorf("%s: %d", q, code)
		}
	}
}

// the device's state machine for the app: one state, and the actions offered in it
func TestDeviceState(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	is := func(what, state string, acts ...string) {
		t.Helper()
		d := getDevice(t, s)
		if acts == nil {
			acts = []string{}
		}
		if d.State != state || !slices.Equal(d.Actions, acts) {
			t.Errorf("%s: state %q actions %v, want %q %v", what, d.State, d.Actions, state, acts)
		}
	}
	is("never seen", "new")
	checkIn(t, s, setupForm)
	is("checking in", "ok", "feed")
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	is("a feeding ordered: no second one", "ok")
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	is("a failed feeding", "stuck", "feed", "dismiss")
	postFeed(t, s, feedForm("empty", time.Now().Unix()+1))
	is("out of food: no dismiss", "empty", "feed")
	mu.Lock()
	alarms[TestID] = &Alarm{Reason: Shutdown, At: time.Now().Unix(), Opened: time.Now()}
	mu.Unlock()
	is("switched off for its battery: nothing to tap", "shutdown")
	mu.Lock()
	alarms[TestID] = &Alarm{Reason: NoReport, At: time.Now().Unix(), Opened: time.Now()}
	mu.Unlock()
	is("a feeding never reported, the feeder back: it can be given now", "offline", "feed", "setup", "dismiss")
	mu.Lock()
	delete(alarms, TestID)
	c := seen[TestID]
	c.At = time.Now().Add(-time.Duration(4*c.Told) * time.Second)
	seen[TestID] = c
	offlineSince[TestID] = c.At
	mu.Unlock()
	is("not present: no feed, set up again", "offline", "setup")
}

// DESIGN.md 11.1: a report is stored once per number, every answer acknowledges the highest one held, an order is
// taken off by the check-in that names it, a feeding cut by a reset is a failure
func TestFeedSync(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	if ans, _ := checkIn(t, s, setupForm); ans["ack"] != float64(0) {
		t.Errorf("ack with no feeding: %v", ans)
	}
	f := feedForm("ok", time.Now().Unix())
	f.Set("seq", "7")
	if _, ans := postFeed(t, s, f); ans["ack"] != float64(7) {
		t.Errorf("ack after seq 7: %v", ans)
	}
	f.Set("at", "0") // sent again by a board that lost the time: the same number is the same feeding
	if st, ans := postFeed(t, s, f); st != http.StatusOK || ans["ack"] != float64(7) {
		t.Errorf("the same number again: %d %v", st, ans)
	}
	mu.Lock()
	n := len(feeds[TestID])
	mu.Unlock()
	if n != 1 {
		t.Errorf("stored %d times, want once", n)
	}
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	ans, _ := checkIn(t, s, setupForm)
	order := strconv.FormatInt(int64(ans["order"].(float64)), 10)
	form := url.Values{}
	for k, v := range setupForm {
		form[k] = v
	}
	form.Set("fseq", "8")
	form.Set("ford", order)
	if ans, _ := checkIn(t, s, form); ans["order"] != nil || ans["feed"] == float64(0) {
		t.Errorf("the check-in named the order, still told: %v", ans)
	}
	r := feedForm("reset", time.Now().Unix()+1)
	r.Set("seq", "8")
	if st, ans := postFeed(t, s, r); st != http.StatusOK || ans["ack"] != float64(8) || ans["alarm"] != float64(1) {
		t.Errorf("a feeding cut by a reset: %d %v", st, ans)
	}
	if d := getDevice(t, s); d.State != "stuck" {
		t.Errorf("state after a reset in the feeding: %q", d.State)
	}
}

// a restart keeps the alarm, the open order and the interval (FEEDER_STATE); what was due while the server was down
// is not held against the board
func TestStateKept(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	checkIn(t, s, setupForm)
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	postFeed(t, s, feedForm("stall", time.Now().Unix()+1))
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	mu.Lock()
	alarms[TestID] = &Alarm{Reason: "stall", At: 7, Opened: time.Now()}
	intervals[TestID] = Intervals{Checkin: 15}
	c := seen[TestID]
	c.At = time.Now().Add(-time.Hour) // its last check-in an hour before the restart
	seen[TestID] = c
	mu.Unlock()
	saveState()
	file := stateFile
	resetState(t) // the restart: every map empty
	withPhones(t)
	stateFile = file
	loadState()
	d := getDevice(t, s)
	if !d.Alarm.Open || d.Alarm.Reason != "stall" || len(d.Pending) != 1 || d.Pending[0].Kind != "feed" || d.Intervals.Checkin != 15 {
		t.Errorf("after the restart: alarm %+v pending %+v intervals %+v", d.Alarm, d.Pending, d.Intervals)
	}
	watchdog(time.Now().Add(time.Second))
	if d := getDevice(t, s); d.OfflineSince != 0 {
		t.Errorf("offline right after the restart: %d", d.OfflineSince)
	}
	watchdog(time.Now().Add(OfflineAfter + time.Hour))
	if d := getDevice(t, s); d.OfflineSince == 0 {
		t.Error("still silent long after the restart: not offline")
	}
	ans, _ := checkIn(t, s, setupForm)
	if ans["feed"] != float64(0) {
		t.Errorf("the kept order not told at the next check-in: %v", ans)
	}
}

// the portion (user 2026-12-04): per time "small" or "big" (absent: big), anything else 400; the answer's "portion" is
// the next feeding's (1 small, 2 big); Feed now / Feed again: big
func TestSchedulePortion(t *testing.T) {
	s := testServer(t)
	soon := time.Now().In(time.UTC).Add(2 * time.Minute).Format("15:04")
	later := time.Now().In(time.UTC).Add(3 * time.Hour).Format("15:04")
	body := func(p string) string {
		return `{"times":[{"at":"` + soon + `","on":true,"portion":"` + p + `"},{"at":"` + later +
			`","on":true},{"at":"00:01","on":false},{"at":"00:02","on":false}],"zone":"UTC"}`
	}
	if c := putSched(t, s, body("medium")); c != http.StatusBadRequest {
		t.Errorf("portion medium: %d, want 400", c)
	}
	if c := putSched(t, s, body("small")); c != http.StatusOK {
		t.Fatalf("PUT small: %d", c)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["portion"] != float64(1) {
		t.Errorf("next feeding small: %v", ans)
	}
	var got Schedule
	r := must(http.Get(s.URL + "/v1/devices/" + TestID + "/schedule"))
	json.NewDecoder(r.Body).Decode(&got)
	r.Body.Close()
	for _, f := range got.Times {
		if want := map[bool]string{true: "small", false: "big"}[f.At == soon]; f.Portion != want {
			t.Errorf("GET %s portion %q, want %q", f.At, f.Portion, want)
		}
	}
	if c := putSched(t, s, body("big")); c != http.StatusOK {
		t.Fatalf("PUT big: %d", c)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["portion"] != float64(2) {
		t.Errorf("next feeding big: %v", ans)
	}
	putSched(t, s, body("small"))
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(0) || ans["portion"] != float64(2) {
		t.Errorf("Feed now: %v, want feed 0 portion 2 (big)", ans)
	}
}

// TestAlertToEveryPhone: a phone that never set this feeder up (no entry in its users) gets the alert too: every
// phone of this server sees every feeder (user 2026-12-04)
func TestAlertToEveryPhone(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	mu.Lock()
	tokens["dddddddddddddddd"] = "tokD" // a family phone, never at the setup
	mu.Unlock()
	at := time.Now().Unix() - 3
	postFeed(t, s, feedForm("stall", at))
	a := strconv.FormatInt(at, 10)
	if p := pushes(); !slices.Equal(p, []string{"tokA feed_failed " + TestID + " stall " + a,
		"tokB feed_failed " + TestID + " stall " + a, "tokD feed_failed " + TestID + " stall " + a}) {
		t.Errorf("pushed %v", p)
	}
}

// the portion checked on the closed chamber (2026-12-04): "short" is an alarm whose state offers Feed now and Dismiss,
// an "ok" feeding after it closes it; "over" (dropped 2026-12-05) is refused
func TestPortionShort(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	checkIn(t, s, setupForm) // present: Feed now offered
	at := time.Now().Unix() - 30
	postFeed(t, s, feedForm("short", at))
	pushes()
	if d := getDevice(t, s); !d.Alarm.Open || d.State != "short" || !slices.Equal(d.Actions, []string{"feed", "dismiss"}) {
		t.Errorf("short: %+v %s %v", d.Alarm, d.State, d.Actions)
	}
	if FeedResults["over"] {
		t.Errorf("over still accepted")
	}
	postFeed(t, s, feedForm("ok", at+10))
	if p := pushes(); len(p) != 0 {
		t.Errorf("pushed for an ok feeding: %v", p)
	}
	if d := getDevice(t, s); d.Alarm.Open || d.State != "ok" || d.LastFeed == nil || d.LastFeed.Result != "ok" || d.MissedFeeds != 0 {
		t.Errorf("ok after short: %+v %s %+v missed %d", d.Alarm, d.State, d.LastFeed, d.MissedFeeds)
	}
}

// a board without a user (not on any phone's list) pushes nothing; the listed one still does
func TestNoPushForBoardWithoutUser(t *testing.T) {
	testServer(t)
	withPhones(t)
	notify([]map[string]string{{"type": "battery_low", "id": "7C3E00000001"}, {"type": "offline", "id": TestID}})
	if k := kinds(); k != "tokA offline,tokB offline" {
		t.Fatalf("pushed %q", k)
	}
}

// a token FCM no longer knows is forgotten at the first push that finds it out; the others still get it
func TestUnregisteredTokenForgotten(t *testing.T) {
	testServer(t)
	withPhones(t)
	mu.Lock()
	tokens["cccccccccccccccc"] = "tokGone"
	mu.Unlock()
	notify([]map[string]string{{"type": "battery_low", "id": TestID}})
	if k := kinds(); k != "tokA battery_low,tokB battery_low" {
		t.Fatalf("pushed %q", k)
	}
	mu.Lock()
	_, kept := tokens["cccccccccccccccc"]
	mu.Unlock()
	if kept {
		t.Fatal("the unregistered token kept")
	}
	var saved map[string]string
	loadJSON(tokenFile, &saved)
	if _, ok := saved["cccccccccccccccc"]; ok || saved["aaaaaaaaaaaaaaaa"] != "tokA" {
		t.Fatalf("saved %v", saved)
	}
}

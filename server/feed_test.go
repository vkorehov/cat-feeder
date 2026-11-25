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
	want := Schedule{[]FeedTime{{"07:00", true}, {"12:00", true}, {"17:00", false}, {"22:00", true}}, "Europe/Riga"}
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
	for _, reason := range []string{"stall", "home", "empty", "battery", "nofood"} {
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
		postFeed(t, s, feedForm("stall", at+60))
		if p := pushes(); len(p) != 0 {
			t.Errorf("%s: pushed again while open: %v", reason, p)
		}
		if d := getDevice(t, s); !d.Alarm.Open || d.Alarm.Reason != reason || d.Alarm.Since != at {
			t.Errorf("%s: device view %+v", reason, d.Alarm)
		}
		if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(15) {
			t.Errorf("%s: check-in while open: %v", reason, ans)
		}
		if _, ans = postFeed(t, s, feedForm("ok", at+120)); ans["checkin"] != float64(CheckinS) {
			t.Errorf("%s: an OK feeding did not close the alarm: %v", reason, ans)
		}
		if d := getDevice(t, s); d.Alarm.Open {
			t.Errorf("%s: still open after an OK feeding", reason)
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
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(15) {
		t.Errorf("after Feed again: checkin %v, want 15", ans["checkin"])
	}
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
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(-1) {
		t.Errorf("Feed again handed over twice: %v", ans)
	}
	putSched(t, s, sched("UTC", "06:00", "10:00", "14:00", "18:00"))
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if _, ans := postFeed(t, s, feedForm("stall", time.Now().Unix())); ans["feed"] != float64(0) || ans["servings"] != float64(1) ||
		ans["checkin"] != float64(15) {
		t.Errorf("Feed again in a feeding's answer during the alarm: %v", ans)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["feed"].(float64) <= 0 {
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

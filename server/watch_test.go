package main

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"strconv"
	"strings"
	"testing"
	"time"
)

// kinds: the pushes so far as "<token> <type>"
func kinds() string {
	var k []string
	for _, p := range pushes() {
		f := strings.Fields(p)
		k = append(k, f[0]+" "+f[1])
	}
	return strings.Join(k, ",")
}

// feedPlanned: a Feed again handed over at a check-in: the board was told to feed now; that time, as the server keeps it
func feedPlanned(t *testing.T, s *httptest.Server) time.Time {
	t.Helper()
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/feed-again", "", nil))
	if ans, _ := checkIn(t, s, setupForm); ans["feed"] != float64(0) {
		t.Fatalf("no feeding told: %v", ans)
	}
	mu.Lock()
	defer mu.Unlock()
	return planned[TestID]
}

// a feeding reported in time: no alarm, no push
func TestWatchFeedConfirmed(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	p := feedPlanned(t, s)
	postFeed(t, s, feedForm("ok", p.Unix()))
	watchdog(p.Add(NoReportAfter + time.Minute))
	if k := kinds(); k != "" {
		t.Errorf("pushed: %s", k)
	}
	if d := getDevice(t, s); d.Alarm.Open || d.Unconfirmed != 0 {
		t.Errorf("device view: %+v %d", d.Alarm, d.Unconfirmed)
	}
}

// no report 10 min after the planned feeding: the alarm "noreport" and its push, once; a late OK report closes it
func TestWatchNoReportThenOK(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	p := feedPlanned(t, s)
	watchdog(p.Add(NoReportAfter - time.Minute))
	if k := kinds(); k != "" {
		t.Fatalf("before the 10 min: %s", k)
	}
	watchdog(p.Add(NoReportAfter + time.Second))
	at := strconv.FormatInt(p.Unix(), 10)
	if got := strings.Join(pushes(), ","); got != "tokA feed_failed "+TestID+" noreport "+at+",tokB feed_failed "+TestID+" noreport "+at {
		t.Fatalf("pushed: %s", got)
	}
	watchdog(p.Add(NoReportAfter + 2*time.Minute))
	if k := kinds(); k != "" {
		t.Errorf("pushed again: %s", k)
	}
	if d := getDevice(t, s); !d.Alarm.Open || d.Alarm.Reason != NoReport || d.Alarm.Since != p.Unix() || d.Unconfirmed != p.Unix() {
		t.Errorf("device view: %+v unconfirmed %d", d.Alarm, d.Unconfirmed)
	}
	if ans, _ := checkIn(t, s, setupForm); ans["checkin"] != float64(15) {
		t.Errorf("the alarm's back-off: %v", ans)
	}
	if _, ans := postFeed(t, s, feedForm("ok", p.Unix())); ans["checkin"] != float64(CheckinS) {
		t.Errorf("the late OK report did not close it: %v", ans)
	}
	if d := getDevice(t, s); d.Alarm.Open || d.Unconfirmed != 0 {
		t.Errorf("after the late report: %+v %d", d.Alarm, d.Unconfirmed)
	}
	if k := kinds(); k != "" {
		t.Errorf("pushed for the late OK: %s", k)
	}
}

// a late failure report keeps the alarm open with its own reason, no second push
func TestWatchNoReportThenFailure(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	p := feedPlanned(t, s)
	watchdog(p.Add(NoReportAfter + time.Second))
	pushes()
	postFeed(t, s, feedForm("empty", p.Unix()))
	if d := getDevice(t, s); !d.Alarm.Open || d.Alarm.Reason != "empty" || d.Unconfirmed != 0 {
		t.Errorf("device view: %+v %d", d.Alarm, d.Unconfirmed)
	}
	if k := kinds(); k != "" {
		t.Errorf("pushed again: %s", k)
	}
}

// a check-in overdue (its interval + 2 min): one "offline" push; back: one "online" push; the interval it was told
// counts (an alarm's 15 s back-off too)
func TestWatchOffline(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	checkIn(t, s, setupForm)
	mu.Lock()
	last := seen[TestID].At
	mu.Unlock()
	watchdog(last.Add(CheckinS*time.Second + OfflineAfter - time.Second))
	if k := kinds(); k != "" {
		t.Fatalf("not yet overdue: %s", k)
	}
	watchdog(last.Add(CheckinS*time.Second + OfflineAfter + time.Second))
	if got := pushes(); len(got) != 2 || !strings.HasPrefix(got[0], "tokA offline "+TestID) {
		t.Fatalf("pushed: %v", got)
	}
	watchdog(last.Add(2 * CheckinS * time.Second))
	if k := kinds(); k != "" {
		t.Errorf("pushed again in the same silence: %s", k)
	}
	if d := getDevice(t, s); d.OfflineSince != last.Unix() {
		t.Errorf("offline_since %d, want %d", d.OfflineSince, last.Unix())
	}
	checkIn(t, s, setupForm)
	if k := kinds(); k != "tokA online,tokB online" {
		t.Errorf("back: %s", k)
	}
	checkIn(t, s, setupForm)
	if k := kinds(); k != "" {
		t.Errorf("online pushed twice: %s", k)
	}
	if d := getDevice(t, s); d.OfflineSince != 0 {
		t.Errorf("offline_since %d after the check-in", d.OfflineSince)
	}
	// an open alarm's 15 s check-ins: overdue after 15 s + 2 min
	postFeed(t, s, feedForm("stall", time.Now().Unix()))
	pushes()
	mu.Lock()
	last, told := seen[TestID].At, seen[TestID].Told
	mu.Unlock()
	if told != 15 {
		t.Fatalf("told %d, want 15", told)
	}
	watchdog(last.Add(15*time.Second + OfflineAfter + time.Second))
	if k := kinds(); k != "tokA offline,tokB offline" {
		t.Errorf("overdue by the 15 s back-off: %q", k)
	}
}

// a board whose last phone left (410) or never seen: no push
func TestWatchUnusedAndUnseen(t *testing.T) {
	s := testServer(t)
	watchdog(time.Now().Add(48 * time.Hour))
	withPhones(t)
	feedPlanned(t, s)
	mu.Lock()
	phones[TestID] = []string{}
	mu.Unlock()
	if _, r := checkIn(t, s, setupForm); r.StatusCode != http.StatusGone {
		t.Fatalf("no user: %s", r.Status)
	}
	watchdog(time.Now().Add(48 * time.Hour))
	if k := kinds(); k != "" {
		t.Errorf("pushed: %s", k)
	}
	if d := getDevice(t, s); d.Alarm.Open || d.OfflineSince != 0 {
		t.Errorf("device view: %+v %d", d.Alarm, d.OfflineSince)
	}
}

// every answer to the board says whether the alarm is open ("alarm" 1/0; the board beeps): 0 healthy; 1 after a
// failure or a missing report; 0 after All clear, an OK feeding, a successful Feed again
func TestAnswerAlarmFlag(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	alarm := func(ans map[string]any) any { return ans["alarm"] }
	report := func(result string, at int64, steps int) url.Values { // distinct reports: one of a second is no resend
		f := feedForm(result, at)
		f.Set("steps", strconv.Itoa(steps))
		return f
	}
	if ans, _ := checkIn(t, s, setupForm); alarm(ans) != float64(0) {
		t.Fatalf("healthy: %v", ans)
	}
	if _, ans := postFeed(t, s, report("ok", time.Now().Unix(), 11)); alarm(ans) != float64(0) {
		t.Errorf("an OK feeding: %v", ans)
	}
	if _, ans := postFeed(t, s, report("stall", time.Now().Unix(), 12)); alarm(ans) != float64(1) {
		t.Errorf("a failure's answer: %v", ans)
	}
	if ans, _ := checkIn(t, s, setupForm); alarm(ans) != float64(1) {
		t.Errorf("a check-in while open: %v", ans)
	}
	must(http.Post(s.URL+"/v1/devices/"+TestID+"/clear", "", nil))
	if ans, _ := checkIn(t, s, setupForm); alarm(ans) != float64(0) {
		t.Errorf("after All clear: %v", ans)
	}
	p := feedPlanned(t, s) // a Feed again handed over
	watchdog(p.Add(NoReportAfter + time.Second))
	if ans, _ := checkIn(t, s, setupForm); alarm(ans) != float64(1) {
		t.Errorf("noreport: %v", ans)
	}
	if _, ans := postFeed(t, s, report("ok", p.Unix(), 1)); alarm(ans) != float64(0) {
		t.Errorf("the late OK report: %v", ans)
	}
	postFeed(t, s, report("nofood", time.Now().Unix(), 13))
	p = feedPlanned(t, s) // Feed again during the alarm, and it worked
	if _, ans := postFeed(t, s, report("ok", time.Now().Unix(), 14)); alarm(ans) != float64(0) || p.IsZero() {
		t.Errorf("a successful Feed again: %v", ans)
	}
	pushes()
}

func withForm(extra ...string) url.Values {
	f := url.Values{}
	for k, v := range setupForm {
		f[k] = v
	}
	for i := 0; i+1 < len(extra); i += 2 {
		f.Set(extra[i], extra[i+1])
	}
	return f
}

// the battery low on the cell: the notice once, again with each serving, gone once it charges
func TestBatteryLow(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV+BatLowClearMV+100), "chg", "0"))
	if k := kinds(); k != "" || getDevice(t, s).BatteryLow {
		t.Fatalf("a good battery: %s", k)
	}
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV), "chg", "0"))
	if got := strings.Join(pushes(), ","); got != "tokA battery_low "+TestID+"  ,tokB battery_low "+TestID+"  " {
		t.Fatalf("low: pushed %q", got)
	}
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV-50), "chg", "0"))
	if k := kinds(); k != "" || !getDevice(t, s).BatteryLow {
		t.Errorf("still low, a second check-in: pushed %q, low %v", k, getDevice(t, s).BatteryLow)
	}
	postFeed(t, s, feedForm("ok", time.Now().Unix()))
	if k := kinds(); k != "tokA battery_low,tokB battery_low" {
		t.Errorf("a serving on the low battery: pushed %q", k)
	}
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV+BatLowClearMV), "chg", "0")) // inside the hysteresis
	if !getDevice(t, s).BatteryLow {
		t.Error("cleared inside the hysteresis")
	}
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV-50), "chg", "1"))
	if getDevice(t, s).BatteryLow {
		t.Error("still low on USB power")
	}
	postFeed(t, s, feedForm("ok", time.Now().Unix()+1))
	if k := kinds(); k != "" {
		t.Errorf("after charging: pushed %q", k)
	}
}

// the board's last word before it shuts down for its battery: the alarm at once, every feeding it then misses told
// with that reason by the schedule alone, closed by its next check-in
func TestBatteryShutdown(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	putSched(t, s, sched("UTC", "06:00", "10:00", "14:00", "18:00"))
	checkIn(t, s, withForm("bat", "3300", "chg", "0", "alert", "battery"))
	if k := kinds(); k != "tokA feed_failed,tokB feed_failed" {
		t.Fatalf("the alert: pushed %q", k)
	}
	if d := getDevice(t, s); !d.Alarm.Open || d.Alarm.Reason != Shutdown {
		t.Fatalf("device view: %+v", d.Alarm)
	}
	mu.Lock()
	p1 := planned[TestID]
	mu.Unlock()
	if p1.IsZero() {
		t.Fatal("no feeding planned by the check-in's answer")
	}
	watchdog(p1.Add(NoReportAfter + time.Second))
	at := strconv.FormatInt(p1.Unix(), 10)
	if got := strings.Join(pushes(), ","); got != "tokA feed_failed "+TestID+" shutdown "+at+",tokB feed_failed "+TestID+" shutdown "+at {
		t.Fatalf("the first missed feeding: pushed %s", got)
	}
	mu.Lock()
	p2 := planned[TestID]
	mu.Unlock()
	if !p2.After(p1) {
		t.Fatalf("the watch did not go on by the schedule: %v after %v", p2, p1)
	}
	watchdog(p2.Add(NoReportAfter + time.Second))
	if k := kinds(); k != "tokA feed_failed,tokB feed_failed" {
		t.Errorf("the second missed feeding: pushed %q", k)
	}
	if d := getDevice(t, s); d.MissedFeeds != 2 || d.Alarm.Reason != Shutdown || d.Alarm.Since != p2.Unix() {
		t.Errorf("after two missed: %+v missed %d", d.Alarm, d.MissedFeeds)
	}
	checkIn(t, s, withForm("bat", "3700", "chg", "1")) // charged: it runs again
	if d := getDevice(t, s); d.Alarm.Open {
		t.Errorf("still open after its next check-in: %+v", d.Alarm)
	}
}

// the battery under load: a feeding whose bat_min came to BatLoadLowMV makes the battery low (the notice), and a stuck
// feeding on a low battery is told as stuck because of it at once; with a good battery a stall stays a stall
func TestStuckOnLowBattery(t *testing.T) {
	s := testServer(t)
	withPhones(t)
	checkIn(t, s, withForm("bat", strconv.Itoa(BatLowMV+BatLowClearMV+100), "chg", "0"))
	now := time.Now().Unix()
	stall := feedForm("stall", now)
	stall.Set("bat_min", strconv.Itoa(BatLoadLowMV+50))
	postFeed(t, s, stall)
	if got := strings.Join(pushes(), ","); !strings.Contains(got, "feed_failed "+TestID+" stall ") ||
		strings.Contains(got, "battery_low") {
		t.Fatalf("a stall on a good battery: pushed %q", got)
	}
	ok := feedForm("ok", now+1)
	ok.Set("bat_min", strconv.Itoa(BatLoadLowMV))
	postFeed(t, s, ok)
	if k := kinds(); k != "tokA battery_low,tokB battery_low" || !getDevice(t, s).BatteryLow {
		t.Fatalf("the cell sagged to the mark under load: pushed %q, low %v", k, getDevice(t, s).BatteryLow)
	}
	stall = feedForm("stall", now+2)
	stall.Set("bat_min", strconv.Itoa(BatLoadLowMV+200)) // low already: the stall is the battery's
	postFeed(t, s, stall)
	if got := strings.Join(pushes(), ","); !strings.Contains(got, "tokA feed_failed "+TestID+" "+StuckBattery+" ") {
		t.Fatalf("stuck on the low battery: pushed %q", got)
	}
	if r := getDevice(t, s).Alarm.Reason; r != StuckBattery {
		t.Fatalf("alarm reason %q", r)
	}
	charged := feedForm("ok", now+3)
	charged.Set("bat_min", strconv.Itoa(BatLoadLowMV-100))
	charged.Set("bat", "4150")
	charged.Set("chg", "1") // on USB power: the reading is not the cell's
	checkIn(t, s, withForm("bat", "4150", "chg", "1"))
	postFeed(t, s, charged)
	if getDevice(t, s).BatteryLow {
		t.Fatal("low on USB power")
	}
}

package main

// feed: the feeding, driven by the server (DESIGN.md 11). Every answer to a board (check-in or feeding report) says
// when the next feeding is ("feed": s from now, -1 none) and how much ("servings": 1 per feeding; "portion": 1 small,
// 2 big, that time's); the schedule (four times of the day, each on or off with its portion, local to the phone's IANA
// zone) lives here per device (FEEDER_SCHEDULE). Every feeding ends with POST /v1/devices/{id}/feed (mTLS), success or
// failure; its answer is a check-in answer. A failed feeding opens an alarm: a push to every phone of the device at
// once (fcm.go), and the board checks in often (AlarmSteps) until an OK feeding, the app's
// All clear (POST .../clear) or the back-off's end. Feed again (POST .../feed-again) answers the next contact with
// "feed":0. The reports are kept on disk (FEEDER_FEEDS, one JSON line each); the alarms and the orders in the kept
// state (state.go: a restart goes on with them).

import (
	"cmp"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"math"
	"net/http"
	"os"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	FeedTimes = 4   // a schedule's times of the day, exactly (user 2026-11-25, DESIGN.md 11)
	Servings  = 1   // per feeding
	FutureS   = 300 // a report's at= at most this far ahead of the server's clock (the board's clock drifts)
)

// FeedResults: what a feeding report may say; every one but "ok" is a failure (DESIGN.md 11). The portion checked on
// the closed chamber (user 2026-12-04): "short" fed less (an alarm). "over" (fed more) was dropped 2026-12-05 (user:
// "remove that over reporting": upright every normal serving fills all four beams). "battery" (not run for a low
// battery) went 2026-12-09 with the board's own battery stops (user: "let it just run")
var FeedResults = map[string]bool{"ok": true, "short": true, "stall": true, "home": true, "empty": true,
	"nofood": true, "reset": true}

// Fed: a result that fed the serving it should (not less)
func Fed(result string) bool { return result == "ok" }

// HomeErrUnseen: a report's home_err when the return never saw the magnet and only the full homing found home
// (firmware motor.h HOME_ERR_UNSEEN)
const HomeErrUnseen = 9999

// homeUnseen: a served feeding whose return never saw the magnet: the drive slips or is blocked, a mechanical fault
// the report's "ok" does not tell (2026-12-28 22:01: the top part loose, 6 tries, one portion served)
func homeUnseen(f *Feed) bool {
	return f != nil && Fed(f.Result) && f.HomeErr != nil && *f.HomeErr == HomeErrUnseen
}

// AlarmSteps: an open alarm's check-in interval by the time since it opened or the app's last request (user
// 2026-11-13/17): every 15 s the first day, every minute the second, every 5 min the third, then the
// normal interval
var AlarmSteps = []struct {
	Until time.Duration
	S     int
}{{24 * time.Hour, 15}, {48 * time.Hour, 60}, {72 * time.Hour, 300}}

// FeedTime: one time of the day ("HH:MM", local to the schedule's zone), fed only when on; an off time keeps its value
type FeedTime struct {
	At string `json:"at"`
	On bool   `json:"on"`
	// the serving's size (user 2026-12-04): "small" (one fill to the 40 % beam) or "big" (two such cycles), stored as
	// one of the two; absent in a PUT: big (the default)
	Portion string `json:"portion"`
}

// Portions: a schedule time's portion -> the board's answer's "portion" (firmware/bl616_main/feed.c maps it to its
// fill-stop beam); PortionDefault for a missing one and for Feed again (an alarm's retry); Feed now names its own
// (POST .../feed-again?portion=small|big, user 2026-12-04: "feed now should offer size of feeding now")
// FeedHow: a feeding's extra attempts to get the discs home. Push and Saw are the cut retry's strokes (back and on
// again towards home), Backoff the back-offs with a full homing, Reopen the reopens of a jammed close with a homing;
// Freed*: the jams each kind ended (home found after a stroke of it; 3 at most each)
type FeedHow struct {
	Push         int `json:"push"`
	Saw          int `json:"saw"`
	Backoff      int `json:"backoff"`
	Reopen       int `json:"reopen"`
	FreedPush    int `json:"freed_push"`
	FreedSaw     int `json:"freed_saw"`
	FreedBackoff int `json:"freed_backoff"`
	FreedReopen  int `json:"freed_reopen"`
}

// ParseHow: the report's how=push,saw,backoff,reopen,freed_push,freed_saw,freed_backoff,freed_reopen
func ParseHow(v string) (*FeedHow, bool) {
	p := strings.Split(v, ",")
	if len(p) != 8 {
		return nil, false
	}
	var n [8]int
	for i, s := range p {
		x, err := strconv.Atoi(s)
		if err != nil || x < 0 || x > 255 {
			return nil, false
		}
		n[i] = x
	}
	return &FeedHow{n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7]}, true
}

// OpenMsRe: a report's open_ms, the fill's open time (one value; up to four per-round values from boards before 2026-12-11)
var OpenMsRe = regexp.MustCompile(`^[0-9]{1,5}(,[0-9]{1,5}){0,3}$`)

var Portions = map[string]int{"small": 1, "big": 2}

const PortionDefault = "big"

// Schedule: a device's four feeding times (sorted) and the IANA zone they are in (the phone's)
type Schedule struct {
	Times []FeedTime `json:"times"`
	Zone  string     `json:"zone"`
}

// Feed: one feeding report as the board sent it
type Feed struct {
	Device     string `json:"device"`
	Result     string `json:"result"`
	Servings   int    `json:"servings"`
	Steps      int    `json:"steps"`
	FillBefore int    `json:"fill_before"`
	FillAfter  int    `json:"fill_after"`
	At         int64  `json:"at"`       // unix s: when the feeding ran (an offline record arrives late)
	Received   int64  `json:"received"` // unix s: when the server got it
	// optional (to judge a serving without the console): the home found at the end against the step
	// count (signed steps), and the lowest battery reading during the moves (mV); nil: not sent
	HomeErr *int `json:"home_err,omitempty"`
	BatMin  *int `json:"bat_min,omitempty"`
	// the feeding's number in the board's own log (DESIGN.md 11.1): a report is stored once per number, and every
	// answer's "ack" tells the board the highest one held; nil: a board without the log
	Seq *int `json:"seq,omitempty"`
	// ms the upper disc stayed open after its first granule (one value since 2026-12-11, when the top-ups went; "a,b,c"
	// per fill round from boards before it, still accepted; near the cap of 20 s fully open the cap may have ended it,
	// else the averaged beams closed it; 2026-12-04, to see what ended a fill); "": a board before it
	OpenMs string `json:"open_ms,omitempty"`
	// 1 + the extra attempts to get the discs home in the serving: the longer search for the magnet, each back-off
	// with a full homing, each reopen of a jammed close (user 2026-12-07: "need to report attempt count if more then
	// one attempt was done to serve"); nil: a board before it
	Tries *int `json:"tries,omitempty"`
	// the extra attempts by kind and what ended the jam (user 2026-12-13: "get finer stats of what helped"); nil: one
	// try, or a board before it
	How *FeedHow `json:"how,omitempty"`
	// where the closing disc was held in the last jam a retry ended: steps from home, negative = the upper disc still
	// open that far (the board's estimate from the stroke that freed it: it backed off b steps and met the magnet's
	// edge after e, so the jam was e - b before the edge; user 2026-12-13: "we need to see stats on which step jam
	// occurs"); nil: no jam ended by a retry
	JamAt *int `json:"jam_at,omitempty"`
	// the board's metrics as it sent the report (every board call carries them); not part of a report's identity
	Metrics map[string]any `json:"metrics,omitempty"`
}

// sameFeed: the same report again (the board resends one whose answer was lost): everything the board wrote about the
// feeding, not when it arrived nor the metrics of the moment it was sent
func sameFeed(a, b Feed) bool {
	return a.Device == b.Device && a.Result == b.Result && a.Servings == b.Servings && a.Steps == b.Steps &&
		a.FillBefore == b.FillBefore && a.FillAfter == b.FillAfter && a.At == b.At && sameInt(a.HomeErr, b.HomeErr) &&
		sameInt(a.BatMin, b.BatMin) && a.OpenMs == b.OpenMs && sameInt(a.Tries, b.Tries)
}

func sameInt(a, b *int) bool { return (a == nil) == (b == nil) && (a == nil || *a == *b) }

// Alarm: a device's open alarm after a failed feeding
type Alarm struct {
	Reason string
	At     int64     // when the failed feeding ran (unix s)
	Opened time.Time // the back-off counts from here, or from the app's last request
}

// AlarmView: the alarm in GET /v1/devices/{id}
type AlarmView struct {
	Open   bool   `json:"open"`
	Reason string `json:"reason,omitempty"`
	Since  int64  `json:"since,omitempty"` // unix s: when the failed feeding ran
}

var (
	hhmmRe       = regexp.MustCompile(`^([01][0-9]|2[0-3]):[0-5][0-9]$`)
	schedules    = map[string]Schedule{}
	scheduleFile = Schedules
	feeds        = map[string][]Feed{} // per device every report, in arrival order
	feedFile     = Feeds
	alarms       = map[string]*Alarm{}
	askedAt      = map[string]time.Time{} // per device the app's last request (Feed again): the fast pace again
	feedNow      = map[string]bool{}      // per device a Feed now / Feed again, told at every answer until its report
	feedTold     = map[string]bool{}      // ... an answer carried it already (the pending list says "sent")
	feedPortion  = map[string]string{}    // ... its portion when Feed now named one (none: PortionDefault)
	tokens       = map[string]string{}    // phone -> FCM token
	tokenFile    = Tokens
	notifying    sync.WaitGroup // the pushes on their way (the tests wait for them)
)

// nextFeed: seconds from now to the device's next feeding (an "on" time of its schedule, in its zone: a day across a
// daylight-saving change is 23 or 25 hours long), -1 none; mu held
func nextFeed(id string, now time.Time) int {
	s, _ := nextFeedTime(id, now)
	return s
}

// nextFeedTime: nextFeed and that time's portion (PortionDefault with none); mu held
func nextFeedTime(id string, now time.Time) (int, string) {
	sc, ok := schedules[id]
	if !ok {
		return -1, PortionDefault
	}
	loc, err := time.LoadLocation(sc.Zone)
	if err != nil {
		log.Printf("%s: zone %q: %v", id, sc.Zone, err)
		return -1, PortionDefault
	}
	local := now.In(loc)
	best, portion := -1, PortionDefault
	for _, f := range sc.Times {
		if !f.On {
			continue
		}
		h, _ := strconv.Atoi(f.At[:2])
		m, _ := strconv.Atoi(f.At[3:])
		for d := 0; d < 2; d++ { // today's, else tomorrow's
			t := time.Date(local.Year(), local.Month(), local.Day()+d, h, m, 0, 0, loc)
			if t.After(now) {
				// rounded up: never told a second early, and the app's "next feeding" reads 22:00, not 21:59
				if s := int(math.Ceil(t.Sub(now).Seconds())); best < 0 || s < best {
					best, portion = s, cmp.Or(f.Portion, PortionDefault)
				}
				break
			}
		}
	}
	return best, portion
}

// boardAnswer: what every answer to the board carries: the next check-in (an open alarm's back-off, only ever
// sooner), the next feeding (a Feed again first, once) and whether the alarm is open ("alarm" 1/0); mu held
func boardAnswer(id string) map[string]any {
	checkin := deviceIntervalsLocked(id).Checkin
	if s := alarmS(id); s > 0 && s < checkin {
		checkin = s
	}
	now := time.Now()
	feed, portion := nextFeedTime(id, now)
	if feedNow[id] && retryTooLow(id) { // an order still open after a failure on a flat battery: dropped, not repeated
		delete(feedNow, id)
		delete(feedPortion, id)
		log.Printf("%s: feed again dropped: battery %d mV, a retry needs %d at rest", id, seen[id].Bat, RetryMinMV)
	}
	if feedNow[id] {
		portion = cmp.Or(feedPortion[id], PortionDefault) // Feed now's own portion, Feed again: the default serving
		// state, not an event (user 2026-11-27: "board should ack all commands and eventually consistent state should
		// be achieved"): told at every contact until the board's feeding report acknowledges it (feedReport), so an
		// answer the board never got loses nothing
		feed = 0
		feedTold[id] = true
	}
	servings := Servings
	if feed < 0 {
		servings = 0
	}
	// the feeding told is watched for its report (watch.go); one already due stays watched until its report or the
	// alarm (a check-in between a feeding and its report must not move the watch to tomorrow's)
	if p, ok := planned[id]; !ok || p.After(now) {
		if feed < 0 {
			delete(planned, id)
		} else {
			planned[id] = now.Add(time.Duration(feed) * time.Second)
		}
	}
	alarm := 0
	if alarms[id] != nil {
		alarm = 1 // the board beeps while it is open (DESIGN.md 11 "A failed feeding also beeps")
	}
	ans := map[string]any{"checkin": checkin, "feed": feed, "servings": servings, "portion": Portions[portion],
		"alarm": alarm, "ack": ackSeq(id)}
	if feedNow[id] {
		ans["order"] = askedAt[id].Unix() // the board's report carries it back: the acknowledgement
	}
	return ans
}

// alarmS: an open alarm's check-in interval by AlarmSteps, 0 none (or past the back-off); mu held
func alarmS(id string) int {
	a := alarms[id]
	if a == nil {
		return 0
	}
	from := a.Opened
	if t := askedAt[id]; t.After(from) {
		from = t
	}
	for _, st := range AlarmSteps {
		if time.Since(from) < st.Until {
			return st.S
		}
	}
	return 0
}

// alarmView: the device's alarm for the app; mu held
func alarmView(id string) AlarmView {
	if a := alarms[id]; a != nil {
		return AlarmView{Open: true, Reason: a.Reason, Since: a.At}
	}
	return AlarmView{}
}

// missedFeeds: how many feedings in a row did not feed, up to now: the failed reports since the last OK one and the
// planned ones no report came for (watch.go); mu held
func missedFeeds(id string) int {
	last := int64(0)
	for _, f := range feeds[id] {
		if Fed(f.Result) && f.At > last {
			last = f.At
		}
	}
	n := unreported[id]
	for _, f := range feeds[id] {
		if !Fed(f.Result) && f.At > last {
			n++
		}
	}
	return n
}

// lastFeed: the device's latest feeding by when it ran (not when it arrived), nil none; mu held
func lastFeed(id string) *Feed {
	var last *Feed
	for i, f := range feeds[id] {
		if last == nil || f.At >= last.At {
			last = &feeds[id][i]
		}
	}
	if last == nil {
		return nil
	}
	c := *last
	return &c
}

// feed: POST /v1/devices/{id}/feed (mTLS, own ID), form result=, servings=, steps=, fill_before=, fill_after=, at=:
// a feeding's report, stored (synced) before the answer, which is a check-in answer. The newest feeding decides the
// alarm: a failure opens it (a push to every phone), "ok" closes it; an older one arriving late is only stored. A
// resend of the same report is stored and pushed once
func feed(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, 1024)
	if err := r.ParseForm(); err != nil {
		http.Error(w, "form: "+err.Error(), http.StatusBadRequest)
		return
	}
	q := r.PostForm
	f := Feed{Device: id, Result: q.Get("result"), Received: time.Now().Unix(), Metrics: callMetrics(r)}
	ints := map[string]*int{"servings": &f.Servings, "steps": &f.Steps, "fill_before": &f.FillBefore, "fill_after": &f.FillAfter}
	bad := !FeedResults[f.Result]
	for k, p := range ints {
		v, err := strconv.Atoi(q.Get(k))
		bad = bad || err != nil || v < -1 || v > 1<<24
		*p = v
	}
	if v := q.Get("home_err"); v != "" { // signed steps
		n, err := strconv.Atoi(v)
		bad = bad || err != nil || n < -1<<24 || n > 1<<24
		f.HomeErr = &n
	}
	if v := q.Get("bat_min"); v != "" {
		n, err := strconv.Atoi(v)
		bad = bad || err != nil || n < 0 || n > 10000
		f.BatMin = &n
	}
	if v := q.Get("seq"); v != "" {
		n, err := strconv.Atoi(v)
		bad = bad || err != nil || n < 1 || n > 1<<30
		f.Seq = &n
	}
	if v := q.Get("open_ms"); v != "" {
		bad = bad || !OpenMsRe.MatchString(v)
		f.OpenMs = v
	}
	// "topups" from a board before 2026-12-11 (the top-ups are gone) is ignored
	if v := q.Get("tries"); v != "" {
		n, err := strconv.Atoi(v)
		bad = bad || err != nil || n < 1 || n > 255
		f.Tries = &n
	}
	if v := q.Get("how"); v != "" {
		h, ok := ParseHow(v)
		bad = bad || !ok
		f.How = h
	}
	if v := q.Get("jam_at"); v != "" {
		n, err := strconv.Atoi(v)
		bad = bad || err != nil || n < -32768 || n > 32767
		f.JamAt = &n
	}
	at, err := strconv.ParseInt(q.Get("at"), 10, 64)
	if err == nil && at == 0 && f.Seq != nil {
		at = f.Received // a board that does not know the time (no answer of the server yet): the server's
	}
	f.At = at
	if bad || err != nil || at <= 0 || at > time.Now().Unix()+FutureS {
		http.Error(w, "result=ok|short|stall|home|empty|nofood|reset, servings=, steps=, fill_before=, fill_after= (integers), at=<unix s>; optional home_err=<steps>, bat_min=<mV>, open_ms=<ms>, tries=<n>, how=<8 counts>, jam_at=<steps> and the metrics",
			http.StatusBadRequest)
		return
	}
	mu.Lock()
	if p, ok := phones[id]; ok && len(p) == 0 {
		mu.Unlock()
		http.Error(w, "no user: back to setup", http.StatusGone)
		return
	}
	// the same report again: by its number when the board numbers them (the same number and result, within a day:
	// a number counted again after a full erase is a new feeding), else by its content
	resend := slices.ContainsFunc(feeds[id], func(o Feed) bool {
		if f.Seq != nil && o.Seq != nil {
			return *o.Seq == *f.Seq && o.Result == f.Result && max(o.At-f.At, f.At-o.At) < 86400
		}
		return sameFeed(o, f)
	})
	confirm(id, f.At)
	// the board's acknowledgement of a Feed now / Feed again: the report names the order it fed for (order=<the
	// answer's "order">); a board that sends none acknowledges with a feeding made after the order
	if feedNow[id] {
		o := q.Get("order")
		if o == strconv.FormatInt(askedAt[id].Unix(), 10) || (o == "" && f.At >= askedAt[id].Unix()-FeedAckSkewS) {
			delete(feedNow, id)
			delete(feedPortion, id)
			log.Printf("%s: feed again done (%s)", id, f.Result)
		}
	}
	var msgs []map[string]string
	if !resend {
		newest := lastFeed(id)
		if err := appendLine(feedFile, f); err != nil {
			mu.Unlock()
			log.Printf("%s: feeding not stored: %v", id, err)
			http.Error(w, "not stored", http.StatusInternalServerError) // the board keeps it and sends it again
			return
		}
		feeds[id] = append(feeds[id], f)
		log.Printf("%s: feeding %s at %s: %d servings, %d steps, fill %d -> %d", id, f.Result,
			time.Unix(f.At, 0).UTC().Format(time.RFC3339), f.Servings, f.Steps, f.FillBefore, f.FillAfter)
		// the battery under load: the cell sagged to the mark in the moves (not on USB power) -> low, as idle
		if f.BatMin != nil && *f.BatMin > 0 && *f.BatMin <= BatLoadLowMV && f.Metrics["chg"] != true && !batLow[id] {
			batLow[id] = true
			log.Printf("%s: battery low under load (%d mV in the moves)", id, *f.BatMin)
		}
		if c := seen[id]; f.Result == "reset" && c.Bat >= 0 && restMV(c.Bat, c.Chg) <= BatLowMV {
			batteryRestart(id, f.At, c.Bat)
		}
		reason := f.Result
		if batLow[id] && (f.Result == "stall" || f.Result == "home" || f.Result == "reset") {
			reason = StuckBattery // stuck on a low cell: the alarm says why at once
		}
		switch {
		case newest != nil && f.At < newest.At:
			log.Printf("%s: an older feeding arrived late: stored only", id)
		case Fed(f.Result):
			if alarms[id] != nil {
				log.Printf("%s: alarm (%s) closed by an OK feeding (%s)", id, alarms[id].Reason, f.Result)
			}
			delete(alarms, id)
			delete(unreported, id)
		case alarms[id] != nil && alarms[id].Reason == NoReport:
			// the unconfirmed feeding's report came: its own failure instead (watch.go), no second push
			log.Printf("%s: alarm %s -> %s", id, NoReport, reason)
			alarms[id].Reason, alarms[id].At = reason, f.At
		default:
			// every failed feeding is told, also with the alarm open already (user 2026-11-26: out of granules "again
			// and again", with each attempt by the schedule); the alarm shows the newest one, its back-off keeps running
			if alarms[id] == nil {
				alarms[id] = &Alarm{Reason: reason, At: f.At, Opened: time.Now()}
			} else {
				alarms[id].Reason, alarms[id].At = reason, f.At
			}
			log.Printf("%s: alarm: feeding failed (%s)", id, reason)
			msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": reason,
				"at": strconv.FormatInt(f.At, 10)})
		}
		// a served feeding that never saw the magnet on its return: the notice, with each such serving
		if homeUnseen(&f) && !(newest != nil && f.At < newest.At) {
			log.Printf("%s: mechanical: served, the return never saw the magnet", id)
			msgs = append(msgs, map[string]string{"type": "mechanical", "id": id, "at": strconv.FormatInt(f.At, 10)})
		}
		// a serving on a low battery: the notice again with each one (user 2026-11-26)
		if batLow[id] {
			mv := seen[id].Bat
			if f.BatMin != nil {
				mv = *f.BatMin
			}
			msgs = append(msgs, map[string]string{"type": "battery_low", "id": id, "mv": strconv.Itoa(mv)})
		}
	}
	ans := boardAnswer(id)
	if c, ok := seen[id]; ok { // a contact like a check-in: presence, and the interval this answer gave it
		c.At, c.Told = time.Now(), ans["checkin"].(int)
		seen[id] = c
		msgs = append(msgs, backOnline(id)...)
	}
	sendLater(msgs)
	mu.Unlock()
	reply(w, ans)
}

// sendLater: the messages pushed in the background (the board's answer does not wait for Google); mu held or not
func sendLater(msgs []map[string]string) {
	if len(msgs) > 0 {
		notifying.Add(1)
		go func() { defer notifying.Done(); notify(msgs) }()
	}
}

// notify: each message to every phone of this server that told its FCM token; failures logged (the app shows an open
// alarm from GET /v1/devices/{id} too). A board without a user is on no phone's list (GET /v1/devices), so nothing is
// pushed for it (user 2026-12-09: a bench board's alarms reached the phones)
func notify(msgs []map[string]string) {
	for _, msg := range msgs {
		mu.Lock()
		if len(phones[msg["id"]]) == 0 {
			mu.Unlock()
			log.Printf("%s: %s not pushed: the board has no user", msg["id"], msg["type"])
			continue
		}
		var ts []string
		for _, t := range tokens { // every phone of this server (user 2026-12-04), not only the board's setup phones
			if t != "" {
				ts = append(ts, t)
			}
		}
		sort.Strings(ts)
		mu.Unlock()
		if len(ts) == 0 {
			log.Printf("%s: %s: no phone with an FCM token", msg["id"], msg["type"])
		}
		for _, t := range ts {
			if err := push(t, msg); errors.Is(err, ErrUnregistered) {
				forgetToken(t)
			} else if err != nil {
				log.Printf("%s: %s not pushed: %v", msg["id"], msg["type"], err)
			} else {
				log.Printf("%s: %s pushed", msg["id"], msg["type"])
			}
		}
	}
}

// forgetToken: a token FCM does not know any more, off every phone that had it (the app sends a new one at its next
// start, putToken)
func forgetToken(t string) {
	mu.Lock()
	defer mu.Unlock()
	for phone, pt := range tokens {
		if pt == t {
			delete(tokens, phone)
			log.Printf("phone %s: FCM token not registered any more: forgotten", phone)
		}
	}
	if err := saveJSON(tokenFile, tokens); err != nil {
		log.Printf("tokens %s: %v", tokenFile, err)
	}
}

// appendLine: one JSON line to path, synced before the board hears its answer
func appendLine(path string, v any) error {
	f, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	b, err := json.Marshal(v)
	if err == nil {
		_, err = f.Write(append(b, '\n'))
	}
	if err == nil {
		err = f.Sync()
	}
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	return err
}

func loadFeeds() {
	b, err := os.ReadFile(feedFile)
	if os.IsNotExist(err) {
		return
	}
	if err != nil {
		log.Fatalf("feedings %s: %v", feedFile, err)
	}
	for _, l := range strings.Split(string(b), "\n") {
		var f Feed
		if l == "" {
			continue
		}
		if err := json.Unmarshal([]byte(l), &f); err != nil {
			log.Fatalf("feedings %s: %v", feedFile, err)
		}
		feeds[f.Device] = append(feeds[f.Device], f)
	}
}

// loadJSON: path into v; none is fine, anything unreadable stops the server
func loadJSON(path string, v any) {
	b, err := os.ReadFile(path)
	if os.IsNotExist(err) {
		return
	}
	if err == nil {
		err = json.Unmarshal(b, v)
	}
	if err != nil {
		log.Fatalf("%s: %v", path, err)
	}
}

// getSchedule: GET /v1/devices/{id}/schedule -> the schedule as stored ({"times":[{"at","on","portion"} x4],"zone"});
// a schedule stored before portions (no "portion"): big, as the board gets it; 404 none
func getSchedule(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	sc, ok := schedules[id]
	mu.Unlock()
	if !ok {
		http.Error(w, "no schedule", http.StatusNotFound)
		return
	}
	sc.Times = slices.Clone(sc.Times) // the stored one untouched
	for i := range sc.Times {
		sc.Times[i].Portion = cmp.Or(sc.Times[i].Portion, PortionDefault)
	}
	reply(w, sc)
}

// putSchedule: PUT /v1/devices/{id}/schedule {"times":[{"at":"HH:MM","on":true|false,"portion":"small"|"big"} x4],
// "zone":"<IANA zone>"} (portion optional: big):
// exactly four distinct times (off ones keep their value), any order, stored sorted, in FEEDER_SCHEDULE; the board gets
// it with its next answer. The app writes the default at the setup's Done
func putSchedule(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	var sc Schedule
	err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&sc)
	if err == nil && !idRe.MatchString(id) {
		err = fmt.Errorf("id: 12 upper-case hex digits")
	}
	if err == nil && len(sc.Times) != FeedTimes {
		err = fmt.Errorf("exactly %d times", FeedTimes)
	}
	seenAt := map[string]bool{}
	for _, f := range sc.Times {
		if err == nil && (!hhmmRe.MatchString(f.At) || seenAt[f.At]) {
			err = fmt.Errorf("time %q: \"HH:MM\", each once (an off one too)", f.At)
		}
		seenAt[f.At] = true
	}
	for i := range sc.Times { // stored as small or big: the app reads what the board gets
		sc.Times[i].Portion = cmp.Or(sc.Times[i].Portion, PortionDefault)
		if _, ok := Portions[sc.Times[i].Portion]; err == nil && !ok {
			err = fmt.Errorf("portion %q: small or big", sc.Times[i].Portion)
		}
	}
	if err == nil && sc.Zone == "" {
		err = fmt.Errorf("zone: an IANA time zone")
	}
	if err == nil {
		if _, zerr := time.LoadLocation(sc.Zone); zerr != nil {
			err = fmt.Errorf("zone %q: %v", sc.Zone, zerr)
		}
	}
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	slices.SortFunc(sc.Times, func(a, b FeedTime) int { return strings.Compare(a.At, b.At) })
	mu.Lock()
	old, had := schedules[id]
	schedules[id] = sc
	if err = saveJSON(scheduleFile, schedules); err != nil {
		if had {
			schedules[id] = old
		} else {
			delete(schedules, id)
		}
	}
	mu.Unlock()
	if err != nil {
		http.Error(w, "not stored: "+err.Error(), http.StatusInternalServerError)
		return
	}
	log.Printf("%s: schedule %+v in %s", id, sc.Times, sc.Zone)
	reply(w, sc)
}

// ackSeq: the highest feeding number held for the board (0 none): told in every answer, the board sends every record of
// its log above it again (DESIGN.md 11.1); mu held
func ackSeq(id string) int {
	n := 0
	for _, f := range feeds[id] {
		if f.Seq != nil && *f.Seq > n {
			n = *f.Seq
		}
	}
	return n
}

// checkInSync: the reconciliation at a check-in (DESIGN.md 11.1): ford = the last order the board executed: an open
// order with that number is done, whatever became of its report; fseq above the held number: reports are on their
// way; mu held
func checkInSync(id, fseq, ford string) {
	if feedNow[id] && ford != "" && ford == strconv.FormatInt(askedAt[id].Unix(), 10) {
		delete(feedNow, id)
		delete(feedPortion, id)
		log.Printf("%s: feed again done (the check-in names its order)", id)
	}
	if n, err := strconv.Atoi(fseq); err == nil && n > ackSeq(id) {
		log.Printf("%s: feeding %d made, its report not here yet (held up to %d)", id, n, ackSeq(id))
	}
}

// FeedAckSkewS: a feeding report this much older than the order still acknowledges it (the two clocks)
const FeedAckSkewS = 10

// feedAgain: POST /v1/devices/{id}/feed-again[?portion=small|big] (the app's Feed now with the size picked, and the
// alarm panel's Feed again with the default): every answer to the board (check-in or feeding report) says "feed":0
// with that portion until its report or check-in names the order; until then it is in the device's pending list; a
// request: an open alarm's fast pace again
func feedAgain(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	portion := r.URL.Query().Get("portion") // Feed now's size; none (Feed again, an alarm's retry): the default
	if _, ok := Portions[portion]; portion != "" && !ok {
		http.Error(w, "portion: small or big", http.StatusBadRequest)
		return
	}
	mu.Lock()
	if retryTooLow(id) {
		bat := seen[id].Bat
		mu.Unlock()
		log.Printf("%s: feed again refused: battery %d mV, a retry needs %d at rest", id, bat, RetryMinMV)
		http.Error(w, fmt.Sprintf("battery %d mV: a retry needs %d at rest", bat, RetryMinMV), http.StatusConflict)
		return
	}
	feedNow[id] = true
	if portion == "" {
		delete(feedPortion, id)
	} else {
		feedPortion[id] = portion
	}
	delete(feedTold, id)
	askedAt[id] = time.Now()
	// the command accepted: the alarm it answers is closed at once, on every phone and at the feeder (its beeps stop
	// with the next answer); the feeding's own report opens it again when it fails too (user 2026-11-27: "pressing
	// retry should hide popup", "reset notification after server accepted our command")
	if a := alarms[id]; a != nil {
		log.Printf("%s: alarm (%s) closed by Feed again", id, a.Reason)
		delete(alarms, id)
	}
	within := deviceIntervalsLocked(id).Checkin
	if s := alarmS(id); s > 0 && s < within {
		within = s
	}
	at := nextCheckin(id)
	d := deviceInfo(id) // the state after the command: the app draws from the answer at once (DESIGN.md 9.4)
	mu.Unlock()
	log.Printf("%s: feed again at its next check-in", id)
	reply(w, map[string]any{"within_s": int64(within), "at": at, "state": d.State, "actions": d.Actions})
}

// FeedsMax: the most feedings GET .../feeds returns (the app's History screen shows about a week: 4 a day)
const FeedsMax = 100

// deviceFeeds: GET /v1/devices/{id}/feeds?n=<count, default 30, at most FeedsMax>: the device's latest feeding reports,
// the newest first by when the feeding ran (an offline record arrives late), each as the board sent it
func deviceFeeds(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	n := 30
	if q := r.URL.Query().Get("n"); q != "" {
		v, err := strconv.Atoi(q)
		if err != nil || v < 1 || v > FeedsMax {
			http.Error(w, "n: 1.."+strconv.Itoa(FeedsMax), http.StatusBadRequest)
			return
		}
		n = v
	}
	mu.Lock()
	f := append([]Feed{}, feeds[id]...)
	mu.Unlock()
	slices.SortStableFunc(f, func(a, b Feed) int { return cmp.Compare(b.At, a.At) })
	reply(w, f[:min(n, len(f))])
}

// clearAlarm: POST /v1/devices/{id}/clear: the app's All clear; the board's next answer is at the normal pace
func clearAlarm(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	open := alarms[id] != nil
	delete(alarms, id)
	d := deviceInfo(id)
	mu.Unlock()
	if open {
		log.Printf("%s: alarm cleared", id)
	}
	reply(w, map[string]any{"cleared": open, "state": d.State, "actions": d.Actions})
}

// putToken: PUT /v1/phones/{phone}/token {"token":"..."}: the app's FCM token (at every start and on a new one)
func putToken(w http.ResponseWriter, r *http.Request) {
	phone := r.PathValue("phone")
	var b struct {
		Token string `json:"token"`
	}
	if !phoneRe.MatchString(phone) || json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&b) != nil ||
		b.Token == "" || len(b.Token) > 512 {
		http.Error(w, "phone: 16 hex digits; body {\"token\": <FCM token>}", http.StatusBadRequest)
		return
	}
	mu.Lock()
	tokens[phone] = b.Token
	err := saveJSON(tokenFile, tokens)
	mu.Unlock()
	if err != nil {
		log.Printf("tokens %s: %v", tokenFile, err)
		http.Error(w, "not stored", http.StatusInternalServerError)
		return
	}
	reply(w, map[string]bool{"kept": true})
}

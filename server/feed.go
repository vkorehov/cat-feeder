package main

// feed: the feeding, driven by the server (DESIGN.md 11). Every answer to a board (check-in or feeding report) says
// when the next feeding is ("feed": s from now, -1 none) and how much ("servings": 1 per feeding); the schedule (four
// times of the day, each on or off, local to the phone's IANA zone) lives here per device (FEEDER_SCHEDULE). Every feeding ends with POST /v1/devices/{id}/feed (mTLS), success or
// failure; its answer is a check-in answer. A failed feeding opens an alarm: a push to every phone of the device at
// once (fcm.go), and the board checks in often (AlarmSteps) until an OK feeding, the app's
// All clear (POST .../clear) or the back-off's end. Feed again (POST .../feed-again) answers the next contact with
// "feed":0. The reports are kept on disk (FEEDER_FEEDS, one JSON line each); alarms in memory (a restart forgets them).

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"regexp"
	"slices"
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

// FeedResults: what a feeding report may say; every one but "ok" is a failure (DESIGN.md 11)
var FeedResults = map[string]bool{"ok": true, "stall": true, "home": true, "empty": true, "battery": true, "nofood": true}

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
}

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
}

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
	feedNow      = map[string]bool{}      // per device a Feed again, for its next answer
	tokens       = map[string]string{}    // phone -> FCM token
	tokenFile    = Tokens
	notifying    sync.WaitGroup // the pushes on their way (the tests wait for them)
)

// nextFeed: seconds from now to the device's next feeding (an "on" time of its schedule, in its zone: a day across a
// daylight-saving change is 23 or 25 hours long), -1 none; mu held
func nextFeed(id string, now time.Time) int {
	sc, ok := schedules[id]
	if !ok {
		return -1
	}
	loc, err := time.LoadLocation(sc.Zone)
	if err != nil {
		log.Printf("%s: zone %q: %v", id, sc.Zone, err)
		return -1
	}
	local := now.In(loc)
	best := -1
	for _, f := range sc.Times {
		if !f.On {
			continue
		}
		h, _ := strconv.Atoi(f.At[:2])
		m, _ := strconv.Atoi(f.At[3:])
		for d := 0; d < 2; d++ { // today's, else tomorrow's
			t := time.Date(local.Year(), local.Month(), local.Day()+d, h, m, 0, 0, loc)
			if t.After(now) {
				if s := int(t.Sub(now).Seconds()); best < 0 || s < best {
					best = s
				}
				break
			}
		}
	}
	return best
}

// boardAnswer: what every answer to the board carries: the next check-in (an open alarm's back-off, only ever
// sooner), the next feeding (a Feed again first, once) and whether the alarm is open ("alarm" 1/0); mu held
func boardAnswer(id string) map[string]any {
	checkin := deviceIntervalsLocked(id).Checkin
	if s := alarmS(id); s > 0 && s < checkin {
		checkin = s
	}
	now := time.Now()
	feed := nextFeed(id, now)
	if feedNow[id] {
		feed = 0
		delete(feedNow, id)
		log.Printf("%s: feed again handed over", id)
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
	return map[string]any{"checkin": checkin, "feed": feed, "servings": servings, "alarm": alarm}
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
	f := Feed{Device: id, Result: q.Get("result"), Received: time.Now().Unix()}
	ints := map[string]*int{"servings": &f.Servings, "steps": &f.Steps, "fill_before": &f.FillBefore, "fill_after": &f.FillAfter}
	bad := !FeedResults[f.Result]
	for k, p := range ints {
		v, err := strconv.Atoi(q.Get(k))
		bad = bad || err != nil || v < -1 || v > 1<<24
		*p = v
	}
	at, err := strconv.ParseInt(q.Get("at"), 10, 64)
	f.At = at
	if bad || err != nil || at <= 0 || at > time.Now().Unix()+FutureS {
		http.Error(w, "result=ok|stall|home|empty|battery|nofood, servings=, steps=, fill_before=, fill_after= (integers), at=<unix s>",
			http.StatusBadRequest)
		return
	}
	mu.Lock()
	if p, ok := phones[id]; ok && len(p) == 0 {
		mu.Unlock()
		http.Error(w, "no user: back to setup", http.StatusGone)
		return
	}
	resend := slices.ContainsFunc(feeds[id], func(o Feed) bool { o.Received = f.Received; return o == f })
	confirm(id, f.At)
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
		switch {
		case newest != nil && f.At < newest.At:
			log.Printf("%s: an older feeding arrived late: stored only", id)
		case f.Result == "ok":
			if alarms[id] != nil {
				log.Printf("%s: alarm (%s) closed by an OK feeding", id, alarms[id].Reason)
			}
			delete(alarms, id)
		case alarms[id] != nil && alarms[id].Reason == NoReport:
			// the unconfirmed feeding's report came: its own failure instead (watch.go), no second push
			log.Printf("%s: alarm %s -> %s", id, NoReport, f.Result)
			alarms[id].Reason, alarms[id].At = f.Result, f.At
		case alarms[id] == nil:
			alarms[id] = &Alarm{Reason: f.Result, At: f.At, Opened: time.Now()}
			log.Printf("%s: alarm: feeding failed (%s)", id, f.Result)
			msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": f.Result,
				"at": strconv.FormatInt(f.At, 10)})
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

// notify: each message to every phone of its device that told its FCM token; failures logged (the app shows an open
// alarm from GET /v1/devices/{id} too)
func notify(msgs []map[string]string) {
	for _, msg := range msgs {
		mu.Lock()
		var ts []string
		for _, p := range phones[msg["id"]] {
			if t := tokens[p]; t != "" {
				ts = append(ts, t)
			}
		}
		mu.Unlock()
		if len(ts) == 0 {
			log.Printf("%s: %s: no phone with an FCM token", msg["id"], msg["type"])
		}
		for _, t := range ts {
			if err := push(t, msg); err != nil {
				log.Printf("%s: %s not pushed: %v", msg["id"], msg["type"], err)
			} else {
				log.Printf("%s: %s pushed", msg["id"], msg["type"])
			}
		}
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

// getSchedule: GET /v1/devices/{id}/schedule -> the schedule as stored ({"times":[{"at","on"} x4],"zone"}); 404 none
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
	reply(w, sc)
}

// putSchedule: PUT /v1/devices/{id}/schedule {"times":[{"at":"HH:MM","on":true|false} x4],"zone":"<IANA zone>"}:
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

// feedAgain: POST /v1/devices/{id}/feed-again: the next answer to the board (check-in or feeding report) says
// "feed":0 once; a request: an open alarm's fast pace again
func feedAgain(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	mu.Lock()
	feedNow[id] = true
	askedAt[id] = time.Now()
	within := deviceIntervalsLocked(id).Checkin
	if s := alarmS(id); s > 0 && s < within {
		within = s
	}
	at := nextCheckin(id)
	mu.Unlock()
	log.Printf("%s: feed again at its next check-in", id)
	reply(w, map[string]int64{"within_s": int64(within), "at": at})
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
	mu.Unlock()
	if open {
		log.Printf("%s: alarm cleared", id)
	}
	reply(w, map[string]bool{"cleared": open})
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

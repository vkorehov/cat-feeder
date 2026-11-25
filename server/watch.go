package main

// watch: the server watches for silence (DESIGN.md 11): the board cannot report what it cannot send, so the server
// checks its own expectations every WatchEvery. A planned feeding (the "feed" it last told the board, as a time) with no
// report NoReportAfter later opens the alarm (reason "noreport": the failed feeding's push and back-off); its report
// arriving later (an offline record) closes it if ok, else the alarm keeps its own reason. A check-in overdue (the last
// contact + the interval told + OfflineAfter) is one "offline" push; the next contact one "online" push. In memory only:
// a restart re-arms both from the boards' next contact. watchdog takes the time: the tests give it theirs.

import (
	"log"
	"strconv"
	"time"
)

const (
	WatchEvery    = 30 * time.Second
	NoReportAfter = 10 * time.Minute // a planned feeding's report this late: the alarm
	OfflineAfter  = 2 * time.Minute  // a check-in this far past due: the "offline" push
	MatchS        = 300              // a report run up to this long before the planned time is still its own (clock drift)
	NoReport      = "noreport"
)

var (
	planned      = map[string]time.Time{} // per device the feeding it was last told, not yet reported
	missed       = map[string]time.Time{} // per device the planned feeding whose report never came (the noreport alarm)
	offlineSince = map[string]time.Time{} // per device its last contact, once its check-in is overdue (pushed)
)

// watch: watchdog every period, for ever
func watch(every time.Duration) {
	for now := range time.Tick(every) {
		watchdog(now)
	}
}

// watchdog: one look at every device at now; the pushes go out in the background
func watchdog(now time.Time) {
	mu.Lock()
	defer mu.Unlock()
	var msgs []map[string]string
	for id, t := range planned {
		if !now.After(t.Add(NoReportAfter)) || unused(id) {
			continue
		}
		delete(planned, id)
		missed[id] = t
		if alarms[id] != nil {
			continue // already open (a failure): nothing more to tell
		}
		alarms[id] = &Alarm{Reason: NoReport, At: t.Unix(), Opened: now}
		log.Printf("%s: alarm: no report for the feeding at %s", id, t.UTC().Format(time.RFC3339))
		msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": NoReport,
			"at": strconv.FormatInt(t.Unix(), 10)})
	}
	for id, c := range seen {
		if c.Told == 0 || unused(id) {
			continue // sent back to setup: no check-ins expected
		}
		if _, told := offlineSince[id]; told || !now.After(c.At.Add(time.Duration(c.Told)*time.Second+OfflineAfter)) {
			continue
		}
		offlineSince[id] = c.At
		log.Printf("%s: offline: no check-in since %s", id, c.At.UTC().Format(time.RFC3339))
		msgs = append(msgs, map[string]string{"type": "offline", "id": id, "since": strconv.FormatInt(c.At.Unix(), 10)})
	}
	sendLater(msgs)
}

// unused: a device whose last phone left (410 at its check-in); mu held
func unused(id string) bool {
	p, ok := phones[id]
	return ok && len(p) == 0
}

// unwatch: nothing more expected from the device (sent back to setup); mu held
func unwatch(id string) {
	delete(planned, id)
	delete(missed, id)
	delete(offlineSince, id)
}

// backOnline: the device was heard from: one "online" push when it was told offline; mu held
func backOnline(id string) []map[string]string {
	t, ok := offlineSince[id]
	if !ok {
		return nil
	}
	delete(offlineSince, id)
	log.Printf("%s: back online (silent since %s)", id, t.UTC().Format(time.RFC3339))
	return []map[string]string{{"type": "online", "id": id, "since": strconv.FormatInt(t.Unix(), 10)}}
}

// confirm: a feeding report run at `at` confirms the planned feeding it belongs to (run no earlier than MatchS before
// it) and ends the watch for a missed one; its own result decides the alarm (feed.go); mu held
func confirm(id string, at int64) {
	if t, ok := planned[id]; ok && at >= t.Unix()-MatchS {
		delete(planned, id)
	}
	if t, ok := missed[id]; ok && at >= t.Unix()-MatchS {
		delete(missed, id)
	}
}

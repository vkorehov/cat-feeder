package main

// watch: the server watches for silence (DESIGN.md 11): the board cannot report what it cannot send, so the server
// checks its own expectations every WatchEvery. A planned feeding (the "feed" it last told the board, as a time) with no
// report NoReportAfter later opens the alarm (reason "noreport": the failed feeding's push and back-off); its report
// arriving later (an offline record) closes it if ok, else the alarm keeps its own reason. A check-in overdue (the last
// contact + the interval told + OfflineAfter) is one "offline" push; the next contact one "online" push. The watch's
// maps are part of the kept state (state.go): a restart goes on with them, counting what fell due while the server
// was down from its start (later(t, started)). watchdog takes the time: the tests give it theirs.

import (
	"log"
	"strconv"
	"time"
)

// the watch's times; a test server shortens them (FEEDER_WATCH_S, FEEDER_NOREPORT_AFTER_S, FEEDER_OFFLINE_AFTER_S:
// seconds), so a UI test waits seconds for "offline", not minutes
var (
	WatchEvery    = 30 * time.Second
	NoReportAfter = 10 * time.Minute // a planned feeding's report this late: the alarm
	OfflineAfter  = 2 * time.Minute  // a check-in this far past due: the "offline" push
)

const (
	MatchS        = 300 // a report run up to this long before the planned time is still its own (clock drift)
	NoReport      = "noreport"
	Shutdown      = "shutdown" // the alarm's reason once the board said it shuts down for its battery
	BatLowClearMV = 100        // the low-battery state ends this far above BatLowMV (or on USB power)
)

// BatLowMV: the battery at or under this idle on the cell is "low" (FEEDER_BAT_LOW_MV); BatLoadLowMV the same for a
// feeding's lowest reading in the motor's moves, bat_min (FEEDER_BAT_LOAD_LOW_MV). From the run-down (DESIGN.md 3.6):
// 2026-12-06 the user saw the motor stall at 4027 mV idle / 3805 mV under load and decided the board does not switch
// off but keeps feeding until it is stuck, with the low battery reported ("maybe dont switch off, just report low
// battery instead, try to feed until stuck"; "better measure not only while idle, but under load"). The marks:
// 4100 / 3805; the same day, the feeder repositioned: "lower battery low warning for now to 3.7V idle
// or 3.3V under load i positioned now differently so it might not stuck" (3700 / 3300), and back after the next
// feeding: "barely feeded with low battery, please restore warning back to previous level, it is valid, it is not
// possible to feed reliably with that battery level"
var BatLowMV, BatLoadLowMV = 4100, 3805

// StuckBattery: the alarm's reason for a feeding that got stuck (stall, home, reset) on a low battery: the push says
// so at once (user 2026-12-06: "make sure stuck with low battery reports straight away stuck because low battery")
const StuckBattery = "stuck_battery"

var (
	planned      = map[string]time.Time{} // per device the feeding it was last told, not yet reported
	missed       = map[string]time.Time{} // per device the planned feeding whose report never came (the noreport alarm)
	offlineSince = map[string]time.Time{} // per device its last contact, once its check-in is overdue (pushed)
	unreported   = map[string]int{}       // per device the planned feedings in a row no report came for (until an OK one)
	shutdown     = map[string]time.Time{} // per device: it said it shuts down for its battery (its last check-in's alert=battery)
	batLow       = map[string]bool{}      // per device: its battery at or under BatLowMV on the cell (pushed)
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
		if !now.After(later(t, started).Add(NoReportAfter)) || unused(id) {
			continue
		}
		delete(planned, id)
		missed[id] = t
		unreported[id]++
		// a silent board is told nothing new, so the watch goes on by the schedule itself: every feeding that does
		// not happen is told (user 2026-11-26), until the board is back
		if s := nextFeed(id, now); s >= 0 {
			planned[id] = now.Add(time.Duration(s) * time.Second)
		}
		reason := NoReport
		if _, off := shutdown[id]; off {
			reason = Shutdown // it said why it is silent
		}
		if a := alarms[id]; a == nil {
			alarms[id] = &Alarm{Reason: reason, At: t.Unix(), Opened: now}
		} else if a.Reason == NoReport || a.Reason == Shutdown {
			a.At = t.Unix()
		} // else a failure the board reported stays the alarm's reason
		log.Printf("%s: alarm: no report for the feeding at %s (%s)", id, t.UTC().Format(time.RFC3339), reason)
		msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": reason,
			"at": strconv.FormatInt(t.Unix(), 10)})
	}
	for id, c := range seen {
		if c.Told == 0 || unused(id) {
			continue // sent back to setup: no check-ins expected
		}
		if _, off := shutdown[id]; off {
			continue // it said it shuts down for its battery: the alarm tells it, no "offline" notice on top
		}
		if _, told := offlineSince[id]; told || !now.After(later(c.At, started).Add(time.Duration(c.Told)*time.Second+OfflineAfter)) {
			continue
		}
		offlineSince[id] = c.At
		log.Printf("%s: offline: no check-in since %s", id, c.At.UTC().Format(time.RFC3339))
		msgs = append(msgs, map[string]string{"type": "offline", "id": id, "since": strconv.FormatInt(c.At.Unix(), 10)})
	}
	sendLater(msgs)
}

// checkInBattery: the battery part of a check-in (bat mV or -1, on USB power, the form's alert=): the board's last
// word before it shuts itself down for its battery (alert=battery, DESIGN.md 3.6) opens the alarm "shutdown" at once;
// any later check-in means it runs again (charged) and closes that alarm. At or under BatLowMV on the cell: the notice
// "battery_low" once, again with each serving (feed.go), until it charges or reads BatLowClearMV more. The pushes; mu
// held
func checkInBattery(id string, bat int, chg bool, alert string, now time.Time) []map[string]string {
	var msgs []map[string]string
	if alert == "battery" {
		if _, told := shutdown[id]; !told {
			shutdown[id] = now
			alarms[id] = &Alarm{Reason: Shutdown, At: now.Unix(), Opened: now}
			log.Printf("%s: alarm: shut down for its battery (%d mV)", id, bat)
			msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": Shutdown,
				"at": strconv.FormatInt(now.Unix(), 10)})
		}
		return msgs
	}
	if _, was := shutdown[id]; was {
		delete(shutdown, id)
		if a := alarms[id]; a != nil && a.Reason == Shutdown {
			delete(alarms, id)
		}
		log.Printf("%s: back after its battery shutdown", id)
	}
	switch {
	case bat >= 0 && !chg && bat <= BatLowMV && !batLow[id]:
		batLow[id] = true
		log.Printf("%s: battery low (%d mV)", id, bat)
		msgs = append(msgs, map[string]string{"type": "battery_low", "id": id, "mv": strconv.Itoa(bat)})
	case batLow[id] && (chg || bat > BatLowMV+BatLowClearMV):
		delete(batLow, id)
		log.Printf("%s: battery no longer low (%d mV, charging %v)", id, bat, chg)
	}
	return msgs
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

// later: the later of two times
func later(a, b time.Time) time.Time {
	if b.After(a) {
		return b
	}
	return a
}

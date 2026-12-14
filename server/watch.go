package main

// watch: the server watches for silence (DESIGN.md 11): the board cannot report what it cannot send, so the server
// checks its own expectations every WatchEvery. A planned feeding (the "feed" it last told the board, as a time) with no
// report NoReportAfter later opens the alarm (reason "noreport": the failed feeding's push and back-off); its report
// arriving later (an offline record) closes it if ok, else the alarm keeps its own reason. A check-in overdue (the last
// contact + the interval told + OfflineAfter, and at least OfflineSilence) is one "offline" push; the next contact one "online" push. The watch's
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
	OfflineAfter  = 2 * time.Minute  // a check-in this far past due: the "offline" push ...
	// ... and silent at least this long (user 2026-12-12: "only alert if device missing presence for more than 1h";
	// Wi-Fi fails now and then, and at the bench's 60 s check-ins a few misses flapped offline/online pushes)
	OfflineSilence = time.Hour
)

const (
	MatchS        = 300 // a report run up to this long before the planned time is still its own (clock drift)
	NoReport      = "noreport"
	BatLowClearMV = 100 // the low-battery state ends this far above BatLowMV (or on USB power)
)

// BatLowMV: the battery at or under this idle on the cell is "low" (FEEDER_BAT_LOW_MV); BatLoadLowMV the same for a
// feeding's lowest reading in the motor's moves, bat_min (FEEDER_BAT_LOAD_LOW_MV). From the run-down (DESIGN.md 3.6):
// 2026-12-06 the user saw the motor stall at 4027 mV idle / 3805 mV under load and decided the board does not switch
// off but keeps feeding until it is stuck, with the low battery reported ("maybe dont switch off, just report low
// battery instead, try to feed until stuck"; "better measure not only while idle, but under load"). The marks:
// 4100 / 3805; the same day, the feeder repositioned: "lower battery low warning for now to 3.7V idle
// or 3.3V under load i positioned now differently so it might not stuck" (3700 / 3300), and back after the next
// feeding: "barely feeded with low battery, please restore warning back to previous level, it is valid, it is not
// possible to feed reliably with that battery level". 2026-12-11 both 200 mV lower (3900 / 3605, user: "make now warning
// to be lower, by 0.2V? whatever we eliminated by plugging directly and bypassing FET in charger chip"): the boost now
// takes the cell directly, not through the BQ24072's BAT->OUT FET (VDO(BAT-OUT) 50 typ / 100 max mV at 1 A = 0.11-0.27 V
// at the motor's 2.2-2.7 A) and no longer meets its supplement-mode short-circuit cut (VBAT - VOUT > 250 mV, off 60 ms).
// 2026-12-14 3400 / 3200 (user: "move also low bettery notification to 3.2V under load and maybe 3.4V idle", with the
// 48.1 : 1 gears fitted: "feeder will be left on battery now, and lets see in practice how low it can go")
var BatLowMV, BatLoadLowMV = 3400, 3200

// StuckBattery: the alarm's reason for a feeding that got stuck (stall, home, reset) on a low battery: the push says
// so at once (user 2026-12-06: "make sure stuck with low battery reports straight away stuck because low battery")
const StuckBattery = "stuck_battery"

var (
	planned      = map[string]time.Time{} // per device the feeding it was last told, not yet reported
	missed       = map[string]time.Time{} // per device the planned feeding whose report never came (the noreport alarm)
	offlineSince = map[string]time.Time{} // per device its last contact, once its check-in is overdue (pushed)
	unreported   = map[string]int{}       // per device the planned feedings in a row no report came for (until an OK one)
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
		if a := alarms[id]; a == nil {
			alarms[id] = &Alarm{Reason: NoReport, At: t.Unix(), Opened: now}
		} else if a.Reason == NoReport {
			a.At = t.Unix()
		} // else a failure the board reported stays the alarm's reason
		log.Printf("%s: alarm: no report for the feeding at %s", id, t.UTC().Format(time.RFC3339))
		msgs = append(msgs, map[string]string{"type": "feed_failed", "id": id, "reason": NoReport,
			"at": strconv.FormatInt(t.Unix(), 10)})
	}
	for id, c := range seen {
		if c.Told == 0 || unused(id) {
			continue // sent back to setup: no check-ins expected
		}
		due := time.Duration(c.Told)*time.Second + OfflineAfter
		if due < OfflineSilence {
			due = OfflineSilence
		}
		if _, told := offlineSince[id]; told || !now.After(later(c.At, started).Add(due)) {
			continue
		}
		offlineSince[id] = c.At
		log.Printf("%s: offline: no check-in since %s", id, c.At.UTC().Format(time.RFC3339))
		msgs = append(msgs, map[string]string{"type": "offline", "id": id, "since": strconv.FormatInt(c.At.Unix(), 10)})
	}
	sendLater(msgs)
}

// checkInBattery: the battery part of a check-in (bat mV or -1, on USB power). The board never switches itself off
// for its battery (user 2026-12-09: "let it just run, absence of presence will send notification to user"): a flat
// cell shows as the offline notice. At or under BatLowMV on the cell: the notice "battery_low" once, again with each
// serving (feed.go), until it charges or reads BatLowClearMV more. The pushes; mu held
func checkInBattery(id string, bat int, chg bool) []map[string]string {
	var msgs []map[string]string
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

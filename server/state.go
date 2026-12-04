package main

import (
	"bytes"
	"encoding/json"
	"log"
	"os"
	"os/signal"
	"syscall"
	"time"
)

// State: what a restart of the server must not forget (DESIGN.md 11.1: the server's side of the synchronisation):
// the open alarms, the orders from the app not yet acknowledged, the intervals set, every board's last check-in and
// the watch's own state. Kept in one file (FEEDER_STATE), rewritten when it changed, looked at once a second and at a
// stop (keepState): a crash loses at most that second, and the boards' next check-ins (fseq, ford) and reports rebuild it. Not in it: a
// waiting Wi-Fi change (it holds the network's password; the app's status shows it gone and the user sends it again)
type State struct {
	Alarms       map[string]*Alarm
	AskedAt      map[string]time.Time
	FeedNow      map[string]bool
	FeedTold     map[string]bool
	Intervals    map[string]Intervals
	Seen         map[string]CheckIn
	Planned      map[string]time.Time
	Missed       map[string]time.Time
	OfflineSince map[string]time.Time
	Unreported   map[string]int
	Shutdown     map[string]time.Time
	BatLow       map[string]bool
	FeedPortion  map[string]string
}

var (
	stateFile  = States
	stateSaved []byte
	// started: the silence watch counts from here for what was due while the server was down: a board cannot have
	// checked in or reported to a server that was not there
	started = time.Now()
)

// loadState: the kept state back into the maps (a missing file: a first start)
func loadState() {
	var s State
	loadJSON(stateFile, &s)
	mu.Lock()
	defer mu.Unlock()
	set := func(dst, src any) {
		b, _ := json.Marshal(src)
		if string(b) != "null" {
			_ = json.Unmarshal(b, dst)
		}
	}
	set(&alarms, s.Alarms)
	set(&askedAt, s.AskedAt)
	set(&feedNow, s.FeedNow)
	set(&feedTold, s.FeedTold)
	set(&intervals, s.Intervals)
	set(&seen, s.Seen)
	set(&planned, s.Planned)
	set(&missed, s.Missed)
	set(&offlineSince, s.OfflineSince)
	set(&unreported, s.Unreported)
	set(&shutdown, s.Shutdown)
	set(&batLow, s.BatLow)
	set(&feedPortion, s.FeedPortion)
	started = time.Now()
	log.Printf("state: %d alarms, %d orders, %d boards seen from %s", len(alarms), len(feedNow), len(seen), stateFile)
}

// saveState: the state to its file when it differs from what the file holds
func saveState() {
	mu.Lock()
	b, err := json.Marshal(State{alarms, askedAt, feedNow, feedTold, intervals, seen, planned, missed, offlineSince,
		unreported, shutdown, batLow, feedPortion})
	mu.Unlock()
	if err != nil || bytes.Equal(b, stateSaved) {
		return
	}
	if err := saveJSON(stateFile, json.RawMessage(b)); err != nil {
		log.Printf("state %s: %v", stateFile, err)
		return
	}
	stateSaved = b
}

// keepState: saveState every period, and once more at a stop (SIGTERM from systemd, SIGINT), then the exit: a
// change in the second before a restart was lost (tests/test127 step 8, 2026-12-03: a silence noticed 0.5 s before
// `systemctl stop` came back as no silence). A crash or a power cut still loses up to one period
func keepState(every time.Duration) {
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
	tick := time.Tick(every)
	for {
		select {
		case <-tick:
			saveState()
		case sig := <-stop:
			saveState()
			log.Printf("state: saved at %v, stopping", sig)
			os.Exit(0)
		}
	}
}

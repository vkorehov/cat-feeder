package main

// battery: what an empty battery means for the next feeding (user 2026-12-24, after the run-down: the 22:00 feeding
// reset the board from 3.21 V at rest, and Feed again on the just plugged-in cells, 3.24 V, reset it once more):
// a retry waits for RetryMinMV, measured at the check-ins while it charges, and every restart on a flat battery is kept.

import (
	"encoding/json"
	"log"
	"os"
	"strings"
	"time"
)

const (
	// the charger lifts the cells' reading while it charges: 107-148 mV between a check-in on the cells and the next on
	// USB (2026-12-16 and 12-20, both ways), 182-260 on the nearly empty cells of 2026-12-24; 200 (user: "about 0.2V
	// probably", "allow retry only once idle estimate is 3.6V so 3.8V during charging") is taken off a reading on USB up to ChargeTopMV. From there its current falls
	// and the lift with it: 12 mV when full (2026-12-14: 4179 on USB, 4167 a minute after), so none at ChargeFullMV
	ChargeLiftMV              = 200
	ChargeTopMV, ChargeFullMV = 4050, 4175
	RestartsFile              = Data + "/restarts.jsonl" // FEEDER_RESTARTS
	restartSame               = 5 * time.Minute          // the check-in and the feeding report of one restart
)

// RetryMinMV: after a failed feeding the battery at rest (restMV) has to reach this before another one is ordered
// (FEEDER_RETRY_MIN_MV; user: "limit retry next time, to have at least 3.4V charged", "do not attempt retry before
// minimum charge", then "better charge to 3.5V", "lets use 3.6V then"). The schedule's feedings are not held back
var RetryMinMV = 3600

// restMV: a check-in's battery as it would read idle on the cells, the charger's lift taken off (user 2026-12-24: "just
// substract voltage which charger chip supplies extra", "to estimate current level without charging at idle")
func restMV(bat int, chg bool) int {
	if !chg || bat >= ChargeFullMV {
		return bat
	}
	return bat - ChargeLiftMV*(ChargeFullMV-max(bat, ChargeTopMV))/(ChargeFullMV-ChargeTopMV)
}

// retryTooLow: a feeding ordered now would be a retry (an alarm open, or the last feeding failed) on a battery under
// RetryMinMV; no reading: false. mu held
func retryTooLow(id string) bool {
	c, ok := seen[id]
	if !ok || c.Bat < 0 || restMV(c.Bat, c.Chg) >= RetryMinMV {
		return false
	}
	f := lastFeed(id)
	return alarms[id] != nil || (f != nil && !Fed(f.Result))
}

// Restart: the board lost its power on a flat battery
type Restart struct {
	Device string `json:"device"`
	At     int64  `json:"at"`
	MV     int    `json:"mv"` // the reading after it
}

var (
	restartsFile = RestartsFile
	restarts     = map[string][]Restart{}
)

// batteryRestart: one more restart, stored; the check-in and the report of the same one count once. mu held
func batteryRestart(id string, at int64, mv int) {
	if n := len(restarts[id]); n > 0 && at-restarts[id][n-1].At < int64(restartSame.Seconds()) {
		return
	}
	r := Restart{id, at, mv}
	if err := appendLine(restartsFile, r); err != nil {
		log.Printf("%s: restart not stored: %v", id, err)
	}
	restarts[id] = append(restarts[id], r)
	log.Printf("%s: restarted on a flat battery (%d mV), %d so far", id, mv, len(restarts[id]))
}

// restartSeen: a check-in after the power was gone: the board's start counter began again (it is kept in HBN RAM, which
// only a loss of power clears) with the battery low before or after. mu held
func restartSeen(id string, last, now CheckIn) {
	a, okA := last.Metrics["boots"]
	b, okB := now.Metrics["boots"]
	if !okA || !okB || now.Bat < 0 || toInt(b) >= toInt(a) {
		return
	}
	if min(restMV(now.Bat, now.Chg), restMV(last.Bat, last.Chg)) <= BatLowMV {
		batteryRestart(id, now.At.Unix(), now.Bat)
	}
}

// toInt: a metric as stored: an int64 from the form, a float64 from the kept state
func toInt(v any) int64 {
	switch n := v.(type) {
	case int64:
		return n
	case float64:
		return int64(n)
	}
	return 0
}

func loadRestarts() {
	b, err := os.ReadFile(restartsFile)
	if os.IsNotExist(err) {
		return
	}
	if err != nil {
		log.Fatalf("restarts %s: %v", restartsFile, err)
	}
	for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
		var r Restart
		if err := json.Unmarshal([]byte(l), &r); err != nil {
			log.Fatalf("restarts %s: %v", restartsFile, err)
		}
		restarts[r.Device] = append(restarts[r.Device], r)
	}
}

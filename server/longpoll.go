package main

import (
	"fmt"
	"net/http"
	"os"
	"strconv"
	"strings"
	"time"
)

// The held check-in (user 2026-12-20: "long polling on usb", "over usb UI actions should be done instantly", "on
// battery same 1 minute checkins"). A board on USB power checks in with ?wait=<s>: an answer with nothing new for it
// is held until there is something (Feed now, a schedule or interval change, a Wi-Fi change, an alarm opened or
// closed, a test order, a new firmware, no user left) or `wait` seconds passed; then the whole answer is made again,
// so it is the same answer a check-in at that moment gets (state, not events: an answer the board never got loses
// nothing, the next check-in tells it again). The answer's "wait" tells the board the longest wait it may ask for
// ("hold" is the motor test's, hold.go). On the cell the board sends no wait= and nothing changes.
const HoldS = 50 // the longest hold, s: under the 60 s after which routers and the board's TCP drop an idle link

// NoOffer: FEEDER_NO_OFFER, the boards never offered the published firmware (offers)
const NoOffer = Data + "/no_offer.txt"

var noOfferFile = NoOffer

var holdTick = 200 * time.Millisecond // how often a held check-in looks for something to tell (tests shorten it)

// waitOf: the request's ?wait= in seconds, 0 (none, or not a number) to HoldS
func waitOf(r *http.Request) time.Duration {
	n, err := strconv.Atoi(r.URL.Query().Get("wait"))
	if err != nil || n < 0 {
		return 0
	}
	return time.Duration(min(n, HoldS)) * time.Second
}

// quietAnswer: the answer holds nothing but what every answer holds
func quietAnswer(ans map[string]any) bool {
	for k := range ans {
		switch k {
		case "checkin", "feed", "servings", "portion", "alarm", "ack", "wait":
		default:
			return false
		}
	}
	return true
}

// toldLocked: what a quiet answer says, without the clock in it (the seconds to the next feeding count down by
// themselves; the board keeps that time itself): a change of it is something to tell; mu held
func toldLocked(id string) string {
	return fmt.Sprint(deviceIntervalsLocked(id), alarmS(id), wakeModeS(id), alarms[id] != nil, ackSeq(id), schedules[id])
}

// waitingLocked: something for this board that the answer made at `told` did not hold; mu held
func waitingLocked(id, told string) bool {
	if p, ok := phones[id]; ok && len(p) == 0 {
		return true // no user left: the next answer is the 410
	}
	if c := wifiChanges[id]; c != nil && c.Delivered.IsZero() {
		return true
	}
	_, hold := holdOrders[id]
	_, home := homeOrders[id]
	return feedNow[id] || hold || home || toldLocked(id) != told
}

// held: a quiet answer held until something waits for the board, the wait is over or the board is gone (false:
// gone, no answer). image() and offers() take mu or read files themselves, so they run outside the lock
func held(r *http.Request, id, main, told string, wait time.Duration) bool {
	end := time.NewTimer(wait)
	defer end.Stop()
	tick := time.NewTicker(holdTick)
	defer tick.Stop()
	for {
		im, ok := image("bl616_main", "main")
		offer := ok && im.Version != main && offers(id)
		mu.Lock()
		w := waitingLocked(id, told)
		mu.Unlock()
		if w || offer {
			return true
		}
		select {
		case <-r.Context().Done():
			return false
		case <-end.C:
			return true
		case <-tick.C:
		}
	}
}

// offers: the published main firmware is offered to this board. Not to the boards listed in noOfferFile (one device
// ID per line, kept on the Pi only, edited there by hand): a bench board carries builds flashed over USB, and the
// offer would take it straight back to the published one; publishing for it would also update every other board
// (the rule: no tests on the feeder in use). No file: every board is offered
func offers(id string) bool {
	b, err := os.ReadFile(noOfferFile)
	if err != nil {
		return true
	}
	for _, l := range strings.Fields(string(b)) {
		if l == id {
			return false
		}
	}
	return true
}

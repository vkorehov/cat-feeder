package main

// The motor hold order: test only (bugs/bug-001, 2026-12-12, user: "rework to test from wifi", "lets not use usb").
// The boost's characteristic is measured with the bench supply in place of the cell and USB-C 1 out (with VBUS in the
// charger pushes current into the supply, which cannot sink it), so there is no console: the order goes in the
// check-in answer instead. PUT /v1/devices/{id}/hold {"ms":5000,"n":6} queues n holds of ms each (both windings on,
// no stepping: `motor hold`); every answer tells it ("hold", "holds", "hseq") until a check-in names its number back
// (hseq=) with the battery readings of the holds (hb0= before, hav= the average during, hmn= the lowest, hn= holds
// done). GET /v1/devices/{id}/hold: the order waiting and the results. In memory only (a restart forgets them).

import (
	"encoding/json"
	"log"
	"net/http"
	"net/url"
	"strconv"
	"time"
)

type HoldOrder struct {
	Seq int `json:"seq"`
	Ms  int `json:"ms"`
	N   int `json:"n"`
}

type HoldResult struct {
	Seq    int    `json:"seq"`
	At     string `json:"at"`      // when the board reported it (UTC)
	Bat0   int    `json:"bat0"`    // mV before the first hold
	BatAvg int    `json:"bat_avg"` // mV, the average during the holds
	BatMin int    `json:"bat_min"` // mV, the lowest during the holds
	Done   int    `json:"done"`    // holds run
}

const (
	HoldMaxMs = 5000 // the firmware's HOLD_MAX_MS
	HoldMaxN  = 12   // 60 s of holds at most
)

var (
	holdSeq     int
	holdOrders  = map[string]HoldOrder{}    // per device, until its result comes; mu held
	holdResults = map[string][]HoldResult{} // per device, the newest last; mu held
)

// putHold: PUT /v1/devices/{id}/hold {"ms":<1-5000>,"n":<1-12>}
func putHold(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	var o HoldOrder
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&o); err != nil {
		http.Error(w, "body: "+err.Error(), http.StatusBadRequest)
		return
	}
	if o.Ms < 1 || o.Ms > HoldMaxMs || o.N < 1 || o.N > HoldMaxN {
		http.Error(w, "ms: 1-5000, n: 1-12", http.StatusBadRequest)
		return
	}
	mu.Lock()
	holdSeq++
	o.Seq = holdSeq
	holdOrders[id] = o
	mu.Unlock()
	log.Printf("%s: hold order %d: %d x %d ms", id, o.Seq, o.N, o.Ms)
	reply(w, o)
}

// getHold: GET /v1/devices/{id}/hold: {"order": the one waiting or null, "results": [...]}
func getHold(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	mu.Lock()
	ans := map[string]any{"order": nil, "results": holdResults[id]}
	if o, ok := holdOrders[id]; ok {
		ans["order"] = o
	}
	mu.Unlock()
	reply(w, ans)
}

// checkInHold: a check-in's hold result taken (its order done) and the order still waiting told; mu held
func checkInHold(id string, q url.Values, ans map[string]any) {
	num := func(k string) int {
		n, err := strconv.Atoi(q.Get(k))
		if err != nil {
			return -1
		}
		return n
	}
	o, ok := holdOrders[id]
	if s := num("hseq"); ok && s >= o.Seq {
		res := HoldResult{s, time.Now().UTC().Format(time.RFC3339), num("hb0"), num("hav"), num("hmn"), num("hn")}
		holdResults[id] = append(holdResults[id], res)
		delete(holdOrders, id)
		log.Printf("%s: hold %d done: %d holds, battery %d mV before, %d avg, %d min", id, s, res.Done, res.Bat0,
			res.BatAvg, res.BatMin)
		return
	}
	if ok {
		ans["hold"], ans["holds"], ans["hseq"] = o.Ms, o.N, o.Seq
	}
}

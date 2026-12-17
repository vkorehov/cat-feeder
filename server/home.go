package main

// The homing order: test only (2026-12-14, the 48.1 : 1 gears just fitted and the feeder on its cells, no console; user:
// "you can test home now? withotu feeding?", "add homing order over wifi"). Like the hold order (hold.go) it goes in the
// check-in answer. PUT /v1/devices/{id}/home {"n":3} queues n homings (the firmware's motor_home(), from the rest
// position the short homing a feeding started with until 2026-12-14: the upper disc stays sealed; a full homing is followed by the move
// onto the rest position); every answer tells it ("home", "mseq") until a check-in names its number back (mseq=) with
// the result: mn= homings run, mok= found, mpos= the position at the end (steps from home), moff= each homing's
// offset, the step count before it minus the position it found (a comma list; an "s" after a short homing, "x" for
// one that did not find home). With "pass": true each run is the feeding's homing in one pass, without a feeding: from
// the rest position across the magnet, a little past the edge the position is taken from, the return home, the rest
// position; moff then holds per run <the count off at the edge>:<the return's home_err>. GET /v1/devices/{id}/home: the order waiting and the results. In memory only.

import (
	"encoding/json"
	"log"
	"net/http"
	"net/url"
	"strconv"
	"time"
)

type HomeOrder struct {
	Seq  int  `json:"seq"`
	N    int  `json:"n"`
	Rate int  `json:"rate"` // with pass: the pass's move at this rate, steps/s (60-600; 0: the firmware's MOTOR_RATE), to hear a speed
	Pass bool `json:"pass"` // the feeding's homing in one pass (motor_run_fill()), then the return home and the rest position
}

type HomeResult struct {
	Seq     int    `json:"seq"`
	At      string `json:"at"`      // when the board reported it (UTC)
	Runs    int    `json:"runs"`    // homings run
	Found   int    `json:"found"`   // homings that found home
	Pos     int    `json:"pos"`     // the position at the end, steps from home
	Offsets string `json:"offsets"` // per homing: the count before minus the position found; "s" short, "x" not found
}

const HomeMaxN = 5 // the firmware's limit

var (
	homeSeq     int
	homeOrders  = map[string]HomeOrder{}    // per device, until its result comes; mu held
	homeResults = map[string][]HomeResult{} // per device, the newest last; mu held
)

// putHome: PUT /v1/devices/{id}/home {"n":<1-5>}
func putHome(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !idRe.MatchString(id) {
		http.Error(w, "id: 12 upper-case hex digits", http.StatusBadRequest)
		return
	}
	var o HomeOrder
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&o); err != nil {
		http.Error(w, "body: "+err.Error(), http.StatusBadRequest)
		return
	}
	if o.N < 1 || o.N > HomeMaxN || (o.Rate != 0 && (o.Rate < 60 || o.Rate > 600)) {
		http.Error(w, "n: 1-5, rate: 60-600 or absent", http.StatusBadRequest)
		return
	}
	mu.Lock()
	homeSeq++
	o.Seq = homeSeq
	homeOrders[id] = o
	mu.Unlock()
	log.Printf("%s: homing order %d: %d homings", id, o.Seq, o.N)
	reply(w, o)
}

// getHome: GET /v1/devices/{id}/home: {"order": the one waiting or null, "results": [...]}
func getHome(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	mu.Lock()
	ans := map[string]any{"order": nil, "results": homeResults[id]}
	if o, ok := homeOrders[id]; ok {
		ans["order"] = o
	}
	mu.Unlock()
	reply(w, ans)
}

// checkInHome: a check-in's homing result taken (its order done) and the order still waiting told; mu held
func checkInHome(id string, q url.Values, ans map[string]any) {
	num := func(k string) int {
		n, err := strconv.Atoi(q.Get(k))
		if err != nil {
			return -1
		}
		return n
	}
	o, ok := homeOrders[id]
	if s := num("mseq"); ok && s >= o.Seq {
		pos, _ := strconv.Atoi(q.Get("mpos"))
		res := HomeResult{s, time.Now().UTC().Format(time.RFC3339), num("mn"), num("mok"), pos, q.Get("moff")}
		homeResults[id] = append(homeResults[id], res)
		delete(homeOrders, id)
		log.Printf("%s: homing %d done: %d of %d found, offsets %s, at %d", id, s, res.Found, res.Runs, res.Offsets, res.Pos)
		return
	}
	if ok {
		ans["home"], ans["mseq"] = o.N, o.Seq
		if o.Pass {
			ans["pass"] = 1
		}
		if o.Rate > 0 {
			ans["rate"] = o.Rate
		}
	}
}

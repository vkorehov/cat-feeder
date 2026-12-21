/*
 * The stepper (DESIGN.md 10; motor.c): ramped moves counted in full steps (driven in microsteps, motor.c MICRO_N),
 * timed by a hardware timer, the Hall home sensor, the position and the last direction, homing, the stall check (TODO.txt SAFETY).
 */
#ifndef FEEDER_MOTOR_H
#define FEEDER_MOTOR_H

#include <stdbool.h>
#include <stdint.h>

/* THE GEAR TRAIN (README Gears): 48.1 : 1 since 2026-12-14 (motor pinion 12 -> middle gear 77 at module 1, its 12 ->
 * the disc's 90), 30 : 1 before. Every position and stroke below was measured or chosen on 30 : 1 and is kept as that
 * number; GEARED() turns it into the same angle at the disc now (x 77 / 48 = 1.604, rounded): SCALED, NOT MEASURED on
 * the new train (tests/test015 has to measure the edges again). Positions in logs and reports are steps of the train
 * fitted. The rates and the ramp (V0, ACCEL) are the motor's, not geared */
#define GEAR_NUM          77
#define GEAR_DEN          48
#define GEARED(n)         (((n) * GEAR_NUM + GEAR_DEN / 2) / GEAR_DEN)
/* ONE SPEED for every move - the opening, the close, homing, the rest edge - and CUT_RATE only for the cut retries
 * (user 2026-12-15/17: "one consistent speed. 100 only for retries"). 170 (user: "170 then?"): between the loud band
 * heard at 160 and the feeder's calculated mode near 190-199 (FREQ.txt); 200-320 resonated on 48.1 : 1 (DESIGN.md 10
 * has the history) */
#define MOTOR_RATE       170.0f
/* a disc open, steps from home. The end ribs, measured on the V1 feeder 2026-11-26: + (lower disc open) ~1486 steps
 * from home (tests/test015 HISTORY), - (upper disc open) ~1750 (stepped out 40 at a time until the user heard it
 * skip, then the Hall edge read on the way back). The home lies ~130 steps to the + side of the swing's middle. The
 * openings go to their ribs (the lower disc ~6 steps before it) */
#define MOTOR_FILL_STEPS  GEARED(1750)      /* the upper disc: to its rib (user 2026-12-06: "go to rib, 1750"). Steps were
                                     * lost between -1720 and -1760: a few may be lost against it, the return's home
                                     * edge then sets the count (motor.c home_quick()) */
#define MOTOR_EMPTY_STEPS GEARED(1480)      /* the lower disc (user 2026-12-05: "go to 1480 and make this new limit"): ~6
                                     * steps before the rib */
/* the travel limits, steps from home (the ribs, set by the user 2026-12-05/06). motor_run() makes no step beyond them
 * once the shaft is homed (`motor: limit`); a homing's own moves are not limited */
#define MOTOR_LIMIT_FILL  GEARED(1750)      /* towards the upper disc open */
#define MOTOR_LIMIT_EMPTY GEARED(1480)      /* towards the lower disc open */
_Static_assert(MOTOR_FILL_STEPS <= MOTOR_LIMIT_FILL && MOTOR_EMPTY_STEPS <= MOTOR_LIMIT_EMPTY, "a disc opening beyond the travel limit");

/* Measured on the V1 feeder, tests/test015 2026-11-26 (10 round trips at MOTOR_RATE): + closes the upper (hopper-side)
 * disc (seen by the user), so the approach from the upper-open (fill) side towards the centre is +. Moving + the sensor
 * is on for 717 steps (43 deg at the disc; edges repeat within 10-15 steps). From the home (that window's middle) the
 * sensor stays on up to 541 steps towards the upper-open side (its off edge moving - lies ~168 steps beyond the on
 * edge moving +: gear play + the sensor's hysteresis) and 367 towards the other: clear = 541 + 2 x the 23-step
 * spread, rounded up. From anywhere on the magnet the way off it is up to 908 steps. */
#define HOME_DIR          (+1)
#define HOME_CLEAR_STEPS  GEARED(600)
#define HOME_WINDOW_STEPS GEARED(716)
#define HOME_OFF_STEPS    GEARED(960)        /* from anywhere on the magnet to off it, against HOME_DIR */
/* the quick return home of a feeding (motor_return_home): where the sensor turns on, from home, coming from the
 * upper-open side moving in HOME_DIR (-229 - 129 of test015's table) and from the lower-open side moving against it
 * (+322 - 130); how far off the edge may come (its spread 10-23 steps, the play's part); and how far past home a return
 * from the lower-open side runs before it comes back in HOME_DIR (more than the ~168 steps of play and hysteresis) */
#define HOME_EDGE_IN      (-GEARED(358))
#define HOME_EDGE_BACK    GEARED(192)
#define HOME_EDGE_TOL     GEARED(40)
/* where the sensor turns OFF moving against HOME_DIR, from home, towards the upper-open side: the on edge moving in
 * HOME_DIR (HOME_EDGE_IN) + the ~168 steps of play and hysteresis (above: 526, "up to 541" with the spread). The
 * position is taken from it when a move crosses the magnet from the lower-open side to the fill (motor_run_fill():
 * every feeding's homing in one pass, user 2026-12-14; first for a big portion's second cycle: "we can remove homing
 * in between of big portion, it is enought o reach magnet in the middle of run"). Derived from the two edges of test015, not measured as such: the second
 * close's home_err in the reports shows how far it is off */
#define HOME_EDGE_OUT     GEARED(526)
#define HOME_TAKEUP_STEPS GEARED(200)
/* THE REST POSITION (user 2026-11-26: "leave it on the edge of homing to home faster", on "the side which will close
 * the plain disc sealed maximum way"; DESIGN.md 10): between feedings the shaft stands just past the edge where the
 * sensor turns OFF moving in HOME_DIR (HOME_DIR turns the upper, plain disc further closed), HOME_EDGE_OFF from home
 * (test015: +489 - 130, and 353-368 in its step 4). The next homing is then short: HOME_REST_BACK steps back onto the
 * magnet (more than the ~168 of play and hysteresis) and forward to that edge again, which gives the position.
 * ~21 deg from the middle at the disc: the lower disc stands that far towards open (DESIGN.md 10, to check on the
 * feeder) */
#define HOME_EDGE_OFF     GEARED(358)
#define HOME_REST_BACK    GEARED(250)
#define HOME_REST_LIMIT   GEARED(150)        /* the edge must come within this many steps of where it is expected */
/* the longest search for the magnet: from the + end rib (~1486 from the centre; from the - rib the sensor turns on after ~1392) to the nearer edge of the
 * window (~230 before the centre), with ~100 over */
#define HOME_BLIND_STEPS  GEARED(1450)
/* the look against HOME_DIR before a search without a sure side (motor.c): from the rest position (374) moving
 * against HOME_DIR the sensor turns on only at HOME_EDGE_BACK (192), 221 steps on; 150 was too short (2026-11-27: the
 * look saw nothing and the search went into the rib). 300 as HOME_REST_BACK + margin */
#define HOME_PEEK_STEPS   GEARED(300)
/* where the sensor is on whichever way the shaft came (the window moving + and moving - overlap there, less the
 * spread): position -340..+170 from home. Beyond it the shaft is on a known side of home, kept in flash (motor.c) */
#define HOME_SURE_MINUS   GEARED(340)
#define HOME_SURE_PLUS    GEARED(170)
/* THE CLOSE AFTER THE FILL CUTS GRANULES (user 2026-12-11: steps were lost there in 8 of 25 feedings). A close that
 * misses the magnet is retried on motor_cut_drive(): the 8 microsteps at 200 % gain (motor.c CUT_GAIN: 95 % of the
 * full steps' pull-out torque, 15 dB quieter; calculated and measured by microphone 2026-12-13), plain full steps from
 * the first cut retry on. Inertia does not help the cut (~8 uJ in the rotor against ~2 mJ of work per step): the
 * torque cuts, so the retries run slower, at CUT_RATE.
 * The cut retry: full steps at CUT_RATE (near holding torque), SAW_STROKES saw strokes (back SAW_BACK_STEPS, on
 * SAW_FWD_STEPS, Hall stop) through the granule; still no magnet: the feeding's reopen + homing (feed.c UNJAM_*).
 * Saw strokes only since 2026-12-21 (user: "start directly from which kind of retry helped"): the longer pushes
 * before them (back 150, on 250) freed no jam in 8 (2026-12-14, 2026-12-21), a saw stroke did; 20 strokes take about
 * the time of the 5 pushes + 15 strokes before. Long strokes since 2026-12-13 (user: "make it travel back and forth
 * more": a jam freed only by the reopen). The back strokes carry no load: at MOTOR_RATE. CUT_RATE 100 (user
 * 2026-12-14: "100 to be used ONLY for retries"; calculated 6.70 N.cm on full steps, tools/motor_model.py) */
#define CUT_RATE          100.0f
#define SAW_STROKES       20
#define SAW_BACK_STEPS    GEARED(80)
#define SAW_FWD_STEPS     GEARED(100)
/* the gear train's backlash, taken up when a move turns round: 0 until tests/test016 measures it */
#define BACKLASH_STEPS    0

struct motor_move {
    int32_t done;           /* steps made, signed */
    int32_t edge_on;        /* steps from the move's start at the first Hall "on" edge, -1 none */
    int32_t edge_off;       /* ... at the first "off" edge after it (the magnet crossed), -1 none */
    uint32_t ms;
    bool hall;              /* at the end */
};

/* one ramped move (40 -> rate -> 40 steps/s, 300 steps/s^2; a short one a triangle), VMOT_EN on 5 ms before; the
 * windings and VMOT_EN off at once after the ramp down (`motor: off`: never energised between moves, DESIGN.md 10).
 * stop_on_hall: decelerate as soon as the Hall sensor turns on; poll (may be NULL) is called every 20 ms from the
 * caller's task and decelerates the move when it returns true. Prints `motor: edge on|off +<n>` per edge when verbose.
 * Blocks for the move */
void motor_run(int32_t steps, float rate, bool stop_on_hall, bool (*poll)(void), bool verbose, struct motor_move *m);
bool motor_hall(void);
/* the flash key says the shaft stands beyond the magnet on the lower-open side (the rest position or further) */
bool motor_side_plus(void);
/* the position counts from a home (this boot, or kept through HBN): the travel limits hold */
bool motor_homed(void);
int32_t motor_position(void);
int8_t motor_last_dir(void);
/* a move or a hold running, or `vmot on`: no HBN sleep */
bool motor_busy(void);
/* both windings on for ms (at most 5000), no stepping; the battery's average and lowest during it, mV (-1 none) */
void motor_hold(uint32_t ms, int *avg, int *min);
/* the full-step phase (0..3) the windings were last driven in */
int motor_phase(void);
/* at boot after a wake from HBN: the position, the last direction and the phase kept through the sleep (hbn_sleep.c) */
void motor_restore(int32_t position, int8_t last_dir, int phase);

/* every move from now on in the cut drive (true: 8 microsteps at 200 % gain, and plain full steps from the first
 * missed magnet on) or the normal microsteps again (false): the close after the fill and every retry of it (feed.c) */
void motor_cut_drive(bool on);
/* homing (DESIGN.md 10): the approach in HOME_DIR, decelerating after the "on" edge; past the centre, back against
 * HOME_DIR by the overshoot + HOME_CLEAR_STEPS and the exact count in HOME_DIR to the magnet's centre (edge + half the
 * window): the last move always in HOME_DIR. Position 0 there (from the rest position: the short homing, position
 * HOME_EDGE_OFF + the run-out, see motor_park()). false: home not found (motor off).
 * It never searches towards the nearer end rib when it knows the side (flash key motor_side, motor.c): with the magnet
 * not seen it goes towards home from the side kept; only with no side kept (first run, a move before any home, a
 * shaft turned by hand) it searches blind, HOME_DIR first, HOME_BLIND_STEPS at most each way - after a look of
 * HOME_PEEK_STEPS against HOME_DIR, which also opens the search after a restart in the feeding's first move (the rest
 * position across home: side 'x', motor.c): from the rest position's side the magnet lies within that look */
bool motor_home(void);
/* from home to the rest position (above); the position is corrected by the edge. false: the edge did not come (motor
 * off). motor_home() from the rest position is the short homing and ends on the rest position again, not at 0 */
bool motor_park(void);
/* the last motor_home(): how far the step count was from where the homing found the shaft (signed steps: the count
 * before minus the position found), and whether it was the short homing from the rest position. For the server's
 * homing order (presence.c) */
int32_t motor_home_found(bool *was_short);
/* after the emptying (user 2026-11-26: "dont re-home at the end, leave sealed. next cycle will re-home"): from the
 * lower-open side straight to the rest position by the step count, no Hall search and never across home, so the upper
 * disc is not opened again (the quick return ran 200 steps past home, over its seal: new granules fell). The next
 * feeding's homing finds the position */
/* the move onto the rest edge at MOTOR_RATE: its ramp down (V0 40, ACCEL 300, motor.c) runs (170^2 - 40^2) / 600 =
 * ~46 steps past the edge: the rest position 620 -> back HOME_REST_BACK (401) = 219, still inside the magnet's edge on
 * the way back (HOME_EDGE_BACK 308; at 320 the run-out was too long for the short homing, tests/test122) */
#define HOME_REST_STEPS   (HOME_EDGE_OFF + 46)       /* where motor_park() stands, from home: the rest edge + the ramp down
                                                      * from MOTOR_RATE (motor steps, not geared) */
void motor_rest(void);
/* the close and the emptying in one move, the magnet checked in passing (motor.c) */
#define CLOSE_EDGE_LATE   GEARED(190)       /* the "on" edge this many steps late by the count ends the move: under the
                                             * 358 (30 : 1) from that edge to home, so the move ends before the count's
                                             * home and the old close takes over from the upper-open side */
bool motor_close_through(int32_t to, bool (*poll)(void), struct motor_move *m, int32_t *err);
/* back to home from an open position, quickly (user 2026-11-26: the cycle faster): by the step count in one move from
 * the upper-open side, from the lower-open side HOME_TAKEUP_STEPS past home and back so the last move is in HOME_DIR;
 * the stall check (TODO.txt SAFETY) rides on it: the Hall edge must come at its count (HOME_EDGE_IN / _BACK +-
 * HOME_EDGE_TOL), else back off a little (ramped), release and a full motor_home(), up to the retries; false after
 * them (a pinch or lost steps: motor off) */
bool motor_return_home(void);
/* HOMING IN ONE PASS, AT SPEED (user 2026-12-14: "optimize home now, to be done on speed and in one direction",
 * "save in flash that we are in fare open position now", "in case device will reset", "then home will be done in one
 * pass", "at speed"): every feeding leaves the shaft beyond the magnet on the lower-open side (the rest position; a
 * big portion's first cycle: the lower-open position) and the flash key motor_side says so ('p' / '+'), through a
 * reset too. From there the move to the fill crosses the whole magnet, and where the sensor turns OFF
 * (HOME_EDGE_OUT) the step interrupt takes the position from the edge and sets the move's end from it: `to` steps from
 * home towards the upper-open side, no stop, no move back. It works without a count (after a reset the shaft is taken
 * to stand as far out as it can, the lower-open limit, and the move is cut to the edge it meets).
 * false without a step: not on that side by the flash key, or the sensor on. false after the move: the magnet's edge
 * did not come (poll ended the move before it, or the shaft was not where the key said): the position is not known
 * (the caller homes). *err: how far the count was off at the edge (signed steps; 0 without a count) */
bool motor_run_fill(int32_t to, float rate, bool (*poll)(void), struct motor_move *m, int32_t *err);
/* how far the last motor_return_home() found home from where the step count had it (signed steps; lost steps, the
 * play): the feeding report's home_err */
#define HOME_ERR_UNSEEN 9999          /* the return did not see the magnet at all (a stall, a block); the full homing
                                       * found home after it: the report must not read as a clean return (it read 0
                                       * before 2026-11-27) */
int32_t motor_home_error(void);
/* how often since the boot a return home needed more than its one move: each saw stroke of the cut retry (motor.h SAW_*) and
 * every back-off with a full homing, one each (the feeding report's tries, feed.c) */
uint32_t motor_home_retries(void);
/* the same by kind, since the boot, and which kind found home (user 2026-12-13, after a serving that took 11 tries:
 * "get finer stats of what helped"): the cut retry's saw strokes, the back-offs with a full homing; freed_*: the
 * returns home that failed at first and were ended by a stroke of that kind (the magnet seen on it and the homing
 * after it good). The report keeps the pushes' slot (0 since 2026-12-21, motor.h SAW_STROKES) */
struct motor_retries {
    uint32_t saw, backoff;
    uint32_t freed_saw, freed_backoff;
    int32_t jam_at;         /* where the disc was held in the last jam that a retry ended, in steps from home (negative:
                             * the upper disc open), 0 none yet. An estimate from the stroke that freed it: that
                             * stroke backed off b steps from the jam and then met the magnet's edge (HOME_EDGE_IN)
                             * after e steps, so the jam was e - b steps before the edge (user 2026-12-13: "we need
                             * to see stats on which step jam occurs, to optimize at that location algorithm").
                             * Right when the disc stood at one point through the failed strokes and the back
                             * stroke lost no steps */
};
void motor_retries_get(struct motor_retries *out);
/* the caller's own retry (feed.c's reopen): it backed off `steps` from the jam before the homing that follows, for
 * jam_at */
void motor_retry_back(int32_t steps);

#endif

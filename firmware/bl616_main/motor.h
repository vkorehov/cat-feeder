/*
 * The stepper (DESIGN.md 10; motor.c): ramped moves counted in full steps (driven in microsteps, motor.c MICRO_N),
 * timed by a hardware timer, the Hall home sensor, the position and the last direction, homing, the stall check (TODO.txt SAFETY).
 */
#ifndef FEEDER_MOTOR_H
#define FEEDER_MOTOR_H

#include <stdbool.h>
#include <stdint.h>

/* THE GEAR TRAIN (README Gears): 48.1 : 1 on the feeder since 2026-12-14 (motor pinion 12 -> middle gear 77 teeth at
 * module 1, its 12 teeth -> the disc's 90; user: "50 to 1 gear installed"), 30 : 1 (12 -> 48 at module 1.5) until
 * then. Every position and stroke below was measured or chosen on the 30 : 1 train and is kept as that number, with
 * its history; GEARED() turns it into the same angle at the disc on the train fitted now (x 77 / 48 = 1.604, rounded).
 * So the constants in use are SCALED, NOT MEASURED on the new train: the first stage's play is another one (other
 * teeth), tests/test015 has to measure the edges again. Positions in the logs and in the feeding reports (steps,
 * home_err, jam_at) are steps of the train fitted: 1.604 x those before 2026-12-14.
 * THE RATES ARE THE MOTOR'S, NOT GEARED (steps/s as on 30 : 1: 320, the close 120, the rest edge 100), so the discs
 * turn 1.6 x slower and push 1.6 x harder, and a feeding takes ~14 s longer. Geared rates were tried for an hour on
 * 2026-12-14 (user: "maybe rise speeds a bit, to keep fiding time about the same", "maybe we can home faster":
 * GEARED_RATE(), 513 / 192 / 160 steps/s = the same speeds at the disc; calculated with tools/motor_model.py, mean
 * pull-out at the motor 5.10 N.cm at 320 and 4.27 at 513, so still 34 % more torque at the discs): three homings ran
 * and found home, and the user heard them: "it is noisy, speed is too fast". Back to the rates heard and measured
 * before; since 2026-12-15 one speed, MOTOR_RATE below, for the moves, the opening and the close (CUT_RATE for the
 * retries, HOME_REST_RATE onto the rest edge). The fill's slow opening alone kept its speed AT THE DISC (feed.c FILL_SLOW_RATE, GEARED_RATE(40) = 64) until 2026-12-15
 * (the portion was tuned to it); since then the opening is one move at MOTOR_RATE.
 * The ramp (V0, ACCEL) is in motor steps and not geared either */
#define GEAR_NUM          77
#define GEAR_DEN          48
#define GEARED(n)         (((n) * GEAR_NUM + GEAR_DEN / 2) / GEAR_DEN)
#define GEARED_RATE(r)    ((r) * GEAR_NUM / GEAR_DEN)
/* MOTOR_RATE IS 170 (the last of the three notes below). 150 first on 2026-12-15 (user: "use averaging of 0.5sec and 150 steps single speed please", "it will be quiet and more
 * conservative to not over feed"): moves, opening and close alike, retries at 100. Calculated (tools/motor_model.py):
 * 5.85 N.cm on the moves' drive and 6.19 on the cut drive, 3-4 % more than at 200. Not checked: the feeder's first
 * calculated mode is 144 Hz (FREQ.txt; ~151 with the knock test's correction), next to 150 steps/s: the sound is the
 * user's to hear. 200 ran 2026-12-14/15 (the text below) */
/* 160 the same morning (user: "ok move to 160"; 150 never ran a feeding). Calculated ~5.8 N.cm on the moves' drive.
 * Earlier notes name 160 steps/s as a loud band (on the old base and gears: the list further down, TODO.txt): the
 * sound on this build is the user's to hear */
/* 170 next and in use since (user: "170 then?"): between the old loud band at 160 and the calculated mode near 190-199 */
#define MOTOR_RATE       170.0f     /* 200 on 2026-12-14 on the 48.1 : 1 gears, heard one speed at a time in feedings
                                       (user: "320 is resonating", then at 240: "240 resonates, try 200"; ~11 s more
                                       per feeding than 320; 200 not judged yet).
                                       Before, on 30 : 1, 320 full steps/s, both windings: user 2026-12-02, for the speed ("otherwise tests are
                                       too long"): heard one speed at a time, 200 and 230 clean, 250-290 resonating,
                                       300 and 310 a bit, 320 "mostly clear", its resonance only "on acceleration and
                                       deceleration" through that band; 230 again after it: "clearly worse" (gears greased that day). ~77 % of the
                                       motor's torque (README Motor): NOT yet tried with granules. 100 on 2026-12-01 (140, the
                                       quietest of a far-microphone sweep, still resonated by ear then; DESIGN.md 10),
                                       184 by ear 2026-11-24 before */
/* a disc open, steps from home. The end ribs, measured on the V1 feeder 2026-11-26: + (lower disc open) ~1486 steps
 * from home (tests/test015 HISTORY), - (upper disc open) ~1750 (stepped out 40 at a time until the user heard it
 * skip, then the Hall edge read on the way back). The home lies ~130 steps to the + side of the swing's middle. The
 * openings go to their ribs (the lower disc ~6 steps before it) */
#define MOTOR_FILL_STEPS  GEARED(1750)      /* the upper disc: to its rib since 2026-12-06 (user: "it could travel futher", "go to rib,
                                     * 1750"); 1700 before, ~50 steps short of it. The rib was measured at ~1750 with
                                     * steps lost between -1720 and -1760: a few may be lost against it, the return's
                                     * home edge then sets the count (motor.c home_quick()) */
/* the lower disc (user 2026-11-26: "already fully open" by +1460). Shortened to 1380 for a few hours on 2026-11-27 on
 * a wrong reading of "bar hit edge" (it was the home search after a restart, motor.c 'x'); restored the same day */
#define MOTOR_EMPTY_STEPS GEARED(1480)      /* 1440 until 2026-12-05 (the feeder upright, user: "now it is not fully opening at the
                                     * end"), then 1460, then 1480 with the limit (user: "maybe go to 1480 and make this
                                     * new limit"): ~6 steps before the rib measured 2026-11-26 */
/* the travel limits, steps from home: the furthest positions reached with no step lost on the feeder 2026-11-26
 * (- side: lost between -1720 and -1760, the limit put on the rib itself 2026-12-06 by the user; + side: none lost at
 * +1460, not pushed further). motor_run() makes no step
 * beyond them once the shaft is homed (`motor: limit`); a homing's own moves are not limited */
#define MOTOR_LIMIT_FILL  GEARED(1750)      /* towards the upper disc open: the rib (1720 until 2026-12-06, user) */
#define MOTOR_LIMIT_EMPTY GEARED(1480)      /* towards the lower disc open (1460 until 2026-12-05, user) */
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
/* THE CLOSE AFTER THE FILL CUTS GRANULES (user 2026-12-11: "steps are lost when we "cut" granules after filling";
 * since 12-05 8 of 25 feedings lost >40 steps there, 5 never saw the magnet): the most torque the drive has at a
 * bearable noise (user 2026-12-13: "full steps are way too loud", "find optimal speed and microsteps, while having
 * high torque"). motor_cut_drive(): the 8 microsteps at 200 % gain, 95 % of the full steps' pull-out torque and
 * 15 dB quieter (motor.c CUT_GAIN: calculated and measured; the "29 % less torque" of the microsteps written here until
 * then was wrong: it is the lowest torque inside a step, which full steps have too; the mean at 141 % is 90 %); plain
 * full steps only once a close has missed the magnet (the cut retry, every later try). And a slower close
 * (README Motor, calculated: 81 % of the torque at 320, 92 % at 150, 95 % at 100). The rate is calculated, not heard (user
 * 2026-12-11: "dont pick by ear, calculate or estimate best speed"): the rotor's resonance f0 = 1/2pi sqrt(T_hold Z / J)
 * = 1/2pi sqrt(0.077 N.m x 50 / 1.1e-6 kg.m^2) ~ 300 Hz unloaded, 250-290 heard on the feeder; full steps excite it at
 * 2x and 3x their rate as well. 120: 2x = 240 and 3x = 360 both outside 250-290 (100: 3x = 300, 140: 2x = 280, 150:
 * 2x = 300 inside or at the edge), ~94 % of the torque. Measured by microphone 2026-12-13 (the close, full steps:
 * 80 -38.9 dB, 120 -43.8, 160 -35.8, 240 -38.9, 320 -46.9; at 200 % gain 100 -55.4, 120 -58.4, 140 -53.1): 160 and 240
 * ring in every drive, 120 is the quiet slow rate. Inertia does not help the
 * cut: the rotor's energy at 120 steps/s is 1/2 J w^2 = 1/2 x 1.1e-6 x 3.77^2 ~ 8 uJ (55 uJ at 320) against ~2 mJ of
 * work per step from the torque (0.07 N.m x 1.8 deg): the torque cuts, so the slower, stronger rate wins.
 * The cut retry's 50 steps/s: 20 ms a step, the rotor settles between steps, near the holding torque */
/* 200 since 2026-12-14 on the 48.1 : 1 gears: one speed for the moves and the close (user: "use single speed maybe?
 * 200 ?"). Calculated (tools/motor_model.py, the cut drive): 6.02 N.cm at 190-200 against 6.32 at 120, 5 % less at
 * the motor, and with the gears still ~52 % more at the disc than 30 : 1 had at 120; the close of ~2100 steps takes
 * 10.5 s instead of 17.5. The text above is the choice of 120 on 30 : 1. The 07:00 feeding of 2026-12-15 closed at 200 on granules: 2 servings, 1 try. 150, 160, then 170 since then (MOTOR_RATE) */
#define MOTOR_CLOSE_RATE  MOTOR_RATE
/* the cut retry, when the close never saw the magnet (a granule held the disc, steps lost): full steps at CUT_RATE
 * (near holding torque), CUT_TRIES times: back CUT_BACK_STEPS and push CUT_PUSH_STEPS (Hall stop), then SAW_CYCLES
 * saw strokes (back SAW_BACK_STEPS, on SAW_FWD_STEPS, Hall stop) through the granule. Net forward per try 160 steps,
 * 800 in all (HOME_EXTRA_STEPS' 400 before); still no magnet: the feeding's reopen + homing (feed.c UNJAM_*).
 * Long strokes since 2026-12-13 (back 150 / push 250, saw back 80 / on 100; before: 60 / 160, 20 / 40): a serving
 * jammed badly, the feeding's 200-step reopen freed it and the short strokes did not (user: "make it travel back and
 * forth more"); the net forward per try is the same. The back strokes carry no load: at MOTOR_CLOSE_RATE.
 * 100 since 2026-12-14 (user: "use two speeds only 200 and 100, 100 to be used ONLY for retries"; 50 before).
 * Calculated (tools/motor_model.py, full steps): 6.70 N.cm at 100 against ~6.9 at 50, 3 % less */
#define CUT_RATE          100.0f
#define CUT_TRIES         5
#define CUT_BACK_STEPS    GEARED(150)
#define CUT_PUSH_STEPS    GEARED(250)
#define SAW_CYCLES        3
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
 * windings and VMOT_EN off at once after the ramp down (`motor: off`: never energised between moves, DESIGN.md 10). stop_on_hall: decelerate as soon as the Hall sensor turns on; poll (may be NULL)
 * is called every 20 ms from the caller's task and decelerates the move when it returns true. Prints `motor: edge
 * on|off +<n>` per edge when verbose. Blocks for the move */
void motor_run(int32_t steps, float rate, bool stop_on_hall, bool (*poll)(void), bool verbose, struct motor_move *m);
/* motor_run() in one direction at rate for the first `fast` steps, then on at rate_slow to `steps` without stopping
 * between them (ramped down to rate_slow by step `fast`; user 2026-12-05: "when speed changes and direction not
 * changing ... it can be improved to not stop"; a turn-around keeps its stop). No Hall stop, not verbose */
void motor_run_slow(int32_t steps, int32_t fast, float rate, float rate_slow, bool (*poll)(void), struct motor_move *m);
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
/* the move onto the rest edge keeps the 100 steps/s the positions were measured at: at MOTOR_RATE 320 the ramp down
 * ran ~120 steps further (parked at 529-530), the short homing's HOME_REST_BACK no longer reached the magnet and every
 * feeding did the full homing (tests/test122, 2026-12-02) */
#define HOME_REST_RATE    100.0f
#define HOME_REST_STEPS   (HOME_EDGE_OFF + 16)       /* where motor_park() stands, from home: the rest edge + the ~16 steps the ramp down from
                                      * HOME_REST_RATE runs out (motor steps, not geared). On 30 : 1 it was 374: 373-374 with the homing at 320 steps/s and the
                                      * rest edge at HOME_REST_RATE (2026-12-02; 413-414 with both at 100, 2026-11-27: the faster
                                      * homing sets its zero ~40 steps later; the other HOME_* edges wait for tests/test015 at 320) */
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
 * (HOME_EDGE_OUT) the step interrupt takes the position from the edge and sets the rest of the move from it: the
 * slow part from `fast` and the end at `to` (both steps from home towards the upper-open side), no stop, no move
 * back. It works without a count (after a reset the shaft is taken to stand as far out as it can, the lower-open
 * limit, and the move is cut to the edge it meets).
 * false without a step: not on that side by the flash key, or the sensor on. false after the move: the magnet's edge
 * did not come (poll ended the move before it, or the shaft was not where the key said): the position is not known
 * (the caller homes). *err: how far the count was off at the edge (signed steps; 0 without a count) */
bool motor_run_fill(int32_t to, int32_t fast, float rate, float rate_slow, bool (*poll)(void), struct motor_move *m,
                    int32_t *err);
/* how far the last motor_return_home() found home from where the step count had it (signed steps; lost steps, the
 * play): the feeding report's home_err */
#define HOME_ERR_UNSEEN 9999          /* the return did not see the magnet at all (a stall, a block); the full homing
                                       * found home after it: the report must not read as a clean return (it read 0
                                       * before 2026-11-27) */
int32_t motor_home_error(void);
/* how often since the boot a return home needed more than its one move: each cut try (motor.h CUT_*) and
 * every back-off with a full homing, one each (the feeding report's tries, feed.c) */
uint32_t motor_home_retries(void);
/* the same by kind, since the boot, and which kind found home (user 2026-12-13, after a serving that took 11 tries:
 * "get finer stats of what helped"): the cut retry's pushes (back CUT_BACK_STEPS, on CUT_PUSH_STEPS) and its saw
 * strokes, the back-offs with a full homing; freed_*: the returns home that failed at first and were ended by a
 * stroke of that kind (the magnet seen on it and the homing after it good) */
struct motor_retries {
    uint32_t push, saw, backoff;
    uint32_t freed_push, freed_saw, freed_backoff;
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

/*
 * One serving, the feeding cycle (DESIGN.md 11; tests/test017), and its console command `feed` (`feed sim [rate]`, test
 * only: the beams' readings come from a simulated chamber that fills and empties by the discs' positions over time,
 * for a cycle without granules; the cycle itself is the same code). Every move ramped at
 * MOTOR_RATE (motor.h, 170 steps/s). No vibration motor (user 2026-11-26: the stepper shakes the granules enough):
 *   1. home: no move of its own when the shaft stands beyond the magnet on the lower-open side (the flash key
 *      motor_side): the fill's opening takes the position from the magnet on its way (motor_run_fill()); else the
 *      full homing (the last approach seals the upper valve); not found -> `home`;
 *   2. fill by the averaged beams: the upper disc opened towards the upper-open end (-HOME_DIR) until every beam from
 *      LEVEL0 up to LEVEL2 (three beams) was blocked in FILL_AVG_PCT % of its readings of the last
 *      0.5 s (FILL_AVG_N; one move at one speed, FILL_SLOW_RATE = MOTOR_RATE; FILL_OPEN_MAX_MS
 *      fully open at most), fully open and nothing seen after FILL_TIMEOUT_MS -> close, `empty`;
 *   3. close: the level read with the disc still open (the beam under the portion's not blocked -> what is in is
 *      dropped all the same, `short`; no top-ups since 2026-12-11, user: "with retries it is not needed"), then one
 *      move at MOTOR_CLOSE_RATE across home to the lower-open position, no stop, the magnet checked in passing
 *      (motor_close_through()). That move missing the magnet: the close as before, on the cut drive, a lost magnet
 *      cut through (motor.h CUT_*) (the stall check), a jammed close reopening UNJAM_STEPS and homing, UNJAM_TRIES
 *      times at most, then the settled reading after FILL_SETTLE_MS;
 *   4. empty: the lower disc open all the way (HOME_DIR; already there after the one-move close), left open (the
 *      motor off) until all four beams are free + EMPTY_MARGIN_MS; not empty EMPTY_TIMEOUT_MS after fully open ->
 *      to the rest position, `nofood`;
 *   5. no move back: emptied, the shaft stays on the lower-open position (since 2026-12-15), LEVEL_ON off, the motor
 *      off.
 * A big serving is two such cycles (feed_run()).
 * A return home whose Hall check fails after the retries -> `stall` (TODO.txt SAFETY), the motor off.
 * Log lines: `feed: home`, `feed: fill open <steps> for <ms> from the first granule at <steps>, beams held|cap, at <ms>`, `feed: close`,
 * `feed: level reached|short`,
 * `feed: empty open`, `feed: empty at <ms>`, `feed: ok|<reason> ...`. The report to the server (POST .../feed) is
 * presence.c's (feeding(), send_reports()), the beeps and the red LED beep.c's. The time constants are PLACEHOLDERS until
 * tests/test011 and test017 measure them (real granules run since 2026-12-01, the averaging not tuned yet).
 */
#include "feed.h"
#include "easyflash.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "bflb_mtimer.h"
#include "shell.h"

#include "beep.h"
#include "level.h"
#include "metrics.h"
#include "motor.h"

/* the fill stops at this beam (LEVEL0 is the lowest): LEVEL2 (three beams), for both sizes; small is
 * one cycle, big two (feed_run()). Mounted at 45 deg the other way round since 2026-12-06: two beams gave "too low
 * portion" (user: "need to use 4 beams not 2 to detect chamber full"), four were tried for some feedings, then
 * "change feed to 3 beams". Before, at LEVEL1 (two beams):
 * upright since 2026-12-05: small at two beams "worked well"; big at three beams (one
 * cycle) came out "almost like small" (user: "change firmware to work twice for big portion instead"). Mounted at
 * 45 deg (2026-12-04) one cycle gave at most about two tablespoons. No "more than the portion" result (`over`, the
 * beam above it blocked, 2026-12-04 to 12-05): upright the granules settle on past the stop and every normal serving
 * fills all four beams (user: "it serves more or less consistent", "remove that over reporting"). test017 */
#define FILL_BEAM_SMALL  2
static int fill_beam = FILL_BEAM_SMALL;
/* the fill's opening (user 2026-11-27): stepped 20 at a time with the user watching, the upper disc showed its first
 * gap between -240 and -280 steps from home and at -280 "one granula can fit": fast to FILL_START_STEPS, then ("need
 * slower speed opening from here till led") slowly on: FILL_SLOW_RATE, the ramp's own start speed (35 s from the first gap to fully open). One move since
 * 2026-12-05: ramped down from MOTOR_RATE to FILL_SLOW_RATE by FILL_START_STEPS and on, no stop between (user: "when
 * speed changes and direction not changing ... it can be improved to not stop") */
#define FILL_START_STEPS GEARED(780)       /* 280 (the first gap) + 2 x 15 deg at the disc (user 2026-11-27: "change to
                                       * slower speed 15 degrees futher. otherwise too slow", then "can be moved 15
                                       * degrees more"). To learn from real feedings: the reports' steps of 12-01..12-03
                                       * (907-932) were bench runs on the simulated chamber, not granules (user
                                       * 2026-12-04); one real feeding so far (12-04 09:44, leftovers only) */
/* the slow opening keeps its speed at the disc on the 48.1 : 1 train (motor.h GEARED_RATE): 40 steps/s on 30 : 1 = 64 now,
 * so the opening takes as long as before and the averaged beams see the same flow growing */
/* = MOTOR_RATE since 2026-12-15: the opening is one move at one speed (user: "use two speeds only 200 and 100, 100 to
 * be used ONLY for retries. close and open use same 200"; after the 07:00 feeding: "it stops, changing speeds,
 * why??"). The text above is the slow opening as it was (64 steps/s from FILL_START_STEPS on). Not measured: how much
 * more the chamber overfills before the beams end the move, and what the close then has to cut */
#define FILL_SLOW_RATE   MOTOR_RATE
#define FILL_TIMEOUT_MS  20000      /* fully open and no granule seen this long: `empty` (placeholder: test017 step 5) */
/* THE PORTION BY THE AVERAGED BEAMS (user 2026-12-04: "lets try not measuring by time, but instead take averaging of
 * beam tripping", "all beams return tripped at the same time with averaging", then "average all beams and all should
 * report 80%", "maybe make it at least one second minimum time", "can you raise to 100% maybe?"). The timed doses
 * before it (1 s / 2 s) gave about half a spoon; stopping the opening at the first granule and then averaging gave a
 * tablespoon (open_ms 480: the beams were all blocked already when the first granule was seen). While the upper disc
 * is open the beams see the granules falling past as well as the level: a falling granule blocks a beam for a moment,
 * the level holds every beam below it. So from the start of the opening the beams LEVEL0 up to the portion's (fill_beam) are read
 * every FILL_AVG_PERIOD_MS (all of them, ~7 ms each, level_beam_blocked()), each beam's blocked readings counted over
 * the last FILL_AVG_N, and the opening stops - and the disc closes at once - only when EVERY one of those beams was
 * blocked in FILL_AVG_PCT % of its readings of the window (0.5 s since 2026-12-15, 1.0 s since 2026-12-11, 1.5 s before); at the latest FILL_OPEN_MAX_MS after the disc stood fully open
 * (the report's open_ms counts from the first granule: the first reading with one of those beams blocked). The closed chamber's settled
 * reading then decides: the beam under the portion's not blocked (one beam less is enough, FILL_OK_BELOW) -> what is in is dropped, `short` (up to two
 * top-ups by the same rule until 2026-12-11, user: "remove topup from firmware, i think with retries it is not needed"). The window and the share are PLACEHOLDERS until real
 * granules (test017); what falls while the disc closes comes on top */
#define FILL_AVG_PERIOD_MS 30       /* one reading of the beams (3 beams take ~21 ms) */
#define FILL_AVG_N         17       /* the window: 17 x 30 ms = 0.5 s, also the shortest time to a close. 0.5 s since
                                     * 2026-12-15 (user, the opening one move at 150 steps/s instead of the slow 64:
                                     * "maybe average speed should also be faster? if speed is faster", "use averaging
                                     * of 0.5sec and 150 steps single speed", "more conservative to not over feed"):
                                     * the disc opens 75 steps further in one window at 150, 85 at the 170 in use (64 in the 1.0 s at 64 steps/s).
                                     * 0.75 s was set for some minutes on a misreading of "150 steps" and never ran a
                                     * feeding. A shorter window takes falling granules for the level sooner: not
                                     * measured.
                                     * 1.0 s (33) before (user
                                     * 2026-12-11: "fill a bit less granules, by making average of beams a bit
                                     * faster": 1.5 s before; 2026-12-06, at 45 deg the other way round: "increase averaging timing to be 3x
                                     * more then current" = 0.9 s, then "make window 1.5sec"; 0.3 s upright 12-05, 1 s
                                     * at 45 deg before that) */
#define FILL_AVG_PCT       100      /* each beam blocked in this share of its readings in the window */
#define FILL_OPEN_MAX_MS   20000    /* the longest wait fully open with granules seen (a flow that stops under the beam);
                                     * 10 s until 2026-12-06, 30 s for an hour (user: "increase this to 30sec"), then
                                     * "make it 15 second timeout", then (seq 139 closed on the limit) "increase
                                     * timeout to 20 secs" */
#define UNJAM_STEPS        GEARED(200)     /* a close that fails (a granule jammed in the closing disc, user 2026-12-04: "it can
                                     * also unjam motor on second try"): open this far again, then a full homing,
                                     * UNJAM_TRIES times at most per close */
#define UNJAM_TRIES        5        /* user 2026-12-07, after a close that "jammed a bit": "also increase unjamming
                                     * attempts", "to 5" (until then while a top-up was left: two at most, and it
                                     * counted as one; top-ups gone since 2026-12-11) */
static int unjams;                  /* this serving's reopens, for its tries */
static int unjam_freed;             /* the closes its reopens ended */
#define FILL_SETTLE_MS     300      /* after a close, before the reading: the last granules land (placeholder) */
#define EMPTY_TIMEOUT_MS 20000      /* placeholder: test017 step 7 */
#define EMPTY_MARGIN_MS  1000       /* placeholder: test017 step 3 (2 x the longest trickle) */
#define ALL_BEAMS        ((1u << LEVEL_BEAMS) - 1)

static uint64_t phase_t0;
static volatile bool feeding;
static struct feed_result *last;       /* the running feeding's result, filled at its end (finish()) */

bool feed_busy(void)
{
    return feeding;
}

static uint32_t since(uint64_t t0)
{
    return (uint32_t)(bflb_mtimer_get_time_ms() - t0);
}

/* the lowest battery reading during the moves (the report's bat_min: the server's battery-low notice under load): one read every 500 ms from the
 * moves' poll (the steps are the timer's, a read does not hold them up) */
static int bat_min;
static uint64_t bat_t;

static void bat_track(void)
{
    if (since(bat_t) < 500)
        return;
    bat_t = bflb_mtimer_get_time_ms();
    int mv = metrics_bat_now();
    if (mv >= 0 && (bat_min < 0 || mv < bat_min))
        bat_min = mv;
}

static void sim_poll(void);             /* `feed sim`: the simulated chamber follows every move (below) */

static bool move_poll(void)
{
    sim_poll();
    bat_track();
    return false;
}

/* `feed sim [rate]` (test only; user 2026-11-26: "bypass real sensor reading with fake, which depends on motor
 * position" "+ time in that position, so it starts more and more granules flowing", "simulate realistically"; the rest
 * of the command the same): a chamber whose level (% of a serving) rises through the upper disc and falls through the
 * lower one. A disc lets nothing through over its seal (SIM_SEAL_STEPS from home, the ~11 deg of DESIGN.md 10) and
 * its opening then grows to 1 at that disc's open position (MOTOR_FILL_STEPS, MOTOR_EMPTY_STEPS); the flow goes with the square of the opening
 * (two round holes sliding over each other), sim_rate %/s at fully open in, twice that out; integrated over the time
 * between two readings with the mean of the flows at both (so what still falls while a disc closes is counted). The
 * beams read from the level: LEVELn blocked at 20 % x (n + 1). sim_rate < 0: the real beams */
#define SIM_SEAL_STEPS GEARED(240)         /* the upper disc's first gap, -240 .. -280 seen 2026-11-27 (was the drawing's 183) */
static float sim_rate = -1, sim_level, sim_flow, sim_peak;
static float sim_out = 2;                /* the flow out through the lower disc, x sim_rate (0: nothing leaves: `nofood`) */
static uint64_t sim_t;

static void sim_follow(void)
{
    int32_t open = -HOME_DIR * motor_position();     /* > 0: the upper disc open, < 0: the lower */
    float f = ((open < 0 ? -open : open) - SIM_SEAL_STEPS) / (float)((open > 0 ? MOTOR_FILL_STEPS : MOTOR_EMPTY_STEPS) - SIM_SEAL_STEPS);
    f = f < 0 ? 0 : f > 1 ? 1 : f;
    float flow = f * f * (open > 0 ? sim_rate : -sim_out * sim_rate);        /* %/s into the chamber */
    uint64_t now = bflb_mtimer_get_time_ms();
    sim_level += (flow + sim_flow) / 2 * (now - sim_t) / 1000.0f;
    sim_level = sim_level < 0 ? 0 : sim_level > 100 ? 100 : sim_level;
    if (sim_level > sim_peak)
        sim_peak = sim_level;
    sim_flow = flow;
    sim_t = now;
}

static void sim_poll(void)
{
    if (sim_rate >= 0)
        sim_follow();
}

static uint8_t sim_mask(void)
{
    sim_follow();
    uint8_t m = 0;
    for (int n = 0; n < LEVEL_BEAMS; n++)
        if (sim_level >= 20 * (n + 1))
            m |= (uint8_t)(1u << n);
    return m;
}

/* one beam, fast (level.c), or the fake's: the simulated chamber's level plus, while food flows in, the granules
 * falling past blocking it now and then (rand), as the real one */
static bool beam(int n)
{
    if (sim_rate < 0)
        return level_beam_blocked(n);
    return (sim_mask() >> n & 1) || (sim_flow > 0 && rand() % 100 < 30);
}

/* the averaged beams (above): one reading every FILL_AVG_PERIOD_MS whoever calls; held = every beam up to fill_beam
 * blocked in FILL_AVG_PCT % of its last FILL_AVG_N readings; flow = any of them that was free before the opening seen blocked once (the first granule;
 * the portion's beam alone until 2026-12-06: the top beam may not see the falling granules at 45 deg, and a fill
 * without `flow` ends as `empty`) */
static struct {
    bool win[FILL_AVG_N][LEVEL_BEAMS];
    int hits[LEVEL_BEAMS], n;
    uint64_t t, flow_t;
    bool held, flow;
    int32_t flow_pos;
    uint8_t base;           /* the beams blocked before the opening (leftovers): not a first granule */
} avg;

static bool avg_step(void)
{
    uint64_t now = bflb_mtimer_get_time_ms();
    if (avg.n && now - avg.t < FILL_AVG_PERIOD_MS)
        return avg.held;
    avg.t = now;
    int i = avg.n % FILL_AVG_N;
    bool all = true;
    for (int b = 0; b <= fill_beam; b++) {
        bool x = beam(b);
        avg.hits[b] += x - avg.win[i][b];
        avg.win[i][b] = x;
        all = all && avg.hits[b] * 100 >= FILL_AVG_PCT * FILL_AVG_N;
        if (x && !(avg.base >> b & 1) && !avg.flow) {
            avg.flow = true;
            avg.flow_t = now;
            avg.flow_pos = -HOME_DIR * motor_position();
        }
    }
    avg.n++;
    avg.held = all && avg.n >= FILL_AVG_N;
    return avg.held;
}

/* while the upper disc opens: the averaged beams end the move; the battery's track as well */
static bool fill_poll(void)
{
    if (avg_step())
        return true;
    bat_track();
    return false;
}

static uint8_t beams(void)
{
    if (sim_rate >= 0)
        return sim_mask();
    struct level l;
    level_read(&l);
    return l.blocked;
}

/* the closed chamber at the portion's level: the settled full reading (not the fast one used while food falls). One
 * beam under the fill's beam is enough: no top-up and no `short` for one beam less (user 2026-12-06, after a top-up's
 * close jammed, when top-ups still ran: "i would recommend not toping up if one beam less only") */
#define FILL_OK_BELOW 1
static bool level_reached(void)
{
    return beams() >> (fill_beam - FILL_OK_BELOW) & 1;
}

/* every way out: the emitters and the motor off */
static const char *finish(const char *result)
{
    if (last)
        last->bat_min = bat_min;
    level_emitters(false);
    beep_feeding(result);                  /* a failure beeps at once and every period; an OK feeding closes it */
    feeding = false;                       /* the motor is off already: every move ends de-energised (motor.c) */
    return result;
}

/* A BIG PORTION'S TWO CYCLES IN ONE GO (user 2026-12-14: "we can remove homing in between of big portion, it is
 * enought o reach magnet in the middle of run"): the first cycle, once its chamber is seen empty, stays on the
 * lower-open position (chain_stay: no move to rest), and the second starts there (chain_cross): no homing, one move
 * across home to the fill, the position taken from the magnet's edge on the way (motor_run_fill(): every feeding's
 * homing since the same day). A first
 * cycle that did not see the chamber empty within EMPTY_TIMEOUT_MS ends the serving as the failure `nofood`, the
 * shaft at rest, no second cycle (user the same day: "dont keep old way, if chamfer is not empty, fire error") */
static bool chain_stay, chain_cross;

const char *feed_once(struct feed_result *r)
{
    struct motor_move m;
    memset(r, 0, sizeof(*r));
    r->bat_min = bat_min = -1;
    last = r;
    bat_t = 0;
    feeding = true;
    uint64_t t0 = bflb_mtimer_get_time_ms();

    /* always a full homing at the start (user 2026-11-26: "better home at start"), also when the count says home */
    /* NO HOMING MOVES when the shaft stands beyond the magnet on the lower-open side, where every feeding leaves it
     * (the rest position; a big portion's second cycle: the lower-open position; the flash key says so through a
     * reset): the move to the fill is the homing, one pass at speed (motor.h motor_run_fill(); user 2026-12-14).
     * Until then every feeding began with the short homing: back onto the magnet and forward to the rest edge
     * again. Anywhere else (a first run, after a failure, the sensor on): the full homing, as ever */
    chain_cross = false;
    bool pass = !motor_hall() && motor_side_plus();
    if (pass)
        printf("feed: no homing move: the fill's opening takes the position from the magnet on its way\r\n");
    else {
        printf("feed: home\r\n");
        if (!motor_home())
            return finish("home");
    }

    /* 2. fill by the averaged beams, one round, checked on the closed chamber (above) */
    level_emitters(true);
    phase_t0 = bflb_mtimer_get_time_ms();
    bool full = level_reached();            /* leftovers already at the level: nothing to add */
    if (full && pass && !motor_homed() && !motor_home())    /* no fill move to home in, and no count (a reset) */
        return finish("home");
    bool flowed = false;
    bool through = false;                   /* the close ran on across home to the lower-open position (step 3) */
    if (!full) {
        /* open: fast to FILL_START_STEPS, then on slowly in the same move (not small start-stop moves: 23 of them put the count
         * 27-41 steps off; held at 40 steps/s a move lost 3 steps in 700, tests/test015), both ended by the averaged
         * beams; fully open: on until they hold, FILL_OPEN_MAX_MS at most, FILL_TIMEOUT_MS if no granule */
        memset(&avg, 0, sizeof(avg));
        avg.base = beams();
        /* one move from home, slowing down at the fast part's end without a stop (user 2026-12-05: a stop only where
         * the direction turns) */
        /* fast to FILL_START_STEPS FROM HOME. Until 2026-12-14 they were counted from the move's start, the rest
         * position after the short homing: the slow part began at -406 from home (30 : 1 steps) instead of -780, ~9 s
         * of slow opening before any gap (user 2026-12-13: "slow speed starts too early while even no single bean
         * drops") */
        int32_t err;
        if (pass && motor_run_fill(MOTOR_FILL_STEPS, FILL_START_STEPS, MOTOR_RATE, FILL_SLOW_RATE, fill_poll, &m, &err))
            printf("feed: home in the pass: the count was %ld steps off at the magnet's edge\r\n", (long)err);
        else {
            if (pass) {                     /* the edge did not come: where the shaft is is not known */
                printf("feed: the magnet NOT met on the way to the fill: the full homing\r\n");
                if (!motor_home())
                    return finish("home");
            }
            motor_run_slow(-HOME_DIR * MOTOR_FILL_STEPS - motor_position(), FILL_START_STEPS, MOTOR_RATE,
                           FILL_SLOW_RATE, fill_poll, &m);
        }
        uint64_t t = bflb_mtimer_get_time_ms();
        /* the cap counts from fully open (or the first granule, if later): counted from the first granule alone it had
         * run out during the slow opening, which takes up to 23 s, and the disc closed the moment it stood fully
         * open, the beams not held (2026-12-06 seq 138: open_ms 13018, then a top-up; the first granule is seen
         * earlier since any beam counts) */
        while (!avg.held && (avg.flow ? since(avg.flow_t > t ? avg.flow_t : t) < FILL_OPEN_MAX_MS
                                      : since(t) < FILL_TIMEOUT_MS)) {
            avg_step();
            move_poll();
            vTaskDelay(pdMS_TO_TICKS(5));
        }
        bool seen = avg.flow;
        r->fill_steps = motor_position();
        if (seen) {
            flowed = true;
            uint32_t open = since(avg.flow_t);
            r->open_ms = (uint16_t)(open > 65535 ? 65535 : open);
            printf("feed: fill open %ld for %lu ms from the first granule at %ld, %s, at %lu\r\n",
                   (long)motor_position(), (unsigned long)open, (long)avg.flow_pos, avg.held ? "beams held" : "cap",
                   (unsigned long)since(phase_t0));
        }
        /* 3. close. Since 2026-12-15 with granules seen: ONE move across home to the lower-open position, no stop on
         * the magnet (motor_close_through(); user: "please dont do stop, continnue without stop until magnet is met"),
         * on the moves' normal drive (user the same day, of the strong cut drive on the close: "we dont need this, use
         * this only for retries"). The level is read just before it, the upper disc still open (the settled reading on
         * the closed chamber went with the stop). Only when that move does not see the magnet where the count has it:
         * the close as it was, on the cut drive (the cut retry in full steps, the back-offs, the reopens below), then
         * the emptying as its own move */
        printf("feed: close\r\n");
        if (seen) {
            int32_t cerr;
            full = level_reached();
            r->fill_before = beams();
            printf("feed: level %s (the disc still open)\r\n", full ? "reached" : "short");
            through = motor_close_through(MOTOR_EMPTY_STEPS, move_poll, &m, &cerr);
            if (through) {
                r->home_err = cerr;
                r->empty_steps = m.done;
            } else
                printf("feed: the close did not pass home: the close with retries\r\n");
        }
        bool home = through;
        if (!through) {
        motor_cut_drive(true);              /* the strong microsteps, full steps on every retry (motor.h) */
        home = motor_return_home();
        for (int k = 1; !home && k <= UNJAM_TRIES; k++) {
            unjams++;
            printf("feed: close jammed: open %d steps again, home, try %d of %d\r\n", UNJAM_STEPS, k, UNJAM_TRIES);
            motor_run(-HOME_DIR * UNJAM_STEPS, MOTOR_RATE, false, move_poll, false, &m);
            motor_retry_back(UNJAM_STEPS);
            home = motor_home();
            if (home) {
                unjam_freed++;
                printf("feed: freed by the reopen\r\n");
            }
        }
        motor_cut_drive(false);
        if (home)
            r->home_err = motor_home_error();
        if (!home)
            return finish("stall");
        }
        if (seen && !through) {             /* !seen: fully open and nothing came: the container is empty */
            t = bflb_mtimer_get_time_ms();
            while (since(t) < FILL_SETTLE_MS) {
                move_poll();
                vTaskDelay(pdMS_TO_TICKS(20));
            }
            full = level_reached();
            printf("feed: level %s\r\n", full ? "reached" : "short");
        }
    }
    if (!through)
        r->fill_before = beams();
    /* the portion as the closed chamber shows it (user 2026-12-04): still under its beam after the fill -> `short`
     * (an alarm at the server) */
    if (!flowed && !full)
        return finish(motor_park() ? "empty" : "home");   /* nothing to drop; back on the rest position */
    /* level short after the fill: what is in is dropped all the same, reported `short` (no top-ups since 2026-12-11) */

    /* 4. empty */
    if (!through) {
        printf("feed: empty open\r\n");
        motor_run(HOME_DIR * MOTOR_EMPTY_STEPS, MOTOR_RATE, false, move_poll, false, &m);
        r->empty_steps = m.done;
    }
    phase_t0 = bflb_mtimer_get_time_ms();  /* the wait counts from fully open, not from the move's start (2026-12-04:
                                            * ~5 s of the 20 went on the move in the first real feeding) */
    bool empty = false;
    while (since(phase_t0) < EMPTY_TIMEOUT_MS && !(empty = beams() == 0))
        vTaskDelay(pdMS_TO_TICKS(50));
    if (empty) {
        printf("feed: empty at %lu\r\n", (unsigned long)since(phase_t0));
        vTaskDelay(pdMS_TO_TICKS(EMPTY_MARGIN_MS));
    }

    /* 5. no move back: seen empty, the shaft stays on the lower-open position after EVERY cycle since 2026-12-15 (user:
     * "whay you still moving back after feeding done?"; until then to the rest position by the count, a big portion's
     * first cycle alone stayed). The next feeding's opening crosses the magnet from here and takes the position from
     * it (motor_run_fill(): the side kept in flash, a reset assumes this very position). The upper disc stays sealed;
     * the lower one stands open to the bowl between feedings. Not seen empty (`nofood`): to rest as before */
    bool stay = empty;
    chain_cross = chain_stay && empty;
    chain_stay = false;
    if (stay) {
        printf("feed: staying on the lower-open position\r\n");
    } else {
        printf("feed: rest\r\n");
        motor_rest();
    }
    level_emitters(false);
    r->fill_after = stay ? 0 : beams();     /* stayed: seen empty just now */
    r->ms = since(t0);
    /* `nofood` (food stuck in the chamber): not seen empty within EMPTY_TIMEOUT_MS of the lower disc standing fully
     * open, every cycle alike (user 2026-12-14: "chamfer should be fully open and that cannot leave beams blocked",
     * "do same behavior in both"). Until then a cycle passed when every beam was free once the shaft stood at rest
     * (`emptied late`: the first real feeding, 2026-12-04 21:49, timed out with a beam blocked while open and had the
     * food in the bowl); a big portion's first cycle fails this way since the same day */
    if (!empty)
        return finish("nofood");
    r->servings = 1;
    return finish(!full ? "short" : "ok");
}

/* `feed mode sim <rate> [out]` (test only): every feeding the server orders runs on the simulated chamber: rate %/s
 * in at fully open (0: nothing comes, the feeding ends `empty`), out x rate through the lower disc (default 2; 0:
 * nothing leaves, `nofood`). `feed mode real` ends it. In RAM only since 2026-12-04 (user: "remove simulated feeding",
 * the first serving with real granules): any reset, an HBN wake included, ends it, so a board cannot stay on the
 * simulated chamber unseen. It was kept in flash (key feed_mode) from 2026-11-27: feed_start() deletes that key */
#define MODE_KEY "feed_mode"
struct feed_mode {
    int16_t rate, out;
};
static struct feed_mode mode;
static bool mode_sim;

void feed_start(void)
{
    size_t n = 0;
    if (ef_get_env_blob(MODE_KEY, NULL, 0, &n), n) {
        (void)ef_del_env(MODE_KEY);
        printf("feed: the stored simulated mode removed: real feedings\r\n");
    }
}

static const char *run(struct feed_result *r, int rate, int out)
{
    sim_rate = (float)rate;
    sim_out = (float)out;
    sim_level = sim_flow = sim_peak = 0;
    sim_t = bflb_mtimer_get_time_ms();
    if (sim_rate >= 0)
        printf("feed: SIMULATED beams (test only): the chamber fills %d %%/s through the fully open upper disc, "
               "empties %d x as fast\r\n", rate, out);
    const char *res = feed_once(r);
    if (sim_rate >= 0)
        printf("feed: simulated level: peak %d %%, at the end %d %%\r\n", (int)sim_peak, (int)sim_level);
    sim_rate = -1;
    return res;
}

/* a serving of the portion: small one cycle, big two (user 2026-12-05: "work twice for big portion"); the second
 * only after a cycle that dropped food (ok, short). The result: the second cycle's beams, steps and open times,
 * the servings of both, `short` if either was short */
static const char *cycles(struct feed_result *r, int portion, int rate, int out);

/* the serving and its tries: 1 + every extra attempt to get the discs home in it (motor_home_retries(): the longer
 * search for the magnet, each back-off with a full homing) + every reopen of a jammed close (user 2026-12-07: "need
 * to report attempt count if more then one attempt was done to serve. because it was jammed last time a bit") */
static const char *serve(struct feed_result *r, int portion, int rate, int out)
{
    uint32_t base = motor_home_retries();
    struct motor_retries a, b;
    motor_retries_get(&a);
    unjams = unjam_freed = 0;
    const char *res = cycles(r, portion, rate, out);
    r->tries = 1 + (int)(motor_home_retries() - base) + unjams;
    motor_retries_get(&b);
    uint32_t n[FEED_KINDS] = { b.push - a.push, b.saw - a.saw, b.backoff - a.backoff, (uint32_t)unjams };
    uint32_t f[FEED_KINDS] = { b.freed_push - a.freed_push, b.freed_saw - a.freed_saw,
                               b.freed_backoff - a.freed_backoff, (uint32_t)unjam_freed };
    for (int k = 0; k < FEED_KINDS; k++) {
        r->retries[k] = (uint8_t)(n[k] > 255 ? 255 : n[k]);
        r->freed[k] = (uint8_t)(f[k] > 255 ? 255 : f[k]);
    }
    r->jam_at = f[0] + f[1] + f[2] + f[3] ? b.jam_at : 0;
    return res;
}

static const char *cycles(struct feed_result *r, int portion, int rate, int out)
{
    fill_beam = FILL_BEAM_SMALL;
    chain_stay = portion != FEED_SMALL;
    chain_cross = false;
    const char *res = run(r, rate, out);
    chain_stay = false;
    if (portion == FEED_SMALL || r->servings == 0) {
        chain_cross = false;                /* stayed open: it stays so (2026-12-15) */
        return res;
    }
    struct feed_result first = *r;
    printf("feed: big: the second cycle\r\n");
    const char *res2 = run(r, rate, out);
    r->servings += first.servings;
    r->ms += first.ms;
    if (r->bat_min < 0 || (first.bat_min >= 0 && first.bat_min < r->bat_min))
        r->bat_min = first.bat_min;
    if (r->servings < 2)
        return res2;                        /* the second cycle failed: its failure */
    return !strcmp(res, "short") ? "short" : res2;
}

const char *feed_run(struct feed_result *r, int portion)
{
    if (mode_sim)
        return serve(r, portion, mode.rate, mode.out);
    return serve(r, portion, -1, 2);
}

static void cmd_feed(int argc, char **argv)
{
    struct feed_result r;
    if (argc > 1 && !strcmp(argv[1], "mode")) {
        struct feed_mode m = { argc > 3 ? (int16_t)atoi(argv[3]) : 50, argc > 4 ? (int16_t)atoi(argv[4]) : 2 };
        if (argc > 2 && !strcmp(argv[2], "real"))
            mode_sim = false;
        else if (argc > 2 && !strcmp(argv[2], "sim") && m.rate >= 0 && m.out >= 0) {
            mode = m;
            mode_sim = true;
        }
        if (mode_sim)
            printf("feed: mode sim, in %d %%/s, out x %d (test only, until a reset: every feeding on the simulated "
                   "chamber)\r\n", mode.rate, mode.out);
        else
            printf("feed: mode real (the beams)\r\n");
        return;
    }
    int portion = argc > 1 && !strcmp(argv[1], "small") ? FEED_SMALL : FEED_BIG;
    const char *res = argc > 1 && !strcmp(argv[1], "sim") ? serve(&r, FEED_SMALL, argc > 2 ? atoi(argv[2]) : 50, argc > 3 ? atoi(argv[3]) : 2)
                                                           : serve(&r, portion, -1, 2);
    printf("feed: %s, servings %d, fill %ld steps, empty %ld steps, beams before %x after %x, %lu ms, home err %ld, "
           "bat min %d mV, tries %d (pushes %u, saw strokes %u, back-offs %u, reopens %u; freed by %u / %u / %u / %u; jam at %ld)"
           "\r\n", res, r.servings, (long)r.fill_steps, (long)r.empty_steps, r.fill_before,
           r.fill_after, (unsigned long)r.ms, (long)r.home_err, r.bat_min, r.tries, r.retries[0], r.retries[1],
           r.retries[2], r.retries[3], r.freed[0], r.freed[1], r.freed[2], r.freed[3], (long)r.jam_at);
}
SHELL_CMD_EXPORT_ALIAS(cmd_feed, feed, one serving: home fill close empty [small: one cycle to three beams - big (default) two - sim rate: the beams from a simulated chamber]);

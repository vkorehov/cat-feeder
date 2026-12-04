/*
 * One serving, the feeding cycle (DESIGN.md 11; tests/test017), and its console command `feed` (`feed sim [rate]`, test
 * only: the beams' readings come from a simulated chamber that fills and empties by the discs' positions over time,
 * for a cycle without granules; the cycle itself is the same code). Every move ramped at
 * 320 steps/s (motor.c). No vibration motor (user 2026-11-26: the stepper shakes the granules enough):
 *   1. home (the last approach seals the upper valve); not found -> `home`;
 *   2. fill by the averaged beams: the upper disc opened towards the upper-open end (-HOME_DIR) until the first granule
 *      is seen, held open from then until all the beams up to the portion's are blocked together in FILL_AVG_PCT %
 *      of the last FILL_AVG_N readings (FILL_OPEN_MAX_MS at most), fully open and nothing seen after FILL_TIMEOUT_MS -> close, `empty`;
 *   3. close: back home (the stall check), the settled reading after FILL_SETTLE_MS: the portion's beam (small: 60 %,
 *      big: 80 %) not blocked -> up to two top-ups by the same rule (a jammed close reopens UNJAM_STEPS and homes, as a top-up); fill_before read;
 *   4. empty: the lower disc opened all the way (HOME_DIR), left open (the motor off) until all four beams are free +
 *      EMPTY_MARGIN_MS;
 *      not empty EMPTY_TIMEOUT_MS after fully open and still blocked after the rest move -> `nofood`;
 *   5. rest: straight to the rest position by the count, no homing (the next feeding homes), LEVEL_ON off, the motor
 *      off, fill_after read; dropped under the portion's beam -> `short`, the next beam up blocked -> `over`.
 * A return home whose Hall check fails after the retries -> `stall` (TODO.txt SAFETY), the motor off.
 * Log lines: `feed: home`, `feed: fill open <steps> for <ms> blocked <n>/<window> round <n> at <ms>`, `feed: close`,
 * `feed: level reached|short after round <n>`,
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

/* the fill stops at this beam, by the serving's size (user 2026-12-04: per feeding time in the app's schedule, the
 * server's answer "portion"): small = LEVEL2, the 60 % beam, big = LEVEL3, the 80 % beam (the default); LEVEL0 is the
 * lowest. One beam higher each since 2026-12-04 22:30: small at the 40 % beam with the portion's beam averaged alone gave "about
 * tablespoon" (user: "maybe raise level to next beams"). Big has no beam above it: never `over`. test017 */
#define FILL_BEAM_SMALL  2
#define FILL_BEAM_BIG    3
static int fill_beam = FILL_BEAM_BIG;   /* this feeding's (feed_run(), `feed small`) */
/* the fill's opening (user 2026-11-27): stepped 20 at a time with the user watching, the upper disc showed its first
 * gap between -240 and -280 steps from home and at -280 "one granula can fit": fast to FILL_START_STEPS, then ("need
 * slower speed opening from here till led") slowly on: FILL_SLOW_RATE, the ramp's own start speed, so that move is
 * flat (35 s from the first gap to fully open) */
#define FILL_START_STEPS 780          /* 280 (the first gap) + 2 x 15 deg at the disc (user 2026-11-27: "change to
                                       * slower speed 15 degrees futher. otherwise too slow", then "can be moved 15
                                       * degrees more"). To learn from real feedings: the reports' steps of 12-01..12-03
                                       * (907-932) were bench runs on the simulated chamber, not granules (user
                                       * 2026-12-04); one real feeding so far (12-04 09:44, leftovers only) */
#define FILL_SLOW_RATE   40.0f
#define FILL_TIMEOUT_MS  20000      /* fully open and no granule seen this long: `empty` (placeholder: test017 step 5) */
/* THE PORTION BY THE AVERAGED BEAMS (user 2026-12-04: "lets try not measuring by time, but instead take averaging of
 * beam tripping", then "all beams return tripped at the same time with averaging"; the timed doses before it, 1 s /
 * 2 s, gave about half a spoon, and the portion's beam alone averaged gave less at the 60 % beam than at the 40 %).
 * While the upper disc is open the beams see the granules falling past as well as the level: a falling granule blocks
 * one beam, the level blocks every beam from the bottom up to its height at once. So from the first granule seen
 * the beams LEVEL0 up to the portion's are read together (~7 ms each, level_beam_blocked()), and the disc closes once
 * all of them were blocked at the same time in FILL_AVG_PCT % of the last FILL_AVG_N readings, at the latest
 * FILL_OPEN_MAX_MS after that first granule. The closed chamber's settled reading then decides: the portion's beam
 * not blocked -> a top-up by the same rule, read again, two at most (FILL_TOPUPS; still short after them: what is in
 * is dropped, `short`). The window and the share are PLACEHOLDERS until real granules (test017); what falls while
 * the disc closes comes on top */
#define FILL_AVG_N         25       /* the window: ~0.55 s for small (3 beams), ~0.7 s for big; also the shortest opening */
#define FILL_AVG_PCT       80       /* all the beams blocked together in this share of the window: the level is there */
#define FILL_OPEN_MAX_MS   10000    /* the longest opening after the first granule (a flow that stops under the beam) */
#define FILL_TOPUPS        2        /* top-ups at most (user 2026-12-04: "cap at 1 topup", then "maybe raise topup
                                     * amount to 2"; each adds what falls while the disc closes) */
_Static_assert(FILL_TOPUPS + 1 == FEED_ROUNDS, "feed.h FEED_ROUNDS: one per fill round");
#define UNJAM_STEPS        200      /* a close that fails (a granule jammed in the closing disc, user 2026-12-04: "it can
                                     * also unjam motor on second try"): open this far again, then a full homing, while
                                     * a top-up is left */
#define FILL_SETTLE_MS     300      /* after a close, before the reading: the last granules land (placeholder) */
#define FILL_GAP_MARGIN    40       /* a top-up goes fast to this many steps before the gap found */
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

/* the lowest battery reading during the moves (the report's bat_min, tests/test129): one read every 500 ms from the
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
#define SIM_SEAL_STEPS 240          /* the upper disc's first gap, -240 .. -280 seen 2026-11-27 (was the drawing's 183) */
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

/* the stop beam alone, fast (level.c), or the fake's */
static bool stop_beam(void)
{
    if (sim_rate < 0)
        return level_beam_blocked(fill_beam);
    /* the granules falling past while food flows in: the beam blocked now and then (rand), as the real one */
    if (sim_mask() >> fill_beam & 1)
        return true;
    return sim_flow > 0 && rand() % 100 < 30;
}

/* the level at the portion's height: every beam from LEVEL0 up to the portion's blocked at the same moment (the
 * averaged beams, above); the simulated chamber's flicker is per beam, as a falling granule's */
static bool portion_level(void)
{
    for (int n = 0; n <= fill_beam; n++) {
        bool b = sim_rate < 0 ? level_beam_blocked(n) : (sim_mask() >> n & 1) || (sim_flow > 0 && rand() % 100 < 30);
        if (!b)
            return false;
    }
    return true;
}

/* while the upper disc opens: the stop beam alone, read fast at every poll (20 ms), ends the move at the first granule
 * seen (falling past or the level: the averaged beams and the closed reading decide, above); the battery's track only while it
 * is not blocked */
static bool fill_poll(void)
{
    if (stop_beam())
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

/* the closed chamber at the portion's level: the settled full reading (not the fast one used while food falls) */
static bool level_reached(void)
{
    return beams() >> fill_beam & 1;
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
    printf("feed: home\r\n");
    if (!motor_home())
        return finish("home");

    /* 2. fill by the averaged beams, each round checked on the closed chamber (above) */
    level_emitters(true);
    phase_t0 = bflb_mtimer_get_time_ms();
    int32_t gap = 0;                        /* steps from home where the first granule was seen, 0 not yet */
    bool full = level_reached();            /* leftovers already at the level: nothing to add */
    bool flowed = false;
    for (int round = 0; !full && round <= FILL_TOPUPS; round++) {
        /* open: fast to just before the gap, then one slow move (not small start-stop moves: 23 of them put the count
         * 27-41 steps off; held at 40 steps/s a move lost 3 steps in 700, tests/test015) until a granule is seen */
        int32_t fast = gap ? gap - FILL_GAP_MARGIN : FILL_START_STEPS;
        motor_run(-HOME_DIR * fast - motor_position(), MOTOR_RATE, false, fill_poll, false, &m);
        if (!stop_beam())
            motor_run(-HOME_DIR * MOTOR_FILL_STEPS - motor_position(), FILL_SLOW_RATE, false, fill_poll, false, &m);
        uint64_t t = bflb_mtimer_get_time_ms();
        bool seen = stop_beam();
        while (!seen && since(t) < FILL_TIMEOUT_MS) {       /* fully open: the food still coming, or none */
            vTaskDelay(pdMS_TO_TICKS(20));
            seen = stop_beam();
        }
        r->fill_steps = motor_position();
        if (seen) {
            flowed = true;
            if (!gap)
                gap = -HOME_DIR * motor_position();
            /* open until all the beams up to the portion's are blocked together in FILL_AVG_PCT % of the last
             * FILL_AVG_N readings (the averaged beams, above) */
            bool win[FILL_AVG_N] = { 0 };
            int n = 0, hits = 0;
            t = bflb_mtimer_get_time_ms();
            while (since(t) < FILL_OPEN_MAX_MS) {
                bool b = portion_level();
                hits += b - win[n % FILL_AVG_N];
                win[n % FILL_AVG_N] = b;
                n++;
                if (n >= FILL_AVG_N && hits * 100 >= FILL_AVG_PCT * FILL_AVG_N)
                    break;
                move_poll();
                vTaskDelay(1);              /* the reads themselves take the time (~7 ms a beam) */
            }
            uint32_t open = since(t);
            r->open_ms[round] = (uint16_t)(open > 65535 ? 65535 : open);
            printf("feed: fill open %ld for %lu ms blocked %d/%d round %d at %lu\r\n", (long)motor_position(),
                   (unsigned long)open, hits, FILL_AVG_N, round, (unsigned long)since(phase_t0));
        }
        /* 3. close (the stall check), then the settled reading decides */
        printf("feed: close\r\n");
        bool home = motor_return_home();
        while (!home && round < FILL_TOPUPS) {
            round++;                        /* the reopen counts as a top-up */
            printf("feed: close jammed: open %d steps again, home, round %d\r\n", UNJAM_STEPS, round);
            motor_run(-HOME_DIR * UNJAM_STEPS, MOTOR_RATE, false, move_poll, false, &m);
            home = motor_home();
        }
        if (home)
            r->home_err = motor_home_error();
        if (!home)
            return finish("stall");
        if (!seen)
            break;                          /* fully open and nothing came: the container is empty */
        t = bflb_mtimer_get_time_ms();
        while (since(t) < FILL_SETTLE_MS) {
            move_poll();
            vTaskDelay(pdMS_TO_TICKS(20));
        }
        full = level_reached();
        printf("feed: level %s after round %d\r\n", full ? "reached" : "short", round);
    }
    r->fill_before = beams();
    /* the portion as the closed chamber shows it (user 2026-12-04): still under its beam after the top-ups -> `short`
     * (an alarm at the server), the next beam up blocked too -> `over` (told in the report, no alarm) */
    bool over = fill_beam + 1 < LEVEL_BEAMS && (r->fill_before >> (fill_beam + 1) & 1);
    if (!flowed && !full)
        return finish(motor_park() ? "empty" : "home");   /* nothing to drop; back on the rest position */
    /* level short after the top-ups: what is in is dropped all the same, reported `short` */

    /* 4. empty */
    printf("feed: empty open\r\n");
    motor_run(HOME_DIR * MOTOR_EMPTY_STEPS, MOTOR_RATE, false, move_poll, false, &m);
    r->empty_steps = m.done;
    phase_t0 = bflb_mtimer_get_time_ms();  /* the wait counts from fully open, not from the move's start (2026-12-04:
                                            * ~5 s of the 20 went on the move in the first real feeding) */
    bool empty = false;
    while (since(phase_t0) < EMPTY_TIMEOUT_MS && !(empty = beams() == 0))
        vTaskDelay(pdMS_TO_TICKS(50));
    if (empty) {
        printf("feed: empty at %lu\r\n", (unsigned long)since(phase_t0));
        vTaskDelay(pdMS_TO_TICKS(EMPTY_MARGIN_MS));
    }

    /* 5. rest: no homing at the end (user 2026-11-26), straight to the rest position; the upper disc stays sealed */
    printf("feed: rest\r\n");
    motor_rest();
    level_emitters(false);
    r->fill_after = beams();
    r->ms = since(t0);
    /* `nofood` only when the chamber is still blocked after the move to rest: the first real feeding (2026-12-04
     * 21:49) timed out with a beam still blocked while the disc stood open, yet every beam was free at rest and the
     * food was in the bowl (user: "it cut granule just ok") - a slow drain or a crumb on a beam is not a jam */
    if (!empty && r->fill_after != 0)
        return finish("nofood");
    if (!empty)
        printf("feed: emptied late (all free only at rest)\r\n");
    r->servings = 1;
    return finish(!full ? "short" : over ? "over" : "ok");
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

const char *feed_run(struct feed_result *r, int portion)
{
    fill_beam = portion == FEED_SMALL ? FILL_BEAM_SMALL : FILL_BEAM_BIG;
    if (mode_sim)
        return run(r, mode.rate, mode.out);
    return run(r, -1, 2);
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
    fill_beam = argc > 1 && !strcmp(argv[1], "small") ? FILL_BEAM_SMALL : FILL_BEAM_BIG;
    const char *res = argc > 1 && !strcmp(argv[1], "sim") ? run(&r, argc > 2 ? atoi(argv[2]) : 50, argc > 3 ? atoi(argv[3]) : 2)
                                                           : run(&r, -1, 2);
    printf("feed: %s, servings %d, fill %ld steps, empty %ld steps, beams before %x after %x, %lu ms, home err %ld, "
           "bat min %d mV\r\n", res, r.servings, (long)r.fill_steps, (long)r.empty_steps, r.fill_before, r.fill_after,
           (unsigned long)r.ms, (long)r.home_err, r.bat_min);
}
SHELL_CMD_EXPORT_ALIAS(cmd_feed, feed, one serving: home fill close empty home [small: to the 60 % beam (big 80 %); sim rate: the beams from a simulated chamber]);

/*
 * One serving, the feeding cycle (feed.c; DESIGN.md 11, tests/test017).
 */
#ifndef FEEDER_FEED_H
#define FEEDER_FEED_H

#include <stdbool.h>
#include <stdint.h>

/* the kinds of an extra attempt (the feeding report's `how`, user 2026-12-13: "get finer stats of what helped"): the
 * cut retry's push and its saw stroke (motor.h CUT_*, SAW_*), the back-off with a full homing (motor.c STALL_TRIES),
 * the reopen of a jammed close with a homing (feed.c UNJAM_*) */
enum { FEED_K_PUSH, FEED_K_SAW, FEED_K_BACKOFF, FEED_K_REOPEN, FEED_KINDS };

struct feed_result {
    int servings;           /* 1 when the cycle dropped its serving */
    int32_t fill_steps;     /* the upper disc's opening when the fill stopped */
    int32_t empty_steps;    /* the lower disc's opening */
    uint8_t fill_before;    /* the beams blocked after the close (bit n: LEVELn) */
    uint8_t fill_after;     /* after the cycle (0: all free) */
    int32_t home_err;       /* the last return home that found it: the magnet against the step count (motor.h); 0 none; HOME_ERR_UNSEEN: not seen, found by the full homing */
    int bat_min;            /* mV: the lowest battery reading during the moves, -1 none */
    uint32_t ms;
    int tries;              /* 1 + the extra attempts to get the discs home in this serving: the longer search for the
                             * magnet, each back-off with a full homing, each reopen of a jammed close (user
                             * 2026-12-07: "report attempt count if more then one attempt was done to serve") */
    uint8_t retries[FEED_KINDS];    /* the extra attempts by kind (FEED_K_*), 255 at most each */
    uint8_t freed[FEED_KINDS];      /* the jams ended by each kind: the stroke after which home was found */
    int32_t jam_at;         /* where the disc was held in the last jam a retry ended, steps from home (negative: the
                             * upper disc open; motor.h jam_at, an estimate); 0: no jam ended by a retry */
    uint16_t open_ms;       /* ms the upper disc stayed open after its first granule (the averaged beams or the cap
                             * ended it); 0: no fill or no granule seen */
};

/* one serving; "ok" (fed, the chamber at most one beam under the portion's after the close), "short" (fed, less:
 * still lower after the fill) or the failure: "home", "empty", "nofood", "stall".
 * Blocks for the cycle (~20 s) */
const char *feed_once(struct feed_result *r);
/* at the start, after easyflash: the simulated mode stored by older images removed (feed.c) */
void feed_start(void);
/* the serving's size, the server's answer "portion" (user 2026-12-04): small one fill to three beams (LEVEL2, since 2026-12-06), big two such cycles (feed_run(), since 2026-12-05) */
enum { FEED_SMALL = 1, FEED_BIG = 2 };
/* a feeding as the server orders it, of that portion: feed_once(), or on the simulated chamber after `feed mode sim`
 * until a reset (test only, feed.c) */
const char *feed_run(struct feed_result *r, int portion);
/* a feeding running: no HBN sleep */
bool feed_busy(void);

#endif

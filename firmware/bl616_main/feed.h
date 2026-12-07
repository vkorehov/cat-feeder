/*
 * One serving, the feeding cycle (feed.c; DESIGN.md 11, tests/test017).
 */
#ifndef FEEDER_FEED_H
#define FEEDER_FEED_H

#include <stdbool.h>
#include <stdint.h>

#define FEED_ROUNDS 3       /* the fill and its top-ups at most (feed.c FILL_TOPUPS + 1) */

struct feed_result {
    int servings;           /* 1 when the cycle dropped its serving */
    int32_t fill_steps;     /* the upper disc's opening when the fill stopped */
    int32_t empty_steps;    /* the lower disc's opening */
    uint8_t fill_before;    /* the beams blocked after the close (bit n: LEVELn) */
    uint8_t fill_after;     /* after the cycle (0: all free) */
    int32_t home_err;       /* the last return home that found it: the magnet against the step count (motor.h); 0 none; HOME_ERR_UNSEEN: not seen, found by the full homing */
    int bat_min;            /* mV: the lowest battery reading during the moves, -1 none */
    uint32_t ms;
    int topups;             /* fill rounds after the first; a big serving: both cycles' (user 2026-12-06: "also report
                             * how many topups was done"; a jammed close's reopen was one of them until 2026-12-07) */
    int tries;              /* 1 + the extra attempts to get the discs home in this serving: the longer search for the
                             * magnet, each back-off with a full homing, each reopen of a jammed close (user
                             * 2026-12-07: "report attempt count if more then one attempt was done to serve") */
    uint16_t open_ms[FEED_ROUNDS];  /* per fill round: ms the disc stayed open after its first granule (the averaged
                                     * beam or the 10 s cap ended it); 0: the round did not run or saw no granule */
};

/* one serving; "ok" (fed, the chamber at most one beam under the portion's after the close), "short" (fed, less:
 * still lower after the top-ups) or the failure: "home", "empty", "nofood", "stall".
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

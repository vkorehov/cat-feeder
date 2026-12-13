/*
 * The feeder's feeding log in flash (DESIGN.md 11.1: the feeder and the server always agree). Every feeding gets a
 * number counted here; a record is written when the feeding STARTS and again when it ends, the last FEEDLOG_N are
 * kept (key feed_log). The reports to the server are made from it and repeated until the server's `ack` covers their
 * number; an order of the app found in it is not executed again; a record still `started` at a start (a reset or a
 * power loss in the feeding) is closed as `reset`. No clock is needed for any of it.
 */
#ifndef FEEDER_FEEDLOG_H
#define FEEDER_FEEDLOG_H

#include <stdbool.h>
#include <stdint.h>

#include "feed.h"

#define FEEDLOG_N 4

struct feedlog_rec {
    uint32_t seq;           /* 1..; 0: an empty slot */
    uint32_t at;            /* unix s at the end, 0 not known */
    int32_t order;          /* the app's order it answered (the server's "order"), 0 none (the schedule) */
    int32_t steps;
    int16_t home_err, bat_min;
    uint8_t result;         /* feedlog_result() */
    uint8_t servings, fill_before, fill_after;
    uint16_t open_ms;       /* feed.h; added 2026-12-04 */
    uint8_t retries[4];     /* feed.h FEED_K_*: the extra attempts by kind (2026-12-13; the top-up rounds' open_ms
                             * until 2026-12-11, 0 since) */
    uint8_t freed;          /* 2 bits per kind (kind k at bit 2k), 3 at most each: the jams that kind ended */
    uint8_t tries;          /* feed.h; 2026-12-07, the last padding byte; 0: a record from before it */
    int16_t jam_at;         /* feed.h; 2026-12-13, the record 32 -> 36 bytes (older logs are read over, load()) */
    uint16_t spare;
};
_Static_assert(sizeof(struct feedlog_rec) == 36, "feedlog_rec: the stored log's size");

/* once at the start, after easyflash: a record still `started` becomes `reset` */
void feedlog_boot(void);
/* a feeding begins: its record (`started`), its number */
uint32_t feedlog_start(long order);
/* it ended: result "ok" or the failure, with the run's figures r */
void feedlog_end(uint32_t seq, const char *result, const struct feed_result *r, uint32_t at);
/* the newest feeding's number (0 none), the last order executed (0 none), whether an order is in the log */
uint32_t feedlog_newest(void);
long feedlog_last_order(void);
bool feedlog_has_order(long order);
/* the oldest finished record above `above` for the report; false: none */
bool feedlog_next(uint32_t above, struct feedlog_rec *out);
const char *feedlog_result(const struct feedlog_rec *r);

#endif

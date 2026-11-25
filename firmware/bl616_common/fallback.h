/*
 * The fallback feeding while the server is lost (DESIGN.md 3.3, tests/test128; user 2026-11-25: "keep feeding every 7
 * hours, hardcoded, until out of granules"): the setup firmware switches to the main firmware FALLBACK_FEED_S after the
 * last feeding (setup_why's counterpart main_why=fallback); the main firmware feeds one serving, tries the server once
 * and goes back to setup if it does not answer. The last feeding's RTC second is kept in HBN RAM (both firmwares link
 * this module: the same .hbn_noinit addresses), so sleeps, resets and the switches keep it; lost only with the cell.
 * Console `fallback` (the state, the next one due) and `fallback period <s>` (RAM only: a reset restores 7 h).
 */
#ifndef FEEDER_FALLBACK_H
#define FEEDER_FALLBACK_H

#include <stdint.h>

#define FALLBACK_FEED_S 25200u                 /* 7 h, a firmware constant (DESIGN.md 3.3) */

/* a feeding done now (the server's or a fallback one): the period starts again */
void fallback_fed(void);
/* the server lost (the main firmware's switch with `lost`): with no feeding recorded yet (fresh HBN RAM) now counts as
 * the last one, so the first fallback comes FALLBACK_FEED_S after the loss, not at once */
void fallback_lost(void);
/* seconds until the next fallback feeding (0: due now). No feeding recorded yet (a new cell): counted from now */
uint32_t fallback_left_s(void);

#endif

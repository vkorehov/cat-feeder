/*
 * The wall clock (SOFTWARE.md "Server": no NTP): every answer of the server carries X-Time: <unix s>, taken from the
 * verified (mTLS) answers only (wifi_check.c). Kept against the HBN RTC (rtc_clock.h) in HBN RAM: through sleep, resets
 * and the switch to the other firmware; lost only with the battery.
 */
#ifndef FEEDER_WALL_CLOCK_H
#define FEEDER_WALL_CLOCK_H

#include <stdint.h>

/* changed only when it is more than 5 s off (or not set yet): every exchange tunes it, a small drift is left */
void wall_clock_set(uint32_t unix_s);
/* unix seconds now, 0 = not known yet */
uint32_t wall_clock_now(void);

#endif

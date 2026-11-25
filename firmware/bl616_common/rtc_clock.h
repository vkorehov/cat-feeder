/*
 * The HBN RTC as the time base: a 40-bit counter at 32768 Hz in the always-on domain. It runs through sleep, every wake
 * and every reset, and stops only with the battery: the wall clock is kept against it (the core timer restarts at
 * every reset).
 */
#ifndef FEEDER_RTC_CLOCK_H
#define FEEDER_RTC_CLOCK_H

#include <stdint.h>

#define RTC_HZ 32768u

uint64_t rtc_clock_ticks(void);
/* seconds on the counter */
uint32_t rtc_clock_s(void);

#endif

/*
 * The main firmware on the cell sleeps in HBN between its events (DESIGN.md 6.2, tests/test020, test122): once nothing runs (no check-in, no motor move, no feeding) and the next event
 * is HBN_SLEEP_MIN_S or more away, HBN level 0 until the next check-in (RTC) or the USB plug (PGOOD on ACOMP0); nothing
 * else wakes it (the next event: the check-in or an open alarm's next beep, beep.c). Every output is parked low first (board_pins_park()); the motor is off anyway between moves (motor.c),
 * but it is NOT homed before the sleep (the homing constants are measured since tests/test015 2026-11-26; every feeding ends at home anyway). Every wake is a reset: the next check-in, the
 * motor's position and last direction are kept here in HBN RAM against the RTC (the interval, the fails count, the
 * wall clock and the fallback clock in their own records); a wake counts as hbnw in the check-in, not as a boot. On USB
 * power it never sleeps.
 */
#ifndef FEEDER_HBN_SLEEP_H
#define FEEDER_HBN_SLEEP_H

#include <stdbool.h>
#include <stdint.h>

#define HBN_SLEEP_MIN_S 10          /* shorter is not worth a wake (a boot, the radio's calibration) */
#define HBN_WAKE_RTC    1u
#define HBN_WAKE_USB    2u

/* main(), right after metrics_boot(): a wake from HBN (its sources, HBN_WAKE_*; 0 = a reset or power-on: the state
 * starts again) */
unsigned hbn_sleep_boot(void);
/* this boot's wake sources, 0 = not a wake from HBN */
unsigned hbn_sleep_woke(void);
/* the sleep task, once at boot after the other tasks */
void hbn_sleep_start(void);

/* the next check-in (RTC s), kept through the sleep (presence.c) */
uint32_t hbn_sleep_checkin_due(void);
void hbn_sleep_checkin_set(uint32_t rtc_s);
/* the next feeding the server told (RTC s, 0 none), kept through the sleep: the board wakes for it (presence.c) */
uint32_t hbn_sleep_feed_due(void);
void hbn_sleep_feed_set(uint32_t rtc_s);
/* that feeding's portion (feed.h FEED_SMALL / FEED_BIG; none kept: big), kept through the sleep with it */
int hbn_sleep_portion(void);
void hbn_sleep_portion_set(int portion);
/* the highest feeding number the server holds (its answers' "ack"), kept through the sleep: after a power loss it is
 * 0 and the log's records go once more, which the server ignores (DESIGN.md 11.1) */
uint32_t hbn_sleep_ack(void);
void hbn_sleep_ack_set(uint32_t seq);
/* HBN with no RTC wake: only the USB plug starts the board again (the low-battery shutdown, DESIGN.md 3.6) */
void hbn_sleep_off(void);
/* the motor's position, last direction and phase through the sleep (motor.c); false: none kept */
void hbn_sleep_motor_save(int32_t position, int8_t last_dir, int phase);
bool hbn_sleep_motor(int32_t *position, int8_t *last_dir, int *phase);

#endif

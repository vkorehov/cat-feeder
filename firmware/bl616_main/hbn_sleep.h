/*
 * The main firmware on the cell sleeps in HBN between its events (DESIGN.md 6.2, tests/test020, test122): once nothing runs (no check-in, no motor move, no feeding, no vibration) and the next event
 * is HBN_SLEEP_MIN_S or more away, HBN level 0 until the next check-in (RTC) or the USB plug (PGOOD on ACOMP0); nothing
 * else wakes it (the next event: the check-in or an open alarm's next beep, beep.c). Every output is parked low first (board_pins_park()); the motor is off anyway between moves (motor.c),
 * but it is NOT homed before the sleep yet: the homing constants are placeholders until tests/test015. Every wake is a reset: the next check-in, the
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
/* the motor's position, last direction and phase through the sleep (motor.c); false: none kept */
void hbn_sleep_motor_save(int32_t position, int8_t last_dir, int phase);
bool hbn_sleep_motor(int32_t *position, int8_t *last_dir, int *phase);

#endif

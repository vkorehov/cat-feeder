/*
 * The board's metrics in every check-in (SOFTWARE.md "Check-in and OTA"):
 * the battery (BAT_SENSE), USB power, the BL616's die temperature and supply, uptime, boots and the reset cause, crashes, the
 * heap, this check-in's Wi-Fi (wifi_check.h), counters since the last good check-in. Kept in HBN RAM where they must
 * outlive a reset or the switch between the two firmwares.
 */
#ifndef FEEDER_METRICS_H
#define FEEDER_METRICS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* each firmware's main(), once, early: the boot counted, the reset cause read and cleared */
void metrics_boot(void);

/* events counted until the next good check-in */
void metrics_switch(void);            /* a switch to the other firmware (switch_to_setup.c, switch_to_main.c, ota.c) */
void metrics_usb_wake(void);          /* the USB plug woke the firmware: setup from PDS (setup_sleep.c), main from HBN (hbn_sleep.c) */
void metrics_hbn_wake(void);          /* this boot is a wake from the main firmware's HBN sleep: hbnw, not a boot */
uint32_t metrics_hbn_wakes(void);

/* the server's check-in interval, kept here across resets and firmware switches: a reset with the server unreachable
 * must not fall back to the default; 0 leaves it as it is / means none yet */
void metrics_checkin_set(uint32_t checkin_s);
uint32_t metrics_checkin_s(void);

/* on USB power now (PGOOD low): each firmware's own reader (the setup firmware's setup_sleep.c, the main firmware's
 * main.c), for chg= */
bool metrics_usb_power(void);

/* before a check-in (and the setup firmware's advertising): the battery, the BL616's die temperature and supply read
 * now (ADC calibration once per boot ~29 ms) */
void metrics_sample(void);
/* the battery at the last metrics_sample(), mV (the mean of 64 conversions); -1 none yet. BAT_SENSE (IO12, ADC channel
 * 6) is VBAT halved by R16 / R17 (1 M / 1 M, C1 100 nF); on USB power it reads the charger's charging voltage, not the
 * resting cell. Read before the radio or the motor runs (quiet rails); also `bat` */
int metrics_bat_mv(void);
/* the battery read now (mV, -1 failed), the kept reading of metrics_sample() untouched: under load, e.g. during a
 * feeding's moves (feed.c bat_min; BAT_SENSE's 1 M / 100 nF follows a sag in ~150 ms) */
int metrics_bat_now(void);

/* the ADC, one user at a time (the check-in's sample, the main firmware's fill-level beams) */
void metrics_adc_take(void);
void metrics_adc_give(void);

/* the check-in's form, appended after what api.c wrote (&key=value...); returns the new length, or cap on overflow */
size_t metrics_form(char *form, size_t len, size_t cap);

/* the check-in's answer: ok resets the counters it reported, a failure counts */
void metrics_checkin(bool ok);
/* failed check-ins in a row since the last good one (fails= in the form; kept in HBN RAM through resets and switches):
 * the main firmware's "server lost" count */
uint32_t metrics_missed(void);
/* a Wi-Fi change from the server tried: its wifi_check state (WIFI_CHK_SAVED: stored), reported once */
void metrics_wifi_change(int state);

#endif

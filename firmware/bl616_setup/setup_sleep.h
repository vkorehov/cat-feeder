/*
 * The setup firmware's sleep: PDS between BLE advertisements with the SDK's
 * low-power firmware (CONFIG_LPAPP, accurate tickless). Rules and obstacles: skill bl616-ble-low-power.
 */
#ifndef FEEDER_SETUP_SLEEP_H
#define FEEDER_SETUP_SLEEP_H

#include <stdbool.h>
#include <stdint.h>

/* the low-power callbacks, the USB plug wake and the unplug (back to the sleep); after bl_lp_init() (setup_boot.c) */
void setup_sleep_init(void);
/* a phone connection keeps the chip awake (ble_pairing_link_cb); before advertising starts */
void setup_sleep_ble_register(void);

/* sleep between advertisements until setup_sleep_end(); refused while USB power is present (awake on USB: the charger
 * feeds the board) unless usb_too (only the bench's current measurement through USB-C 1), and while a check-in runs
 * (switch_to_main.c begins it after the run). Nothing when it already sleeps. The USB console is detached for the
 * whole sleep and the watchdog's feeding held */
void setup_sleep_begin(bool usb_too);
/* the sleep window runs (setup_sleep_begin() .. setup_sleep_end()) */
bool setup_sleeping(void);
/* a phone connected (true: awake, console back) or left (false: asleep again if the sleep still runs) */
void setup_sleep_pause(bool pause);
void setup_sleep_end(void);

/* BQ24072 PGOOD low: USB-C 1 has power */
bool setup_usb_present(void);
/* given by main.c: USB-C 1 was plugged in during the sleep (task context, the sleep has ended): fast advertising and a
 * check-in (switch_to_main.c) */
void setup_usb_plugged(void);

#endif

#pragma once

#include <stdbool.h>

/* The setup firmware's check-in and its switch to the main firmware (SOFTWARE.md "Check-in and OTA"; slot.c). With a
 * network stored it checks in (the connectivity probe, then POST /v1/poll with setup=<version>&main=<main_ver or
 * none>): at the start, after new credentials (once the phone left), on a USB plug, and again while it stays in setup
 * on USB power (every "checkin" s from the server, 60 s until it said one). Then:
 *   - an offer in the answer: the main firmware downloaded into slot 0 (ota.c), then the switch;
 *   - else, slot 0 recorded and intact (ota_main_ok()): the switch;
 *   - 410 (the board's last phone left): setup stays;
 *   - a failed check-in: setup stays, tried again later.
 * The fallback feeding (fallback.h, DESIGN.md 3.3): FALLBACK_FEED_S after the last feeding, on the cell or on USB power,
 * the switch to the main firmware with main_why=fallback (no check-in first); on the cell that is the only wake of the
 * task (no retry timer of its own).
 * The switch waits while a phone is connected. One check-in at a time, in a task of its own (a run takes up to a minute, a download longer); the sleep window
 * ends for the run and begins again after it when the board stays on the cell. */

/* at the start, after easyflash: reads (and deletes) why the main firmware switched here ("setup_why": ota, guard,
 * lost, unused; none after a power-on or a flash), starts the task and, with a network stored, its first
 * check-in; false when no network is stored (the caller starts the sleep) */
bool switch_to_main_start(void);
void switch_to_main_on_usb(void);
void switch_to_main_after_credentials(void);
/* a check-in running (setup_sleep_begin() leaves the sleep to it) */
bool switch_to_main_busy(void);

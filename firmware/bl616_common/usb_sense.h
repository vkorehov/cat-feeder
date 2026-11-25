/*
 * USB power (PGOOD, IO3: BQ24072 U1.7, open drain, R23 100 k to 3V3_SLEEP, low while USB power is valid) as both
 * firmwares report it (DESIGN.md 6.2, tests/test006): a line `usb: plugged` / `usb: unplugged` per edge and the console
 * command `usb` (PGOOD's state, this boot's wake source, the edges seen). Each firmware reads the pin its own way and
 * calls usb_sense_edge(): the setup firmware digital with its PDS plug wake (setup_sleep.c), the main firmware on the
 * comparator ACOMP0 at 1.65 V (main.c). metrics_usb_power() is the state.
 */
#ifndef FEEDER_USB_SENSE_H
#define FEEDER_USB_SENSE_H

#include <stdbool.h>

/* an edge seen (task context): counted and printed */
void usb_sense_edge(bool plugged);
/* what woke or started this boot: "boot" until a firmware says otherwise ("usb": the setup firmware's last PDS wake was
 * the plug) */
void usb_sense_wake(const char *what);

#endif

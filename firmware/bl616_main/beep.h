/*
 * The piezo (IO22, SMD9018, ~4 kHz), the red LED (IO21) and the failed feeding's alarm (beep.c; DESIGN.md 11 "A failed feeding also beeps",
 * tests/test005, test126): a failure beeps 3 x 200 ms at once and every BEEP_PERIOD_S until a check-in answer says
 * "alarm":0 or the board's own next feeding is OK. The open alarm and the next beep are kept in HBN RAM (a reset keeps
 * them, a power loss does not); on the cell each beep is an RTC wake from HBN (hbn_sleep.c).
 */
#ifndef FEEDER_BEEP_H
#define FEEDER_BEEP_H

#include <stdbool.h>
#include <stdint.h>

#define BEEP_PERIOD_S 300u

/* the task, once at boot */
void beep_start(void);
/* a feeding ended with its result: "ok" closes the alarm; "empty" opens the out-of-granules one; any other failure the
 * failed-feeding one (it wins over empty); both beep at once */
void beep_feeding(const char *result);
/* the check-in answer's "alarm":0: closed by the server (All clear) */
void beep_closed(void);
/* the alarm open: the next beep (RTC s); false: none due */
bool beep_due(uint32_t *rtc_s);
/* a beep sounding, or the LED's 10 s burst after one on the cell: no HBN sleep */
bool beep_busy(void);

#endif

/*
 * The vibration motor's console command (vib.c; tests/test012).
 */
#ifndef FEEDER_VIB_H
#define FEEDER_VIB_H

#include <stdbool.h>

/* switched on by `vib on` / `vib pulse` and not yet off: no HBN sleep */
bool vib_running(void);

#endif

/*
 * The main firmware's check-ins and its ways back to the setup firmware (presence.c).
 */
#ifndef FEEDER_PRESENCE_H
#define FEEDER_PRESENCE_H

#include <stdbool.h>

/* after easyflash, RF and Wi-Fi: the boot guard counted, then the check-in task. The next check-in is kept in HBN RAM
 * (hbn_sleep.c): a wake from HBN goes on with it, a reset checks in at once */
void presence_start(void);
/* a check-in running or asked (`presence now`): no HBN sleep */
bool presence_busy(void);

#endif

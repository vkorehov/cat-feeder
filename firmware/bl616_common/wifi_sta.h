/*
 * The BL616's own Wi-Fi station for wifi_check.c, in both firmwares (wifi_sta.c). The feeder has no K230, so there is
 * no bridge and no second radio user to claim the radio from.
 */
#ifndef FEEDER_WIFI_STA_H
#define FEEDER_WIFI_STA_H

#include <stdbool.h>

/* lwIP and the Wi-Fi task, once at boot after RF (rfparam_init); the Wi-Fi manager comes up by itself after it */
void wifi_sta_start(void);

/* for wifi_check.c: the Wi-Fi manager's events (CODE_WIFI_ON_*) to ev until wifi_sta_local_end(); ev gets
 * CODE_WIFI_ON_MGMR_DONE once the manager can take requests (at once if it already can) */
void wifi_sta_local_begin(void (*ev)(int code));
void wifi_sta_local_end(void);
/* autoconnect off and disconnect until the supplicant has no scan or join of its own running (usually 0-3 s, at most
 * 10 s); false if it stayed busy. Never call wifi_mgmr_sta_connect() before it said true: into a busy station it
 * never returns. Blocks: not from the Wi-Fi event callback */
bool wifi_sta_leave(void);

#endif

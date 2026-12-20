/*
 * Network check, for BLE provisioning and the setup firmware's check-in: join the network with the SSID and passphrase,
 * get an address by DHCP, fetch a well-known internet URL and then check in at the feeder API (api.h: the end goal),
 * all on the BL616's own station (wifi_sta.h). The run with the API alone as its target is the main firmware's
 * check-in (presence.c); a run with a sink is the setup firmware's download of the main firmware (ota.c). States and
 * codes: wifi_check_calc.h.
 */
#ifndef FEEDER_WIFI_CHECK_H
#define FEEDER_WIFI_CHECK_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "wifi_check_calc.h"

/* the probe: Android's own connectivity check, a 204 with an empty body; anything else is a
 * captive portal or a filtering proxy */
#define WIFI_CHK_PROBE_HOST "connectivitycheck.gstatic.com"
#define WIFI_CHK_PROBE_PATH "/generate_204"

typedef void (*wifi_check_progress_cb)(enum wifi_check_state state, uint16_t detail);

/* what the run fetches over HTTP once it has an address */
struct wifi_check_target {
    const char *host;                    /* a name or a dotted IP */
    const char *port;                    /* "80" */
    const char *path;                    /* with its query */
    int expect;                          /* the HTTP status that means "reached" */
    char *body;                          /* the answer's body, NUL-terminated (NULL: not kept) */
    size_t body_cap;
    bool api;                            /* the feeder API (api.h): once it answered, a kept crash record goes too */
    const char *post;                    /* NULL: GET; else POST of this url-encoded form */
    /* or the form written just before the request (the check-in: this run's link figures in it, metrics.h) */
    size_t (*form)(char *buf, size_t cap);
    /* a download (the main firmware, ota.c): the body handed over piece by piece instead of kept; false stops */
    bool (*sink)(const uint8_t *data, size_t n, void *arg);
    void *sink_arg;
    /* a held check-in (DESIGN.md 6.2 "The held check-in on USB power", the path's wait=<s>: the server answers when it
     * has something for the board or the wait is over): the answer is waited for as long as waiting() says, asked every
     * HOLD_POLL_MS. When it says stop (a feeding due, a check-in asked, USB power gone), the run ends as reached
     * (WIFI_CHK_INTERNET) with an empty body: no failure, the server's hold just ends. Over the mTLS session only */
    bool (*waiting)(void);
    /* more requests on this run's link once the check-in is answered (LEAKCAM: the K230's console text; no user
     * here yet): asked with the last one's result (-1 before the first, 1 reached, 0 failed), it fills x and says
     * true while there is one; x NULL: only the result. At most WIFI_CHK_EXTRA_MAX per run */
    bool (*extra)(struct wifi_check_target *x, int last);
};
#define WIFI_CHK_EXTRA_MAX 8
extern const struct wifi_check_target wifi_check_probe;   /* WIFI_CHK_PROBE_HOST / PATH, 204 */

/* the link of the running (or last) check: the AP the scan picked and the time of each step, 0 = not reached */
struct wifi_check_link {
    int8_t rssi;                         /* dBm, at the scan; the joined AP's own when no scan ran (the remembered AP) */
    uint8_t channel;
    uint32_t scan_ms, join_ms, dhcp_ms;
};
const struct wifi_check_link *wifi_check_last_link(void);

/* Blocking, from a task of its own. One run at a time: a second caller waits for the first (the BLE credential check
 * and a check-in). Reports each step
 * through progress and returns the last state: WIFI_CHK_INTERNET when the target answered with its
 * status and then api (when not NULL) with its own, else a failure (with *detail): WIFI_CHK_NO_API when only the API
 * failed (no new progress state: an app treats every state from WIFI_CHK_SAVED up as final). The station is disconnected and its DHCP client stopped
 * on return. Takes up to about a minute. */
enum wifi_check_state wifi_check_run(const char *ssid, size_t ssid_len, const char *psk, size_t psk_len,
                                     const struct wifi_check_target *t, const struct wifi_check_target *api,
                                     wifi_check_progress_cb progress, uint16_t *detail);

#endif

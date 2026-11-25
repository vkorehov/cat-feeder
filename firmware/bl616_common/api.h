/*
 * The feeder API (the server, server/; SOFTWARE.md "Server"): the check-in both firmwares make. The network check ends
 * there (user: "API reachable should be the end goal of the network test"): the BLE credential
 * check (provision.c) and the setup firmware's check-in run the probe, then this check-in; the main firmware's
 * check-in (presence.c) is this alone.
 */
#ifndef FEEDER_API_H
#define FEEDER_API_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "wifi_check.h"

/* the bench server on the Raspberry Pi (SOFTWARE.md "Server"). The boards'
 * port is mTLS only (tls_link.h): the server's name in its certificate is checked (TLS_SERVER_NAME), whatever the
 * address */
#define API_HOST "192.168.1.159"
#define API_PORT "8444"

/* the main firmware's image (SOFTWARE.md "Check-in and OTA"): downloaded by the setup firmware into slot 0 (ota.c) */
#define API_MAIN_IMAGE_PATH "/v1/images/bl616_main"

/* the check-in for this device (POST /v1/poll?id=<id>, the form ssid=<ssid>&<image>=<version>[&main=<version in slot
 * 0, or none>]&<metrics.h's>: the SSID for the app, never the passphrase), 200 expected; reads the sensors now
 * (metrics_sample()); path (>= API_PATH_CAP) and body are the caller's, body NULL: not kept. One check-in at a time
 * (the form's SSID is kept here) */
#define API_PATH_CAP (64 + 1)                /* /v1/devices/<id>/crash, /v1/poll?id=<id> */
void api_poll_target(struct wifi_check_target *t, char *path, const char *ssid, size_t ssid_len, char *body,
                     size_t body_cap);
/* this image's version (feeder_version.h, which the SDK's main file cannot include: it is built outside the app
 * target) */
const char *api_version(void);
/* the version slot 0 holds, for the form's main= ("none": no main firmware recorded); the setup firmware's is ota.c's
 * stored main_ver, the main firmware's is its own (it sends main=<version> as its image key, once) */
const char *api_main_version(void);

/* the kept crash record for the server: POST /v1/devices/<id>/crash, the form image=..&ver=..&n=..&k=..&t=..&up=..&c=..
 * &pc=..&v=..&ra=..&sp=..&st=..&bt=<hex,...>; 200 expected; false with no record. path >= API_PATH_CAP, form >=
 * API_CRASH_FORM_CAP; *count: the record's count, for crash_rec_sent() */
#define API_CRASH_FORM_CAP 768   /* with a fatal error's message (m=, up to 216 encoded) and 16 addresses */
bool api_crash_target(struct wifi_check_target *t, char *path, char *form, uint32_t *count);

/* the answer's JSON: "<key>":<n> (-1 when absent); "<key>":"<[0-9A-Za-z.+-]...>" into out (false when absent, empty,
 * other characters or >= cap) */
long api_answer_num(const char *body, const char *key);
bool api_answer_str(const char *body, const char *key, char *out, size_t cap);

#endif

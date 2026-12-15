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

/* THE SERVER'S ADDRESS is a setup parameter (user 2026-12-15: "we should add to setup firmware one more parameter",
 * "so setup should include server address"): the phone writes "host:port" with the Wi-Fi network (provision.c: BLE
 * characteristic 6, the cable's SERVER line), the credential check runs against it and it is stored with the
 * credentials, flash key api_addr. Both firmwares read it there; a board set up before this (no key) uses the
 * default below, the bench server on the Raspberry Pi (SOFTWARE.md "Server"). The boards' port is mTLS only
 * (tls_link.h): the server's name in its certificate is checked (TLS_SERVER_NAME), whatever the address. A dotted
 * address costs no DNS query per check-in; a name works too (lwip_getaddrinfo) */
#define API_HOST_DEFAULT "192.168.1.159"
#define API_PORT_DEFAULT "8444"
#define API_ADDR_KEY     "api_addr"
#define API_ADDR_CAP     70                  /* "host:port", host up to 63 */
/* the address in use: the stored one, else the default (read from flash at the first call) */
const char *api_host(void);
const char *api_port(void);
/* another address from now on, in RAM (the check of a setup runs against it): "host[:port]", host of letters,
 * digits, '.', '-' (1-63), port 1-65535 (none: the default's). false and nothing changed when it is not that */
bool api_addr_use(const char *s, size_t n);
/* the address in use into flash (written only when it differs); false: the write failed */
bool api_addr_store(void);
/* back to what flash holds (a setup's check failed) */
void api_addr_reload(void);

/* the main firmware's image (SOFTWARE.md "Check-in and OTA"): downloaded by the setup firmware into slot 0 (ota.c) */
#define API_MAIN_IMAGE_PATH "/v1/images/bl616_main"

/* the check-in for this device (POST /v1/poll?id=<id>, the form ssid=<ssid>&<image>=<version>[&main=<version in slot
 * 0, or none>]&<metrics.h's>: the SSID for the app, never the passphrase), 200 expected; reads the sensors now
 * (metrics_sample()); path (>= API_PATH_CAP) and body are the caller's, body NULL: not kept. One check-in at a time
 * (the form's SSID is kept here) */
#define API_PATH_CAP (64 + 1)                /* /v1/devices/<id>/crash, /v1/poll?id=<id> */
void api_poll_target(struct wifi_check_target *t, char *path, const char *ssid, size_t ssid_len, char *body,
                     size_t body_cap);
/* the reconciliation fields of the next check-ins' form (DESIGN.md 11.1): the feeder's newest feeding number and the
 * last order it executed */
void api_poll_sync(unsigned long fseq, long ford);
/* the server's hold order done (test only, bugs/bug-001): its number and the battery's readings go with every next
 * check-in's form (hseq= hb0= hav= hmn= hn=) until the server stops telling it; seq 0: none */
void api_poll_hold(long seq, int bat0, int avg, int min, int done);
/* the server's homing order done (test only, presence.c home_order()): its number, the homings run and found, the
 * position at the end and each homing's offset (comma list, an `s` after a short homing, `x` for one not found) go
 * with every next check-in's form (mseq= mn= mok= mpos= moff=) until the server stops telling it; seq 0: none */
void api_poll_home(long seq, int runs, int ok, long pos, const char *offs);
/* a feeding's report (DESIGN.md 11): POST /v1/devices/<id>/feed of form (the caller's: result=..&servings=..&steps=..
 * &fill_before=..&fill_after=..&at=<unix s>&home_err=..&bat_min=..&open_ms=<ms>&tries=n&how=..&jam_at=.., len bytes of it written, >= API_FEED_FORM_CAP
 * in all) with the metrics added; 200 expected, the answer (a check-in answer) into body */
#define API_FEED_FORM_CAP 512
void api_feed_target(struct wifi_check_target *t, char *path, char *form, size_t len, char *body, size_t body_cap);
/* this image's version (feeder_version.h, which the SDK's main file cannot include: it is built outside the app
 * target) */
const char *api_version(void);
/* the version slot 0 holds, for the form's main= ("none": no main firmware recorded); the setup firmware's is ota.c's
 * stored main_ver, the main firmware's is its own (it sends main=<version> as its image key, once) */
const char *api_main_version(void);

/* the kept crash record for the server: POST /v1/devices/<id>/crash, the form image=..&ver=..&n=..&k=..&t=..&cup=..&c=..
 * &pc=..&v=..&ra=..&sp=..&st=..&bt=<hex,...> and the metrics (metrics.h; cup = the uptime at the crash in ms, the
 * metrics' up = now in s); 200 expected; false with no record. path >= API_PATH_CAP, form >=
 * API_CRASH_FORM_CAP; *count: the record's count, for crash_rec_sent() */
#define API_CRASH_FORM_CAP 1024  /* with a fatal error's message (m=, up to 216 encoded), 16 addresses and the metrics (~230) */
bool api_crash_target(struct wifi_check_target *t, char *path, char *form, uint32_t *count);

/* the answer's JSON: "<key>":<n> (-1 when absent); "<key>":"<[0-9A-Za-z.+-]...>" into out (false when absent, empty,
 * other characters or >= cap) */
long api_answer_num(const char *body, const char *key);
bool api_answer_str(const char *body, const char *key, char *out, size_t cap);

#endif

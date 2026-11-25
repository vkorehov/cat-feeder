/*
 * The main firmware's presence (DESIGN.md 3.3, 6.2): the
 * mTLS check-in on the stored network every "checkin" s (the server's, kept in HBN RAM across resets and switches; 60 s
 * until it gave one; no sleep yet), and every way back to the setup firmware (setup_why):
 *   ota      an offer in the answer: the setup firmware downloads it into slot 0;
 *   unused   410: the board's last phone left;
 *   lost     three failed server contacts in a row (a check-in; later a feeding report too), counted in HBN RAM
 *            (metrics' fails); after a fallback feeding the first failure;
 *   guard    a start after three without a successful check-in (main_starts in flash, cleared by one);
 *   cable    `SETUP` on the USB setup port with the board's PIN (DESIGN.md 3.4a);
 *   (none)   no network stored.
 * A Wi-Fi change in the answer ("wifi":{"ssid","psk"}) is checked with a whole check-in on the new network, stored
 * only when it passes, and reported at once (wchg=). main_why=fallback (the setup firmware's fallback feeding, fallback.h)
 * runs the feeding hook, then one check-in: answered -> the board stays, not -> straight back to setup (lost).
 * Console: `presence` (state, interval, missed), `presence now`, `switch_to_setup lost|unused`, `wifi off|on` (RAM
 * only: every contact fails as out of range until `wifi on` or a reset; tests/test127).
 */
#include "presence.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "bflb_mtimer.h"
#include "easyflash.h"
#include "shell.h"

#include "api.h"
#include "beep.h"
#include "device_id.h"
#include "fallback.h"
#include "hbn_sleep.h"
#include "metrics.h"
#include "rtc_clock.h"
#include "setup_port.h"
#include "slot.h"
#include "wifi_check.h"

#define CHECKIN_S     60                /* until the server says otherwise (the bench, on USB) */
#define CHECKIN_MIN_S 5
#define CHECKIN_MAX_S 3600
#define MISSED_MAX    3                 /* failed contacts in a row: the server lost (DESIGN.md 3.3) */
#define GUARD_STARTS  3                 /* starts in a row without a successful check-in: back to setup */
#define GUARD_KEY     "main_starts"     /* in flash: counts through every kind of reset, cleared by a check-in */

static uint32_t checkin_s = CHECKIN_S;
static enum wifi_check_state last = WCHK_IDLE;
static uint16_t last_detail;
static uint32_t last_ms;
static bool fallback_run;               /* this start is the setup firmware's fallback feeding */
static volatile bool radio_off;         /* `wifi off` (tests/test127): no run, every contact fails as out of range */
static TaskHandle_t task;
static volatile bool busy = true;       /* a check-in running or asked; the first one at the start */

static void no_progress(enum wifi_check_state st, uint16_t detail)
{
    (void)st;
    (void)detail;
}

/* why goes to "setup_why" for the setup firmware (switch_to_main.c there); returns only when the switch failed */
static void switch_to_setup(const char *why)
{
    if (why && !strcmp(why, "lost"))
        fallback_lost();                    /* no feeding recorded: the 7 h count starts now */
    if (why && ef_set_env_blob("setup_why", why, strlen(why)) != EF_NO_ERR)
        printf("switch_to_setup: setup_why not stored, switching anyway\r\n");
    printf("switch_to_setup: %s\r\n", why ? why : "no network stored");
    metrics_switch();
    if (slot_switch() != 0)
        printf("switch_to_setup: slot switch failed, staying\r\n");
}

/* the boot guard: this start counted before anything that could hang or crash; the check-in clears it. GUARD_STARTS
 * starts before this one without a check-in: back to setup now */
static void guard(void)
{
    char v[4] = { 0 };
    size_t n = 0;
    (void)ef_get_env_blob(GUARD_KEY, v, sizeof(v) - 1, &n);
    int before = atoi(v);
    if (before >= GUARD_STARTS) {
        (void)ef_del_env(GUARD_KEY);
        switch_to_setup("guard");
    }
    snprintf(v, sizeof(v), "%d", before + 1);
    if (ef_set_env_blob(GUARD_KEY, v, strlen(v)) != EF_NO_ERR)
        printf("presence: %s not stored\r\n", GUARD_KEY);
}

/* a JSON string value "<key>":"..." at or after `from`, unescaped into out (\" \\ \/ and \u00XX; anything else
 * refused: an SSID is 1-32 bytes, a passphrase 8-63 printable); its length, -1 when absent or refused */
static int answer_string(const char *from, const char *key, char *out, size_t cap)
{
    char k[24];
    snprintf(k, sizeof(k), "\"%s\":\"", key);
    const char *p = strstr(from, k);
    if (!p)
        return -1;
    size_t n = 0;
    for (p += strlen(k); *p && *p != '"'; p++) {
        char c = *p;
        if (c == '\\') {
            c = *++p;
            if (c == 'u' && p[1] == '0' && p[2] == '0' && isxdigit((unsigned char)p[3]) && isxdigit((unsigned char)p[4])) {
                char hex[3] = { p[3], p[4], 0 };
                c = (char)strtol(hex, NULL, 16);
                p += 4;
            } else if (c != '"' && c != '\\' && c != '/')
                return -1;
        }
        if (n + 1 >= cap)
            return -1;
        out[n++] = c;
    }
    if (*p != '"')
        return -1;
    out[n] = 0;
    return (int)n;
}

/* a new network from the server (the app's PUT .../wifi): tested with the whole check-in on it, stored only when it
 * passes, else the old one kept; the result (its wifi_check state, WCHK_SAVED when stored) goes into the next form as
 * wchg=. true when one was tried */
static bool wifi_change(const char *answer)
{
    const char *w = strstr(answer, "\"wifi\":{");
    if (!w)
        return false;
    char ssid[33], psk[64], path[API_PATH_CAP], body[64];
    int sl = answer_string(w, "ssid", ssid, sizeof(ssid));
    int pl = answer_string(w, "psk", psk, sizeof(psk));
    if (sl < 1 || pl < 0 || (pl > 0 && pl < 8)) {
        printf("presence: a Wi-Fi change the board cannot read\r\n");
        metrics_wifi_change(WCHK_JOIN_FAILED);
        return true;
    }
    printf("presence: trying the new Wi-Fi \"%s\" from the server\r\n", ssid);   /* the SSID is not secret */
    struct wifi_check_target t;
    api_poll_target(&t, path, ssid, (size_t)sl, body, sizeof(body));
    uint16_t detail = 0;
    enum wifi_check_state st = wifi_check_run(ssid, (size_t)sl, psk, (size_t)pl, &t, NULL, no_progress, &detail);
    if (st == WCHK_INTERNET && (ef_set_env_blob("wifi_ssid", ssid, (size_t)sl) != EF_NO_ERR ||
                                ef_set_env_blob("wifi_psk", psk, (size_t)pl) != EF_NO_ERR))
        st = WCHK_SAVE_FAILED;
    if (st == WCHK_INTERNET)
        st = WCHK_SAVED;                     /* reported as the app's setup reports it: checked and stored */
    memset(psk, 0, sizeof(psk));
    printf("presence: the new Wi-Fi: state 0x%02x detail %u, %s\r\n", st, detail,
           st == WCHK_SAVED ? "stored" : "the old one kept");
    metrics_wifi_change(st);
    return true;
}

/* one check-in; true: another one at once (a Wi-Fi change's result to report) */
static bool check_in(void)
{
    static char ssid[33], psk[64], path[API_PATH_CAP], body[512], ver[48];
    size_t ss = 0, ps = 0;
    struct wifi_check_target t;

    size_t sl = ef_get_env_blob("wifi_ssid", ssid, sizeof(ssid) - 1, &ss);
    size_t pl = ef_get_env_blob("wifi_psk", psk, sizeof(psk) - 1, &ps);
    if (ss == 0) {
        switch_to_setup(NULL);              /* none (erased by `provision erase`): a phone sets it there */
        return false;
    }
    body[0] = 0;
    if (radio_off) {                        /* as a network out of range: the radio never starts a run */
        last = WCHK_NOT_FOUND;
        last_detail = 0;
        metrics_checkin(false);
    } else {
        api_poll_target(&t, path, ssid, sl, body, sizeof(body));
        last = wifi_check_run(ssid, sl, psk, ps ? pl : 0, &t, NULL, no_progress, &last_detail);
    }
    last_ms = (uint32_t)bflb_mtimer_get_time_ms();
    memset(psk, 0, sizeof(psk));
    if (last == WCHK_CAPTIVE && last_detail == 410) {
        switch_to_setup("unused");          /* no user left */
        return false;
    }
    if (last != WCHK_INTERNET) {
        /* the server does not flap the board into setup: lost only after MISSED_MAX in a row; after a fallback
         * feeding the first one (DESIGN.md 3.3) */
        if (fallback_run || metrics_missed() >= MISSED_MAX)
            switch_to_setup("lost");
        return false;
    }
    fallback_run = false;                   /* the server is back: the board stays */
    (void)ef_del_env(GUARD_KEY);            /* reached the server: this firmware works */
    if (api_answer_num(body, "alarm") == 0)
        beep_closed();                      /* All clear in the app (DESIGN.md 11) */
    long v = api_answer_num(body, "checkin");
    if (v >= CHECKIN_MIN_S && v <= CHECKIN_MAX_S) {
        checkin_s = (uint32_t)v;
        metrics_checkin_set(checkin_s);     /* kept across a reset and the switch (HBN RAM) */
    }
    if (api_answer_str(body, "main", ver, sizeof(ver)) && strcmp(ver, api_version()) != 0) {
        printf("presence: main firmware %s offered\r\n", ver);
        switch_to_setup("ota");             /* the setup firmware downloads it into slot 0 */
        return false;
    }
    return wifi_change(body);
}

/* the feeding hook of the fallback run (DESIGN.md 3.3, 11): the feeding firmware homes, feeds one serving and keeps the
 * offline record here. The placeholder only restarts the period, or the setup firmware would switch again at once */
static void fallback_feed(void)
{
    printf("presence: fallback feeding (placeholder: no feeding yet)\r\n");
    fallback_fed();
}

static void presence_task(void *arg)
{
    (void)arg;
    char why[12] = { 0 };
    size_t n = 0;
    (void)ef_get_env_blob("main_why", why, sizeof(why) - 1, &n);
    if (n && ef_del_env("main_why") != EF_NO_ERR)
        vAssertCalled();                    /* kept, it would decide the next start too */
    fallback_run = n && !strcmp(why, "fallback");
    if (fallback_run)
        fallback_feed();
    uint32_t kept = metrics_checkin_s();
    if (kept >= CHECKIN_MIN_S && kept <= CHECKIN_MAX_S)
        checkin_s = kept;                   /* the server's, from before the reset or the switch */
    if (!hbn_sleep_woke())
        hbn_sleep_checkin_set(rtc_clock_s());   /* a reset: at once; a wake from HBN: the due one kept through it */
    for (;;) {
        int32_t left = (int32_t)(hbn_sleep_checkin_due() - rtc_clock_s());
        if (left > 0 && !busy) {
            if (ulTaskNotifyTake(pdTRUE, (TickType_t)left * configTICK_RATE_HZ) == 0)
                continue;                   /* due now: looked at again */
        }
        busy = true;
        bool again = check_in();
        hbn_sleep_checkin_set(rtc_clock_s() + (again ? 0 : checkin_s));
        busy = again;
        (void)ulTaskNotifyTake(pdTRUE, 0);
    }
}

bool presence_busy(void)
{
    return busy;
}

void presence_start(void)
{
    guard();
    if (xTaskCreate(presence_task, "pres", 3072, NULL, 2, &task) != pdPASS)
        vAssertCalled();
}

/* `SETUP` on the USB setup port (after its PIN, setup_port.c): to the setup firmware, which the app then sets up over
 * the cable (DESIGN.md 3.4a). From its own task: the line runs in the USB console task, and the switch's USB detach
 * must let the OK go out first */
static void cable_task(void *arg)
{
    (void)arg;
    vTaskDelay(pdMS_TO_TICKS(200));
    switch_to_setup("cable");
    vTaskDelete(NULL);
}

void setup_port_line(const char *cmd, char *arg)
{
    (void)arg;
    if (strcmp(cmd, "SETUP") != 0) {
        setup_port_answer("ERR CMD");       /* the main firmware answers ID and SETUP only */
        return;
    }
    setup_port_answer("OK");
    if (xTaskCreate(cable_task, "cable", 512, NULL, 5, NULL) != pdPASS)
        vAssertCalled();
}

/* `presence`: the state; `presence now`: a check-in now (the tests parse these lines) */
static void cmd_presence(int argc, char **argv)
{
    if (argc > 1 && !strcmp(argv[1], "now")) {
        busy = true;                        /* asked: no sleep before it ran */
        if (task)
            xTaskNotifyGive(task);
        printf("presence: check-in now\r\n");
        return;
    }
    printf("presence: id %s, server %s:%s, check-in every %lu s\r\n", device_id(), API_HOST, API_PORT,
           (unsigned long)checkin_s);
    if (last_ms)
        printf("presence: last check-in state 0x%02x detail %u, %lu s ago, missed %lu of %u\r\n", last, last_detail,
               (unsigned long)(((uint32_t)bflb_mtimer_get_time_ms() - last_ms) / 1000), (unsigned long)metrics_missed(),
               MISSED_MAX);
    else
        printf("presence: no check-in yet, missed %lu of %u\r\n", (unsigned long)metrics_missed(), MISSED_MAX);
}
SHELL_CMD_EXPORT_ALIAS(cmd_presence, presence, device ID and the last server check-in [now]);

/* as the triggers do (a test's switch without stopping the server) */
static void cmd_switch_to_setup(int argc, char **argv)
{
    if (argc > 1 && (!strcmp(argv[1], "lost") || !strcmp(argv[1], "unused")))
        switch_to_setup(argv[1]);
    else
        printf("switch_to_setup: lost | unused\r\n");
}
SHELL_CMD_EXPORT_ALIAS(cmd_switch_to_setup, switch_to_setup, to the setup firmware as on a lost server or no user left [lost | unused]);

static void cmd_wifi(int argc, char **argv)
{
    if (argc > 1 && (!strcmp(argv[1], "off") || !strcmp(argv[1], "on")))
        radio_off = !strcmp(argv[1], "off");
    printf("wifi: %s\r\n", radio_off ? "off (contacts fail as out of range until wifi on or a reset)" : "on");
}
SHELL_CMD_EXPORT_ALIAS(cmd_wifi, wifi, the radio for the check-ins: off as out of range or on [off | on]);

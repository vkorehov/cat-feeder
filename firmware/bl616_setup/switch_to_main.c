#include "switch_to_main.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "easyflash.h"

#include "api.h"
#include "ble_pairing.h"
#include "fallback.h"
#include "metrics.h"
#include "ota.h"
#include "provision.h"
#include "setup_sleep.h"
#include "slot.h"
#include "wifi_check.h"

#define USB_CHECKIN_S   60              /* until the server gave its "checkin" (USB power and the cell) */
#define CHECKIN_MIN_S   5
#define CHECKIN_MAX_S   3600

static TaskHandle_t task;
static volatile bool busy;
/* the last check-in, readable at any time (`switch_to_main`): a test reads the state, never waits for a line */
static enum { RUN_NONE, RUN_RUNNING, RUN_NO_NETWORK, RUN_FAILED, RUN_UNUSED, RUN_NO_MAIN, RUN_OTA_FAILED } last;
static uint8_t last_state;
static uint16_t last_detail;

static void no_progress(enum wifi_check_state st, uint16_t detail)
{
    (void)st;
    (void)detail;
}

static bool network_stored(void)
{
    char c[2];
    size_t n = 0;
    (void)ef_get_env_blob("wifi_ssid", c, sizeof(c), &n);
    return n > 0;
}

/* why: NULL after a check-in, "fallback" for the main firmware's fallback feeding (main_why, fallback.h) */
static void switch_now(const char *why)
{
    while (ble_pairing_connected())
        vTaskDelay(pdMS_TO_TICKS(1000));
    if (!ota_main_ok())                     /* a phone may have erased or a test changed it meanwhile */
        return;
    if (why && ef_set_env_blob("main_why", why, strlen(why)) != EF_NO_ERR)
        printf("switch_to_main: main_why not stored, switching anyway\r\n");
    printf("switch_to_main: to the main firmware %s%s%s\r\n", api_main_version(), why ? ", " : "", why ? why : "");
    metrics_switch();
    if (slot_switch() != 0)                 /* returns only on a failed partition-table write */
        printf("switch_to_main: slot switch failed, staying in setup\r\n");
}

static void run(void)
{
    static char ssid[33], psk[64], path[API_PATH_CAP], body[512];
    size_t ss = 0, ps = 0;
    struct wifi_check_target api;
    uint16_t detail = 0;

    size_t sl = ef_get_env_blob("wifi_ssid", ssid, sizeof(ssid) - 1, &ss);
    size_t pl = ef_get_env_blob("wifi_psk", psk, sizeof(psk) - 1, &ps);
    if (ss == 0) {
        last = RUN_NO_NETWORK;
        return;
    }
    last = RUN_RUNNING;
    body[0] = 0;
    api_poll_target(&api, path, ssid, sl, body, sizeof(body));
    enum wifi_check_state st = wifi_check_run(ssid, sl, psk, ps ? pl : 0, &wifi_check_probe, &api, no_progress, &detail);
    last_state = (uint8_t)st;
    last_detail = detail;
    if (st == WIFI_CHK_NO_API && detail == 410) {
        last = RUN_UNUSED;                  /* the board's last phone left (SOFTWARE.md): a phone sets it up again */
        printf("switch_to_main: 410, no phone left: setup stays\r\n");
    } else if (st != WIFI_CHK_INTERNET) {
        last = RUN_FAILED;
        printf("switch_to_main: check-in failed (state 0x%02x detail %u): setup stays\r\n", st, detail);
    } else {
        long v = api_answer_num(body, "checkin");
        if (v >= CHECKIN_MIN_S && v <= CHECKIN_MAX_S)
            metrics_checkin_set((uint32_t)v);   /* the main firmware's interval too, kept across the switch */
        enum ota_result r = ota_fetch(body, ssid, sl, psk, ps ? pl : 0);
        if (r == OTA_FAILED) {
            last = RUN_OTA_FAILED;
        } else if (!ota_main_ok()) {
            last = RUN_NO_MAIN;
            printf("switch_to_main: no main firmware in slot 0: setup stays\r\n");
        } else {
            switch_now(NULL);               /* never returns once it switched */
        }
    }
    memset(psk, 0, sizeof(psk));
}

/* the next look: the next check-in at the server's interval, on USB power and on the cell alike (user 2026-12-12: "it is
 * not normal to go to setup and never retry to presence again", "always try to recover again, even in setup firmware";
 * until then the cell waited for the 7 h fallback feeding only), or the fallback feeding when that comes first */
static uint32_t wait_s(void)
{
    uint32_t left = fallback_left_s();
    uint32_t s = metrics_checkin_s();
    s = s >= CHECKIN_MIN_S && s <= CHECKIN_MAX_S ? s : USB_CHECKIN_S;
    return left < s ? left : s;
}

#define CABLE_SETUP_S 120
static volatile bool cable_setup;       /* started by the cable's SETUP: no check-in of its own yet (checkin_task) */
static bool cable_first;                /* the start's own ask, which is the one to skip */
static TickType_t cable_until;

static void checkin_task(void *arg)
{
    (void)arg;
    for (;;) {
        /* asked (start, credentials, plug, `switch_to_main now`) or due again; nothing to do without a network */
        bool asked = ulTaskNotifyTake(pdTRUE, network_stored() ? (TickType_t)wait_s() * configTICK_RATE_HZ
                                                               : portMAX_DELAY) != 0;
        if (cable_setup) {
            /* sent here by a phone on the cable for a new setup (the main firmware's SETUP line, setup_why "cable"):
             * the network stored is the one being replaced. The check-in at the start joined it, succeeded and
             * switched back to the main firmware 1.7 s into the app's "now joining" - the cable dropped and the app
             * said "unplugged before it confirmed" (tests/test104, 2026-12-03). The start's own ask and the due
             * check-ins are skipped until the phone's credentials ask (switch_to_main_after_credentials()), the cable
             * leaves or CABLE_SETUP_S pass (a setup given up: back to the main firmware with the old network); any
             * other ask (`switch_to_main now`, a plug) ends the hold */
            bool start = cable_first;
            cable_first = false;
            if ((start || !asked) && setup_usb_present() && (int32_t)(xTaskGetTickCount() - cable_until) < 0) {
                busy = false;
                continue;
            }
            cable_setup = false;
        }
        if (!network_stored()) {
            last = RUN_NO_NETWORK;          /* the state as it is now, not the last check-in's (an erase after a 410
                                             * still read "410", tests/test112 2026-11-27) */
            continue;
        }
        while (ble_pairing_connected() || provision_checking())
            vTaskDelay(pdMS_TO_TICKS(1000));   /* the phone first: its setup ends with a check-in of its own */
        busy = true;
        if (setup_sleeping())
            setup_sleep_end();              /* awake for Wi-Fi: no Wi-Fi run inside a PDS sleep window */
        if (!asked && fallback_left_s() == 0 && ota_main_ok()) {
            /* the server lost for FALLBACK_FEED_S since the last feeding: the main firmware feeds one serving and
             * tries the server once (DESIGN.md 3.3, tests/test128); no check-in here first */
            switch_now("fallback");
            fallback_fed();                 /* the switch failed: not again at once */
        } else {
            if (!asked && fallback_left_s() == 0)
                fallback_fed();             /* due without a main firmware to feed: the next period, no spin */
            run();
        }
        busy = false;
        if (!setup_usb_present() && !ble_pairing_connected())
            setup_sleep_begin(false);
    }
}

static void ask(void)
{
    if (task)
        xTaskNotifyGive(task);
}

void switch_to_main_on_usb(void)
{
    ask();
}

void switch_to_main_after_credentials(void)
{
    cable_setup = false;                    /* the phone's setup is done: its check-in runs */
    ask();
}

bool switch_to_main_busy(void)
{
    return busy;
}

bool switch_to_main_start(void)
{
    char why[8] = { 0 };
    size_t sent = 0;
    (void)ef_get_env_blob("setup_why", why, sizeof(why) - 1, &sent);
    if (sent && ef_del_env("setup_why") != EF_NO_ERR)
        vAssertCalled();                    /* a flash error: kept, it would decide the next start too */
    if (!strcmp(why, "guard"))
        ota_guard();                        /* three main starts without a check-in: kept out of slot 0 */
    if (!strcmp(why, "cable")) {
        cable_setup = cable_first = true;
        cable_until = xTaskGetTickCount() + (TickType_t)CABLE_SETUP_S * configTICK_RATE_HZ;
    }
    bool stored = network_stored();
    if (stored)
        busy = true;                        /* the first check-in follows at once: no sleep before it */
    if (xTaskCreate(checkin_task, "checkin", 2048, NULL, 3, &task) != pdPASS)
        vAssertCalled();
    if (stored)
        ask();
    return stored;
}

#ifdef CONFIG_SHELL
#include "shell.h"

/* `switch_to_main`: the last check-in's outcome; `switch_to_main now`: a check-in now */
static void cmd_switch_to_main(int argc, char **argv)
{
    static const char *const what[] = { "no check-in yet", "check-in running", "no network stored: setup stays",
                                        "check-in failed: setup stays", "410, no phone left: setup stays",
                                        "no main firmware in slot 0: setup stays", "main firmware download failed" };
    if (argc > 1 && !strcmp(argv[1], "now")) {
        ask();
        printf("switch_to_main: check-in now\r\n");
        return;
    }
    printf("switch_to_main: %s (state 0x%02x detail %u), main %s\r\n", what[last], last_state, last_detail,
           api_main_version());
}
SHELL_CMD_EXPORT_ALIAS(cmd_switch_to_main, switch_to_main, the last check-in in setup and its outcome [now]);
#endif

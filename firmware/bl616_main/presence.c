/*
 * The main firmware's presence (DESIGN.md 3.3, 6.2): the
 * mTLS check-in on the stored network every "checkin" s (the server's, kept in HBN RAM across resets and switches; 60 s
 * until it gave one; on the cell HBN sleep between, hbn_sleep.c), the feedings it tells (feeding(), the reports from
 * feedlog.c), and every way back to the setup firmware (setup_why):
 *   ota      an offer in the answer: the setup firmware downloads it into slot 0;
 *   unused   410: the board's last phone left;
 *   lost     failed server contacts for LOST_AFTER_S (1 h) and MISSED_MAX (3) in a row at least, counted in HBN RAM
 *            (metrics' fails); after a fallback feeding the first failure;
 *   guard    a start after three without a successful check-in (counted in HBN RAM, cleared by one);
 *   cable    `SETUP` on the USB setup port with the board's PIN (DESIGN.md 3.4a);
 *   (none)   no network stored.
 * A Wi-Fi change in the answer ("wifi":{"ssid","psk"}) is checked with a whole check-in on the new network, stored
 * only when it passes, and reported at once (wchg=). main_why=fallback (the setup firmware's fallback feeding, fallback.h)
 * runs one feeding, then one check-in: answered -> the board stays, not -> straight back to setup (lost).
 * Console: `presence` (state, interval, missed, the next feeding), `presence now`, `presence lostafter <s>`,
 * `switch_to_setup lost|unused|guard`, `wifi off|on` (RAM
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
#include "feed.h"
#include "feedlog.h"
#include "hbn_sleep.h"
#include "metrics.h"
#include "motor.h"
#include "rtc_clock.h"
#include "setup_port.h"
#include "slot.h"
#include "wall_clock.h"
#include "wifi_check.h"

#define CHECKIN_S     60                /* until the server says otherwise (the bench, on USB) */
#define CHECKIN_MIN_S 5
#define CHECKIN_MAX_S 3600
#define MISSED_MAX    3                 /* failed contacts in a row, at least, before the server is lost (DESIGN.md 3.3) */
#define LOST_AFTER_S  3600              /* ... and for this long (missed x the check-in period): Wi-Fi fails now and
                                         * then; 3 at a 60 s period sent the board to setup in 3 min (2026-12-12, user:
                                         * "3 checkin attempts is too little", "do it if it is 1h") */
static uint32_t lost_after_s = LOST_AFTER_S;    /* `presence lostafter <s>`: a test's shorter one, until a reset */
#define GUARD_STARTS  3                 /* starts in a row without a successful check-in: back to setup */
#define GUARD_MAGIC   0x31445247u       /* "GRD1" */
/* the starts without a check-in, in HBN RAM since 2026-12-17 (was the flash key main_starts: a write at every start and
 * a delete at every check-in, ~2900 flash writes a day with the minute check-ins; user: "please do"). It counts
 * through wakes, crashes and watchdog resets (HBN RAM keeps its power); a power loss starts it from 0 again. Main
 * firmware only: sorted last ("zzz"), after every other record, so none of theirs moves */
static struct {
    uint32_t magic, starts;
} guard_rec __attribute__((section(".hbn_noinit.zzzguard")));

static uint32_t checkin_s = CHECKIN_S;
static enum wifi_check_state last = WIFI_CHK_IDLE;
static uint16_t last_detail;
static uint32_t last_ms;
static bool fallback_run;               /* this start is the setup firmware's fallback feeding */
static volatile bool radio_off;         /* `wifi off` (tests/test127): no run, every contact fails as out of range */
static TaskHandle_t task;
static volatile bool busy = true;       /* a check-in running or asked; the first one at the start */
/* the held check-in on USB power (DESIGN.md 6.2 "The held check-in on USB power"; user 2026-12-20: "over usb UI
 * actions should be done instantly", "on battery same 1 minute checkins"): on USB power the check-in asks the server to
 * hold its answer up to the answer's own "wait" s, and the next one starts HELD_GAP_S after it, so Feed now and every
 * setting arrive within a second instead of at the next interval. On the cell nothing changes */
#define HOLD_MAX_S     50
#define HELD_GAP_S     1
#define HELD_MIN_S     5                /* held runs never start closer than this: a server that does not hold */
#define HOLD_LATE_S    10               /* no answer this long after the hold's end: the check-in failed */
static uint32_t hold_s;                 /* the server's longest hold, from its last answer; 0: none said yet */
static uint32_t hold_from;              /* rtc s: the running held check-in's start, 0 none */
static bool hold_late;                  /* its answer did not come in the hold + HOLD_LATE_S: a failed check-in */
static volatile bool now_asked;         /* `presence now` during a held check-in: the hold given up for it */

/* a held answer is waited for while the board is on USB power and nothing else is due: a planned feeding, a check-in
 * asked now. A server that died never answers: past the hold + HOLD_LATE_S the wait ends as a failed check-in
 * (LEAKCAM's bench 2026-12-20: the server locked up and the board held for 3 min without a missed check-in) */
static bool hold_waiting(void)
{
    if (hold_from && rtc_clock_s() - hold_from > hold_s + HOLD_LATE_S) {
        hold_late = true;
        return false;
    }
    uint32_t feed = hbn_sleep_feed_due();
    return metrics_usb_power() && !now_asked && !radio_off && !(feed && (int32_t)(feed - rtc_clock_s()) <= 0);
}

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
    if (guard_rec.magic != GUARD_MAGIC || guard_rec.starts > GUARD_STARTS) {
        guard_rec.magic = GUARD_MAGIC;
        guard_rec.starts = 0;
    }
    if (guard_rec.starts >= GUARD_STARTS) {
        guard_rec.starts = 0;
        switch_to_setup("guard");
    }
    guard_rec.starts++;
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
 * passes, else the old one kept; the result (its wifi_check state, WIFI_CHK_SAVED when stored) goes into the next form as
 * wchg=. true when one was tried */
static bool wifi_change(const char *answer)
{
    const char *w = strstr(answer, "\"wifi\":{");
    if (!w)
        return false;
    char ssid[33], psk[64], path[API_PATH_CAP], body[64];
    int sl = answer_string(w, "ssid", ssid, sizeof(ssid));
    int pl = answer_string(w, "psk", psk, sizeof(psk));
    if (sl < 1 || pl < 0) {
        printf("presence: a Wi-Fi change the board cannot read\r\n");
        metrics_wifi_change(WIFI_CHK_JOIN_FAILED);
        return true;
    }
    printf("presence: trying the new Wi-Fi \"%s\" from the server\r\n", ssid);   /* the SSID is not secret */
    struct wifi_check_target t;
    api_poll_target(&t, path, ssid, (size_t)sl, body, sizeof(body));
    uint16_t detail = 0;
    enum wifi_check_state st = wifi_check_run(ssid, (size_t)sl, psk, (size_t)pl, &t, NULL, no_progress, &detail);
    if (st == WIFI_CHK_INTERNET && (ef_set_env_blob("wifi_ssid", ssid, (size_t)sl) != EF_NO_ERR ||
                                ef_set_env_blob("wifi_psk", psk, (size_t)pl) != EF_NO_ERR))
        st = WIFI_CHK_SAVE_FAILED;
    if (st == WIFI_CHK_INTERNET)
        st = WIFI_CHK_SAVED;                     /* reported as the app's setup reports it: checked and stored */
    memset(psk, 0, sizeof(psk));
    printf("presence: the new Wi-Fi: state 0x%02x detail %u, %s\r\n", st, detail,
           st == WIFI_CHK_SAVED ? "stored" : "the old one kept");
    metrics_wifi_change(st);
    return true;
}

/* the server's hold order (test only, bugs/bug-001, 2026-12-12, user: "rework to test from wifi", "lets not use usb";
 * server/hold.go): `holds` x `motor hold` of `hold` ms with USB-C 1 out, 200 ms apart; the battery before and during
 * go into every next check-in's form (api_poll_hold()) until the server stops telling the order. Run once per number
 * ("hseq"). true: run now, the result to report at once */
static long hold_done;

static bool hold_order(const char *body)
{
    long seq = api_answer_num(body, "hseq"), ms = api_answer_num(body, "hold"), n = api_answer_num(body, "holds");
    if (seq <= 0) {
        if (hold_done) {
            hold_done = 0;                  /* the server has the result */
            api_poll_hold(0, 0, 0, 0, 0);
        }
        return false;
    }
    if (seq == hold_done || ms < 1 || ms > 5000 || n < 1 || n > 12)
        return false;                       /* done, its result not there yet (it goes with every check-in) */
    int bat0 = metrics_bat_now(), lo = -1, cnt = 0;
    long sum = 0;
    printf("presence: hold order %ld: %ld x %ld ms, battery %d mV before\r\n", seq, n, ms, bat0);
    for (long k = 0; k < n; k++) {
        int avg, min;
        motor_hold((uint32_t)ms, &avg, &min);
        printf("presence: hold %ld: battery %d mV average, %d mV lowest\r\n", k + 1, avg, min);
        if (avg >= 0) {
            sum += avg;
            cnt++;
        }
        if (min >= 0 && (lo < 0 || min < lo))
            lo = min;
        vTaskDelay(pdMS_TO_TICKS(200));
    }
    hold_done = seq;
    api_poll_hold(seq, bat0, cnt ? (int)(sum / cnt) : -1, lo, (int)n);
    return true;
}

/* the server's homing order (test only, user 2026-12-14, the 48.1 : 1 gears just fitted and no USB: "you can test home
 * now? withotu feeding?", "add homing order over wifi"; server/home.go): `home` x motor_home(), each followed by
 * motor_park() when it was the full homing (so the next one is the short homing from the rest position, the one a
 * feeding started with until 2026-12-14: it stays on the lower-open side of home, the upper disc sealed, no granule
 * falls; only a homing that does not find the rest edge goes the full way). Each homing's offset (the count before minus the
 * position found) goes into every next check-in's form (api_poll_home()) until the server stops telling the order.
 * With "pass": 1 each run is the feeding's homing in one pass instead, without a feeding (motor.h motor_run_fill()):
 * from the rest position across the magnet, stopped just past the edge the position is taken from (the ramp down
 * + PASS_ON: the upper disc's first gap, short of where granules come), then the close's return home, whose own edge checks the
 * count (motor_home_error()), and onto the rest position. Reported per run as <count off at the edge>:<the
 * return's home_err>: the second number is how far HOME_EDGE_OUT is off against the measured HOME_EDGE_IN.
 * Run once per number ("mseq"). true: run now, the result to report at once */
static long home_done;
#define PASS_ON GEARED(25)           /* past the edge and the ramp down from the rate: the upper disc short of its granules */

static bool home_order(const char *body)
{
    long seq = api_answer_num(body, "mseq"), n = api_answer_num(body, "home");
    if (seq <= 0) {
        if (home_done) {
            home_done = 0;                  /* the server has the result */
            api_poll_home(0, 0, 0, 0, "");
        }
        return false;
    }
    if (seq == home_done || n < 1 || n > 5 || feed_busy())
        return false;
    char offs[64] = "";
    int ok = 0, len = 0;
    bool pass = api_answer_num(body, "pass") == 1;
    /* "rate": the pass's move at this rate instead of MOTOR_RATE, to hear one speed at a time on the feeder (user
     * 2026-12-14, the 48.1 : 1 gears: "try lower 240 steps? 320 is resonating") */
    long rate = api_answer_num(body, "rate");
    float r = rate >= 60 && rate <= 600 ? (float)rate : MOTOR_RATE;
    printf("presence: homing order %ld: %ld homings%s at %d steps/s\r\n", seq, n, pass ? " in one pass" : "", (int)r);
    for (long k = 0; k < n && pass; k++) {
        struct motor_move m;
        int32_t err;
        int32_t to = HOME_EDGE_OUT + (int32_t)((r * r - 1600.0f) / 600.0f) + PASS_ON;   /* the ramp down + PASS_ON */
        bool found = motor_run_fill(to, r, NULL, &m, &err);
        bool back = found ? motor_return_home() : motor_home();
        long herr = back && found ? (long)motor_home_error() : 0;
        if (back)
            back = motor_park();
        ok += found && back;
        if (found && back)
            len += snprintf(offs + len, sizeof(offs) - (size_t)len, "%s%ld:%ld", k ? "," : "", (long)err, herr);
        else
            len += snprintf(offs + len, sizeof(offs) - (size_t)len, "%sx", k ? "," : "");
        if (len >= (int)sizeof(offs) || !back)
            break;
        vTaskDelay(pdMS_TO_TICKS(300));
    }
    for (long k = 0; k < n && !pass; k++) {
        bool found = motor_home(), was_short = false;
        long off = found ? (long)motor_home_found(&was_short) : 0;
        if (found && !was_short)
            found = motor_park();           /* onto the rest position, as after a feeding */
        ok += found;
        if (found)
            len += snprintf(offs + len, sizeof(offs) - (size_t)len, "%s%ld%s", k ? "," : "", off, was_short ? "s" : "");
        else
            len += snprintf(offs + len, sizeof(offs) - (size_t)len, "%sx", k ? "," : "");
        if (len >= (int)sizeof(offs))
            break;
        vTaskDelay(pdMS_TO_TICKS(300));
    }
    printf("presence: homing order %ld: %d of %ld found, offsets %s, at %ld\r\n", seq, ok, n, offs,
           (long)motor_position());
    home_done = seq;
    api_poll_home(seq, (int)n, ok, (long)motor_position(), offs);
    return true;
}

/* one check-in; true: another one at once (a Wi-Fi change's result to report) */
static long feed_order;                 /* the app's order the next feeding answers (the server's "order"), 0 none */

/* what every answer of the server says (a check-in's or a feeding report's, DESIGN.md 11): the alarm closed, the next
 * check-in, the next feeding ("feed": s from now, -1 none; "servings"; "portion" 1 small, 2 big, absent: big) */
static void take_answer(const char *body)
{
    if (api_answer_num(body, "alarm") == 0)
        beep_closed();                      /* All clear in the app (DESIGN.md 11) */
    long v = api_answer_num(body, "checkin");
    if (v >= CHECKIN_MIN_S && v <= CHECKIN_MAX_S) {
        checkin_s = (uint32_t)v;
        metrics_checkin_set(checkin_s);     /* kept across a reset and the switch (HBN RAM) */
    }
    long f = api_answer_num(body, "feed"), n = api_answer_num(body, "servings");
    hbn_sleep_feed_set(f >= 0 && n > 0 ? rtc_clock_s() + (uint32_t)f + (f == 0) : 0);   /* never 0 = none */
    hbn_sleep_portion_set(api_answer_num(body, "portion") == FEED_SMALL ? FEED_SMALL : FEED_BIG);
    /* a Feed now / Feed again of the app carries its order number; the feeding's report names it back, which is the
     * acknowledgement that takes the order off the server's list (user 2026-11-27: "board should ack all commands and
     * eventually consistent state should be achieved"); until then every answer tells it again */
    long o = api_answer_num(body, "order");
    feed_order = f == 0 && o > 0 ? o : 0;
    long ack = api_answer_num(body, "ack");
    if (ack >= 0)
        hbn_sleep_ack_set((uint32_t)ack);   /* the feeding numbers the server holds: the log's above it go again */
    if (feed_order && feedlog_has_order(feed_order)) {
        /* told again because its report or the acknowledgement was lost: executed exactly once (DESIGN.md 11.1), the
         * report goes again instead (send_reports()) */
        printf("presence: order %ld is in the log already: not fed again\r\n", feed_order);
        feed_order = 0;
        hbn_sleep_feed_set(0);
        return;
    }
    if (f >= 0 && n > 0)
        printf("presence: next feeding in %ld s%s\r\n", f, feed_order ? " (ordered from the app)" : "");
}

/* No shutdown of its own on a low cell (user 2026-12-09: "stall will happen first"): the server tells the phones of
 * a low battery from the check-ins' readings (DESIGN.md 3.6) */

static bool check_in(void)
{
    static char ssid[33], psk[64], path[API_PATH_CAP], body[512], ver[48];
    size_t ss = 0, ps = 0;
    struct wifi_check_target t;

    api_poll_sync(feedlog_newest(), feedlog_last_order());   /* the check-in reconciles (DESIGN.md 11.1) */

    size_t sl = ef_get_env_blob("wifi_ssid", ssid, sizeof(ssid) - 1, &ss);
    size_t pl = ef_get_env_blob("wifi_psk", psk, sizeof(psk) - 1, &ps);
    if (ss == 0) {
        switch_to_setup(NULL);              /* none (erased by `provision erase`): a phone sets it there */
        return false;
    }
    body[0] = 0;
    if (radio_off) {                        /* as a network out of range: the radio never starts a run */
        last = WIFI_CHK_NOT_FOUND;
        last_detail = 0;
        metrics_checkin(false);
    } else {
        api_poll_target(&t, path, ssid, sl, body, sizeof(body));
        now_asked = false;                  /* this run is the one asked for */
        if (hold_s > 0 && hold_waiting()) { /* held: the server answers when it has something, or after hold_s */
            size_t at = strlen(path);
            if (snprintf(path + at, sizeof(path) - at, "&wait=%lu", (unsigned long)hold_s) >= (int)(sizeof(path) - at))
                vAssertCalled();            /* API_PATH_CAP: a build-time mistake */
            t.waiting = hold_waiting;
            hold_from = rtc_clock_s();
            hold_late = false;
        }
        last = wifi_check_run(ssid, sl, psk, ps ? pl : 0, &t, NULL, no_progress, &last_detail);
        hold_from = 0;
        if (hold_late && last == WIFI_CHK_INTERNET) {
            printf("presence: no answer %u s after the hold's end: a failed check-in\r\n", HOLD_LATE_S);
            last = WIFI_CHK_NO_INTERNET;
            last_detail = 0;
            metrics_checkin(false);
        }
    }
    last_ms = (uint32_t)bflb_mtimer_get_time_ms();
    memset(psk, 0, sizeof(psk));
    if (last == WIFI_CHK_CAPTIVE && last_detail == 410) {
        switch_to_setup("unused");          /* no user left */
        return false;
    }
    if (last != WIFI_CHK_INTERNET) {
        /* the server does not flap the board into setup: lost only after MISSED_MAX in a row that span LOST_AFTER_S;
         * after a fallback feeding the first one (DESIGN.md 3.3) */
        if (fallback_run || (metrics_missed() >= MISSED_MAX && metrics_missed() * checkin_s >= lost_after_s))
            switch_to_setup("lost");
        return false;
    }
    fallback_run = false;                   /* the server is back: the board stays */
    guard_rec.starts = 0;                   /* reached the server: this firmware works */
    if (!body[0])
        return false;                       /* a hold given up (hold_waiting): reached, nothing told */
    long hw = api_answer_num(body, "wait");
    if (hw >= 0)
        hold_s = hw > HOLD_MAX_S ? HOLD_MAX_S : (uint32_t)hw;
    take_answer(body);
    if (api_answer_str(body, "main", ver, sizeof(ver)) && strcmp(ver, api_version()) != 0) {
        printf("presence: main firmware %s offered\r\n", ver);
        switch_to_setup("ota");             /* the setup firmware downloads it into slot 0 */
        return false;
    }
    bool again = wifi_change(body);
    if (hold_order(body))
        again = true;                       /* its result to the server at once */
    if (home_order(body))
        again = true;
    return again;
}

/* the log's records above the server's `ack` to the server, the oldest first (DESIGN.md 11.1); each answer is a
 * check-in answer and moves `ack`. false: one could not be delivered (it stays in the log for the next contact) */
static bool send_reports(void)
{
    static char ssid[33], psk[64], path[API_PATH_CAP], body[512], form[API_FEED_FORM_CAP];
    struct feedlog_rec e;
    for (int k = 0; k < FEEDLOG_N && feedlog_next(hbn_sleep_ack(), &e); k++) {
        size_t ss = 0, ps = 0;
        struct wifi_check_target t;
        uint16_t detail = 0;
        size_t sl = ef_get_env_blob("wifi_ssid", ssid, sizeof(ssid) - 1, &ss);
        size_t pl = ef_get_env_blob("wifi_psk", psk, sizeof(psk) - 1, &ps);
        if (ss == 0 || radio_off)
            return false;
        int n = snprintf(form, sizeof(form), "result=%s&servings=%u&steps=%ld&fill_before=%u&fill_after=%u&at=%lu"
                         "&home_err=%d&seq=%lu", feedlog_result(&e), e.servings, (long)e.steps, e.fill_before,
                         e.fill_after, (unsigned long)e.at, e.home_err, (unsigned long)e.seq);
        if (e.bat_min >= 0)
            n += snprintf(form + n, sizeof(form) - (size_t)n, "&bat_min=%d", e.bat_min);
        if (e.order > 0)
            n += snprintf(form + n, sizeof(form) - (size_t)n, "&order=%ld", (long)e.order);
        n += snprintf(form + n, sizeof(form) - (size_t)n, "&open_ms=%u", e.open_ms);
        if (e.tries)
            n += snprintf(form + n, sizeof(form) - (size_t)n, "&tries=%u", e.tries);
        if (e.tries > 1)                /* by kind and what freed it: push,saw,backoff,reopen (feed.h FEED_K_*) */
            n += snprintf(form + n, sizeof(form) - (size_t)n, "&how=%u,%u,%u,%u,%u,%u,%u,%u", e.retries[0],
                          e.retries[1], e.retries[2], e.retries[3], e.freed & 3, (e.freed >> 2) & 3,
                          (e.freed >> 4) & 3, (e.freed >> 6) & 3);
        if (e.jam_at)
            n += snprintf(form + n, sizeof(form) - (size_t)n, "&jam_at=%d", e.jam_at);
        body[0] = 0;
        api_feed_target(&t, path, form, (size_t)n, body, sizeof(body));
        enum wifi_check_state st = wifi_check_run(ssid, sl, psk, ps ? pl : 0, &t, NULL, no_progress, &detail);
        memset(psk, 0, sizeof(psk));
        printf("presence: feeding %lu report %s (state 0x%02x detail %u)\r\n", (unsigned long)e.seq,
               st == WIFI_CHK_INTERNET ? "sent" : "NOT sent, kept", st, detail);
        if (st != WIFI_CHK_INTERNET)
            return false;
        uint32_t before = hbn_sleep_ack();
        take_answer(body);
        if (hbn_sleep_ack() <= before && hbn_sleep_ack() < e.seq)
            hbn_sleep_ack_set(e.seq);       /* a server without `ack`: sent once is all that can be known */
    }
    return true;
}

/* the feeding the server told (DESIGN.md 11): one serving, logged in flash at its start and its end, then always the
 * report, OK or failed */
static void feeding(int portion)
{
    struct feed_result r;
    const char *res;
    long order = feed_order;
    hbn_sleep_feed_set(0);
    feed_order = 0;
    uint32_t seq = feedlog_start(order);
    res = feed_run(&r, portion);
    printf("presence: feeding %s, servings %d, %s\r\n", res, r.servings, portion == FEED_SMALL ? "small" : "big");
    feedlog_end(seq, res, &r, wall_clock_now());
    fallback_fed();                         /* the fallback's 7 h count from the last feeding tried */
    (void)send_reports();
}

/* the fallback run's feeding (DESIGN.md 3.3, 11): the server is lost, the setup firmware sends the board here every
 * FALLBACK_FEED_S; one serving as any other, its record kept in the feeding log (its report cannot go now: it goes
 * with the first check-in the server answers, feedlog.c). feeding() restarts the period (fallback_fed()). Until
 * 2026-11-27 a placeholder that fed nothing (found when tests/test128 was first prepared) */
static void fallback_feed(void)
{
    printf("presence: fallback feeding\r\n");
    feed_order = 0;
    feeding(FEED_BIG);                      /* big (user 2026-12-17): no server told a portion */
}

static void presence_task(void *arg)
{
    (void)arg;
    char why[12] = { 0 };
    size_t n = 0;
    (void)ef_get_env_blob("main_why", why, sizeof(why) - 1, &n);
    if (n && ef_del_env("main_why") != EF_NO_ERR)
        vAssertCalled();                    /* kept, it would decide the next start too */
    feedlog_boot();                         /* a feeding cut by a reset: closed, reported with the rest */
    fallback_run = n && !strcmp(why, "fallback");
    if (fallback_run)
        fallback_feed();
    uint32_t kept = metrics_checkin_s();
    if (kept >= CHECKIN_MIN_S && kept <= CHECKIN_MAX_S)
        checkin_s = kept;                   /* the server's, from before the reset or the switch */
    if (!hbn_sleep_woke())
        hbn_sleep_checkin_set(rtc_clock_s());   /* a reset: at once; a wake from HBN: the due one kept through it */
    else {
        /* woken for a planned feeding: the feeding first, not the start's check-in. That check-in's answer names the
         * NEXT planned feeding (this one's time has just passed) and replaced the due one: on the cell the feeding
         * was skipped, a check-in in its place (tests/test122, 2026-11-27: planned 21:27:00, a check-in at 21:27:02,
         * no feeding) */
        uint32_t fd = hbn_sleep_feed_due();
        /* ... also when a check-in falls due within the same seconds (until 2026-12-14 the feeding went first only
         * with the check-in more than 2 s off: a firmware update at 21:59:02 put the check-in on 22:00:02, the
         * check-in went first and the 22:00 feeding was never given) */
        if (fd && (int32_t)(fd - rtc_clock_s()) <= 2)
            busy = false;
    }
    for (;;) {
        int32_t left = (int32_t)(hbn_sleep_checkin_due() - rtc_clock_s());
        uint32_t due = hbn_sleep_feed_due();
        if (due && (int32_t)(due - rtc_clock_s()) < left)
            left = (int32_t)(due - rtc_clock_s());      /* the feeding first */
        bool asked = busy;                  /* a check-in asked for (`presence now`, the start): before a feeding */
        if (left > 0 && !busy) {
            if (ulTaskNotifyTake(pdTRUE, (TickType_t)left * configTICK_RATE_HZ) == 0)
                continue;                   /* due now: looked at again */
            asked = true;
        }
        busy = true;
        uint32_t feed = hbn_sleep_feed_due();
        if (feed && (int32_t)(feed - rtc_clock_s()) <= 0 && !asked) {
            feeding(hbn_sleep_portion());                    /* its report is a contact: the next check-in a period on */
            hbn_sleep_checkin_set(rtc_clock_s() + checkin_s);
            busy = false;
            (void)ulTaskNotifyTake(pdTRUE, 0);
            continue;
        }
        asked = false;
        uint32_t began = rtc_clock_s();
        bool again = check_in();
        if (last == WIFI_CHK_INTERNET)
            (void)send_reports();           /* the log's records the server does not hold yet (its ack) */
        /* on USB power with a server that holds: the next one right after this one's answer (its hold is the wait) */
        bool next_held = last == WIFI_CHK_INTERNET && hold_s > 0 && metrics_usb_power();
        uint32_t next = rtc_clock_s() + (again ? 0 : next_held ? HELD_GAP_S : checkin_s);
        if (!again && next_held && (int32_t)(began + HELD_MIN_S - next) > 0)
            next = began + HELD_MIN_S;
        hbn_sleep_checkin_set(next);
        busy = again || now_asked;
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
    /* 2048 words: the switch's flash writes (easyflash, boot2's partition table) overflowed 512 (2026-12-16 bench:
     * a stack overflow, the board reset into the main firmware again); the task lives only until the reset */
    if (xTaskCreate(cable_task, "cable", 2048, NULL, 5, NULL) != pdPASS)
        vAssertCalled();
}

/* `presence`: the state; `presence now`: a check-in now (the tests parse these lines) */
static void cmd_presence(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "lostafter")) {
        lost_after_s = (uint32_t)strtoul(argv[2], NULL, 10);    /* test only: RAM, a reset brings LOST_AFTER_S back */
        printf("presence: lost after %u failed contacts and %lu s (until a reset)\r\n", MISSED_MAX,
               (unsigned long)lost_after_s);
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "now")) {
        busy = true;                        /* asked: no sleep before it ran */
        now_asked = true;                   /* a held check-in running: given up for this one */
        if (task)
            xTaskNotifyGive(task);
        printf("presence: check-in now\r\n");
        return;
    }
    printf("presence: id %s, server %s:%s, check-in every %lu s\r\n", device_id(), api_host(), api_port(),
           (unsigned long)checkin_s);
    struct feedlog_rec e;
    bool waits = feedlog_next(hbn_sleep_ack(), &e);
    uint32_t due = hbn_sleep_feed_due();
    if (due)
        printf("presence: next feeding in %ld s%s\r\n", (long)(int32_t)(due - rtc_clock_s()), waits ? ", a report waits" : "");
    else
        printf("presence: no feeding told%s\r\n", waits ? ", a report waits" : "");
    if (last_ms)
        printf("presence: last check-in state 0x%02x detail %u, %lu s ago, missed %lu (lost at %u and %u s)\r\n", last,
               last_detail, (unsigned long)(((uint32_t)bflb_mtimer_get_time_ms() - last_ms) / 1000),
               (unsigned long)metrics_missed(), MISSED_MAX, (unsigned)lost_after_s);
    else
        printf("presence: no check-in yet, missed %lu (lost at %u and %u s)\r\n", (unsigned long)metrics_missed(),
               MISSED_MAX, (unsigned)lost_after_s);
}
SHELL_CMD_EXPORT_ALIAS(cmd_presence, presence, device ID and the last server check-in [now]);

/* as the triggers do (a test's switch without stopping the server) */
static void cmd_switch_to_setup(int argc, char **argv)
{
    /* guard: as the boot guard's last start does it (tests/test121: on the bench the starts without a check-in
     * count three failed contacts first, which is the other rule, "lost") */
    if (argc > 1 && (!strcmp(argv[1], "lost") || !strcmp(argv[1], "unused") || !strcmp(argv[1], "guard")))
        switch_to_setup(argv[1]);
    else
        printf("switch_to_setup: lost | unused | guard\r\n");
}
SHELL_CMD_EXPORT_ALIAS(cmd_switch_to_setup, switch_to_setup, to the setup firmware as on a lost server or no user left or the boot guard [lost | unused | guard]);

static void cmd_wifi(int argc, char **argv)
{
    if (argc > 1 && (!strcmp(argv[1], "off") || !strcmp(argv[1], "on")))
        radio_off = !strcmp(argv[1], "off");
    printf("wifi: %s\r\n", radio_off ? "off (contacts fail as out of range until wifi on or a reset)" : "on");
}
SHELL_CMD_EXPORT_ALIAS(cmd_wifi, wifi, the radio for the check-ins: off as out of range or on [off | on]);

#include "ota.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "bflb_flash.h"
#include "bflb_mtimer.h"
#include "easyflash.h"

#include "api.h"
#include "evlog.h"
#include "flash_sha.h"
#include "wifi_check.h"

struct dl {
    uint32_t size, off, erased;
};

static bool env_present(const char *key)
{
    char c;
    size_t n = 0;
    (void)ef_get_env_blob(key, &c, 1, &n);
    return n > 0;
}

bool ota_main_ok(void)
{
    return env_present(OTA_ENV_SHA) && !env_present(OTA_ENV_BROKEN);
}

void ota_guard(void)
{
    if (ef_set_env_blob(OTA_ENV_BROKEN, "1", 1) != EF_NO_ERR)
        printf("ota: %s not stored\r\n", OTA_ENV_BROKEN);
    printf("ota: the main firmware never reached a check-in: kept out until a new version is offered\r\n");
}

/* slot 0 carries "feeder-build main <ver>" (crash_rec_build, a NUL-terminated array) somewhere: matched with its NUL,
 * else "...g<hash>" would match "...g<hash>-dirty-<time>" (the bench, 2026-12-16) */
static bool slot0_has(const char *tag)
{
    static uint8_t buf[4096 + 72];
    size_t t = strlen(tag) + 1, keep = 0;
    if (t < 2 || t > 72)
        return false;
    for (uint32_t off = 0; off < OTA_SLOT0_LEN; off += 4096) {
        if (bflb_flash_read(OTA_SLOT0 + off, buf + keep, 4096) != 0)
            return false;
        size_t n = keep + 4096;
        for (size_t i = 0; i + t <= n; i++)
            if (buf[i] == (uint8_t)tag[0] && memcmp(buf + i, tag, t) == 0)
                return true;
        keep = t - 1;
        memmove(buf, buf + n - keep, keep);
    }
    return false;
}

/* the form's main= (api.c): the version slot 0 holds, "none" without one. The keys say it; once per start slot 0 is
 * read for that version's build tag too: a slot 0 written past the keys (a `make usb` that stopped before
 * tools/main_keys.py) made the main firmware go to setup for the server's image and setup straight back, as main= named
 * that image, ~12 switches in 24 s on the bench (2026-12-16). Not there: the keys go, main=none, the server offers. */
const char *api_main_version(void)
{
    static char ver[48];
    static bool checked;
    size_t n = 0;
    (void)ef_get_env_blob(OTA_ENV_VER, ver, sizeof(ver) - 1, &n);
    ver[n < sizeof(ver) ? n : sizeof(ver) - 1] = 0;
    if (n && !checked) {
        char tag[72];             /* "feeder-build main " + a version of up to 47 + NUL */
        snprintf(tag, sizeof(tag), "feeder-build main %s", ver);
        uint64_t t0 = bflb_mtimer_get_time_ms();
        bool there = slot0_has(tag);
        checked = true;
        printf("ota: slot 0 %s main %s (read in %lu ms)\r\n", there ? "holds" : "does NOT hold", ver,
               (unsigned long)(bflb_mtimer_get_time_ms() - t0));
        if (!there) {
            (void)ef_del_env(OTA_ENV_VER);
            (void)ef_del_env(OTA_ENV_SHA);
            n = 0;
        }
    }
    return n ? ver : "none";
}

static void no_progress(enum wifi_check_state st, uint16_t detail)
{
    (void)st;
    (void)detail;
}

/* the download into slot 0: each sector erased as the image reaches it, never past the offered length */
static bool flash_chunk(const uint8_t *data, size_t n, void *arg)
{
    struct dl *d = arg;
    if (n > d->size - d->off) {
        printf("ota: the download is longer than offered (%lu B)\r\n", (unsigned long)d->size);
        return false;
    }
    while (d->erased < d->off + n) {
        if (bflb_flash_erase(OTA_SLOT0 + d->erased, OTA_SECTOR) != 0)
            return false;
        d->erased += OTA_SECTOR;
    }
    if (bflb_flash_write(OTA_SLOT0 + d->off, (uint8_t *)data, n) != 0)
        return false;
    d->off += n;
    return true;
}

static enum ota_result failed(const char *why, uint32_t got)
{
    printf("ota: %s: setup stays, the next check-in tries again\r\n", why);
    evlog_add(EV_OTA, -1, got);
    return OTA_FAILED;
}

enum ota_result ota_fetch(const char *body, const char *ssid, size_t ssid_len, const char *psk, size_t psk_len)
{
    char ver[48], sha[65], got[65];
    long size = api_answer_num(body, "main_size");

    if (!api_answer_str(body, "main", ver, sizeof(ver)))
        return OTA_NONE;
    if (ota_main_ok() && strcmp(ver, api_main_version()) == 0)
        return OTA_NONE;                     /* slot 0 holds it already */
    if (!api_answer_str(body, "main_sha", sha, sizeof(sha)) || strlen(sha) != 64 || size <= 0 ||
        size > OTA_SLOT0_LEN) {
        printf("ota: main firmware %s offered, but its sha or size (%ld B, slot 0 %u B) is not usable\r\n", ver, size,
               OTA_SLOT0_LEN);
        return OTA_FAILED;
    }
    /* slot 0 is no longer what main_ver / main_sha say from the first erase on: main=none until the new one checked */
    if (ef_set_env_blob(OTA_ENV_BROKEN, "1", 1) != EF_NO_ERR || ef_del_env(OTA_ENV_VER) != EF_NO_ERR ||
        ef_del_env(OTA_ENV_SHA) != EF_NO_ERR)
        return failed("the keys not changed before the erase: nothing written", 0);
    printf("ota: main firmware %s (%ld B) into slot 0\r\n", ver, size);
    evlog_add(EV_OTA, 1, (unsigned)size);
    struct dl d = { (uint32_t)size, 0, 0 };
    struct wifi_check_target t = { api_host(), api_port(), API_MAIN_IMAGE_PATH, 200, NULL, 0, false, NULL, NULL, flash_chunk, &d };
    uint16_t detail = 0;
    uint64_t t0 = bflb_mtimer_get_time_ms();
    enum wifi_check_state st = wifi_check_run(ssid, ssid_len, psk, psk_len, &t, NULL, no_progress, &detail);
    uint32_t ms = (uint32_t)(bflb_mtimer_get_time_ms() - t0);
    if (st != WIFI_CHK_INTERNET || d.off != d.size) {
        printf("ota: download state 0x%02x detail %u, %lu of %lu B in %lu ms\r\n", st, detail, (unsigned long)d.off,
               (unsigned long)d.size, (unsigned long)ms);
        return failed("download failed", d.off);
    }
    uint64_t t1 = bflb_mtimer_get_time_ms();
    flash_sha256(OTA_SLOT0, d.size, got);
    if (strcmp(got, sha) != 0) {
        printf("ota: slot 0's SHA-256 %.16s... is not the offered %.16s...\r\n", got, sha);
        return failed("checksum", d.off);
    }
    printf("ota: %lu B in %lu ms, SHA-256 read back in %lu ms\r\n", (unsigned long)d.size, (unsigned long)ms,
           (unsigned long)(bflb_mtimer_get_time_ms() - t1));
    if (ef_set_env_blob(OTA_ENV_VER, ver, strlen(ver)) != EF_NO_ERR ||
        ef_set_env_blob(OTA_ENV_SHA, sha, 64) != EF_NO_ERR || ef_del_env(OTA_ENV_BROKEN) != EF_NO_ERR)
        return failed("the keys not stored", d.off);
    evlog_add(EV_OTA, 0, d.size);
    return OTA_DONE;
}

#ifdef CONFIG_SHELL
#include "shell.h"

/* `ota`: what slot 0 holds by the keys */
static void cmd_ota(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    char sha[65] = { 0 };
    (void)ef_get_env_blob(OTA_ENV_SHA, sha, 64, NULL);
    printf("ota: main %s, sha %.16s%s, %s\r\n", api_main_version(), sha[0] ? sha : "none", sha[0] ? "..." : "",
           env_present(OTA_ENV_BROKEN) ? "broken (no switch)" : ota_main_ok() ? "ok (the switch allowed)" : "none");
}
SHELL_CMD_EXPORT_ALIAS(cmd_ota, ota, the main firmware in slot 0: version and state);
#endif

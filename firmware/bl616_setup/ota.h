#pragma once

#include <stdbool.h>
#include <stddef.h>

/* The main firmware's OTA, done by the setup firmware (SOFTWARE.md "Check-in and OTA"): it runs from slot 1, so it
 * writes the offered image straight into slot 0. Kept in the key-value store:
 *   main_ver     the version slot 0 holds (the form's main=; "none" without it)
 *   main_sha     its SHA-256 (64 lower-case hex digits)
 *   main_broken  slot 0 must not start: set before the first erase (a half-written slot), or after the main firmware
 *                sent the board back with setup_why=guard (it never reached a check-in; main_ver kept, so the server
 *                offers only a different version) */
#define OTA_ENV_VER     "main_ver"
#define OTA_ENV_SHA     "main_sha"
#define OTA_ENV_BROKEN  "main_broken"

#define OTA_SLOT0       0x10000         /* the partition table's FW, address 0 */
#define OTA_SLOT0_LEN   0x200000
#define OTA_SECTOR      4096

/* slot 0 may start: main_sha stored and main_broken absent */
bool ota_main_ok(void);
/* the main firmware sent the board back after three starts without a check-in: main_broken set */
void ota_guard(void);

enum ota_result {
    OTA_NONE,           /* no offer in the answer (or one for the version slot 0 already holds) */
    OTA_DONE,           /* slot 0 written, read back, its keys stored: switch to it */
    OTA_FAILED,         /* refused or failed: main_broken stays, main=none, the next check-in is offered it again */
};
/* the check-in answer's offer ("main", "main_sha", "main_size") downloaded from GET /v1/images/bl616_main into slot 0
 * over the stored network (ssid/psk): each sector erased as the download reaches it, the SHA-256 read back. Blocks
 * (a download is ~1 MB): from switch_to_main.c's task */
enum ota_result ota_fetch(const char *body, const char *ssid, size_t ssid_len, const char *psk, size_t psk_len);

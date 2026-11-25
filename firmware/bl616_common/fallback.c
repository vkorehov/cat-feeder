#include "fallback.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "shell.h"

#include "rtc_clock.h"

#define MAGIC 0x31424c46u                    /* "FLB1" */

static struct {
    uint32_t magic, fed_rtc_s;
} rec __attribute__((section(".hbn_noinit.fallback")));
static uint32_t period = FALLBACK_FEED_S;    /* `fallback period <s>`: tests only, gone with a reset */

void fallback_fed(void)
{
    rec.fed_rtc_s = rtc_clock_s();
    rec.magic = MAGIC;
}

void fallback_lost(void)
{
    if (rec.magic != MAGIC)
        fallback_fed();
}

uint32_t fallback_left_s(void)
{
    if (rec.magic != MAGIC)
        fallback_fed();
    uint32_t since = rtc_clock_s() - rec.fed_rtc_s;
    return since >= period ? 0 : period - since;
}

static void cmd_fallback(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "period")) {
        uint32_t s = (uint32_t)strtoul(argv[2], NULL, 10);
        if (s < 10) {
            printf("fallback: period at least 10 s\r\n");
            return;
        }
        period = s;
    }
    uint32_t left = fallback_left_s();
    printf("fallback: last feeding %lu s ago, next in %lu s (period %lu s%s)\r\n",
           (unsigned long)(rtc_clock_s() - rec.fed_rtc_s), (unsigned long)left, (unsigned long)period,
           period == FALLBACK_FEED_S ? "" : ", test override until a reset");
}
SHELL_CMD_EXPORT_ALIAS(cmd_fallback, fallback, the fallback feeding while the server is lost [period s]);

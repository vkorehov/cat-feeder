#include "setup_port.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "easyflash.h"

#include "device_id.h"
#include "feeder_version.h"
#include "metrics.h"
#include "usb_console2.h"

#define PIN_TRIES 5
#define LINE_CAP  160                        /* "SSID " + 64 hex, "PSK " + 126 hex, "SERVER " + 138 hex: the longest lines */

static char line[LINE_CAP];
static unsigned len;
static bool overlong, authed;
static unsigned wrong;

void setup_port_reset(void)
{
    len = 0;
    overlong = authed = false;
    wrong = 0;
}

bool setup_port_authed(void)
{
    return authed;
}

void setup_port_answer(const char *s)
{
    (void)usb_setup_write(s, strlen(s));
    (void)usb_setup_write("\r\n", 2);
}

int setup_port_pin(void)
{
    char v[7];
    size_t saved = 0;
    size_t n = ef_get_env_blob("pair_pin", v, sizeof(v) - 1, &saved);
    if (saved != 6 || n != 6)
        return -1;
    v[6] = 0;
    for (int i = 0; i < 6; i++)
        if (v[i] < '0' || v[i] > '9')
            return -1;
    return atoi(v);
}

static void one_line(char *l)
{
    char *arg = strchr(l, ' ');
    if (arg)
        *arg++ = 0;
    else
        arg = l + strlen(l);

    if (!strcmp(l, "ID")) {
        char s[64];
        size_t saved = 0;
        (void)ef_get_env_blob("wifi_ssid", NULL, 0, &saved);   /* only the length: 0 when none is stored */
        snprintf(s, sizeof(s), "ID %s %d %d %d " FEEDER_IMAGE, device_id(), saved ? 1 : 0, metrics_bat_mv(),
                 metrics_usb_power() ? 1 : 0);
        setup_port_answer(s);
        return;
    }
    if (!strcmp(l, "PIN")) {
        int pin = setup_port_pin();
        if (wrong >= PIN_TRIES) {
            setup_port_answer("ERR LOCKED");
        } else if (pin >= 0 && strlen(arg) == 6 && strspn(arg, "0123456789") == 6 && atoi(arg) == pin) {
            authed = true;
            wrong = 0;
            printf("usb_setup: phone authenticated\r\n");
            setup_port_answer("OK");
        } else {
            wrong++;
            printf("usb_setup: wrong PIN (%u of %u)\r\n", wrong, PIN_TRIES);
            setup_port_answer(wrong >= PIN_TRIES ? "ERR LOCKED" : "ERR PIN");
        }
        return;
    }
    if (!authed) {
        setup_port_answer("ERR AUTH");
        return;
    }
    setup_port_line(l, arg);
}

void setup_port_rx(const uint8_t *data, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) {
        char c = (char)data[i];
        if (c == '\r' || c == '\n') {
            if (overlong)
                setup_port_answer("ERR CMD");
            else if (len) {
                line[len] = 0;
                one_line(line);
            }
            memset(line, 0, sizeof(line));   /* a passphrase's bytes do not stay in RAM */
            len = 0;
            overlong = false;
        } else if (len + 1 < LINE_CAP) {
            line[len++] = c;
        } else {
            overlong = true;
        }
    }
}

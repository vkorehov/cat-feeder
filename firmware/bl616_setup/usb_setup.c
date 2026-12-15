/*
 * Setup over the USB cable (DESIGN.md 3.4a, tests/test019, test104): the setup firmware's lines on the USB device's
 * port 1 after `ID` and `PIN` (setup_port.c); the provisioning the same
 * as over BLE (provision.c):
 *
 *   SSID <hex>               -> OK | ERR SSID      (hex: any byte, nothing escaped)
 *   PSK <hex>                -> OK | ERR PSK       (empty = an open network)
 *   SERVER <hex>             -> OK | ERR SERVER    (optional: the server's "host[:port]", api.h; without it the
 *                                                   stored address stays)
 *   COMMIT <1|2> <attempt>   -> OK | ERR COMMIT    (1 check then store, 2 store as is)
 *   STATUS                   -> STATUS <state> <detail> <attempt>   (also sent by itself on every change)
 *   SETUP                    -> OK                 (the board is in the setup firmware already; the main firmware
 *                                                   switches here on it)
 *   anything else            -> ERR CMD
 *
 * STATUS lines are pushed whenever the state changes, also in the middle of a command: after COMMIT the first STATUS
 * comes before its OK. A reader takes STATUS by its keyword, never as the reply to its last
 * command. The lines carry the credentials: nothing here prints a line. After SAVED the check-in and the switch follow
 * as after a BLE setup (switch_to_main.c).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "api.h"
#include "provision.h"
#include "setup_port.h"

static void status_line(const uint8_t st[PROVISION_STATUS_LEN])
{
    char s[48];
    uint32_t a = st[3] | st[4] << 8 | st[5] << 16 | (uint32_t)st[6] << 24;
    snprintf(s, sizeof(s), "STATUS %u %u %lu", st[0], st[1] | st[2] << 8, (unsigned long)a);
    setup_port_answer(s);
}

/* provision.c's listener: every change to an authenticated cable session (dropped while no host is attached) */
static void status_changed(const uint8_t st[PROVISION_STATUS_LEN])
{
    if (setup_port_authed())
        status_line(st);
}

static int hexval(char c)
{
    return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

/* hex -> bytes in out (cap); the length, or -1: odd, not hex or too long */
static int unhex(const char *h, char *out, size_t cap)
{
    size_t n = strlen(h);
    if (n % 2 || n / 2 > cap)
        return -1;
    for (size_t i = 0; i < n / 2; i++) {
        int a = hexval(h[2 * i]), b = hexval(h[2 * i + 1]);
        if (a < 0 || b < 0)
            return -1;
        out[i] = (char)(a << 4 | b);
    }
    return (int)(n / 2);
}

void setup_port_line(const char *cmd, char *arg)
{
    static bool listening;
    if (!listening) {
        provision_on_status(status_changed);
        listening = true;
    }
    char buf[API_ADDR_CAP];
    int n;
    if (!strcmp(cmd, "SSID")) {
        n = unhex(arg, buf, 32);
        setup_port_answer(n > 0 && !provision_ssid(buf, (size_t)n) ? "OK" : "ERR SSID");
    } else if (!strcmp(cmd, "PSK")) {
        n = unhex(arg, buf, 63);
        setup_port_answer(n >= 0 && !provision_psk(buf, (size_t)n) ? "OK" : "ERR PSK");
    } else if (!strcmp(cmd, "SERVER")) {
        n = unhex(arg, buf, API_ADDR_CAP - 1);
        setup_port_answer(n > 0 && !provision_server(buf, (size_t)n) ? "OK" : "ERR SERVER");
    } else if (!strcmp(cmd, "COMMIT")) {
        char *end;
        unsigned long c = strtoul(arg, &end, 10), id = strtoul(end, NULL, 10);
        setup_port_answer(!provision_commit((uint8_t)c, (uint32_t)id) ? "OK" : "ERR COMMIT");
    } else if (!strcmp(cmd, "STATUS")) {
        uint8_t st[PROVISION_STATUS_LEN];
        provision_status(st);
        status_line(st);
    } else if (!strcmp(cmd, "SETUP")) {
        setup_port_answer("OK");
    } else {
        setup_port_answer("ERR CMD");
    }
    memset(buf, 0, sizeof(buf));
}

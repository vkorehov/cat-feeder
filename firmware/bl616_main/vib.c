/*
 * The vibration motor (VIBRATOR_ON, IO30; tests/test012): console `vib` (the state), `vib on`, `vib off`, `vib pulse
 * <ms>`. Every on ends by itself after VIB_MAX_MS with `vib: off (limit)`, so a lost console never leaves it running;
 * a pulse ends after its ms with `vib: off`. The feeding cycle switches it itself (feed.c).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "timers.h"
#include "bflb_gpio.h"
#include "shell.h"

#include "board_pins.h"
#include "vib.h"

#define VIB_MAX_MS 30000

static TimerHandle_t limit;
static volatile bool on, pulse;

static void set(bool v)
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    if (v)
        bflb_gpio_set(gpio, PIN_VIBRATOR_ON);
    else
        bflb_gpio_reset(gpio, PIN_VIBRATOR_ON);
    on = v;
}

bool vib_running(void)
{
    return on;
}

static void timed_off(TimerHandle_t t)
{
    (void)t;
    set(false);
    printf("vib: off%s\r\n", pulse ? "" : " (limit)");
}

static void cmd_vib(int argc, char **argv)
{
    if (!limit && (limit = xTimerCreate("vib", pdMS_TO_TICKS(VIB_MAX_MS), pdFALSE, NULL, timed_off)) == NULL)
        vAssertCalled();
    if (argc > 1 && !strcmp(argv[1], "off")) {
        (void)xTimerStop(limit, 0);
        set(false);
        printf("vib: off\r\n");
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "on")) {
        pulse = false;
        set(true);
        if (xTimerChangePeriod(limit, pdMS_TO_TICKS(VIB_MAX_MS), 0) != pdPASS)
            vAssertCalled();
        printf("vib: on (off by itself after %d ms)\r\n", VIB_MAX_MS);
        return;
    }
    if (argc > 2 && !strcmp(argv[1], "pulse")) {
        long ms = strtol(argv[2], NULL, 10);
        if (ms < 1 || ms > VIB_MAX_MS) {
            printf("vib: pulse 1..%d ms\r\n", VIB_MAX_MS);
            return;
        }
        pulse = true;
        set(true);
        if (xTimerChangePeriod(limit, pdMS_TO_TICKS(ms), 0) != pdPASS)
            vAssertCalled();
        printf("vib: pulse %ld ms\r\n", ms);
        return;
    }
    printf("vib: %s\r\n", on ? "on" : "off");
}
SHELL_CMD_EXPORT_ALIAS(cmd_vib, vib, the vibration motor IO30: on / off / pulse ms (on ends by itself after 30 s));

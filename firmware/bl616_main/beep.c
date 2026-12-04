/*
 * The piezo, the red LED and the failed feeding's alarm (beep.h; DESIGN.md 9.2): two rhythms, the failure wins over
 * empty -
 *   failed (stall, home, nofood, battery, noreport): LED fast 100 ms on / 150 ms off, beep 3 x 200 ms;
 *   empty (out of granules):                         LED slow 200 ms on / 1800 ms off, beep 1 x 800 ms.
 * The beeps at once and every period; the LED on USB power all the time, on the cell for a 10 s burst after each beep
 * (the board stays awake for it) and for as long as any other wake lasts (a flash at each check-in). No alarm: the LED off. `led: fast|slow|off` on each change. The square wave on IO22 is timer1's compare interrupt toggling the
 * pin (timer0 is the motor's), so a tone keeps its pitch whatever the tasks do; it ends by itself. Console:
 *   buzz [hz] [ms]       a tone (default 4000 Hz, 200 ms; 100..10000 Hz, at most 5000 ms): `buzz: <hz> Hz <ms> ms`
 *   beep                 the alarm's state and the next beep
 *   beep period <s>      the period, RAM only (tests: a reset restores BEEP_PERIOD_S)
 */
#include "beep.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "bflb_clock.h"
#include "bflb_gpio.h"
#include "bflb_irq.h"
#include "bflb_timer.h"
#include "shell.h"

#include "board_pins.h"
#include "metrics.h"
#include "rtc_clock.h"

#define MAGIC        0x31504542u    /* "BEP1" */
#define LED_BURST_S  10             /* on the cell: the LED after each beep */
#define KIND_FAILED  1
#define KIND_EMPTY   2
#define TONE_HZ      4000
#define TONE_MAX_MS  5000

/* main firmware only, after the shared records; kept through resets (an open alarm must not end with a reset) */
static struct {
    uint32_t magic, open, next_s;    /* open: KIND_FAILED or KIND_EMPTY, 0 closed */
} st __attribute__((section(".hbn_noinit.zzbeep")));
static volatile uint32_t burst_until;   /* RTC s: the LED's burst on the cell */
static uint32_t period = BEEP_PERIOD_S;
static struct bflb_device_s *gpio, *timer;
static volatile uint32_t toggles;
static volatile bool level, sounding;
static TaskHandle_t task, tone_waiter;

/* `led on|off|fast|slow` holds the LED for a test (tests/test004); LED_AUTO: the alarm decides. A reset ends it */
#define LED_AUTO 0xffu
#define LED_ON   3u
static volatile uint32_t led_hold = LED_AUTO;

static void tone_isr(int irq, void *arg)
{
    (void)irq;
    (void)arg;
    if (!bflb_timer_get_compint_status(timer, TIMER_COMP_ID_0))
        return;
    bflb_timer_compint_clear(timer, TIMER_COMP_ID_0);
    level = !level;
    if (level)
        bflb_gpio_set(gpio, PIN_BUZZ);
    else
        bflb_gpio_reset(gpio, PIN_BUZZ);
    if (toggles && --toggles == 0) {
        bflb_timer_stop(timer);
        bflb_gpio_reset(gpio, PIN_BUZZ);
        BaseType_t woken = pdFALSE;
        vTaskNotifyGiveFromISR(tone_waiter, &woken);
        portYIELD_FROM_ISR(woken);
    }
}

static void init(void)
{
    if (timer)
        return;
    gpio = bflb_device_get_by_name("gpio");
    timer = bflb_device_get_by_name("timer1");
    PERIPHERAL_CLOCK_TIMER0_1_WDG_ENABLE();
    struct bflb_timer_config_s cfg = {
        .counter_mode = TIMER_COUNTER_MODE_PROLOAD,
        .clock_source = TIMER_CLKSRC_XTAL,
        .clock_div = 39,                              /* 1 MHz */
        .trigger_comp_id = TIMER_COMP_ID_0,
        .comp0_val = 0xFFFFFFFF,
        .comp1_val = 0xFFFFFFFF,
        .comp2_val = 0xFFFFFFFF,
        .preload_val = 0,
    };
    bflb_timer_init(timer, &cfg);
    bflb_irq_attach(timer->irq_num, tone_isr, NULL);
    bflb_irq_enable(timer->irq_num);
}

/* one tone, blocking for its length; the pin low after it */
static void tone(uint32_t hz, uint32_t ms)
{
    init();
    sounding = true;
    tone_waiter = xTaskGetCurrentTaskHandle();
    (void)ulTaskNotifyTake(pdTRUE, 0);
    level = false;
    toggles = 2 * hz * ms / 1000;
    bflb_timer_set_compvalue(timer, TIMER_COMP_ID_0, 500000 / hz);   /* half a period, us */
    bflb_timer_start(timer);
    (void)ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(ms + 100));
    bflb_timer_stop(timer);
    bflb_gpio_reset(gpio, PIN_BUZZ);
    sounding = false;
}

static bool open_now(void)
{
    return st.magic == MAGIC && st.open;
}

bool beep_due(uint32_t *rtc_s)
{
    if (!open_now())
        return false;
    *rtc_s = st.next_s;
    return true;
}

bool beep_busy(void)
{
    return sounding || (led_hold != LED_AUTO && led_hold != 0) || (open_now() && (int32_t)(burst_until - rtc_clock_s()) > 0);
}

static void set_open(uint32_t kind)
{
    st.magic = MAGIC;
    st.open = kind;
    st.next_s = rtc_clock_s();                /* open: the first beeps at once */
    if (task)
        xTaskNotifyGive(task);
}

void beep_feeding(const char *result)
{
    if (!strcmp(result, "ok") || !strcmp(result, "over")) {   /* fed (too much is told in the report only) */
        if (open_now()) {
            printf("beep: closed (an OK feeding)\r\n");
            set_open(0);
        }
        return;
    }
    uint32_t kind = strcmp(result, "empty") ? KIND_FAILED : KIND_EMPTY;
    if (open_now() && st.open == KIND_FAILED)
        kind = KIND_FAILED;                   /* the failure wins over empty */
    set_open(kind);
}

void beep_closed(void)
{
    if (!open_now())
        return;
    printf("beep: closed (the server's alarm 0)\r\n");
    set_open(0);
}

static void beep_task(void *arg)
{
    (void)arg;
    for (;;) {
        uint32_t due;
        if (!beep_due(&due)) {
            (void)ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
            continue;
        }
        int32_t left = (int32_t)(due - rtc_clock_s());
        if (left > 0) {
            (void)ulTaskNotifyTake(pdTRUE, (TickType_t)left * configTICK_RATE_HZ);
            continue;                        /* looked at again: closed meanwhile, or due now */
        }
        bool failed = st.open == KIND_FAILED;
        int n = failed ? 3 : 1, ms = failed ? 200 : 800;
        printf("buzz: %d x %d ms at %d Hz (%s)\r\n", n, ms, TONE_HZ, failed ? "a failed feeding" : "out of granules");
        burst_until = rtc_clock_s() + LED_BURST_S;
        for (int i = 0; i < n; i++) {
            tone(TONE_HZ, (uint32_t)ms);
            if (i + 1 < n)
                vTaskDelay(pdMS_TO_TICKS(ms));
        }
        st.next_s = rtc_clock_s() + period;
    }
}

/* the red LED's rhythm now: 0 off, KIND_FAILED fast, KIND_EMPTY slow, LED_ON held on (only by `led on`) */
static uint32_t led_kind(void)
{
    if (led_hold != LED_AUTO)
        return led_hold;
    if (!open_now())
        return 0;
    /* on the cell too, whenever the board is awake: the 10 s burst after a beep (beep_busy() keeps it awake for that)
     * and every other wake while the alarm is open - the check-ins come every 15-20 s then, each shows at least the
     * rhythm's first flash at no extra awake time (user 2026-12-03: an `empty` alarm on the cell looked dead between
     * the 5 min beeps) */
    return st.open;
}

static const char *const led_name[] = { "off", "fast", "slow", "on" };

static void led_task(void *arg)
{
    (void)arg;
    uint32_t shown = 0;
    for (uint32_t t = 0;; t += 50) {
        uint32_t k = led_kind();
        if (k != shown) {
            printf("led: %s\r\n", led_name[k]);
            shown = k;
            t = 0;
        }
        uint32_t on = k == KIND_FAILED ? 100 : 200, cycle = k == KIND_FAILED ? 250 : 2000;
        if (k == LED_ON || (k && t % cycle < on))
            bflb_gpio_set(gpio, PIN_RED_LED);
        else
            bflb_gpio_reset(gpio, PIN_RED_LED);
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

void beep_start(void)
{
    init();
    if (xTaskCreate(beep_task, "beep", 512, NULL, 4, &task) != pdPASS ||
        xTaskCreate(led_task, "led", 512, NULL, 2, NULL) != pdPASS)
        vAssertCalled();
}

static void cmd_buzz(int argc, char **argv)
{
    long hz = argc > 1 ? strtol(argv[1], NULL, 10) : TONE_HZ;
    long ms = argc > 2 ? strtol(argv[2], NULL, 10) : 200;
    if (hz < 100 || hz > 10000 || ms < 1 || ms > TONE_MAX_MS) {
        printf("buzz: [hz 100..10000] [ms 1..%d]\r\n", TONE_MAX_MS);
        return;
    }
    printf("buzz: %ld Hz %ld ms\r\n", hz, ms);
    tone((uint32_t)hz, (uint32_t)ms);
}
SHELL_CMD_EXPORT_ALIAS(cmd_buzz, buzz, the piezo IO22: a tone [hz] [ms]);

static void cmd_beep(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "period")) {
        long s = strtol(argv[2], NULL, 10);
        if (s < 5) {
            printf("beep: period at least 5 s\r\n");
            return;
        }
        period = (uint32_t)s;
    }
    uint32_t due;
    if (beep_due(&due)) {
        int32_t left = (int32_t)(due - rtc_clock_s());
        printf("beep: open (%s), next in %ld s (period %lu s%s)\r\n",
               st.open == KIND_FAILED ? "a failed feeding" : "out of granules", (long)(left > 0 ? left : 0), (unsigned long)period,
               period == BEEP_PERIOD_S ? "" : ", test override until a reset");
    } else {
        printf("beep: closed (period %lu s%s)\r\n", (unsigned long)period,
               period == BEEP_PERIOD_S ? "" : ", test override until a reset");
    }
}
SHELL_CMD_EXPORT_ALIAS(cmd_beep, beep, the failed feeding beeps: state and next [period s]);

static void cmd_led(int argc, char **argv)
{
    if (argc > 1) {
        uint32_t k = LED_AUTO;
        for (uint32_t i = 0; i < sizeof(led_name) / sizeof(led_name[0]); i++)
            if (!strcmp(argv[1], led_name[i]))
                k = i;
        if (k == LED_AUTO && strcmp(argv[1], "auto")) {
            printf("led: on | off | fast | slow | auto\r\n");
            return;
        }
        led_hold = k;
        vTaskDelay(pdMS_TO_TICKS(60));       /* led_task prints the change */
    }
    printf("led: %s (%s, alarm %s)\r\n", led_name[led_kind()], led_hold == LED_AUTO ? "auto" : "held by a command",
           open_now() ? (st.open == KIND_FAILED ? "a failed feeding" : "out of granules") : "none");
}
SHELL_CMD_EXPORT_ALIAS(cmd_led, led, the red LED: state [on | off | fast | slow: hold it | auto: the alarm decides]);

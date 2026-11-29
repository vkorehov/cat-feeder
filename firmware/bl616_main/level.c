#include "level.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "timers.h"
#include "bflb_adc.h"
#include "bflb_clock.h"
#include "bflb_gpio.h"
#include "bflb_mtimer.h"
#include "shell.h"

#include "board_pins.h"
#include "metrics.h"

#define SAMPLES  64
#define SKIP     6                          /* the SDK's first results after a start are stale */
#define SETTLE_US 500                       /* the phototransistors after LEVEL_ON (microseconds; to confirm, test011) */

/* LEVEL0..3: IO27 ADC 10, IO20 ADC 0, IO14 ADC 4, IO13 ADC 5 (the SDK's board_adc_gpio_init()) */
static const uint8_t pin[LEVEL_BEAMS] = { PIN_LEVEL0, PIN_LEVEL1, PIN_LEVEL2, PIN_LEVEL3 };
static const uint8_t chan[LEVEL_BEAMS] = { ADC_CHANNEL_10, ADC_CHANNEL_0, ADC_CHANNEL_4, ADC_CHANNEL_5 };
static bool held;

static int mean_mv(struct bflb_device_s *adc, int ch_no, int samples)
{
    struct bflb_adc_config_s cfg = {
        .clk_div = ADC_CLK_DIV_32, .scan_conv_mode = false, .continuous_conv_mode = true,
        .differential_mode = false, .resolution = ADC_RESOLUTION_16B, .vref = ADC_VREF_3P2V,
    };
    struct bflb_adc_channel_s ch = { .pos_chan = ch_no, .neg_chan = ADC_CHANNEL_GND };
    bflb_adc_init(adc, &cfg);
    bflb_adc_channel_config(adc, &ch, 1);
    bflb_adc_start_conversion(adc);
    int64_t sum = 0;
    int got = 0;
    for (int i = 0, waited = 0; got < samples && waited < 20000;) {
        if (bflb_adc_get_count(adc) == 0) {
            bflb_mtimer_delay_us(10);
            waited++;
            continue;
        }
        uint32_t raw = bflb_adc_read_raw(adc);
        if (i++ < SKIP)
            continue;
        struct bflb_adc_result_s r;
        bflb_adc_parse_result(adc, &raw, &r, 1);
        sum += r.millivolt;
        got++;
    }
    bflb_adc_stop_conversion(adc);
    bflb_adc_deinit(adc);
    return got ? (int)(sum / got) : -1;
}

static void read_all(int mv[LEVEL_BEAMS])
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    struct bflb_device_s *adc = bflb_device_get_by_name("adc");
    PERIPHERAL_CLOCK_ADC_DAC_ENABLE();
    for (int i = 0; i < LEVEL_BEAMS; i++)
        bflb_gpio_init(gpio, pin[i], GPIO_ANALOG | GPIO_SMT_EN | GPIO_DRV_0);
    for (int i = 0; i < LEVEL_BEAMS; i++)
        mv[i] = mean_mv(adc, chan[i], SAMPLES);
}

void level_emitters(bool on)
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    held = on;
    if (on) {
        bflb_gpio_set(gpio, PIN_LEVEL_ON);
        bflb_mtimer_delay_us(SETTLE_US);
    } else {
        bflb_gpio_reset(gpio, PIN_LEVEL_ON);
    }
}

/* 8 conversions after the stale ones: ~7 ms instead of a full read's ~115 ms; the beams read ~60 mV free and ~3 V
 * blocked against the 1.2 V threshold (tests/test010), so the mean of 8 decides safely */
#define FAST_SAMPLES 8

bool level_beam_blocked(int beam)
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    metrics_adc_take();
    PERIPHERAL_CLOCK_ADC_DAC_ENABLE();
    bflb_gpio_init(gpio, pin[beam], GPIO_ANALOG | GPIO_SMT_EN | GPIO_DRV_0);
    int mv = mean_mv(bflb_device_get_by_name("adc"), chan[beam], FAST_SAMPLES);
    metrics_adc_give();
    return mv > LEVEL_THRESHOLD_MV;
}

void level_read(struct level *l)
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    metrics_adc_take();
    if (!held) {
        bflb_gpio_set(gpio, PIN_LEVEL_ON);
        bflb_mtimer_delay_us(SETTLE_US);
    }
    read_all(l->lit_mv);
    if (!held)
        bflb_gpio_reset(gpio, PIN_LEVEL_ON);   /* the emitters only on for a read (~65 mA) */
    metrics_adc_give();
    l->blocked = 0;
    for (int i = 0; i < LEVEL_BEAMS; i++)
        if (l->lit_mv[i] > LEVEL_THRESHOLD_MV)
            l->blocked |= (uint8_t)(1u << i);
}

#define EMIT_MAX_MS 60000                   /* `level on`: the four IR LEDs (~65 mA) off by themselves after this */
static TimerHandle_t emit_limit;

static void emit_timed_off(TimerHandle_t t)
{
    (void)t;
    level_emitters(false);
    printf("level: emitters off (limit)\r\n");
}

/* `level`: ambient (emitters off) and lit per beam, the decision and the read's time; `level raw [n]`: n lit reads;
 * `level on|off`: the emitters held on for a look with a camera (tests/test010), off by themselves after EMIT_MAX_MS */
static void cmd_level(int argc, char **argv)
{
    struct level l;
    if (argc > 1 && (!strcmp(argv[1], "on") || !strcmp(argv[1], "off"))) {
        bool on = argv[1][1] == 'n';
        if (!emit_limit && (emit_limit = xTimerCreate("emit", pdMS_TO_TICKS(EMIT_MAX_MS), pdFALSE, NULL,
                                                      emit_timed_off)) == NULL)
            vAssertCalled();
        if ((on ? xTimerReset(emit_limit, 0) : xTimerStop(emit_limit, 0)) != pdPASS)
            vAssertCalled();
        level_emitters(on);
        printf(on ? "level: emitters on (off by themselves after %d ms)\r\n" : "level: emitters off\r\n", EMIT_MAX_MS);
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "raw")) {
        int n = argc > 2 ? atoi(argv[2]) : 10;
        for (int k = 0; k < n && k < 600; k++) {
            level_read(&l);
            printf("level: %d %d %d %d mV, blocked %x\r\n", l.lit_mv[0], l.lit_mv[1], l.lit_mv[2], l.lit_mv[3],
                   l.blocked);
            if (k + 1 < n)
                vTaskDelay(pdMS_TO_TICKS(1000));
        }
        return;
    }
    int ambient[LEVEL_BEAMS];
    metrics_adc_take();
    read_all(ambient);
    metrics_adc_give();
    uint64_t t0 = bflb_mtimer_get_time_us();
    level_read(&l);
    uint32_t us = (uint32_t)(bflb_mtimer_get_time_us() - t0);
    for (int i = 0; i < LEVEL_BEAMS; i++)
        printf("level: LEVEL%d (%d %%) ambient %d mV, lit %d mV: %s\r\n", i, 20 + 20 * i, ambient[i], l.lit_mv[i],
               l.blocked & (1u << i) ? "blocked" : "free");
    printf("level: read in %lu us, threshold %d mV\r\n", (unsigned long)us, LEVEL_THRESHOLD_MV);
}
SHELL_CMD_EXPORT_ALIAS(cmd_level, level, the fill-level beams: ambient and lit per beam [raw n | on | off: the emitters held]);

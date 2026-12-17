#include "metrics.h"
#include "evlog.h"
#include "feeder_version.h"

#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "semphr.h"
#include <stdlib.h>

#include "bflb_adc.h"
#include "bflb_clock.h"
#include "bflb_gpio.h"
#include "bflb_mtimer.h"
#include "bl616_glb.h"
#include "shell.h"

#include "easyflash.h"

#include "board_pins.h"
#include "crash_rec.h"
#include "mem_stat.h"
#include "wifi_check.h"

#define MAGIC 0x32544d46u                    /* "FMT2": the record is set (2: hbn_wakes) */

/* at a fixed place in both firmwares: .hbn_noinit sections are sorted by name (bl616_feeder.ld.in); lost only with
 * the battery */
static struct {
    uint32_t magic;
    uint32_t boots;                          /* BL616 boots since the battery was connected */
    uint32_t fails;                          /* failed check-ins since the last good one */
    uint32_t switches, usb_wakes;            /* since the last good check-in */
    uint32_t hbn_wakes;                      /* ... HBN sleeps woken (the main firmware on the cell: not boots) */
    uint32_t checkin_s;                      /* the server's interval, 0 = none yet */
    int32_t wifi_change;                     /* the last Wi-Fi change from the server: its wifi_check state, 0 none;
                                              * until a good check-in reported it */
} rec __attribute__((section(".hbn_noinit.metrics")));

static uint8_t rst;                          /* GLB reset recorder bits of this boot (bl616_glb.h) */
static SemaphoreHandle_t adc_mu;             /* one ADC user at a time */
static StaticSemaphore_t adc_mu_buf;         /* static: metrics_boot() runs before board_init() sets up the heap */
static int tdie_x10 = -1000, vdd_mv = -1, bat_mv = -1;
static int bat_raw = -1, bat_spread = -1;   /* the last battery read: the raw mean, max - min of its samples (mV) */

static uint32_t up_s(void)
{
    return (uint32_t)(bflb_mtimer_get_time_ms() / 1000);
}

void metrics_boot(void)
{
    if (rec.magic != MAGIC) {
        memset(&rec, 0, sizeof(rec));
        rec.magic = MAGIC;
    }
    adc_mu = xSemaphoreCreateMutexStatic(&adc_mu_buf);
    rec.boots++;
    GLB_RESET_RECORD_Type r;
    if (GLB_Get_Reset_Reason(&r) == SUCCESS)
        memcpy(&rst, &r, 1);
    GLB_Clr_Reset_Reason();                  /* the next boot reads only its own cause */
    evlog_add(EV_BOOT, strcmp(FEEDER_IMAGE, "setup") == 0, rst);
}

void metrics_switch(void)
{
    rec.switches++;
}

void metrics_usb_wake(void)
{
    rec.usb_wakes++;
}

void metrics_hbn_wake(void)
{
    rec.boots--;                             /* metrics_boot() counted it: a wake from the sleep, not a boot */
    rec.hbn_wakes++;
}

uint32_t metrics_hbn_wakes(void)
{
    return rec.hbn_wakes;
}

void metrics_checkin_set(uint32_t checkin_s)
{
    if (checkin_s)
        rec.checkin_s = checkin_s;
}

uint32_t metrics_checkin_s(void)
{
    return rec.checkin_s;
}

/* one ADC conversion (the SDK's first results after a start are stale: the 6th) */
static bool adc_raw(struct bflb_device_s *adc, uint32_t *raw)
{
    bflb_adc_start_conversion(adc);
    bool got = false;
    for (int i = 0, waited = 0; !got && waited < 5000;) {
        if (bflb_adc_get_count(adc) == 0) {
            bflb_mtimer_delay_us(10);
            waited++;
            continue;
        }
        *raw = bflb_adc_read_raw(adc);
        got = i++ == 5;
    }
    bflb_adc_stop_conversion(adc);
    return got;
}

#define BAT_SAMPLES 64
#define BAT_SKIP    6                        /* the SDK's first results after a start are stale (low): dropped */

/* `bat fake <mV>` (test only, key bat_fake in flash so it holds through the HBN sleep's resets): the low-battery notice
 * of tests/test133 without a bench supply or a drained cell. Read from flash once per boot (every battery read used
 * it: each move's reads, every 250 ms), 0 = none */
#define BAT_FAKE_KEY "bat_fake"
static int32_t bat_fake;
static bool bat_fake_read;

static int32_t fake_mv(void)
{
    if (!bat_fake_read) {
        size_t n = 0;
        if (ef_get_env_blob(BAT_FAKE_KEY, &bat_fake, sizeof(bat_fake), &n) != sizeof(bat_fake))
            bat_fake = 0;
        bat_fake_read = true;
    }
    return bat_fake;
}

/* BAT_SENSE: VBAT halved by R16 / R17 (1 M / 1 M, C1 100 nF), the mean of BAT_SAMPLES conversions (DESIGN.md 7,
 * tests/test007): the 1 M source rides on C1, one conversion alone is noisy */
static void bat_read(struct bflb_device_s *adc)
{
    struct bflb_adc_config_s cfg = {
        .clk_div = ADC_CLK_DIV_32, .scan_conv_mode = false, .continuous_conv_mode = true,
        .differential_mode = false, .resolution = ADC_RESOLUTION_16B, .vref = ADC_VREF_3P2V,
    };
    struct bflb_adc_channel_s ch = { .pos_chan = ADC_CHANNEL_6, .neg_chan = ADC_CHANNEL_GND };   /* IO12 */
    bflb_gpio_init(bflb_device_get_by_name("gpio"), PIN_BAT_SENSE, GPIO_ANALOG | GPIO_SMT_EN | GPIO_DRV_0);
    bflb_adc_init(adc, &cfg);                /* calibrates once per boot (28.6 ms) */
    bflb_adc_channel_config(adc, &ch, 1);
    bflb_adc_start_conversion(adc);
    int64_t raw_sum = 0, mv_sum = 0;
    int got = 0, lo = 1 << 30, hi = -1;
    for (int i = 0, waited = 0; got < BAT_SAMPLES && waited < 20000;) {
        if (bflb_adc_get_count(adc) == 0) {
            bflb_mtimer_delay_us(10);
            waited++;
            continue;
        }
        uint32_t raw = bflb_adc_read_raw(adc);
        if (i++ < BAT_SKIP)
            continue;
        struct bflb_adc_result_s r;
        bflb_adc_parse_result(adc, &raw, &r, 1);
        raw_sum += r.value;
        mv_sum += r.millivolt;
        lo = r.millivolt < lo ? r.millivolt : lo;
        hi = r.millivolt > hi ? r.millivolt : hi;
        got++;
    }
    bflb_adc_stop_conversion(adc);
    bflb_adc_deinit(adc);
    if (got < BAT_SAMPLES) {
        bat_mv = bat_raw = bat_spread = -1;
        return;
    }
    bat_raw = (int)(raw_sum / got);
    bat_mv = (int)(2 * mv_sum / got);        /* the divider halves it */
    if (fake_mv())
        bat_mv = (int)fake_mv();
    bat_spread = 2 * (hi - lo);
}

/* one channel in mV, doubled: the chip's VBAT channel (VDD33 halved inside) */
static int halved_mv(struct bflb_device_s *adc, int chan, bool vbat)
{
    struct bflb_adc_config_s cfg = {
        .clk_div = ADC_CLK_DIV_32, .scan_conv_mode = false, .continuous_conv_mode = true,
        .differential_mode = false, .resolution = ADC_RESOLUTION_16B, .vref = ADC_VREF_3P2V,
    };
    struct bflb_adc_channel_s ch = { .pos_chan = chan, .neg_chan = ADC_CHANNEL_GND };
    bflb_adc_init(adc, &cfg);                /* calibrates once per boot (28.6 ms) */
    bflb_adc_channel_config(adc, &ch, 1);
    if (vbat)
        bflb_adc_vbat_enable(adc);
    uint32_t raw;
    int mv = -1;
    if (adc_raw(adc, &raw)) {
        struct bflb_adc_result_s r;
        bflb_adc_parse_result(adc, &raw, &r, 1);
        mv = r.millivolt * 2;
    }
    if (vbat)
        bflb_adc_vbat_disable(adc);
    bflb_adc_deinit(adc);
    return mv;
}

/* the SDK's adc_tsen example: 2.0 V reference, the internal diode */
static int die_x10(struct bflb_device_s *adc)
{
    struct bflb_adc_config_s cfg = {
        .clk_div = ADC_CLK_DIV_32, .scan_conv_mode = false, .continuous_conv_mode = true,
        .differential_mode = false, .resolution = ADC_RESOLUTION_16B, .vref = ADC_VREF_2P0V,
    };
    struct bflb_adc_channel_s ch = { .pos_chan = ADC_CHANNEL_TSEN_P, .neg_chan = ADC_CHANNEL_GND };
    bflb_adc_init(adc, &cfg);
    bflb_adc_channel_config(adc, &ch, 1);
    bflb_adc_tsen_init(adc, ADC_TSEN_MOD_INTERNAL_DIODE);
    float t = bflb_adc_tsen_get_temp(adc);
    bflb_adc_stop_conversion(adc);
    bflb_adc_deinit(adc);
    return t < -60 || t > 200 ? -1000 : (int)(t * 10);   /* -ETIMEDOUT comes back as a temperature */
}

void metrics_adc_take(void)
{
    (void)xSemaphoreTake(adc_mu, portMAX_DELAY);
}

void metrics_adc_give(void)
{
    (void)xSemaphoreGive(adc_mu);
}

void metrics_sample(void)
{
    metrics_adc_take();
    /* the setup firmware gates every clock it does not need after each PDS wake (setup_sleep.c clocks_after_wake()):
     * the ADC on again here; the next wake gates it again */
    PERIPHERAL_CLOCK_ADC_DAC_ENABLE();
    struct bflb_device_s *adc = bflb_device_get_by_name("adc");
    bat_read(adc);                           /* IO12 = ADC channel 6 (the SDK's board_adc_gpio_init()) */
    vdd_mv = halved_mv(adc, ADC_CHANNEL_VABT_HALF, true);
    tdie_x10 = die_x10(adc);
    metrics_adc_give();
}

int metrics_bat_mv(void)
{
    return bat_mv;
}

int metrics_bat_now(void)
{
    metrics_adc_take();
    PERIPHERAL_CLOCK_ADC_DAC_ENABLE();
    int mv = bat_mv, raw = bat_raw, spread = bat_spread;
    bat_read(bflb_device_get_by_name("adc"));
    int now = bat_mv;
    bat_mv = mv, bat_raw = raw, bat_spread = spread;   /* the check-in's stays the quiet-rails reading */
    metrics_adc_give();
    return now;
}

#define ADD(...)                                                                     \
    do {                                                                             \
        int n_ = snprintf(form + len, cap - len, __VA_ARGS__);                       \
        if (n_ < 0 || (size_t)n_ >= cap - len)                                       \
            return cap;                                                              \
        len += (size_t)n_;                                                           \
    } while (0)

size_t metrics_form(char *form, size_t len, size_t cap)
{
    struct mem_stat m;
    struct crash_rec_info c;
    const struct wifi_check_link *w = wifi_check_last_link();
    mem_stat(&m);
    ADD("&bat=%d&chg=%d&tdie=%d&vdd=%d", bat_mv, metrics_usb_power() ? 1 : 0, tdie_x10, vdd_mv);
    ADD("&up=%lu&boots=%lu&rst=%02x&crash=%lu", (unsigned long)up_s(), (unsigned long)rec.boots, rst,
        crash_rec_get(&c) ? (unsigned long)c.count : 0UL);
    ADD("&free=%u&minfree=%u&blocks=%lu", (unsigned)m.free_bytes, (unsigned)m.min_free, (unsigned long)m.blocks);
    ADD("&rssi=%d&ch=%u&scan=%lu&join=%lu&dhcp=%lu&fails=%lu", w->rssi, w->channel, (unsigned long)w->scan_ms,
        (unsigned long)w->join_ms, (unsigned long)w->dhcp_ms, (unsigned long)rec.fails);
    ADD("&sw=%lu&usbw=%lu&hbnw=%lu", (unsigned long)rec.switches, (unsigned long)rec.usb_wakes,
        (unsigned long)rec.hbn_wakes);
    if (rec.wifi_change)
        ADD("&wchg=%ld", (long)rec.wifi_change);
    const struct crash_rec_fp_off *f = crash_rec_fp_off();
    if (f->count)                            /* the FPU found off in running code since the boot (crash_rec.c) */
        ADD("&fpoff=%lu&fpoffpc=%08lx&fpofft=%s", (unsigned long)f->count, (unsigned long)f->pc, f->task);
    return len;
}

void metrics_checkin(bool ok)
{
    if (!ok) {
        rec.fails++;
        return;
    }
    rec.fails = rec.switches = rec.usb_wakes = rec.hbn_wakes = 0;
    rec.wifi_change = 0;
}

uint32_t metrics_missed(void)
{
    return rec.fails;
}

void metrics_wifi_change(int state)
{
    rec.wifi_change = state;
}

static void cmd_metrics(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    static char form[640];
    metrics_sample();
    size_t n = metrics_form(form, 0, sizeof(form));
    printf("metrics: %s\r\n", n < sizeof(form) ? form : "over the form's room");
}
SHELL_CMD_EXPORT_ALIAS(cmd_metrics, metrics, the check-in metrics read now);

/* `bat`: the battery read now (tests/test007) */
static void cmd_bat(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "fake")) {
        int32_t mv = (int32_t)atoi(argv[2]);
        if (mv >= 2000 && mv <= 5000)
            (void)ef_set_env_blob(BAT_FAKE_KEY, &mv, sizeof(mv));
        else
            (void)ef_del_env(BAT_FAKE_KEY);     /* `bat fake off` */
        bat_fake_read = false;                  /* read back from flash: what is stored is what counts */
    }
    metrics_sample();
    if (fake_mv())
        printf("bat: FAKED %ld mV (test only, `bat fake off`); the real reading follows as raw\r\n", (long)fake_mv());
    printf("bat: %d mV (raw mean %d, spread %d mV, %d samples), PGOOD %s\r\n", bat_mv, bat_raw, bat_spread, BAT_SAMPLES,
           metrics_usb_power() ? "low (USB power)" : "high (no USB power)");
}
SHELL_CMD_EXPORT_ALIAS(cmd_bat, bat, the battery on BAT_SENSE read now);

#define PGOOD_SAMPLES 2000

/* `pgood`: PGOOD (IO3 = ADC channel 3) sampled PGOOD_SAMPLES times by the ADC: min / max / mean and how many samples
 * sat below the BL616's VIL (0.3 x 3V3) and above its VIH (0.7 x 3V3), so a steady weak level and a switching one
 * tell apart (tests/test001 HISTORY 2026-11-25: the meter read 2.0-2.4 V with USB in, the charger's spec is < 0.4 V).
 * The pin is left as the firmware's own PGOOD read sets it again (metrics_usb_power()). */
static void cmd_pgood(int argc, char **argv)
{
    /* `pgood <ch>`: the same sampling on ADC channel ch (6 = BAT_SENSE, half the cell: a known level), to check the
     * path itself */
    int chan = argc > 1 ? atoi(argv[1]) : ADC_CHANNEL_3;
    if (chan < 0 || chan > 11) {
        printf("pgood: channel 0..11\r\n");
        return;
    }
    metrics_adc_take();
    PERIPHERAL_CLOCK_ADC_DAC_ENABLE();
    struct bflb_device_s *adc = bflb_device_get_by_name("adc");
    struct bflb_adc_config_s cfg = {
        .clk_div = ADC_CLK_DIV_32, .scan_conv_mode = false, .continuous_conv_mode = true,
        .differential_mode = false, .resolution = ADC_RESOLUTION_16B, .vref = ADC_VREF_3P2V,
    };
    struct bflb_adc_channel_s ch = { .pos_chan = chan, .neg_chan = ADC_CHANNEL_GND };   /* 3 = IO3 */
    if (chan == ADC_CHANNEL_3)
        bflb_gpio_init(bflb_device_get_by_name("gpio"), PIN_USB_PGOOD, GPIO_ANALOG | GPIO_FLOAT | GPIO_DRV_0);
    bflb_adc_init(adc, &cfg);
    bflb_adc_channel_config(adc, &ch, 1);
    bflb_adc_start_conversion(adc);
    int64_t sum = 0;
    int got = 0, lo = 1 << 30, hi = -1, below_vil = 0, above_vih = 0;
    uint64_t t0 = bflb_mtimer_get_time_us();
    for (int i = 0, waited = 0; got < PGOOD_SAMPLES && waited < 200000;) {
        if (bflb_adc_get_count(adc) == 0) {
            bflb_mtimer_delay_us(5);
            waited++;
            continue;
        }
        uint32_t raw = bflb_adc_read_raw(adc);
        if (i++ < BAT_SKIP)
            continue;
        struct bflb_adc_result_s r;
        bflb_adc_parse_result(adc, &raw, &r, 1);
        int mv = r.millivolt;
        sum += mv;
        lo = mv < lo ? mv : lo;
        hi = mv > hi ? mv : hi;
        below_vil += mv < 990;
        above_vih += mv > 2310;
        got++;
    }
    uint32_t us = (uint32_t)(bflb_mtimer_get_time_us() - t0);
    bflb_adc_stop_conversion(adc);
    bflb_adc_deinit(adc);
    metrics_adc_give();
    if (!got) {
        printf("pgood: no ADC samples\r\n");
        return;
    }
    printf("pgood: channel %d, %d samples in %lu us: min %d mV, max %d mV, mean %d mV; below VIL 0.99 V %d, above VIH 2.31 V %d; "
           "digital read: %s\r\n", chan, got, (unsigned long)us, lo, hi, (int)(sum / got), below_vil, above_vih,
           metrics_usb_power() ? "low (USB power)" : "high (no USB power)");
}
SHELL_CMD_EXPORT_ALIAS(cmd_pgood, pgood, PGOOD on IO3 sampled by the ADC: min max mean [ch]);

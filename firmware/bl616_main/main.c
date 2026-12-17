/*
 * The feeder's BL616 main firmware, slot 0 (image "main"): the feeding firmware (feed.c, the feedings the server tells
 * and the fallback feeding in presence.c). The red
 * LED (D10) is off while nothing is wrong and blinks the alarm's rhythm (beep.c, DESIGN.md 9.2); the low-level commands (`hall`, `motor`, `level`, `feed`, ...) are in
 * their modules (no separate test firmware, user 2026-11-25). The check-ins and every way back to the setup firmware (OTA, 410, server lost, boot
 * guard, the cable's SETUP, the fallback feeding's run) are presence.c; the USB device's setup port answers ID and PIN
 * (setup_port.c) and SETUP (presence.c). USB power is PGOOD on the comparator ACOMP0, polled here for the `usb:` lines. On the cell it sleeps in HBN between its events, woken by the RTC and
 * PGOOD's ACOMP0 only (hbn_sleep.c, DESIGN.md 6.2).
 */
#include <stdbool.h>
#include <stdio.h>

#include "feed.h"
#include "evlog.h"
#include "FreeRTOS.h"
#include "task.h"
#include "board.h"
#include "bflb_acomp.h"
#include "bflb_boot2.h"
#include "bflb_gpio.h"
#include "bflb_mtimer.h"
#include "bl616_common.h"
#include "bl616_hbn.h"
#include "easyflash.h"
#include "rfparam_adapter.h"

#include "beep.h"
#include "board_pins.h"
#include "crash_rec.h"
#include "metrics.h"
#include "hbn_sleep.h"
#include "motor.h"
#include "presence.h"
#include "usb_sense.h"
#include "wdg_guard.h"
#include "wifi_sta.h"

/* static memory for the idle task (configSUPPORT_STATIC_ALLOCATION) */
void vApplicationGetIdleTaskMemory(StaticTask_t **tcb, StackType_t **stack, uint32_t *size)
{
    static StaticTask_t idle_tcb;
    static StackType_t idle_stack[1024];

    *tcb = &idle_tcb;
    *stack = idle_stack;
    *size = 1024;
}

/* PGOOD (IO3) analog on ACOMP0 at 1.65 V (vio_sel 33 / 66 x 3V3_SLEEP, half of it), 50 mV hysteresis; the comparator
 * is also what the HBN sleep wakes on. The first V1 board's IO3 reads 0 mV on the ADC with USB in (`pgood`, tests/test001
 * HISTORY 2026-11-25) */
static void usb_sense_init(void)
{
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    bflb_gpio_init(gpio, PIN_USB_PGOOD, GPIO_ANALOG | GPIO_FLOAT | GPIO_DRV_0);
    struct bflb_acomp_config_s cfg = {
        .mux_en = ENABLE,
        .pos_chan_sel = AON_ACOMP_CHAN_ADC3,                    /* IO03 */
        .neg_chan_sel = AON_ACOMP_CHAN_VIO_X_SCALING_FACTOR_1,
        .vio_sel = 33,
        .scaling_factor = AON_ACOMP_SCALING_FACTOR_1,
        .bias_prog = AON_ACOMP_BIAS_POWER_MODE1,
        .hysteresis_pos_volt = AON_ACOMP_HYSTERESIS_VOLT_50MV,
        .hysteresis_neg_volt = AON_ACOMP_HYSTERESIS_VOLT_50MV,
    };
    bflb_acomp_init(AON_ACOMP0_ID, &cfg);
    bflb_acomp_enable(AON_ACOMP0_ID);
    bflb_mtimer_delay_ms(1);
}

/* chg= in the check-in (metrics.c), the setup port's ID: PGOOD low = USB power */
bool metrics_usb_power(void)
{
    return bflb_acomp_get_result(AON_ACOMP0_ID) == 0;
}

static unsigned boot_woke;                  /* hbn_sleep_boot(): what woke this boot from HBN, 0 = a reset */

/* PGOOD's edges as `usb:` lines (every 100 ms: awake, the comparator costs nothing to read) */
static void usb_task(void *arg)
{
    (void)arg;
    bool usb = metrics_usb_power();
    if (!boot_woke)                         /* a reset or a firmware switch: the state at the start, so the log's latest
                                             * usb line is true also when the plug came during the switch (no edge then) */
        evlog_add(EV_USB, usb, 0);
    for (;;) {
        bool now = metrics_usb_power();
        if (now != usb) {
            evlog_add(EV_USB, now, 0);      /* as the setup firmware: the tests read the plug from the event log */
            usb_sense_edge(now);
        }
        usb = now;
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

static void boot_task(void *arg)
{
    (void)arg;
    /* the partition table, easyflash and the RF calibration, in this order (rfparam reads through the partition
     * table): nothing works without them */
    if (bflb_boot2_init() != 0 || easyflash_init() != EF_NO_ERR || rfparam_init(0, NULL, 0) != 0)
        vAssertCalled();
    metrics_sample();                       /* the battery before the radio and any motor move */
    feed_start();                           /* no simulated chamber left from a test (feed.c) */
    int32_t pos;
    int8_t dir;
    int phase;
    if (hbn_sleep_motor(&pos, &dir, &phase))
        motor_restore(pos, dir, phase);     /* the next move starts in the same phase */
    wifi_sta_start();
    if (xTaskCreate(usb_task, "usb", 512, NULL, 2, NULL) != pdPASS)
        vAssertCalled();
    presence_start();
    beep_start();                           /* an alarm left open by a reset or a sleep beeps on */
    hbn_sleep_start();                      /* on the cell HBN between the events (DESIGN.md 6.2) */
    vTaskDelete(NULL);
}

int main(void)
{
    board_pins_park();              /* the motor, vibrator, emitters, piezo and LED off before anything else */
    /* HBN RAM rule: retention/sleep mode off before the first HBN RAM access */
    BL_WR_REG(HBN_BASE, HBN_SRAM, BL_RD_REG(HBN_BASE, HBN_SRAM) & ~(HBN_RETRAM_RET_MSK | HBN_RETRAM_SLP_MSK));
    metrics_boot();                 /* boots and the reset cause, for the check-in */
    boot_woke = hbn_sleep_boot();   /* a wake from HBN sleep (hbnw, not a boot), and the state kept through it */
    board_init();                   /* clocks, the USB device and its shell */
    crash_rec_report();             /* the last crash's record, if any, at every boot */
    (void)wdg_guard_start();        /* hangs are reset and recorded (crash_rec.c) */
    usb_sense_init();
    if (xTaskCreate(boot_task, "boot", 1536, NULL, 3, NULL) != pdPASS)
        vAssertCalled();
    vTaskStartScheduler();
    for (;;) {
    }
}

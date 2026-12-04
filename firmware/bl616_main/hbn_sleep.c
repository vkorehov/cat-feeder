#include "evlog.h"
#include "hbn_sleep.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "bflb_acomp.h"
#include "bflb_mtimer.h"
#include "bl616_hbn.h"
#include "bl616_pm.h"
#include "hardware/hbn_reg.h"
#include "shell.h"

#include "beep.h"
#include "board_pins.h"
#include "feed.h"
#include "metrics.h"
#include "motor.h"
#include "presence.h"
#include "rtc_clock.h"
#include "usb_sense.h"

#define MAGIC       0x34504c53u     /* "SLP4" (the portion added 2026-12-04: an older layout is not read) */
#define F_SLEEPING  1u              /* set right before HBN: the next boot is its wake */
#define F_MOTOR     2u              /* the motor's position kept */
#define POLL_MS     250

/* main firmware only: sorted last ("zz"), after the records both firmwares share at the same addresses */
static struct {
    uint32_t magic, flags;
    uint32_t checkin_s;              /* due, RTC s */
    uint32_t feed_s;                 /* the next feeding the server told, RTC s; 0 none */
    uint32_t ack;                    /* the highest feeding number the server holds (its "ack") */
    uint32_t portion;                /* that feeding's size (FEED_SMALL, FEED_BIG; 0: big) */
    int32_t position;
    int32_t last_dir, phase;
} st __attribute__((section(".hbn_noinit.zzsleep")));
static unsigned woke;
static uint32_t slept_s;             /* the last sleep asked, for `hbn` */

unsigned hbn_sleep_boot(void)
{
    bool asleep = st.magic == MAGIC && (st.flags & F_SLEEPING);
    unsigned w = 0;
    if (HBN_Get_INT_State(HBN_INT_ACOMP0) == SET)
        w |= HBN_WAKE_USB;
    if (HBN_Get_INT_State(HBN_INT_RTC) == SET)
        w |= HBN_WAKE_RTC;
    HBN_Clear_IRQ(HBN_INT_ACOMP0);
    HBN_Clear_IRQ(HBN_INT_RTC);
    if (asleep) {
        woke = w ? w : HBN_WAKE_RTC;
        st.flags &= ~F_SLEEPING;
        metrics_hbn_wake();
        if (woke & HBN_WAKE_USB) {
            evlog_add(EV_USB, 1, 0);        /* the plug that woke it: no edge is seen after the wake's reset */
            metrics_usb_wake();             /* `usbw` in the next check-in, as the setup firmware's plug wake */
        }
        usb_sense_wake(woke & HBN_WAKE_USB ? "usb (HBN)" : "rtc (HBN)");
    } else {                             /* a reset or a power-on: due now, nothing kept */
        memset(&st, 0, sizeof(st));
        st.magic = MAGIC;
        woke = 0;
    }
    return woke;
}

unsigned hbn_sleep_woke(void)
{
    return woke;
}

uint32_t hbn_sleep_checkin_due(void)
{
    return st.checkin_s;
}

void hbn_sleep_checkin_set(uint32_t s)
{
    st.checkin_s = s;
}

uint32_t hbn_sleep_feed_due(void)
{
    return st.magic == MAGIC ? st.feed_s : 0;
}

void hbn_sleep_feed_set(uint32_t s)
{
    st.feed_s = s;
}

int hbn_sleep_portion(void)
{
    return st.magic == MAGIC && st.portion == FEED_SMALL ? FEED_SMALL : FEED_BIG;
}

void hbn_sleep_portion_set(int portion)
{
    st.portion = (uint32_t)portion;
}

uint32_t hbn_sleep_ack(void)
{
    return st.magic == MAGIC ? st.ack : 0;
}

void hbn_sleep_ack_set(uint32_t seq)
{
    st.ack = seq;
}

void hbn_sleep_motor_save(int32_t position, int8_t last_dir, int phase)
{
    st.position = position;
    st.last_dir = last_dir;
    st.phase = phase;
    st.flags |= F_MOTOR;
}

bool hbn_sleep_motor(int32_t *position, int8_t *last_dir, int *phase)
{
    if (!(st.flags & F_MOTOR))
        return false;
    *position = st.position;
    *last_dir = (int8_t)st.last_dir;
    *phase = (int)st.phase;
    return true;
}

/* the RTC on the 32.768 kHz crystal (IO16/17) before the first sleep: it must already run when selected - selected
 * while still starting it stopped the counter and the chip never woke; watched up to 3 s, else
 * RC32K (the chip still wakes, less exact). Once selected it stays through sleeps and resets */
static bool rtc_xtal(void)
{
    if (BL_GET_REG_BITS_VAL(BL_RD_REG(HBN_BASE, HBN_GLB), HBN_F32K_SEL) == HBN_32K_XTAL)
        return true;
    HBN_Power_On_Xtal_32K();
    HBN_32K_Sel(HBN_32K_XTAL);
    uint64_t t0 = rtc_clock_ticks();
    for (int ms = 0; ms < 3000; ms += 10) {
        bflb_mtimer_delay_ms(10);
        if (rtc_clock_ticks() - t0 > 100) {      /* ~328 ticks per 10 ms once running */
            printf("rtc: crystal running after %d ms\r\n", ms);
            return true;
        }
    }
    HBN_32K_Sel(HBN_32K_RC);
    printf("rtc: crystal not running after 3 s, the RTC on RC32K\r\n");
    return false;
}

/* why the board stays awake now, NULL = it may sleep */
static const char *awake_why(void)
{
    if (metrics_usb_power())
        return "USB power";
    if (presence_busy())
        return "a check-in";
    if (motor_busy())
        return "the motor";
    if (feed_busy())
        return "a feeding";
    if (beep_busy())
        return "a beep";
    return NULL;
}

/* HBN level 0 until the RTC (s) or, unless noacomp, the USB plug (PGOOD falling on ACOMP0); the
 * wake is a reset */
static void enter(uint32_t s, bool acomp)
{
    (void)rtc_xtal();
    hbn_sleep_motor_save(motor_position(), motor_last_dir(), motor_phase());
    printf("sleep: HBN %lu s%s\r\n", (unsigned long)s, acomp ? "" : ", no USB wake");
    bflb_mtimer_delay_ms(20);            /* the console sends the line */
    vTaskSuspendAll();
    __disable_irq();
    board_pins_park();                   /* every output low: motor, boost, emitters, vibrator, piezo, LED */
    HBN_Clear_IRQ(HBN_INT_ACOMP0);
    HBN_Disable_AComp_IRQ(AON_ACOMP0_ID, HBN_ACOMP_INT_EDGE_POSEDGE);
    if (acomp)
        HBN_Enable_AComp_IRQ(AON_ACOMP0_ID, HBN_ACOMP_INT_EDGE_NEGEDGE);
    else
        HBN_Disable_AComp_IRQ(AON_ACOMP0_ID, HBN_ACOMP_INT_EDGE_NEGEDGE);
    if (metrics_usb_power()) {           /* plugged while arming: that edge is gone, stay awake */
        __enable_irq();
        (void)xTaskResumeAll();
        printf("sleep: USB plugged while arming: awake\r\n");
        return;
    }
    /* HBN gives GPIO16-19 hardware pulls unless disabled: on IO16/17 (the crystal) they stop it, the RTC never wakes
     * the chip; pm_hbn_mode_enter() does not disable them */
    HBN_Hw_Pu_Pd_Cfg(DISABLE);
    st.flags |= F_SLEEPING;
    HBN_Set_HRAM_Ret();                  /* last: no HBN RAM access after it (the HBN RAM rule) */
    pm_hbn_mode_enter(PM_HBN_LEVEL_0, (uint64_t)s * RTC_HZ);
    for (;;) {
    }
}

void hbn_sleep_off(void)
{
    printf("sleep: off until the USB plug\r\n");
    enter(0, true);                      /* 0: no RTC alarm set (pm_hbn_mode_enter) */
}

static void sleep_task(void *arg)
{
    (void)arg;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(POLL_MS));
        if (awake_why())
            continue;
        uint32_t now = rtc_clock_s(), beep;
        int32_t s = (int32_t)(st.checkin_s - now);   /* the next event: the check-in (the feeding to come), a beep */
        if (st.feed_s && (int32_t)(st.feed_s - now) < s)
            s = (int32_t)(st.feed_s - now);
        if (beep_due(&beep) && (int32_t)(beep - now) < s)
            s = (int32_t)(beep - now);
        if (s < HBN_SLEEP_MIN_S)
            continue;
        slept_s = (uint32_t)s;
        enter((uint32_t)s, true);
    }
}

void hbn_sleep_start(void)
{
    if (xTaskCreate(sleep_task, "sleep", 768, NULL, 1, NULL) != pdPASS)
        vAssertCalled();
}

/* `hbn`: this boot's wake source, hbnw, why awake; `hbn sleep <s> [noacomp]`: HBN now for s seconds (test only;
 * noacomp: the RTC alone wakes it, the comparator's share of the floor). The SDK's shell has its own `sleep` (a delay) */
static void cmd_hbn(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "sleep")) {
        long s = strtol(argv[2], NULL, 10);
        if (s < 1 || s > 86400) {
            printf("hbn: sleep 1..86400 s\r\n");
            return;
        }
        if (metrics_usb_power() || motor_busy() || feed_busy()) {
            printf("hbn: not now (%s)\r\n", awake_why());
            return;
        }
        slept_s = (uint32_t)s;
        enter((uint32_t)s, !(argc > 3 && !strcmp(argv[3], "noacomp")));
        return;
    }
    const char *why = awake_why();
    int32_t next = (int32_t)(st.checkin_s - rtc_clock_s());
    printf("hbn: this boot %s, hbnw %lu, %s; next check-in in %ld s; last sleep asked %lu s\r\n",
           woke ? (woke & HBN_WAKE_USB ? "a wake by USB" : "a wake by the RTC") : "a reset",
           (unsigned long)metrics_hbn_wakes(), why ? why : "may sleep", (long)(next > 0 ? next : 0),
           (unsigned long)slept_s);
}
SHELL_CMD_EXPORT_ALIAS(cmd_hbn, hbn, HBN sleep on the cell: state [sleep s noacomp]);

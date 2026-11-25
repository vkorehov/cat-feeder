/*
 * One serving, the feeding cycle (DESIGN.md 11; tests/test017), and its console command `feed` / `feed novib` (the
 * vibration forced off: test only). Every move ramped at 184 steps/s (motor.c); the vibration motor (VIBRATOR_ON,
 * IO30) on exactly during the fill and the empty:
 *   1. home (the last approach seals the upper valve); not found -> `home`;
 *   2. fill: the upper disc opened towards the upper-open end (-HOME_DIR) while the beams are read, stopping as soon as
 *      FILL_STOP_BEAM is blocked; fully open and not blocked after FILL_TIMEOUT_MS -> close, `empty`;
 *   3. close: back home (the stall check), vibration off, fill_before read;
 *   4. empty: the lower disc opened all the way (HOME_DIR), left open (the motor off) until all four beams are free +
 *      EMPTY_MARGIN_MS;
 *      not empty after EMPTY_TIMEOUT_MS -> `nofood`;
 *   5. home, LEVEL_ON off, the motor off, fill_after read.
 * A return home whose Hall check fails after the retries -> `stall` (TODO.txt SAFETY), the motor off.
 * Log lines: `feed: home`, `feed: vibration on|off`, `feed: fill open <steps> beam <n> at <ms>`, `feed: close`,
 * `feed: empty open`, `feed: empty at <ms>`, `feed: ok|<reason> ...`. The report to the server (POST .../feed) and the
 * red LED patterns are not built yet. The constants are PLACEHOLDERS until tests/test011 and test017.
 */
#include "feed.h"

#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "bflb_gpio.h"
#include "bflb_mtimer.h"
#include "shell.h"

#include "board_pins.h"
#include "beep.h"
#include "level.h"
#include "motor.h"
#include "vib.h"

#define FILL_STOP_BEAM   1          /* LEVEL1 = the 40 % beam (DESIGN.md 11; test017 picks it; LEVEL0 is the lowest) */
#define FILL_TIMEOUT_MS  20000      /* placeholder: test017 step 5 (the longest fill x 3) */
#define EMPTY_TIMEOUT_MS 20000      /* placeholder: test017 step 7 */
#define EMPTY_MARGIN_MS  1000       /* placeholder: test017 step 3 (2 x the longest trickle) */
#define ALL_BEAMS        ((1u << LEVEL_BEAMS) - 1)

static uint64_t phase_t0;
static volatile bool feeding;

bool feed_busy(void)
{
    return feeding || vib_running();
}

static uint32_t since(uint64_t t0)
{
    return (uint32_t)(bflb_mtimer_get_time_ms() - t0);
}

static void vibration(bool on, bool allowed)
{
    if (!allowed)
        return;
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");
    if (on)
        bflb_gpio_set(gpio, PIN_VIBRATOR_ON);
    else
        bflb_gpio_reset(gpio, PIN_VIBRATOR_ON);
    printf("feed: vibration %s\r\n", on ? "on" : "off");
}

static bool stop_beam_blocked(void)
{
    struct level l;
    level_read(&l);
    return l.blocked & (1u << FILL_STOP_BEAM);
}

static uint8_t beams(void)
{
    struct level l;
    level_read(&l);
    return l.blocked;
}

/* every way out: the vibration, the emitters and the motor off */
static const char *finish(const char *result)
{
    bflb_gpio_reset(bflb_device_get_by_name("gpio"), PIN_VIBRATOR_ON);
    level_emitters(false);
    beep_feeding(result);                  /* a failure beeps at once and every period; an OK feeding closes it */
    feeding = false;                       /* the motor is off already: every move ends de-energised (motor.c) */
    return result;
}

const char *feed_one(bool vib, struct feed_result *r)
{
    struct motor_move m;
    memset(r, 0, sizeof(*r));
    feeding = true;
    uint64_t t0 = bflb_mtimer_get_time_ms();

    printf("feed: home\r\n");
    if (!motor_home())
        return finish("home");

    /* 2. fill */
    level_emitters(true);
    vibration(true, vib);
    phase_t0 = bflb_mtimer_get_time_ms();
    motor_run(-HOME_DIR * MOTOR_FEED_STEPS, MOTOR_RATE, false, stop_beam_blocked, false, &m);
    bool full = stop_beam_blocked();
    while (!full && since(phase_t0) < FILL_TIMEOUT_MS) {   /* fully open: the food still falling, or none */
        vTaskDelay(pdMS_TO_TICKS(50));
        full = stop_beam_blocked();
    }
    r->fill_steps = m.done;
    if (full)
        printf("feed: fill open %ld beam %d at %lu\r\n", (long)m.done, FILL_STOP_BEAM, (unsigned long)since(phase_t0));

    /* 3. close */
    printf("feed: close\r\n");
    bool home = motor_return_home();
    vibration(false, vib);
    if (!home)
        return finish("stall");
    r->fill_before = beams();
    if (!full)
        return finish("empty");            /* nothing to drop */

    /* 4. empty */
    printf("feed: empty open\r\n");
    vibration(true, vib);
    phase_t0 = bflb_mtimer_get_time_ms();
    motor_run(HOME_DIR * MOTOR_FEED_STEPS, MOTOR_RATE, false, NULL, false, &m);
    r->empty_steps = m.done;
    bool empty = false;
    while (since(phase_t0) < EMPTY_TIMEOUT_MS && !(empty = beams() == 0))
        vTaskDelay(pdMS_TO_TICKS(50));
    if (empty) {
        printf("feed: empty at %lu\r\n", (unsigned long)since(phase_t0));
        vTaskDelay(pdMS_TO_TICKS(EMPTY_MARGIN_MS));
    }
    vibration(false, vib);

    /* 5. home */
    printf("feed: home\r\n");
    home = motor_return_home();
    level_emitters(false);
    r->fill_after = beams();
    r->ms = since(t0);
    if (!home)
        return finish("stall");
    if (!empty)
        return finish("nofood");
    r->servings = 1;
    return finish("ok");
}

static void cmd_feed(int argc, char **argv)
{
    struct feed_result r;
    bool vib = !(argc > 1 && !strcmp(argv[1], "novib"));
    const char *res = feed_one(vib, &r);
    printf("feed: %s, servings %d, fill %ld steps, empty %ld steps, beams before %x after %x, %lu ms\r\n", res,
           r.servings, (long)r.fill_steps, (long)r.empty_steps, r.fill_before, r.fill_after, (unsigned long)r.ms);
}
SHELL_CMD_EXPORT_ALIAS(cmd_feed, feed, one serving: home fill close empty home [novib]);

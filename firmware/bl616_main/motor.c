/*
 * The stepper and the Hall home sensor (motor.h; DESIGN.md 10; tests/test015, test016), and their console commands:
 *
 *   hall                         IO11: `hall: on` (low: the magnet over U2) / `hall: off`
 *   motor move <steps> [rate]    RAW: exactly the steps asked (the tests need that), negative = the other way; full
 *                                steps on both windings (the DRV8833 inputs AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15 in
 *                                tools/motor_bench.py's two-phase sequence), ramped 20 -> rate (default 184) -> 20
 *                                steps/s at 600 steps/s^2 (a short move is a triangle), VMOT_EN (IO29: the boost and
 *                                nSLEEP) on 5 ms before, off after. `motor: edge on|off +<n>` per Hall edge (n = steps
 *                                from the move's start), then `motor: moved <steps> in <ms> ms, hall on|off`
 *   motor goto <position>        the feeding moves' entry point: to a position in steps, BACKLASH_STEPS added inside the
 *                                same ramped move when the direction turns round; then `motor: at <position>`
 *   motor home                   homing, always ending with a move in HOME_DIR (HOME_* constants: PLACEHOLDERS until
 *                                test015); `motor: home at <n>, approach
 *                                <dir>, clear <steps>` (n: the old position of home) or `motor: home not found`
 *   motor hold <ms>              both windings on in the current full step, no stepping, at most 5000 ms (refused
 *                                above), then off (tests/test013: the full load)
 *   motor off                    windings and VMOT_EN off: `motor: off`
 *   vmot [on|off]                VMOT_EN with the outputs all low (the boost alone), on ends by itself after 30 s:
 *                                `vmot: off (limit)`; the wait before a move may start logged
 *
 * The motor is de-energised whenever it is not moving (DESIGN.md 10): AIN/BIN and VMOT_EN low at once after every
 * move's ramp down, `motor: off` logged each time; the phase and the position kept (through HBN too, hbn_sleep.c), so
 * the next move starts in the same phase.
 *
 * The steps are timed by timer0 (1 MHz from the 40 MHz crystal): its compare interrupt drives the outputs and sets the
 * next period, so neither the scheduler nor Wi-Fi tasks move a step; a stop (the Hall, a caller's condition) shortens
 * the move to the steps its ramp-down needs. The position counts from this boot until the first home.
 */
#include "motor.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "FreeRTOS.h"
#include "task.h"
#include "timers.h"
#include "bflb_clock.h"
#include "bflb_gpio.h"
#include "bflb_irq.h"
#include "bflb_mtimer.h"
#include "bflb_timer.h"
#include "shell.h"

#include "board_pins.h"

#define V0           20.0f          /* steps/s at both ends of every move (motor_bench.py V0) */
#define ACCEL        600.0f         /* steps/s^2 */
#define RATE_MAX     400.0f
#define STEPS_MAX    20000
#define VMOT_UP_MS   5              /* MT3608 boost up before the first step */
#define EDGES        32
#define STALL_TRIES  3              /* TODO.txt SAFETY: a few retries, then the failure */
#define BACKOFF_STEPS 100           /* the stall's back-off (ramped), away from the pinch */
#define HOLD_MAX_MS  5000           /* `motor hold`: the full load, refused above (tests/test013) */
#define VMOT_MAX_MS  30000          /* `vmot on` ends by itself (tests/test013) */

/* AIN1 AIN2 BIN1 BIN2 as bits 0..3 (motor_bench.py STEPS): A+B+, A-B+, A-B-, A+B- */
static const uint8_t seq[4] = { 0x5, 0x6, 0xA, 0x9 };
static const uint8_t pins[4] = { PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2 };

static struct bflb_device_s *gpio, *timer;
static volatile int32_t total, done;    /* the move's steps (count) and those made */
static volatile int8_t dir;
static volatile bool stop_hall;
static volatile int32_t edge_on_at;     /* the first "on" edge of this move, -1 none */
static int phase;                       /* seq index, kept across moves: the rotor is where the last one left it */
static float rate;
static volatile bool hall_last;
static volatile uint32_t edge_n[EDGES]; /* edges in the ISR, printed by the caller's task */
static volatile bool edge_on[EDGES];
static volatile uint32_t edges;
static TaskHandle_t waiter;
static volatile bool vmot_alone;       /* `vmot on`: the boost on with the outputs low (tests/test013) */
static TimerHandle_t vmot_limit;
static int32_t position;                /* the shaft in steps (no backlash counted) */
static int8_t last_dir;                 /* the last move's direction, 0 none yet */

static bool hall_on(void)
{
    return !bflb_gpio_read(gpio, PIN_HALL_IN);   /* push-pull, low while the magnet is near (DRV5032FA) */
}

static void coils(uint8_t bits)
{
    for (int i = 0; i < 4; i++) {
        if (bits & (1u << i))
            bflb_gpio_set(gpio, pins[i]);
        else
            bflb_gpio_reset(gpio, pins[i]);
    }
}

static void all_off(void)
{
    coils(0);
    bflb_gpio_reset(gpio, PIN_VMOT_EN);
}

/* DESIGN.md 10: the motor de-energised whenever it is not moving - every move's end, between the feeding's phases,
 * after a stall, `motor off`; the phase and the position kept, so the next move starts in the same phase */
static void off(void)
{
    all_off();
    printf("motor: off\r\n");
}

/* VMOT_EN on and the boost's settle wait before the windings may draw (the time logged by `vmot on`) */
static uint32_t vmot_up(void)
{
    uint64_t t0 = bflb_mtimer_get_time_us();
    bflb_gpio_set(gpio, PIN_VMOT_EN);
    vTaskDelay(pdMS_TO_TICKS(VMOT_UP_MS));
    return (uint32_t)(bflb_mtimer_get_time_us() - t0);
}

/* the trapezoid of motor_bench.py: v = sqrt(v0^2 + 2 a s), s = the steps to the nearer end, at most rate */
static float speed(int32_t i)
{
    int32_t s = i < total - 1 - i ? i : total - 1 - i;
    float v = sqrtf(V0 * V0 + 2.0f * ACCEL * (float)(s > 0 ? s : 0));
    return v > rate ? rate : v;
}

/* the move ends after the ramp-down from where it is now (interrupts off or in the ISR) */
static void stop_soon_locked(void)
{
    float v = speed(done);
    int32_t down = (int32_t)ceilf((v * v - V0 * V0) / (2.0f * ACCEL)) + 1;
    if (done + down < total)
        total = done + down;
}

static void step_isr(int irq, void *arg)
{
    (void)irq;
    (void)arg;
    if (!bflb_timer_get_compint_status(timer, TIMER_COMP_ID_0))
        return;
    bflb_timer_compint_clear(timer, TIMER_COMP_ID_0);
    if (done >= total)
        return;
    phase = (phase + dir) & 3;
    coils(seq[phase]);
    done++;
    bool h = hall_on();
    if (h != hall_last) {
        hall_last = h;
        if (h && edge_on_at < 0) {
            edge_on_at = done;
            if (stop_hall)
                stop_soon_locked();
        }
        if (edges < EDGES) {
            edge_n[edges] = (uint32_t)done;
            edge_on[edges] = h;
            edges++;
        }
    }
    if (done >= total) {
        bflb_timer_stop(timer);
        BaseType_t woken = pdFALSE;
        vTaskNotifyGiveFromISR(waiter, &woken);
        portYIELD_FROM_ISR(woken);
        return;
    }
    bflb_timer_set_compvalue(timer, TIMER_COMP_ID_0, (uint32_t)(1e6f / speed(done)));
}

static void init(void)
{
    if (timer)
        return;
    gpio = bflb_device_get_by_name("gpio");
    bflb_gpio_init(gpio, PIN_HALL_IN, GPIO_INPUT | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_0);
    timer = bflb_device_get_by_name("timer0");
    PERIPHERAL_CLOCK_TIMER0_1_WDG_ENABLE();
    struct bflb_timer_config_s cfg = {
        .counter_mode = TIMER_COUNTER_MODE_PROLOAD,   /* back to 0 at the match: comp0 is the period */
        .clock_source = TIMER_CLKSRC_XTAL,
        .clock_div = 39,                              /* 40 MHz / 40 = 1 MHz */
        .trigger_comp_id = TIMER_COMP_ID_0,
        .comp0_val = 0xFFFFFFFF,
        .comp1_val = 0xFFFFFFFF,
        .comp2_val = 0xFFFFFFFF,
        .preload_val = 0,
    };
    bflb_timer_init(timer, &cfg);
    bflb_irq_attach(timer->irq_num, step_isr, NULL);
    bflb_irq_enable(timer->irq_num);
}

bool motor_hall(void)
{
    init();
    return hall_on();
}

int32_t motor_position(void)
{
    return position;
}

int8_t motor_last_dir(void)
{
    return last_dir;
}

static volatile bool running;

bool motor_busy(void)
{
    return running || vmot_alone;
}

int motor_phase(void)
{
    return phase;
}

void motor_restore(int32_t p, int8_t d, int ph)
{
    position = p;
    last_dir = d;
    phase = ph & 3;
}

void motor_run(int32_t steps, float r, bool stop_on_hall, bool (*poll)(void), bool verbose, struct motor_move *m)
{
    init();
    running = true;
    total = abs(steps);
    dir = steps < 0 ? -1 : 1;
    rate = r;
    done = 0;
    edges = 0;
    edge_on_at = -1;
    stop_hall = stop_on_hall;
    hall_last = hall_on();
    waiter = xTaskGetCurrentTaskHandle();
    (void)ulTaskNotifyTake(pdTRUE, 0);
    (void)vmot_up();
    uint64_t t0 = bflb_mtimer_get_time_ms();
    coils(seq[phase]);                       /* the rotor held where it stands, the first step after one period */
    bflb_timer_set_compvalue(timer, TIMER_COMP_ID_0, (uint32_t)(1e6f / speed(0)));
    bflb_timer_start(timer);
    uint32_t printed = 0;
    for (;;) {                               /* the edges as they come; the step timing is the timer's */
        bool end = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(20)) != 0;
        for (; printed < edges; printed++)
            if (verbose)
                printf("motor: edge %s +%lu\r\n", edge_on[printed] ? "on" : "off", (unsigned long)edge_n[printed]);
        if (end)
            break;
        if (poll && poll()) {
            taskENTER_CRITICAL();
            stop_soon_locked();
            taskEXIT_CRITICAL();
        }
    }
    all_off();                               /* at once after the ramp down: within 10 ms of the last step */
    printf("motor: off\r\n");
    m->ms = (uint32_t)(bflb_mtimer_get_time_ms() - t0);
    m->done = dir * done;
    m->edge_on = edge_on_at;
    m->hall = hall_on();
    position += m->done;
    last_dir = dir;
    running = false;
    if (verbose && edges >= EDGES)
        printf("motor: more than %d edges, the rest not logged\r\n", EDGES);
}

/* an approach in HOME_DIR stopping at the "on" edge, then to the magnet's centre (edge + half the window). The last
 * move always runs in HOME_DIR (DESIGN.md 10: homing ends sealing the upper valve, the backlash and the sensor's
 * hysteresis taken up on that side): run past the centre while ramping down -> back against HOME_DIR by the overshoot +
 * HOME_CLEAR_STEPS, then the exact count in HOME_DIR to the centre */
static bool approach(int32_t limit)
{
    struct motor_move m;
    motor_run(HOME_DIR * limit, MOTOR_RATE, true, NULL, false, &m);
    if (m.edge_on < 0)
        return false;
    int32_t past = abs(m.done) - m.edge_on;  /* run on while ramping down after the edge */
    int32_t to_centre = HOME_WINDOW_STEPS / 2 - past;
    if (to_centre < 0) {
        motor_run(-HOME_DIR * (past + HOME_CLEAR_STEPS), MOTOR_RATE, false, NULL, false, &m);
        to_centre = HOME_CLEAR_STEPS + HOME_WINDOW_STEPS / 2;
    }
    if (to_centre > 0)
        motor_run(HOME_DIR * to_centre, MOTOR_RATE, false, NULL, false, &m);
    return true;
}

bool motor_home(void)
{
    struct motor_move m;
    int32_t old = position;
    if (hall_on())                           /* on the magnet: off it to the upper-open side first */
        motor_run(-HOME_DIR * HOME_CLEAR_STEPS, MOTOR_RATE, false, NULL, false, &m);
    bool found = approach(HOME_SEARCH_STEPS);
    if (!found) {
        /* on the closing (lower-open) side: back past the magnet, clear of it, then the approach again */
        motor_run(-HOME_DIR * 2 * HOME_SEARCH_STEPS, MOTOR_RATE, true, NULL, false, &m);
        if (m.edge_on >= 0) {
            motor_run(-HOME_DIR * HOME_CLEAR_STEPS, MOTOR_RATE, false, NULL, false, &m);
            found = approach(2 * HOME_CLEAR_STEPS + HOME_WINDOW_STEPS);
        }
    }
    if (!found)
        return false;
    printf("motor: home at %ld, approach %+d, clear %d\r\n", (long)(old - position), HOME_DIR, HOME_CLEAR_STEPS);
    position = 0;
    return true;
}

/* one try home from the position: from the lower-open side past the magnet (it must be seen) to the upper-open side,
 * then the approach in HOME_DIR (it must find the edge within the window): the stall check of TODO.txt SAFETY */
static bool home_try(void)
{
    struct motor_move m;
    if (position * HOME_DIR > 0) {
        motor_run(-position - HOME_DIR * HOME_CLEAR_STEPS, MOTOR_RATE, false, NULL, false, &m);
        if (m.edge_on < 0)
            return false;                    /* the magnet never came by: blocked or steps lost */
    } else if (position * HOME_DIR < -HOME_CLEAR_STEPS) {
        motor_run(-position - HOME_DIR * HOME_CLEAR_STEPS, MOTOR_RATE, false, NULL, false, &m);
    }
    return approach(2 * HOME_CLEAR_STEPS + HOME_WINDOW_STEPS);
}

bool motor_return_home(void)
{
    for (int k = 0; k < STALL_TRIES; k++) {
        if (home_try()) {
            position = 0;
            return true;
        }
        /* stop, reverse a little, release (no holding current), then again */
        struct motor_move m;
        printf("motor: home not at the expected count (try %d of %d): back off\r\n", k + 1, STALL_TRIES);
        motor_run(-last_dir * BACKOFF_STEPS, MOTOR_RATE, false, NULL, false, &m);   /* ends de-energised */
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    return false;
}

static void cmd_hall(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    printf("hall: %s\r\n", motor_hall() ? "on" : "off");
}
SHELL_CMD_EXPORT_ALIAS(cmd_hall, hall, the Hall home sensor IO11: on = magnet);

static void cmd_motor(int argc, char **argv)
{
    struct motor_move m;
    init();
    if (argc > 1 && !strcmp(argv[1], "off")) {
        bflb_timer_stop(timer);
        total = done;
        vmot_alone = false;
        off();
        return;
    }
    if (argc > 2 && !strcmp(argv[1], "hold")) {
        long ms = strtol(argv[2], NULL, 10);
        if (ms < 1 || ms > HOLD_MAX_MS) {
            printf("motor: hold 1..%d ms (refused)\r\n", HOLD_MAX_MS);
            return;
        }
        running = true;
        (void)vmot_up();
        coils(seq[phase]);                   /* both windings in the current full step, no stepping: the full load */
        printf("motor: hold %ld ms\r\n", ms);
        vTaskDelay(pdMS_TO_TICKS(ms));
        off();
        running = false;
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "home")) {
        if (!motor_home())
            printf("motor: home not found\r\n");
        return;
    }
    if (argc > 2 && !strcmp(argv[1], "move")) {
        long n = strtol(argv[2], NULL, 10);
        float r = argc > 3 ? strtof(argv[3], NULL) : MOTOR_RATE;
        if (n == 0 || labs(n) > STEPS_MAX || r < V0 || r > RATE_MAX) {
            printf("motor: move 1..%d steps (negative = the other way), rate %.0f..%.0f steps/s\r\n", STEPS_MAX,
                   (double)V0, (double)RATE_MAX);
            return;
        }
        motor_run((int32_t)n, r, false, NULL, true, &m);
        printf("motor: moved %ld in %lu ms, hall %s\r\n", (long)m.done, (unsigned long)m.ms, m.hall ? "on" : "off");
        return;
    }
    if (argc > 2 && !strcmp(argv[1], "goto")) {
        long to = strtol(argv[2], NULL, 10);
        int32_t n = (int32_t)(to - position);
        if (n == 0 || labs(n) > STEPS_MAX - BACKLASH_STEPS) {
            printf("motor: goto %ld from %ld: nothing to do or over %d steps\r\n", to, (long)position, STEPS_MAX);
            return;
        }
        int8_t d = n < 0 ? -1 : 1;
        int32_t extra = last_dir && d != last_dir ? BACKLASH_STEPS : 0;   /* the turn-round's slack, same ramp */
        motor_run(n + d * extra, MOTOR_RATE, false, NULL, true, &m);
        position = (int32_t)to;
        printf("motor: moved %ld in %lu ms, hall %s\r\n", (long)m.done, (unsigned long)m.ms, m.hall ? "on" : "off");
        printf("motor: at %ld\r\n", (long)position);
        return;
    }
    printf("motor: move <steps> [rate] | goto <position> | home | hold <ms> | off\r\n");
}
SHELL_CMD_EXPORT_ALIAS(cmd_motor, motor, the stepper: move steps [rate] / goto position / home / hold ms / off);

static void vmot_timed_off(TimerHandle_t t)
{
    (void)t;
    if (!vmot_alone)
        return;
    all_off();
    vmot_alone = false;
    printf("vmot: off (limit)\r\n");
}

/* `vmot on|off` (tests/test013): VMOT_EN with the DRV8833's outputs all low - the boost alone, the driver awake with its
 * outputs off; on ends by itself after VMOT_MAX_MS; `vmot` the state */
static void cmd_vmot(int argc, char **argv)
{
    init();
    if (!vmot_limit && (vmot_limit = xTimerCreate("vmot", pdMS_TO_TICKS(VMOT_MAX_MS), pdFALSE, NULL,
                                                  vmot_timed_off)) == NULL)
        vAssertCalled();
    if (argc > 1 && !strcmp(argv[1], "on")) {
        if (running) {
            printf("vmot: the motor runs\r\n");
            return;
        }
        coils(0);
        vmot_alone = true;
        uint32_t us = vmot_up();
        if (xTimerReset(vmot_limit, 0) != pdPASS)
            vAssertCalled();
        printf("vmot: on, waited %lu us before a move may start (off by itself after %d ms)\r\n", (unsigned long)us,
               VMOT_MAX_MS);
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "off")) {
        (void)xTimerStop(vmot_limit, 0);
        vmot_alone = false;
        if (!running)
            all_off();
        printf("vmot: off\r\n");
        return;
    }
    printf("vmot: %s\r\n", bflb_gpio_read(gpio, PIN_VMOT_EN) || vmot_alone ? "on" : "off");
}
SHELL_CMD_EXPORT_ALIAS(cmd_vmot, vmot, VMOT_EN with the motor outputs low: on / off (on ends by itself after 30 s));

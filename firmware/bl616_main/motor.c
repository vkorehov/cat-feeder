/*
 * The stepper and the Hall home sensor (motor.h; DESIGN.md 10; tests/test015, test016), and their console commands:
 *
 *   hall                         IO11: `hall: on` (low: the magnet over U2) / `hall: off`
 *   motor move <steps> [rate]    RAW: exactly the steps asked (the tests need that), negative = the other way; full
 *                                steps on both windings (the DRV8833 inputs AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15 in
 *                                tools/motor_bench.py's two-phase sequence), ramped 40 -> rate (default MOTOR_RATE, 513) -> 40
 *                                steps/s at 300 steps/s^2 (a short move is a triangle), VMOT_EN (IO29: the boost and
 *                                nSLEEP) on 5 ms before, off after. `motor: edge on|off +<n>` per Hall edge (n = steps
 *                                from the move's start), then `motor: moved <steps> in <ms> ms, hall on|off`
 *   motor goto <position>        the feeding moves' entry point: to a position in steps, BACKLASH_STEPS added inside the
 *                                same ramped move when the direction turns round; then `motor: at <position>`
 *   motor home                   homing, always ending with a move in HOME_DIR (HOME_* constants measured in
 *                                test015; towards home from the side kept in flash); `motor: home at <n>, approach
 *                                <dir>, clear <steps>` (n: the old position of home) or `motor: home not found`
 *   motor park                   from home to the rest position: just past the edge where the sensor turns off in
 *                                HOME_DIR (the upper disc further closed); `motor home` from there is short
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
 * The interrupt's work is in floating point: step_isr() keeps the interrupted code's FPU state round it.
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
#include "bflb_pwm_v2.h"
#include "bflb_timer.h"
#include "shell.h"
#include "easyflash.h"

#include "board_pins.h"
#include "crash_rec.h"
#include "metrics.h"

/* steps/s at both ends of every move: 40 since 2026-11-27 (user), was 20 (motor_bench.py V0): held constant, 20
 * stalled the assembled feeder part-way (446 of 700 steps lost), 40 lost none, 60 a few (tests/test015 HISTORY) */
#define V0           40.0f
static float v0 = V0;               /* `motor v0 <steps/s>`: test only, gone with a reset (how V0 was
                                     * found, tests/test015 2026-11-27) */
/* steps/s^2: 300 since 2026-11-27 (user: "always use soft"), was 600: braked by hand at 184 steps/s the 300 ramp was
 * harder to stop than 600, and 1500 stalled (tests/test014 HISTORY) */
#define ACCEL        300.0f
static float accel = ACCEL;         /* `motor accel <steps/s^2>`: test only, gone with a reset (torque by hand, test014) */
#define RATE_MAX     600.0f        /* `motor move`'s highest rate (400 until 2026-12-14) */
#define STEPS_MAX    20000
/* `motor move` alone may go on for half an hour at 320 steps/s (user 2026-12-09, measuring the supply on the scope:
 * "keep it running", a move every 62 s was not that); the shell is held for the move, a reset ends it early */
#define MOVE_MAX     600000
#define VMOT_UP_MS   5              /* MT3608 boost up before the first step */
#define SETTLE_MS    0              /* the windings held this long before a move's first step and after its last one;
                                     * 0: as measured so far. Under test (user 2026-11-27: "too fast turn around?"):
                                     * `motor settle <ms>` */
static uint32_t settle_ms = SETTLE_MS;
#define EDGES        32
#define STALL_TRIES  3              /* TODO.txt SAFETY: a few retries, then the failure */
#define BACKOFF_STEPS GEARED(100)         /* the stall's back-off (ramped), away from the pinch */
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
static int32_t slow_at;                 /* from this step on at rate_slow, the ramp down to it before (motor_run_slow()) */
static float rate_slow;
/* motor_run_fill(): the step interrupt's part (step_work()): at the first "off" edge after an "on" edge the move's
 * end and its slow part are set from the edge */
static volatile bool recount, recounted;
static volatile int32_t recount_to, recount_slow, recount_at;
static volatile int32_t need_edge_by;   /* motor_close_through(): no "on" edge by this step of the move: it ramps down and
                                         * ends there (the magnet did not come by: steps lost in the cut); 0 = off */
static volatile bool hall_last;
static volatile uint32_t edge_n[EDGES]; /* edges in the ISR, printed by the caller's task */
static volatile bool edge_on[EDGES];
static volatile uint32_t edges;
static TaskHandle_t waiter;
static volatile bool move_over;         /* set by the step interrupt at the last step: the move's end is this flag, not
                                         * the task notification alone (the caller's task gets notified for other things
                                         * too: `presence now` during a feeding ended the fill's move at -448, 2026-11-27) */
static volatile bool vmot_alone;       /* `vmot on`: the boost on with the outputs low (tests/test013) */
static TimerHandle_t vmot_limit;
static int32_t position;                /* the shaft in steps (no backlash counted) */
static int8_t last_dir;                 /* the last move's direction, 0 none yet */

/* Which side of home the shaft is on, kept in flash (key motor_side) so that a homing after a reset never searches
 * towards the nearer end rib (tests/test015 2026-11-26: a blind search in + from the lower-open side pushed the disc
 * against its rib): '0' on the magnet for sure, '+' / '-' beyond it, 'p' parked at the rest position (motor_park()),
 * 'x' in the move from the rest position across home to the fill start (a restart in it: motor_home() looks a few
 * steps against HOME_DIR first), '?' not known (no home yet in this state, or another move across home was cut). State, not events: written before a move with where the shaft is until the move is
 * over, after it with where it stands; only when it changes (a feeding: about four writes). */
#define SIDE_KEY "motor_side"
static char side_now;                   /* 0: not read from flash yet */
static bool homed;                      /* the position counts from a home (this boot, or kept through HBN) */
static bool homing;                     /* motor_home() keeps the side itself */

static char side_get(void)
{
    if (!side_now) {
        char v = '?';
        size_t n = 0;
        if (ef_get_env_blob(SIDE_KEY, &v, 1, &n) != 1 || !strchr("0+-px", v))
            v = '?';
        side_now = v;
    }
    return side_now;
}

static void side_set(char v)
{
    if (side_get() == v)
        return;
    if (ef_set_env_blob(SIDE_KEY, &v, 1) != EF_NO_ERR)
        printf("motor: side not written\r\n");
    side_now = v;
}

static char side_of(int32_t p)
{
    return p > HOME_SURE_PLUS ? '+' : p < -HOME_SURE_MINUS ? '-' : '0';
}

/* The battery during every move, kept in flash (user 2026-11-27, after the board lost all power in a motor run and
 * the retained RAM with it: "track voltage during motor run and record it in nv ram"). Key bat_trace: written before
 * the move (moving, the battery then), after it (ended, the lowest reading), and DURING it only when the battery
 * falls below BAT_CRIT_MV / BAT_CRIT2_MV, once each: a flash write holds the step timer for milliseconds (a step may
 * be lost), which is accepted only where the supply is about to go. Read every BAT_TRACE_MS from motor_run()'s loop.
 * `motor bat` prints it. Two flash writes per move: a diagnostic for the bring-up, to review before the product */
#define BAT_KEY      "bat_trace"
#define BAT_TRACE_MS 250
#define BAT_CRIT_MV  3300
#define BAT_CRIT2_MV 3000
/* No stop on a low reading (user 2026-12-09: "simply remove this", "i dont want it reset that way"): until then a
 * reading under 2.5 V in a move switched the motor off and reset the board with a fatal error (2026-11-27, for a
 * missing cell); on the board with the boost fed from the cell (bugs/bug-001) it reset a motor that was turning.
 * The readings are still recorded (`motor bat`) */
static struct bat_trace {
    int32_t from, steps;                    /* the move: the position it started on, the steps asked */
    uint16_t start_mv, min_mv, last_mv;     /* before the move, the lowest during it, the last read */
    uint16_t min_ms;                        /* into the move at the lowest, /10 ms */
    uint8_t moving;                         /* 1: written at the start or at a critical low, the move did not end */
    uint8_t rate;                           /* steps/s / 4 (/ 2 until 2026-12-14: 513 steps/s did not fit) */
} bat;
static uint64_t bat_t0, bat_last;
static uint8_t bat_crit;

static void bat_store(void)
{
    (void)ef_set_env_blob(BAT_KEY, &bat, sizeof(bat));
}

static void bat_begin(int32_t steps, float r)
{
    int mv = metrics_bat_now();
    bat = (struct bat_trace){ .from = position, .steps = steps, .start_mv = mv > 0 ? mv : 0, .min_mv = mv > 0 ? mv : 0,
                              .last_mv = mv > 0 ? mv : 0, .moving = 1, .rate = (uint8_t)(r / 4) };
    bat_crit = 0;
    bat_store();
    bat_t0 = bat_last = bflb_mtimer_get_time_ms();
}

static void bat_poll(void)
{
    uint64_t now = bflb_mtimer_get_time_ms();
    if (now - bat_last < BAT_TRACE_MS)
        return;
    bat_last = now;
    int mv = metrics_bat_now();
    if (mv <= 0)
        return;
    bat.last_mv = mv;
    if (mv < bat.min_mv || !bat.min_mv) {
        bat.min_mv = mv;
        bat.min_ms = (now - bat_t0) / 10 > 65535 ? 65535 : (uint16_t)((now - bat_t0) / 10);   /* 655 s and later: 655 s */
    }
    uint8_t level = mv < BAT_CRIT2_MV ? 2 : mv < BAT_CRIT_MV ? 1 : 0;
    if (level > bat_crit) {                  /* the evidence first: the supply may be gone before the move ends */
        bat_crit = level;
        bat_store();
    }
}

static void bat_end(void)
{
    bat_poll();
    bat.moving = 0;
    bat_store();
}

static void bat_print(void)
{
    struct bat_trace b;
    size_t n = 0;
    if (ef_get_env_blob(BAT_KEY, &b, sizeof(b), &n) != sizeof(b)) {
        printf("motor: no battery record of a move yet\r\n");
        return;
    }
    printf("motor: last move from %ld, %ld steps at %d steps/s: battery %u mV before, lowest %u mV at %u ms, last read "
           "%u mV, %s\r\n", (long)b.from, (long)b.steps, b.rate * 4, b.start_mv, b.min_mv, b.min_ms * 10, b.last_mv,
           b.moving ? "DID NOT END (power lost or a reset during the move)" : "ended");
}

static bool hall_on(void)
{
    return !bflb_gpio_read(gpio, PIN_HALL_IN);   /* push-pull, low while the magnet is near (DRV5032FA) */
}

/* The drive: MICRO_N microsteps per full step (user 2026-11-28: "try smooth drive", "super smooth", "definitely
 * great improvement"; measured by microphone at 184 steps/s: -50 dB against the full steps' -39 dB, the room -63 dB;
 * the same Hall edges, no step lost); `motor micro <n> [gain %]` changes it until a reset (test only). The noise is the
 * pinion's teeth rattling in the play under the full steps' 1.8 deg jerks, TODO.txt): n microsteps per full step, the
 * windings driven by PWM on the DRV8833's four inputs (IO0, IO1, IO10, IO15 = PWM0 channels 0..3, single-ended) at
 * 25 kHz, slow decay (one input high, the other chopped). Winding A = gain x cos, B = gain x sin of the electrical
 * angle, clipped at the full voltage: at gain 141 % every full-step position has both windings fully on as the full
 * steps do (no holding torque given up: "we will not sacrifice torque"), and the change between them is spread over
 * n small moves. Steps, positions, ramps and the Hall check stay in full steps. n 1: plain full steps on the GPIOs */
#define MICRO_N    8
#define PWM_PERIOD 800                  /* 40 MHz / 2 / 800 = 25 kHz */
static int micro_n = MICRO_N, micro_gain = 141;
/* the close that cuts granules (motor_cut_drive(), motor.h): the same 8 microsteps at CUT_GAIN, the windings held
 * fully on for longer round every full-step position. Calculated (tools/motor_model.py, mean pull-out at 120 steps/s):
 * full steps 6.63 N.cm, gain 141 % 5.97 (90 %), 200 % 6.32 (95 %), 283 % ~6.45, 400 % 6.55 (99 %); the lowest torque
 * inside a step is the same 5.2 N.cm for all of them (one winding passes zero in full steps too). Measured on the
 * feeder by microphone 2026-12-13, the close at 120 steps/s: full steps -43.8 dB, gain 400 % -52.2, 283 % -49.8,
 * 200 % -58.4, 141 % -55.7 (the room -56 .. -65): 200 % is the knee, 95 % of the full steps' torque at the microsteps'
 * noise. 16 microsteps no quieter (-58.3). After the first miss (the magnet not seen, a retry) plain full steps. */
#define CUT_GAIN   200
static bool cut_drive;                  /* motor_cut_drive(): the moves at CUT_GAIN */
static bool full_steps;                 /* a cut retry: every move in plain full steps until motor_cut_drive(false) */

void motor_cut_drive(bool on)
{
    cut_drive = on;
    full_steps = false;
}

static int drive_n(void)
{
    return full_steps ? 1 : micro_n;
}
static struct bflb_device_s *pwm;
static bool pwm_pins;                   /* the four inputs on the PWM function now */
static volatile int micro_u;            /* the microstep inside the electrical turn, 0 .. 4 n - 1 */

static void pwm_drive(int u)
{
    float th = (0.25f + (float)u / (float)micro_n) * 1.5707963f;    /* phase 0 = 45 deg: both windings + */
    float g = (float)(cut_drive ? CUT_GAIN : micro_gain) / 100.0f;
    float d[2] = { cosf(th) * g, sinf(th) * g };
    for (int w = 0; w < 2; w++) {
        float a = fabsf(d[w]) > 1.0f ? 1.0f : fabsf(d[w]);
        uint16_t chop = (uint16_t)((1.0f - a) * PWM_PERIOD);         /* the other input's high time: slow decay */
        int hi = d[w] >= 0 ? 0 : 1;                                  /* IN1 high: +, IN2 high: - */
        bflb_pwm_v2_channel_set_threshold(pwm, (uint8_t)(w * 2 + hi), 0, PWM_PERIOD);
        bflb_pwm_v2_channel_set_threshold(pwm, (uint8_t)(w * 2 + !hi), 0, chop);
    }
}

static void pwm_begin(void)
{
    if (!pwm) {
        pwm = bflb_device_get_by_name("pwm_v2_0");
        struct bflb_pwm_v2_config_s cfg = { .clk_source = BFLB_SYSTEM_XCLK, .clk_div = 2, .period = PWM_PERIOD };
        bflb_pwm_v2_feature_control(pwm, PWM_CMD_IO_SEL, PWM_IO_SEL_SINGLE_END);
        bflb_pwm_v2_init(pwm, &cfg);
        for (uint8_t ch = 0; ch < 4; ch++) {
            bflb_pwm_v2_channel_set_threshold(pwm, ch, 0, 0);
            bflb_pwm_v2_channel_positive_start(pwm, ch);
        }
        bflb_pwm_v2_start(pwm);
    }
    micro_u = phase * micro_n;
    pwm_drive(micro_u);
    for (int i = 0; i < 4; i++)
        bflb_gpio_init(gpio, pins[i], GPIO_FUNC_PWM0 | GPIO_ALTERNATE | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_1);
    pwm_pins = true;
}

static void coils(uint8_t bits)
{
    if (pwm_pins) {                      /* back to plain outputs: every level below is the GPIO's */
        for (int i = 0; i < 4; i++) {
            bflb_gpio_init(gpio, pins[i], GPIO_OUTPUT | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_0);
            bflb_gpio_reset(gpio, pins[i]);
        }
        pwm_pins = false;
    }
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
    float v = sqrtf(v0 * v0 + 2.0f * accel * (float)(s > 0 ? s : 0));
    float cap = rate;
    if (i >= slow_at)
        cap = rate_slow;
    else {                                   /* down to rate_slow by slow_at, never a stop between the two speeds */
        float d = sqrtf(rate_slow * rate_slow + 2.0f * accel * (float)(slow_at - 1 - i));
        if (d < cap)
            cap = d;
    }
    return v > cap ? cap : v;
}

/* the move ends after the ramp-down from where it is now (interrupts off or in the ISR) */
static void stop_soon_locked(void)
{
    float v = speed(done);
    int32_t down = (int32_t)ceilf((v * v - v0 * v0) / (2.0f * accel)) + 1;
    if (done + down < total)
        total = done + down;
}

static void step_work(void);

/* The step interrupt computes in floating point (the ramp's sqrtf, the microsteps' sin and cos), and it arrives in
 * whatever task runs: the FreeRTOS port keeps a task's FPU registers only across a switch (when they are dirty), not
 * across an interrupt, and a task may run with the FPU off (mstatus FS 0), where the first FPU instruction is an
 * illegal one. 2026-12-07 05:00:07 UTC, in the 05:00 feeding: crash "exception in task 'wifi fw'", mcause 2, mepc
 * pwm_drive()'s first instruction `fsw fs0` (mtval 0xf622), the board reset, the serving not given (report `reset`).
 * So the interrupt keeps the interrupted code's FPU state itself: the FPU on, all its registers and fcsr saved, the
 * work, all restored, FS as it was. This function itself has no floating point (its entry code must not touch the
 * FPU before it is on); step_work() does, and is never inlined into it. Never floating point in another interrupt
 * handler without the same */
#define FS_MASK 0x6000u
static uint32_t fpu_keep[33];
#define F4(op, n) #op " f" #n ", 4*" #n "(%0)\n"
#define F32(op) F4(op, 0) F4(op, 1) F4(op, 2) F4(op, 3) F4(op, 4) F4(op, 5) F4(op, 6) F4(op, 7) F4(op, 8) F4(op, 9) \
    F4(op, 10) F4(op, 11) F4(op, 12) F4(op, 13) F4(op, 14) F4(op, 15) F4(op, 16) F4(op, 17) F4(op, 18) F4(op, 19) \
    F4(op, 20) F4(op, 21) F4(op, 22) F4(op, 23) F4(op, 24) F4(op, 25) F4(op, 26) F4(op, 27) F4(op, 28) F4(op, 29) \
    F4(op, 30) F4(op, 31)
_Static_assert(__riscv_flen == 32, "fpu_keep holds 32-bit FPU registers");

static void step_isr(int irq, void *arg)
{
    (void)irq;
    (void)arg;
    uint32_t was, fs = FS_MASK;
    __asm volatile("csrrs %0, mstatus, %1" : "=r"(was) : "r"(fs));
    crash_rec_fp_check(was);                 /* who runs with the FPU off: counted for the metrics */
    __asm volatile(F32(fsw) "frcsr t0\n sw t0, 4*32(%0)" : : "r"(fpu_keep) : "t0", "memory");
    step_work();
    __asm volatile("lw t0, 4*32(%0)\n fscsr t0\n" F32(flw) : : "r"(fpu_keep) : "t0", "memory");
    __asm volatile("csrc mstatus, %0" : : "r"(fs));
    was &= FS_MASK;
    __asm volatile("csrs mstatus, %0" : : "r"(was));
}

static void __attribute__((noinline)) step_work(void)
{
    if (!bflb_timer_get_compint_status(timer, TIMER_COMP_ID_0))
        return;
    bflb_timer_compint_clear(timer, TIMER_COMP_ID_0);
    if (done >= total)
        return;
    if (pwm_pins) {
        micro_u = (micro_u + dir + 4 * micro_n) % (4 * micro_n);
        pwm_drive(micro_u);
        if (micro_u % micro_n)
            return;                      /* inside a full step: the same period again */
        phase = micro_u / micro_n;
    } else {
        phase = (phase + dir) & 3;
        coils(seq[phase]);
    }
    done++;
    if (need_edge_by > 0 && done >= need_edge_by && edge_on_at < 0) {
        need_edge_by = 0;
        stop_soon_locked();
    }
    bool h = hall_on();
    if (h != hall_last) {
        hall_last = h;
        if (h && edge_on_at < 0) {
            edge_on_at = done;
            if (stop_hall)
                stop_soon_locked();
        }
        if (!h && recount && !recounted && edge_on_at >= 0) {   /* motor_run_fill(): the rest of the move from this edge */
            recounted = true;
            recount_at = done;
            total = done + (recount_to > 1 ? recount_to : 1);
            slow_at = done + (recount_slow > 0 ? recount_slow : 0);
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
        move_over = true;
        vTaskNotifyGiveFromISR(waiter, &woken);
        portYIELD_FROM_ISR(woken);
        return;
    }
    bflb_timer_set_compvalue(timer, TIMER_COMP_ID_0, (uint32_t)(1e6f / speed(done) / (float)(pwm_pins ? micro_n : 1)));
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

bool motor_homed(void)
{
    init();
    return homed;
}

bool motor_side_plus(void)
{
    char side = side_get();
    return side == 'p' || side == (HOME_DIR > 0 ? '+' : '-');
}

bool motor_hall(void)
{
    init();
    return hall_on();
}

static volatile bool running;

/* live: during a move the steps made so far are in it (the feeding's simulated chamber follows the discs, feed.c) */
int32_t motor_position(void)
{
    return running ? position + dir * done : position;
}

int8_t motor_last_dir(void)
{
    return last_dir;
}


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
    homed = side_get() != '?';               /* the position kept through HBN counts from a home only then */
}

static void run(int32_t steps, float r, int32_t slow_from, float r_slow, bool stop_on_hall, bool (*poll)(void),
                bool verbose, struct motor_move *m);

void motor_run(int32_t steps, float r, bool stop_on_hall, bool (*poll)(void), bool verbose, struct motor_move *m)
{
    run(steps, r, INT32_MAX, r, stop_on_hall, poll, verbose, m);
}

void motor_run_slow(int32_t steps, int32_t fast, float r, float r_slow, bool (*poll)(void), struct motor_move *m)
{
    run(steps, r, fast, r_slow, false, poll, false, m);
}

static void run(int32_t steps, float r, int32_t slow_from, float r_slow, bool stop_on_hall, bool (*poll)(void),
                bool verbose, struct motor_move *m)
{
    init();
    if (!homing && homed) {                  /* never into an end rib (motor.h, measured) */
        int32_t to = HOME_DIR * (position + steps);
        int32_t in = to > MOTOR_LIMIT_EMPTY ? MOTOR_LIMIT_EMPTY : to < -MOTOR_LIMIT_FILL ? -MOTOR_LIMIT_FILL : to;
        if (in != to) {
            printf("motor: limit, to %ld instead of %ld\r\n", (long)(HOME_DIR * in), (long)(position + steps));
            steps = HOME_DIR * in - position;
            if ((steps > 0) != (HOME_DIR * (to - in) > 0))      /* already beyond it: no step further out */
                steps = 0;
        }
        if (steps == 0) {
            *m = (struct motor_move){ .edge_on = -1, .hall = hall_on() };
            return;
        }
    }
    if (!homing) {                           /* where the shaft is until this move is over */
        char a = side_of(position), b = side_of(position + steps);
        /* across home from the lower-open side (the feeding's first move, from the rest position to the fill start):
         * 'x', not '?': a restart in it must not search blind in HOME_DIR (motor_home()) */
        char lower = HOME_DIR > 0 ? '+' : '-';
        side_set(!homed ? '?' : a == b ? a : a == '0' ? b : b == '0' ? a : a == lower ? 'x' : '?');
    }
    bat_begin(steps, r);
    running = true;
    total = abs(steps);
    dir = steps < 0 ? -1 : 1;
    rate = r;
    slow_at = slow_from < 0 ? 0 : slow_from;
    rate_slow = r_slow;
    done = 0;
    edges = 0;
    edge_on_at = -1;
    stop_hall = stop_on_hall;
    hall_last = hall_on();
    move_over = false;
    waiter = xTaskGetCurrentTaskHandle();
    (void)ulTaskNotifyTake(pdTRUE, 0);
    (void)vmot_up();
    uint64_t t0 = bflb_mtimer_get_time_ms();
    if (drive_n() > 1)
        pwm_begin();                         /* the same hold, by PWM */
    else
        coils(seq[phase]);                   /* the rotor held where it stands, the first step after one period */
    if (settle_ms)
        vTaskDelay(pdMS_TO_TICKS(settle_ms));    /* the boost up and the rotor pulled into its phase before it turns */
    bflb_timer_set_compvalue(timer, TIMER_COMP_ID_0, (uint32_t)(1e6f / speed(0) / (float)drive_n()));
    bflb_timer_start(timer);
    uint32_t printed = 0;
    for (;;) {                               /* the edges as they come; the step timing is the timer's */
        (void)ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(20));
        bool end = move_over;
        for (; printed < edges; printed++)
            if (verbose)
                printf("motor: edge %s +%lu\r\n", edge_on[printed] ? "on" : "off", (unsigned long)edge_n[printed]);
        if (end)
            break;
        bat_poll();
        if (poll && poll()) {
            taskENTER_CRITICAL();
            stop_soon_locked();
            taskEXIT_CRITICAL();
        }
    }
    if (settle_ms)
        vTaskDelay(pdMS_TO_TICKS(settle_ms));    /* held until the disc stands, then off */
    all_off();                               /* settle_ms 0: at once after the ramp down, within 10 ms of the last step */
    printf("motor: off\r\n");
    m->ms = (uint32_t)(bflb_mtimer_get_time_ms() - t0);
    m->done = dir * done;
    m->edge_on = edge_on_at;
    m->edge_off = -1;
    for (uint32_t i = 0; i < edges && i < EDGES; i++)
        if (!edge_on[i] && edge_on_at >= 0 && (int32_t)edge_n[i] > edge_on_at) {
            m->edge_off = (int32_t)edge_n[i];
            break;
        }
    m->hall = hall_on();
    running = false;                         /* before the count moves into position: motor_position() never has it twice */
    position += m->done;
    last_dir = dir;
    bat_end();
    if (!homing && homed)
        side_set(side_of(position));
    if (verbose && edges >= EDGES)
        printf("motor: more than %d edges, the rest not logged\r\n", EDGES);
}

/* an approach in HOME_DIR stopping at the "on" edge, then to the magnet's centre (edge + half the window). The last
 * move always runs in HOME_DIR (DESIGN.md 10: homing ends sealing the upper valve, the backlash and the sensor's
 * hysteresis taken up on that side): run past the centre while ramping down -> back against HOME_DIR by the overshoot +
 * HOME_CLEAR_STEPS, then the exact count in HOME_DIR to the centre */
static int32_t approach_edge;           /* approach(): steps to the magnet's edge, -1 none */

static struct motor_retries retries;    /* motor_retries_get() */
static int32_t retry_back;              /* a retry backed off this far from the jam before its move towards home; 0 none */

/* a retry's move towards home met the magnet's edge after e steps: the jam's place (motor.h jam_at) */
static void jam_found(int32_t e)
{
    if (retry_back > 0 && e >= 0) {
        retries.jam_at = HOME_DIR * (HOME_EDGE_IN - (e - retry_back));
        printf("motor: the jam was at %ld (back %ld, edge after %ld)\r\n", (long)retries.jam_at, (long)retry_back,
               (long)e);
    }
    retry_back = 0;
}

void motor_retry_back(int32_t steps)
{
    retry_back = steps;
}

static bool approach(int32_t limit)
{
    struct motor_move m;
    motor_run(HOME_DIR * limit, MOTOR_RATE, true, NULL, false, &m);
    approach_edge = m.edge_on;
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

static bool hall_gone(void)
{
    return !hall_on();
}

/* in HOME_DIR until the sensor turns off, at most limit steps; the position then counts from that edge (HOME_EDGE_OFF)
 * plus the run-out of the ramp down. Starts on the magnet */
static int32_t found_off;               /* motor_home_found() */
static bool found_short;

int32_t motor_home_found(bool *was_short)
{
    *was_short = found_short;
    return found_off;
}

static bool to_rest_edge(int32_t limit)
{
    struct motor_move m;
    motor_run(HOME_DIR * limit, HOME_REST_RATE, false, hall_gone, false, &m);
    for (uint32_t i = 0; i < edges && i < EDGES; i++)
        if (!edge_on[i]) {
            int32_t counted = position;
            position = HOME_DIR * (HOME_EDGE_OFF + (abs(m.done) - (int32_t)edge_n[i]));
            found_off = counted - position;
            return !hall_on();
        }
    return false;
}

bool motor_park(void)
{
    init();
    if (!homed || !hall_on())
        return false;
    int32_t at = position;
    homing = true;                           /* the side kept by hand: 'p' only once it stands there */
    bool ok = to_rest_edge(HOME_EDGE_OFF - HOME_DIR * at + HOME_REST_LIMIT);
    homing = false;
    side_set(ok ? 'p' : side_of(position));
    printf(ok ? "motor: parked at %ld\r\n" : "motor: rest edge not found (at %ld)\r\n", (long)position);
    return ok;
}

void motor_rest(void)
{
    struct motor_move m;
    init();
    int32_t n = HOME_DIR * HOME_REST_STEPS - position;
    if (n)
        motor_run(n, MOTOR_RATE, false, NULL, false, &m);
    side_set('p');
    printf("motor: at rest by the count (%ld)\r\n", (long)position);
}

bool motor_home(void)
{
    struct motor_move m;
    init();                                  /* a feeding's homing can be the first motor call after a start: without it
                                              * hall_on() read through a NULL gpio (three crashes, 2026-11-26/27) */
    int32_t old = position;
    char side = side_get();
    bool found = false;
    homing = true;
    if (side == 'p' && !hall_on()) {         /* at the rest position: the short homing */
        motor_run(-HOME_DIR * HOME_REST_BACK, MOTOR_RATE, false, NULL, false, &m);
        if (hall_on() && to_rest_edge(HOME_REST_BACK + HOME_REST_LIMIT)) {
            homing = false;
            homed = true;
            found_short = true;
            printf("motor: home (short) at %ld\r\n", (long)position);
            return true;                     /* 'p' stays: it stands on the rest position again */
        }
        side = HOME_DIR > 0 ? '+' : '-';     /* not there: the full homing from the lower-open side */
        side_set(side);
    } else if (side == 'p') {                /* the magnet seen where it should not be: the full homing */
        side = '0';
    }
    if (!hall_on() && (side == 'x' || side == '?')) {
        /* a restart in the move from the rest position across home ('x'), or no side kept: a short look against
         * HOME_DIR first. From the rest position's side of the magnet it reaches the magnet within
         * HOME_PEEK_STEPS (the sensor turns on at HOME_EDGE_BACK moving that way); the blind search in HOME_DIR from there ran into the lower-open rib and pushed on it (user
         * 2026-11-27, twice, after tests/test136's restart in a feeding). Further along that move the look is
         * harmless: it ends at the fill start, far from the other rib */
        printf("motor: side %c, a look of %d steps against HOME_DIR first\r\n", side, HOME_PEEK_STEPS);
        motor_run(-HOME_DIR * HOME_PEEK_STEPS, MOTOR_RATE, true, NULL, false, &m);
        if (!hall_on() && side == 'x')
            side = HOME_DIR > 0 ? '-' : '+';     /* past the magnet: the upper-open side, the approach as it is */
    }
    if (!hall_on() && side == '?') {         /* no side kept and no magnet near: blind, HOME_DIR first */
        printf("motor: side not known, blind search\r\n");
        found = approach(HOME_BLIND_STEPS);
        if (!found)                          /* it was the lower-open side: back to the magnet */
            motor_run(-HOME_DIR * 2 * HOME_BLIND_STEPS, MOTOR_RATE, true, NULL, false, &m);
    } else if (!hall_on() && side == (HOME_DIR > 0 ? '-' : '+')) {
        found = approach(HOME_BLIND_STEPS);  /* the upper-open side: the approach as it is */
        if (found)
            jam_found(approach_edge);        /* a retry's homing (its back-off before it): where the disc was held */
    } else if (!hall_on()) {                 /* the lower-open side: towards home until the magnet */
        motor_run(-HOME_DIR * HOME_BLIND_STEPS, MOTOR_RATE, true, NULL, false, &m);
    }
    if (!found && hall_on()) {               /* on the magnet (anywhere on it): off it to the upper-open side, then the approach */
        motor_run(-HOME_DIR * HOME_OFF_STEPS, MOTOR_RATE, false, NULL, false, &m);
        if (!hall_on()) {
            side_set(HOME_DIR > 0 ? '-' : '+');
            /* the sensor stays on to ~541 steps on that side (its off edge, motor.h) and turns on again only at
             * HOME_EDGE_IN (358): a start from that band needs up to 183 steps more than HOME_OFF_STEPS to see the
             * edge; +100 fell a few steps short ("home not found" after a restart in a return move, 2026-11-27) */
            found = approach(HOME_OFF_STEPS + 300);
        }
    }
    homing = false;
    homed = found;
    if (!found) {
        side_set('?');
        return false;
    }
    printf("motor: home at %ld, approach %+d, clear %d\r\n", (long)(old - position), HOME_DIR, HOME_CLEAR_STEPS);
    found_off = old - position;
    found_short = false;
    position = 0;
    side_set('0');
    return true;
}

bool motor_run_fill(int32_t to, int32_t fast, float r, float r_slow, bool (*poll)(void), struct motor_move *m,
                    int32_t *err)
{
    init();
    char side = side_get();
    *err = 0;
    *m = (struct motor_move){ .edge_on = -1, .edge_off = -1, .hall = hall_on() };
    if (m->hall || (side != 'p' && side != (HOME_DIR > 0 ? '+' : '-')))
        return false;
    bool counted = homed && HOME_DIR * position > HOME_SURE_PLUS;
    if (!counted)
        position = HOME_DIR * MOTOR_LIMIT_EMPTY;    /* no count (a reset): as far out as it can stand */
    int32_t lead = HOME_DIR * position;
    side_set('x');                           /* across home: a restart in it looks against HOME_DIR first (motor_home()) */
    recount_to = to - HOME_EDGE_OUT;
    recount_slow = fast - HOME_EDGE_OUT;
    recounted = false;
    recount = true;
    homing = true;                           /* the side kept by hand, no travel limit on a count not yet set */
    run(-HOME_DIR * (lead + (counted ? to : HOME_EDGE_OUT + HOME_REST_LIMIT)), r, lead + fast, r_slow, false, poll, false, m);
    homing = false;
    recount = false;
    if (!recounted) {
        homed = false;
        side_set('?');
        return false;
    }
    int32_t by_count = position;
    position = -HOME_DIR * (HOME_EDGE_OUT + (abs(m->done) - recount_at));
    if (counted)
        *err = by_count - position;
    homed = true;
    side_set(side_of(position));
    return true;
}

static int32_t home_error;
static uint32_t home_retries;           /* motor_home_retries() */

uint32_t motor_home_retries(void)
{
    return home_retries;
}

void motor_retries_get(struct motor_retries *out)
{
    *out = retries;
}

int32_t motor_home_error(void)
{
    return home_error;
}

/* the quick way home by the count (motor.h). A move that starts off the magnet must see the sensor turn on at its
 * count; one that starts on it (a small opening) cannot be checked by an edge and ends on the count alone */
/* the cut retry (motor.h CUT_*): pushes and saw strokes towards home, each ended by the magnet; *saw: the magnet
 * came on a saw stroke (else on a push) */
static bool cut_through(bool *saw)
{
    struct motor_move m;
    *saw = false;
    full_steps = cut_drive;                  /* the first close missed the magnet: full steps from here (CUT_GAIN) */
    for (int k = 1; k <= CUT_TRIES; k++) {
        home_retries++;
        retries.push++;
        printf("motor: magnet not seen on the way back: cut try %d of %d\r\n", k, CUT_TRIES);
        motor_run(-HOME_DIR * CUT_BACK_STEPS, MOTOR_CLOSE_RATE, false, NULL, false, &m);
        motor_run(HOME_DIR * CUT_PUSH_STEPS, CUT_RATE, true, NULL, false, &m);
        if (hall_on()) {
            retry_back = CUT_BACK_STEPS;
            jam_found(m.edge_on);
            return true;
        }
        for (int i = 0; i < SAW_CYCLES; i++) {
            retries.saw++;
            motor_run(-HOME_DIR * SAW_BACK_STEPS, MOTOR_CLOSE_RATE, false, NULL, false, &m);
            motor_run(HOME_DIR * SAW_FWD_STEPS, CUT_RATE, true, NULL, false, &m);
            if (hall_on()) {
                *saw = true;
                retry_back = SAW_BACK_STEPS;
                jam_found(m.edge_on);
                return true;
            }
        }
    }
    return false;
}

static bool home_quick(void)
{
    struct motor_move m;
    int32_t from = position, want = HOME_DIR * HOME_EDGE_IN;
    bool off = !hall_on();
    if (!homed)
        return false;
    if (from * HOME_DIR > 0) {               /* the lower-open side: past home, then back in HOME_DIR */
        motor_run(-from - HOME_DIR * HOME_TAKEUP_STEPS, MOTOR_RATE, false, NULL, false, &m);
        want = HOME_DIR * HOME_EDGE_BACK;
    } else if (from != 0) {
        motor_run(-from, MOTOR_CLOSE_RATE, false, NULL, false, &m);   /* the close that cuts: slow, CUT_GAIN (feed.c) */
    } else {
        return hall_on();
    }
    home_error = 0;
    if (off) {
        if (m.edge_on < 0) {
            home_error = HOME_ERR_UNSEEN;    /* the magnet never came by: blocked or steps lost */
            /* steps lost on the way back from the fill: a granule cut by the closing disc held it (user 2026-12-04:
             * "it might loose steps, so if magnet is not sensed try longer trip"; 2026-12-11: "a retry built to cut",
             * "a sawing retry", full steps): cut_through(), then home on the magnet exactly (motor_home() from on the
             * magnet). Not from the lower-open side (its move ends past home on purpose) */
            bool saw;
            if (from * HOME_DIR < 0 && cut_through(&saw)) {
                if (!motor_home())
                    return false;
                printf("motor: freed by a %s\r\n", saw ? "saw stroke" : "push");
                if (saw)
                    retries.freed_saw++;
                else
                    retries.freed_push++;
                return true;
            }
            return false;
        }
        home_error = from + (m.done < 0 ? -m.edge_on : m.edge_on) - want;
        if (abs(home_error) > HOME_EDGE_TOL) {
            /* the edge came, just not at the count: steps were lost on the way (2026-12-04 22:00: a granule cut by
             * the closing disc, 48 steps). The edge tells where the shaft is, so the count is set from it and the
             * return goes on; no back-off (that reopened the upper disc) and no full homing. Only a return from the
             * upper-open side (its edge is the one measured with HOME_EDGE_IN) */
            if (from * HOME_DIR >= 0)
                return false;
            printf("motor: home edge %ld steps off the count: the count set from the edge\r\n", (long)home_error);
            position -= home_error;
        }
    }
    if (position != 0)                       /* from the lower-open side: the last move in HOME_DIR */
        motor_run(-position, MOTOR_RATE, false, NULL, false, &m);
    return hall_on();
}

bool motor_return_home(void)
{
    init();
    retry_back = 0;
    if (home_quick()) {
        side_set('0');
        return true;
    }
    for (int k = 0; k < STALL_TRIES; k++) {
        /* stop, reverse a little, release (no holding current), then the full homing */
        struct motor_move m;
        full_steps = cut_drive;              /* a retry of the close that cuts: full steps (CUT_GAIN) */
        home_retries++;
        retries.backoff++;
        printf("motor: home not at the expected count (%ld; try %d of %d): back off\r\n", (long)home_error, k + 1,
               STALL_TRIES);
        retry_back = last_dir == HOME_DIR ? BACKOFF_STEPS : 0;    /* backed off from a jam on the way home */
        motor_run(-last_dir * BACKOFF_STEPS, MOTOR_RATE, false, NULL, false, &m);   /* ends de-energised */
        vTaskDelay(pdMS_TO_TICKS(500));
        if (motor_home()) {
            printf("motor: freed by the back-off\r\n");
            retries.freed_backoff++;
            return true;
        }
    }
    return false;
}

/* THE CLOSE AND THE EMPTYING IN ONE MOVE (user 2026-12-14: "after we cut granulas, we can accelerate to fully open
 * location, after we med magnet"; 2026-12-15: "there is stop on closing cycle, please dont do stop, continnue without
 * stop until magnet is met"): from the upper-open side in HOME_DIR across home to `to` steps on the lower-open side,
 * no stop on the magnet. The magnet is checked in passing by the step interrupt:
 *  - its "off" edge (HOME_EDGE_OFF past home, moving this way) sets the rest of the move, so the move ends `to` from
 *    home whatever steps the cut lost before it (the mechanism of motor_run_fill());
 *  - no "on" edge by CLOSE_EDGE_LATE steps after its place by the count: the move ramps down and ends (a granule holds
 *    the disc), false, the count still on the upper-open side: the caller's motor_return_home() then does what a
 *    close always did (on to the count's home, the cut retry, back-offs).
 * true: the shaft stands `to` from home by the edge, *err = the "on" edge against the count (as motor_home_error()).
 * false also when it cannot start (no count, the sensor on, too near home) and when the "on" edge came but the "off"
 * edge did not: the count is then set from the "on" edge and the caller's motor_return_home() brings it home */
bool motor_close_through(int32_t to, bool (*poll)(void), struct motor_move *m, int32_t *err)
{
    init();
    *err = 0;
    *m = (struct motor_move){ .edge_on = -1, .edge_off = -1, .hall = hall_on() };
    int32_t from = position, lead = -HOME_DIR * from;
    if (!homed || m->hall || lead <= -HOME_EDGE_IN + HOME_EDGE_TOL)
        return false;
    side_set('x');
    recount_to = to - HOME_EDGE_OFF;
    recount_slow = recount_to;
    recounted = false;
    recount = true;
    need_edge_by = lead + HOME_EDGE_IN + CLOSE_EDGE_LATE;
    homing = true;                           /* the side kept by hand */
    run(HOME_DIR * (lead + to), MOTOR_CLOSE_RATE, lead + to, MOTOR_CLOSE_RATE, false, poll, false, m);
    homing = false;
    recount = false;
    need_edge_by = 0;
    if (m->edge_on < 0) {                    /* stopped by the count: the magnet never came by */
        home_error = HOME_ERR_UNSEEN;
        side_set(side_of(position));
        printf("motor: close: no magnet by %ld steps, stopped at %ld by the count\r\n",
               (long)(lead + HOME_EDGE_IN + CLOSE_EDGE_LATE), (long)position);
        return false;
    }
    home_error = *err = from + HOME_DIR * m->edge_on - HOME_DIR * HOME_EDGE_IN;
    if (!recounted) {                        /* the "on" edge alone: the count from it */
        position = HOME_DIR * (HOME_EDGE_IN + (abs(m->done) - m->edge_on));
        side_set(side_of(position));
        printf("motor: close: the magnet's off edge not met, at %ld by its on edge\r\n", (long)position);
        return false;
    }
    position = HOME_DIR * (HOME_EDGE_OFF + (abs(m->done) - recount_at));
    side_set(side_of(position));
    printf("motor: close through home, the count %ld off at the magnet, now at %ld\r\n", (long)*err, (long)position);
    return true;
}

static void cmd_hall(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    printf("hall: %s\r\n", motor_hall() ? "on" : "off");
}
SHELL_CMD_EXPORT_ALIAS(cmd_hall, hall, the Hall home sensor IO11: on = magnet);

/* both windings on in the current full step for ms (at most HOLD_MAX_MS), no stepping: the full load (`motor hold`,
 * tests/test013; the server's hold order, presence.c, bugs/bug-001). The battery is read every HOLD_BAT_MS during it:
 * its average and lowest, mV (-1: no reading) */
#define HOLD_BAT_MS 250
void motor_hold(uint32_t ms, int *avg, int *min)
{
    long sum = 0;
    int n = 0, lo = -1;
    if (ms > HOLD_MAX_MS)
        ms = HOLD_MAX_MS;
    init();                              /* the server's hold order comes before any move: without it the pins' device
                                          * was NULL and the board crashed at every check-in (2026-12-13) */
    running = true;
    (void)vmot_up();
    coils(seq[phase]);
    uint64_t t0 = bflb_mtimer_get_time_ms();
    while ((uint32_t)(bflb_mtimer_get_time_ms() - t0) + HOLD_BAT_MS <= ms) {
        vTaskDelay(pdMS_TO_TICKS(HOLD_BAT_MS));
        int mv = metrics_bat_now();
        if (mv >= 0) {
            sum += mv;
            n++;
            if (lo < 0 || mv < lo)
                lo = mv;
        }
    }
    uint32_t left = (uint32_t)(bflb_mtimer_get_time_ms() - t0);
    if (left < ms)
        vTaskDelay(pdMS_TO_TICKS(ms - left));
    off();
    running = false;
    *avg = n ? (int)(sum / n) : -1;
    *min = lo;
}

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
        printf("motor: hold %ld ms\r\n", ms);
        int avg, min;
        motor_hold((uint32_t)ms, &avg, &min);
        printf("motor: hold done, battery %d mV average, %d mV lowest\r\n", avg, min);
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "home")) {
        if (!motor_home())
            printf("motor: home not found\r\n");
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "park")) {
        (void)motor_park();
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "bat")) {
        bat_print();
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "accel")) {
        float a = argc > 2 ? strtof(argv[2], NULL) : accel;
        if (a < 50 || a > 10000) {
            printf("motor: accel 50..10000 steps/s^2\r\n");
            return;
        }
        accel = a;
        printf("motor: ramps at %d steps/s^2 (%s)\r\n", (int)accel, accel == ACCEL ? "the default" : "test, until a reset");
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "micro")) {
        long n = argc > 2 ? strtol(argv[2], NULL, 10) : micro_n, g = argc > 3 ? strtol(argv[3], NULL, 10) : micro_gain;
        if ((n != 1 && n != 2 && n != 4 && n != 8 && n != 16 && n != 32) || g < 50 || g > 400) {
            printf("motor: micro 1|2|4|8|16|32 [gain 50..400 %%]\r\n");
            return;
        }
        micro_n = (int)n;
        micro_gain = (int)g;
        printf("motor: %d microsteps per step, gain %d %% (%s)\r\n", micro_n, micro_gain,
               micro_n == MICRO_N ? "the default" : micro_n == 1 ? "full steps, test, until a reset" : "test, until a reset");
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "settle")) {
        long ms = argc > 2 ? strtol(argv[2], NULL, 10) : (long)settle_ms;
        if (ms < 0 || ms > 1000) {
            printf("motor: settle 0..1000 ms\r\n");
            return;
        }
        settle_ms = (uint32_t)ms;
        printf("motor: windings held %lu ms before and after every move (%s)\r\n", (unsigned long)settle_ms,
               settle_ms == SETTLE_MS ? "the default" : "test, until a reset");
        return;
    }
    if (argc > 1 && !strcmp(argv[1], "v0")) {
        float v = argc > 2 ? strtof(argv[2], NULL) : v0;
        if (v < 10 || v > MOTOR_RATE) {
            printf("motor: v0 10..%d steps/s\r\n", (int)MOTOR_RATE);
            return;
        }
        v0 = v;
        /* integers: this libc's printf read a %s after a %.0f from the wrong place (a load fault in strnlen, crash record
         * of 2026-11-27) */
        printf("motor: ramps start and end at %d steps/s (%s)\r\n", (int)v0, v0 == V0 ? "the default" : "test, until a reset");
        return;
    }
    if (argc > 2 && !strcmp(argv[1], "move")) {
        long n = strtol(argv[2], NULL, 10);
        float r = argc > 3 ? strtof(argv[3], NULL) : MOTOR_RATE;
        if (n == 0 || labs(n) > MOVE_MAX || r < v0 || r > RATE_MAX) {
            printf("motor: move 1..%d steps (negative = the other way), rate %d..%d steps/s\r\n", MOVE_MAX,
                   (int)v0, (int)RATE_MAX);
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
        if (m.done == n + d * extra)             /* the slack is not travel; a move cut at a travel limit keeps its count */
            position -= d * extra;
        printf("motor: moved %ld in %lu ms, hall %s\r\n", (long)m.done, (unsigned long)m.ms, m.hall ? "on" : "off");
        printf("motor: at %ld\r\n", (long)position);
        return;
    }
    printf("motor: move <steps> [rate] | goto <position> | home | park | hold <ms> | off | micro <n> [gain]\r\n");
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

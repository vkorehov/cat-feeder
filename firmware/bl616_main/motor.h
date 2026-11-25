/*
 * The stepper (DESIGN.md 10; motor.c): ramped full-step moves on both windings, timed by a hardware timer, the Hall
 * home sensor, the position and the last direction, homing, the stall check (TODO.txt SAFETY).
 */
#ifndef FEEDER_MOTOR_H
#define FEEDER_MOTOR_H

#include <stdbool.h>
#include <stdint.h>

#define MOTOR_RATE       184.0f     /* full steps/s, both windings (tools/motor_bench.py FEED_RATE, by ear 2026-11-24) */
#define MOTOR_FEED_STEPS 1584       /* a disc fully open: 95 deg at the disc on the 30 : 1 train (motor_bench.py) */

/* PLACEHOLDERS until tests/test015 measures them (DESIGN.md 10): the sign that moves from the upper-open (fill) side
 * towards the centre (closing the upper valve), the steps that always take the magnet off the sensor, how wide "on" is,
 * the longest search */
#define HOME_DIR          (+1)
#define HOME_CLEAR_STEPS  60
#define HOME_WINDOW_STEPS 20
#define HOME_SEARCH_STEPS (MOTOR_FEED_STEPS + HOME_CLEAR_STEPS)
/* the gear train's backlash, taken up when a move turns round: 0 until tests/test016 measures it */
#define BACKLASH_STEPS    0

struct motor_move {
    int32_t done;           /* steps made, signed */
    int32_t edge_on;        /* steps from the move's start at the first Hall "on" edge, -1 none */
    uint32_t ms;
    bool hall;              /* at the end */
};

/* one ramped move (20 -> rate -> 20 steps/s, 600 steps/s^2; a short one a triangle), VMOT_EN on 5 ms before; the
 * windings and VMOT_EN off at once after the ramp down (`motor: off`: never energised between moves, DESIGN.md 10). stop_on_hall: decelerate as soon as the Hall sensor turns on; poll (may be NULL)
 * is called every 20 ms from the caller's task and decelerates the move when it returns true. Prints `motor: edge
 * on|off +<n>` per edge when verbose. Blocks for the move */
void motor_run(int32_t steps, float rate, bool stop_on_hall, bool (*poll)(void), bool verbose, struct motor_move *m);
bool motor_hall(void);
int32_t motor_position(void);
int8_t motor_last_dir(void);
/* a move or a hold running, or `vmot on`: no HBN sleep */
bool motor_busy(void);
/* the full-step phase (0..3) the windings were last driven in */
int motor_phase(void);
/* at boot after a wake from HBN: the position, the last direction and the phase kept through the sleep (hbn_sleep.c) */
void motor_restore(int32_t position, int8_t last_dir, int phase);

/* homing (DESIGN.md 10): the approach in HOME_DIR, decelerating after the "on" edge; past the centre, back against
 * HOME_DIR by the overshoot + HOME_CLEAR_STEPS and the exact count in HOME_DIR to the magnet's centre (edge + half the
 * window): the last move always in HOME_DIR. Position 0 there. false: home not found (motor off) */
bool motor_home(void);
/* back to home from an open position with the stall check (TODO.txt SAFETY): the Hall must come at the expected count,
 * else stop, back off a little (ramped), release, retry; false after the retries (a pinch or lost steps: motor off) */
bool motor_return_home(void);

#endif

# test016 gear backlash: measured from the Hall edges and by hand, at home and at both open ends

Status: **pass 2026-11-27 on the Hall figure: the same edge from the two directions ~168 steps apart at the then 184 steps/s on the 30 : 1 gears (play + the sensor's hysteresis, tests/test015 step 2); part A's single steps on hold (they run at the speed that stalled); part B by eye: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now"); to run again on the 48.1 : 1 gears fitted 2026-12-14 (a new first stage, other play)** (2026-11-27; written 2026-11-25). Low level, **unassisted** (user 2026-11-25: "no manual assist needed": the Hall
sensor's very edge detects the motion; part B, one visual reading, is needed only once per magnet/sensor geometry to
learn the sensor's hysteresis h), on the **main firmware**'s console commands (no separate test firmware, user 2026-11-25).

## Why

Between the stepper and the discs are two printed stages (48.1 : 1 since 2026-12-14: pinion 12 -> middle gear 77, its
12 -> the disc's 90; 30 : 1 before, where the runs below were made), each with play (on 30 : 1: the pinion's teeth
0.19 mm, the middle gear on its M5 bolt ~0.3 mm, TODO.txt 2026-11-24). When the motor
reverses, it turns through the backlash before the discs move. The firmware needs that number:
- homing ends moving in the direction that seals the upper valve (DESIGN.md, Motor and homing), so at home the play is
  always taken up on the closing side; every move that reverses from there loses the backlash at the disc;
- the open positions (`MOTOR_FILL_STEPS` / `MOTOR_EMPTY_STEPS`, 2807 / 2374 steps on 48.1 : 1) are reached after a reversal: without the backlash added, the opening
  is short by it;
- the stall check (home expected at a step count, TODO.txt SAFETY) must allow for it;
- a value that grows over the weeks shows wear (the printed teeth, the middle gear's bore).

## Setup

As test015: V1 board with the main firmware, USB-C 1 to the bench PC (USB power, both windings), feeder assembled with
the 48.1 : 1 train, hopper **empty**, nothing in the openings. For the assisted part: a thin pointer (a strip of tape)
stuck on the gear disc's rim and a fixed mark (pen line on tape) on the frame beside it, so a movement of the disc of
~0.2 mm (~0.1 deg) is visible; good light.

## Needs

test015 done first (`HOME_DIR`, `HOME_CLEAR_STEPS`, the edge spread); the main firmware's `hall`, `motor move <steps> [rate]`,
`motor goto <position>`, `motor home`, `motor off` (firmware/bl616_main/motor.c); `mem`, `metrics`, `crash`. `motor move`
refuses a rate under the ramp's start (40 steps/s, motor.c V0): part A's single steps at 20 steps/s need `motor v0 20`
first (test only, until a reset). `BACKLASH_STEPS` in motor.h stays 0 until this test measures it.

## Steps

### A. On the very edge of the Hall sensor (no hands; user 2026-11-25: "use the very edge of the Hall sensor to detect motion")

Parked exactly where the sensor has just switched, the smallest movement of the arm switches it back, so the sensor
itself tells when the output starts to move after a reversal. The magnet sits on the output (the stop arm), the step
count on the motor.

1. **Park on the edge.** From the upper-open side of home, single steps `motor move +1 20` with >= 60 ms between them
   (more than one Hall sample per step: no sampling lag) until `hall` turns on: motor position p1. The output has just
   crossed the switch-on field (B_OP).
2. **Reverse until it switches back.** Single steps `-1`, the same pace, until `hall` turns off: p2. The arm moved back
   only after the play was taken up, and must also go back past the switch-off point (B_RP, further out than B_OP):
   **p1 - p2 = B + h** (B the backlash, h the sensor's hysteresis in steps; h is the magnet-sensor geometry, it does
   not change).
3. **Forward again** single steps until on: p3; p3 - p2 = B + h again. Back and forth like this 10 times, and the same
   on the other edge of the window (the lower-open side). Record the mean and spread of B + h.
4. No single Hall method separates B from h (each edge passed in the other direction differs by B + h, and so does
   the window's centre). **h comes from part B**: h = (B + h)_hall - B_hand. Once h is known, the firmware can measure
   B by itself at any time with steps 1-3 (wear of the printed teeth over the weeks) without a person.
5. The same at `MOTOR_RATE` (170 steps/s) with ramped moves (lag ~9 steps): only to see the lag; the firmware's self-check uses the
   single steps.

### B. By hand, once per magnet/sensor geometry (to learn h), at home and at both open ends

The runner moves one way far enough to take up the play, then reverses one step at a time and asks the person to
press Enter the moment the pointer leaves the mark.

4. **At home, back and forth** (user 2026-11-25: "move back and forth and I will tell when the main valve starts to
   move"). `motor home`. `motor move -200`: the play is
   taken up in -. Then `motor move +1 20` repeatedly, one step per 0.5 s; the runner counts the steps until the person
   says the main valve (the gear disc) started to move: n+. Then `motor move +50` more (play taken up in +), and single
   steps `-1` until the person says it moves: n-. Back and forth like this 5 times each way.
5. **At the upper-open end** (`motor goto -2807`, ramped) and **at the lower-open end** (`motor goto 2374`): the same
   as step 4 there. The gears mesh on different teeth at each end: runout of the printed gears shows as a different B.
6. If n+ and n- differ by more than 2 steps: the motor's own detent / the driver's step error is in it; report both,
   B_hand = their mean.
7. h = (B + h)_hall (step 3) - B_hand at home. It must be positive and the same on both edges of the window within
   the spreads; if not, the magnet is loose in its bore or the arm flexes: find out before the firmware takes either
   number.

### C. Under load (optional, after the feed tests)

8. Step 4 again with food in the hopper and the chamber full: the granules' drag can hold the discs against one side
   and show less play than empty. Record only; the firmware takes the empty value.

## Pass

B by hand and B + h on the Hall edge found at home, h positive and the same on both edges; B at both open ends recorded; spreads small enough that one constant
serves (all within +-3 steps of the mean), else the firmware needs B per position.
Results hardcoded as `BACKLASH_STEPS` (= (B + h)_hall - h) and `HALL_HYST_STEPS` (h) in firmware/bl616_main and DESIGN.md
section 10 (user 2026-11-25: "hardcode it in firmware and always apply on direction changes"): added to every move
that reverses direction, so the discs reach the commanded angle; the open positions and the stall check use it.

## Result

Partly run on the 30 : 1 gears, board 7C3E8262BA4F (V1), 2026-11-26 (HISTORY.md). Part A with single steps: **B + h = 93 steps on the upper-open edge (83 .. 105), 125 on
the lower-open edge (94 .. 143)**, i.e. 5.6 / 7.5 deg at the disc on 30 : 1 (the 48.1 : 1 gears: not measured). The scatter on the lower edge is wide and not
explained. BACKLASH_STEPS stays 0 in motor.h until h is known.

Open: all of it again on 48.1 : 1; 10 cycles per edge, step 5, part B (by hand: h), part C.

Open (test quality review, 2026-11-25): no run.py yet; step numbers repeat (A 1-5, B 4-7, C 8); part B's "press Enter when the pointer moves" is a person's judgement with no bound and nothing the board can detect (bound it, `r.hand`); memory only before / after (a `mem` per back-and-forth, >= 8).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot (power-on to console) | **MISSING** | - |  |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| B + h on the Hall edge, single steps (steps, spread, each edge) | **MISSING** | - |  |
| h, the sensor hysteresis (steps) | **MISSING** | - |  |
| B + h at `MOTOR_RATE` ramped (lag seen) | **MISSING** | - |  |
| B by hand at home, n+ / n- (steps) | **MISSING** | - |  |
| B by hand at the upper-open end | **MISSING** | - |  |
| B by hand at the lower-open end | **MISSING** | - |  |
| B in degrees at the disc (steps x 1.8 / 48.1) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the motor and Hall pins' parking to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

Per move / per serving: the motor's current from the cell (both windings 2.2-2.7 A through the 9.4 V boost, DESIGN.md 2) x VBAT x the move time (`motor: moved N in <ms> ms`), over the idle floor; per day with the schedule's servings (skill feeder-test-metrics 4). The sag on the cell from `bat` during a move (Voltage under load row). No battery-side meter (LEAKCAM rule).

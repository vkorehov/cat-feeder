# test013: the stepper's supply - the MT3608 boost (VMOT), its voltages idle, under load and off

Status: **pass 2026-11-27: 9.43 V with no load (2026-11-25); under load the motor runs every move from it and the cell sags ~0.5 V (tests/test014, `motor bat`); VMOT itself under the full load measured 2026-12-13 on the scope (the second V1 board, bench supply on short leads): held from 4.4 V down to 3.5 V at the board, 13 % down at 3.0 V; the other hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one chip), on the main firmware's console (no test
firmware, user 2026-11-25: "stepper needs to be powered, add a low level test for the boost and measuring voltages").
Before test015 (homing) and every motor test.

The circuit (V1 schematic POWER / STEP, checked 2026-11-25): U3 MT3608 from VBAT (IN, C7 10 uF), L1 10 uH
(APH0630T100M, 4.5 A), D8 SS34 to VMOT, C6 10 uF + C8 10 uF on VMOT, feedback R19 100 k (VMOT -> FB) / R20 6.8 k
(FB -> GND): **VMOT = 0.6 V x (1 + 100 / 6.8) = 9.42 V**. EN = VMOT_EN (IO29), which is also the DRV8833's nSLEEP (U4.1):
one pin wakes the boost and the driver together. Off: VMOT = VBAT minus D8's drop (the boost's path L1 -> D8 stays),
and R19 + R20 draw ~35 uA from the cell through it (tests/test020). The stepper (ACT 16HS2405L20, 25-26 ohm per
winding) draws ~0.37 A per winding at 9.4 V: both windings ~0.75 A from VMOT, ~2.2-2.7 A from the cell (TODO.txt), near
the BQ24072's ~2 A battery-path limit. Without current regulation (AISEN / BISEN to GND) the winding current is VMOT / R.

## Setup

Main firmware, USB-C 1 to the bench PC (console), the stepper on J5, the feeder assembled and homed (or the motor
free on the bench), a multimeter (DC V, and the A range in series where a step says so). Measuring points: **VMOT**
on C6 / C8's top pad or D8's cathode (the bar), **VBAT** on C7 / U3 pin 5, GND on J5's mounting tab or JB1 pin 1.
Steps 1-5 on USB power, steps 6-7 on the cell (VBUS out by the relay box: the console stays only with relay K4 alone,
cable.py; else read the meter only).

## Needs

Main firmware: `vmot on|off` (VMOT_EN with the DRV8833's outputs all low: the boost alone; stops by itself after
`VMOT_MAX_MS` 30 s), `motor hold <ms>` (both windings on in one full step, no stepping, at most 5 s: the full load),
`motor move` (test015), `bat`, `metrics` (vdd). All exist (firmware/bl616_main/motor.c).

## Steps

1. **Off:** after a reset, VMOT_EN low: VMOT = VBAT - D8's drop (~0.1-0.3 V at uA): record VBAT and VMOT. The DRV8833
   asleep (its outputs high-impedance: J5 pins float).
2. **On, no load:** `vmot on`: VMOT 9.42 V +- 3 % (9.14-9.70 V, the resistors' and FB's tolerance), within 5 ms
   (`vmot on` logs the time it waited before a move may start; the meter's reading settles); `vmot off`: VMOT back to
   step 1's value (C6 / C8 discharge into R19 / R20: ~2 ms).
3. **Full load:** `motor hold 3000` (both windings, 0.75 A from VMOT): VMOT during the hold (the meter's min hold):
   >= 9.0 V; VBAT during the hold (on USB power the charger feeds it); the board does not reset.
4. **Moving:** `motor move 1584` and back at `MOTOR_RATE` (170 steps/s since 2026-12-15; `motor move`'s default): VMOT during the move (min hold) >= 9.0 V; no reset; the Hall
   home found after (the supply does not cost steps).
5. **Boost efficiency:** with the meter in series at JB1 / the bench supply in place of the cell at 3.7 V: the input
   current at `motor hold` against VMOT x 0.75 A: efficiency (MT3608 datasheet ~85-90 % at this load); the
   input current must stay under the charger's ~2 A battery path (TODO.txt) - if not, one winding at a time on the
   cell (DESIGN.md 10's open point).
6. **On the cell:** steps 2-4 with VBUS out: VMOT the same; VBAT's sag during the hold (`bat` before / during / after,
   tests/test007), no BL616 brown-out (`metrics` rst unchanged, `evlog`); at a low cell (bench supply 3.4 V) the same.
7. **The safety limits:** `vmot on` and nothing more: off by itself at 30 s with a console line; `motor hold` refused
   above 5 s; after any stop (a `motor off`, a stall, a reset) VMOT_EN is low within 10 ms (step 1's VMOT).
8. **De-energised whenever idle** (DESIGN.md 10, user 2026-11-25): after every `motor move` (10 moves of 50-1584
   steps, both directions) and every `motor hold`: VMOT back to the off value (step 1) within 10 ms of the move's
   end line (the meter's reading and `vmot` = off), J5's four outputs floating (the meter across J5 pins 1-2 and 3-4:
   no voltage), the cell's current (step 5's meter) back to the idle floor. Also after `motor home`, a `feed`'s every
   phase (its log lines: `motor: off` between them) and a stall (`feed: stall`). 20 such checks: never a winding left
   on.
9. **Temperature:** after 10 x `motor hold 3000` 2 s apart: U3, L1, D8 and U4 by finger (warm, not hot) and the BL616
   die (`metrics` tdie).
10. **Memory:** `mem` before and after 20 `vmot` cycles and the holds: no leak.

## Pass

VMOT 9.42 V +- 3 % when on, >= 9.0 V under the full load and while moving, back to VBAT minus the diode when off; on in
5 ms; no reset on USB or on the cell; the cell's current at the full load recorded against the charger's ~2 A; the
safety limits hold; the motor is de-energised (VMOT off, outputs floating) within 10 ms after every move and stop.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, on USB power, no motor connected: `vmot on` gives **VMOT 9.43 V** on C6 and C8 (9.42 V nominal, band 9.14-9.70 V), the settle wait logged 4.1-4.7 ms; off: 4.30 V at VBAT 4.36 V (test001). No reset, no crash record over ~4 min on.

**VMOT under the full load, 2026-12-13** (step 3 and 5's supply sweep; the second V1 board 7C3E8262B1E9 with the boost
fed from the cell's node, a bench supply on short leads in place of the cell, no USB, `motor hold` ordered over
Wi-Fi, the scope on the battery node and on VMOT; all 20 points and the pictures in bugs/bug-001):

| At the board | VMOT in the hold (scope) | Supply current |
|---|---|---|
| 4.4 V | 10.06 V | 1.83 A |
| 4.0 V | 10.01 V | 2.08 A |
| 3.7 V | 10.00 V | 2.37 A |
| 3.5 V | 9.96 V | 2.62 A |
| 3.4 V | 9.84 V | 2.67 A |
| 3.2 V | 9.39 V | 2.86 A (the most) |
| 3.0 V | 8.67 V | 2.50 A |
| 2.5 V | 6.19 V | 1.42 A |
| 2.4 V | not steady: the boost fails | not readable |

- The level is held under both windings down to 3.5 V at the board; under that the boost is at its limit. The
  ">= 9.0 V under the full load" of Pass holds down to ~3.1 V at the board.
- The scope's held level is 10.0 V against 9.42 V nominal and the meter's 9.43 V unloaded (above): its channel reads
  the idle rail 0.16-0.20 V high, the rest is not explained; a meter on VMOT in a hold is still to do.
- The input current is over the charger's ~2 A from 4.1 V down; on these boards the boost no longer runs through
  the charger's switch (the rework, bugs/bug-001).

Open: the rest of steps 3-10 (moving, on the cell, the limits, temperature, memory).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| VMOT off / on idle / under full load / moving (V) | off 4.30 (VBAT 4.36) / on idle 9.43 (meter) / full load 10.0 on the scope from 4.4 to 3.5 V at the board, 8.67 at 3.0 V (2026-12-13) / moving n/a: not probed in a move on this run | 9.42 V +- 3 %, >= 9.0 V loaded |  |
| VBAT during the full load, USB / cell (V) | **MISSING** | - |  |
| VMOT rise time (ms) | **MISSING** | 5 ms |  |
| Move end -> VMOT off and windings floating (ms, max of 20) | **MISSING** | 10 ms |  |
| Cell current at the full load (A), boost efficiency (%) | 1.83 A at 4.4 V, 2.37 A at 3.7 V, 2.86 A at 3.2 V (bench supply, 2026-12-13); efficiency n/a: the scope's VMOT level is in doubt (Result) | < ~2 A (charger) |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

**MISSING**: the BL616's start (reset -> shell: port gone, enumerated, shell) in this test, and this part's share.

## Battery energy

**MISSING**: current -> power -> energy per operation and per day (skill feeder-test-metrics 4).

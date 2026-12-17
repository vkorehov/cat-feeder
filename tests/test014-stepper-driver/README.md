# test014: the stepper driver DRV8833 - each winding alone, its polarity and current, single full steps, 200 per turn

Status: **pass 2026-11-27: holds and turns (2026-11-25), torque by hand, the ramp's start 40 steps/s and 300 steps/s^2 chosen (at the then 184 steps/s), the battery logged per move; OPEN: one power loss in a braked run not reproduced (HISTORY.md); marks and currents: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one chip), partly **assisted** (the person watches a mark on
the shaft), on the main firmware's console (no test firmware, user 2026-11-25). No run.py yet; step 3 needs
`motor coil` (to add). Bring-up order 13: after test013 (VMOT up and under load), before test015 (homing).

The circuit (V1 schematic = git bad6f9c electronics/STEP.SchDoc + POWER.SchDoc + WIFI.SchDoc, netlist checked
2026-11-25):

| U4 DRV8833PWPR pin | Net | To |
|---|---|---|
| 16 AIN1 / 15 AIN2 | AIN1 / AIN2 | U11.13 IO0 / U11.6 IO1 |
| 9 BIN1 / 10 BIN2 | BIN1 / BIN2 | U11.14 IO10 / U11.19 IO15 |
| 2 AOUT1 / 4 AOUT2 | - | **J5.1 / J5.2** (winding A) |
| 7 BOUT1 / 5 BOUT2 | - | **J5.4 / J5.3** (winding B: BOUT1 is on pin 4, BOUT2 on pin 3) |
| 1 nSLEEP | VMOT_EN | U11.42 IO29 (R25 100 k to GND), also the MT3608's EN |
| 12 VM | VMOT | C8 10 uF, C10 10 nF to VCP (11); C6 on POWER |
| 14 VINT | - | C9 2.2 uF |
| 3 AISEN / 6 BISEN | GND | **no current regulation**: the winding current is VMOT / R |
| 8 nFAULT | **unconnected** | a fault (over-current, over-temperature, under-voltage) is not seen by the BL616 |
| 13, 17 GND | GND | |

The DRV8833 truth table: xIN1 = 1, xIN2 = 0 -> xOUT1 high, xOUT2 low (forward); 0 / 1 reverse; 0 / 0 coast (both
outputs off); 1 / 1 brake (both low). The firmware's full-step sequence (motor.c `seq`, motor_bench.py's two-phase
one; bits AIN1 AIN2 BIN1 BIN2): A+B+, A-B+, A-B-, A+B-, so A+ = J5.1 high / J5.2 low and **B+ = J5.4 high / J5.3 low**.
Since 2026-11-28 every move is driven in 8 microsteps per full step (motor.c MICRO_N, PWM on the four inputs, gain
141 %; `motor micro 1` = plain full steps until a reset); steps, positions and ramps stay in full steps.
The motor (NEMA 16, 1.8 deg = 200 full steps per turn; 25-26 Ohm per winding, test013) on J5 "1-2 one winding, 3-4 the
other" (electronics/README.md: the wire order not settled by a datasheet: step 1 settles it). At 9.42 V a winding draws
~0.36 A (VMOT / R, the DRV8833's on-resistance small against 25 Ohm); both windings ~0.73 A from VMOT.

## Setup

Main firmware, USB-C 1 to the bench PC (console), the stepper on J5 with its shaft free (the motor out of the feeder or
the gear train uncoupled: single steps must be seen on the shaft, not through the 48.1 : 1 gears), a paper flag or tape mark on the
shaft; the multimeter on DC V across J5's pins (the plug's back, the motor connected) and on Ohm for step 1; a USB meter
in USB-C 1's VBUS (the board's input). test013 passed (VMOT 9.42 V).

## Needs

Main firmware: `motor move <n> [rate]`, `motor hold <ms>`, `motor micro <n> [gain]`, `motor off`, `vmot on|off`, `mem`,
`metrics` (motor.c).
**To add:** `motor coil a+|a-|b+|b- <ms>` (one winding, one polarity, VMOT on 5 ms before, everything off after, at
most 5 s; `motor: coil a+ <ms> ms`), for step 3. Host: the harness (`r.hand` for the shaft steps).

## Steps

1. **The motor's windings (unpowered, the motor's plug):** J5 plug pins 1-2 and 3-4 each 25-26 Ohm (+- 10 %), 1-3, 1-4,
   2-3, 2-4 open (> 1 MOhm): the plug's order is winding A on 1-2, B on 3-4.
2. **Idle:** after a reset and after `vmot on` (VMOT 9.42 V, the driver awake, inputs low = coast): the voltage across
   J5.1-J5.2 and J5.4-J5.3 < 0.1 V, the USB meter at the board's idle (no winding current); `vmot off`.
3. **Each winding alone, each polarity** (`motor coil`, to add; 2 s each): a+: J5.1-J5.2 = +(VMOT - drop), within 5 %
   of VMOT; a-: the same negative; b+: J5.4-J5.3 positive; b-: negative; the other winding < 0.1 V each time. The
   winding current I = V(across) / R(step 1): 0.33-0.39 A. The shaft moves to a detent and stays while on, free after.
4. **Both windings, one step:** `motor hold 2000`: J5.1-J5.2 and J5.4-J5.3 both at ~VMOT, signs as the phase; the USB
   meter's rise (both windings from VMOT through the boost) recorded; after the hold both < 0.1 V, `motor: off`.
5. **Single full steps (assisted):** 8 x `motor move 1` (one ramped step each, then off): "watch the mark: say if every
   command turned it one small click the same way" - the person confirms 8 equal clicks, same direction; 8 x
   `motor move -1`: back to the start mark. Then `motor move 4` four times and `motor move -4` four times: no click
   missed or doubled (the phase kept across moves, motor.c).
6. **Steps per turn (assisted):** `motor move 200 20` (20 steps/s, slow): the mark back at the start (one turn, 1.8 deg
   each); `motor move -200 20`: back again; `motor move 1000`: five turns at the feed speed (`MOTOR_RATE`, 170 steps/s), the mark
   back at the start (no lost step at 170 steps/s with no load). The direction of + steps seen from the shaft's end (clockwise or
   counter-clockwise) recorded: test015's `HOME_DIR` starts from it.
7. **The move time:** `motor move 200` (`MOTOR_RATE` 170 steps/s): `motor: moved 200 in <ms> ms`, expected ~1.51 s (ramps
   40 -> 170 -> 40 at 300 steps/s^2: 2 x 0.43 s over 2 x 45 steps, 110 steps at 170 steps/s: 0.65 s) +- 10 % (the per-step speed
   is taken at each step, not integrated). The 1386 ms of 2026-11-25 were at 184 steps/s on the 20 / 600 ramp.
8. **De-energised after every move:** after each move of steps 5-7 `motor: off` and J5 both windings < 0.1 V within the
   meter's reading (no holding current, DESIGN.md 10); VMOT back to VBAT - D8 (test013 step 8 measures the 10 ms).
9. **nFAULT:** not connected (above): no firmware check possible; a winding short is not provoked here. Note for V2:
   no free BL616 pin on V1 to read it.
10. **Memory:** a `mem` sample after each of 8 `motor move 200` (a leak test over 8 cycles).

## Pass

Winding A on J5.1-2, B on J5.3-4; each winding alone drives its pair with the right sign and 0.33-0.39 A, the other
off; single steps all equal and in one direction, reversible; 200 steps = one turn at 20 and 170 steps/s, none lost;
`moved 200` within 10 % of 1.51 s; windings off after every move; no leak.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, on USB power: `motor hold 2000` held without a reset; 200 steps out
and back at 50 steps/s (4071 ms each) and at the then 184 steps/s on the 20 / 600 ramp (**1386 ms** each, ~1.33 s expected then: +4 %); the shaft rotates
(by eye); the windings off after every move; no crash record.

Open: steps 1, 3, 5, 6 (the windings' resistances, each winding alone, single steps and a full turn against a mark, the
direction), the voltages on J5, memory.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | |
| Test run time | **MISSING** | - | |
| Speed against the top | **MISSING** | 170 steps/s (`MOTOR_RATE`, motor.h) | 1000 steps at 170 with none lost: % of 170 |
| Winding resistance A (1-2), B (3-4) (Ohm) | **MISSING** | 25-26 Ohm | step 1 |
| Voltage across each winding a+ / a- / b+ / b- (V), current (A) | **MISSING** | +-VMOT, 0.33-0.39 A | step 3 |
| Board input current: idle / one winding / both (mA, USB meter) | **MISSING** | - | steps 2-4 |
| Steps per turn at 20 and 170 steps/s; + direction from the shaft end | **MISSING** | 200, none lost | step 6 |
| `motor move 200` time (ms) | **MISSING** | ~1510 ms +- 10 % | step 7 |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell in test013 |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) during a hold |
| Power, energy per operation | **MISSING** | - | per `motor move 200`: both windings x VMOT x time |
| Per day | n/a: a driver check; the feeding's daily cost is test017's | - | |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie; U4 by finger after step 6 |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | 8 x `motor move 200` |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `motor coil` (to add) |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell (port gone, enumerated, shell); the driver adds no boot step (parked pins only).

## Battery energy

**MISSING**: both windings ~0.73 A from VMOT (9.42 V) = ~6.9 W at the motor, from the cell through the boost
(test013's efficiency); energy per `motor move 200` (~1.51 s) from the measured current; per feeding: test017.

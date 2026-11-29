# test007: battery level - the cell's voltage on BAT_SENSE (IO12) against a meter

Status: **pass 2026-11-27 for the reading at the present charge (step 2: -14 mV against the meter at 4.18 V) and its stability; the range on a bench supply against its display (step 3: 3.97-2.55 V, 2026-11-27); step 7, the setup firmware (6) and the memory step (8): not run** (written 2026-11-25). Low level, on the product firmwares' console (no test firmware,
user 2026-11-25). LEAKCAM's test023 read the cell on the K230; the feeder's BL616 reads it itself.

The circuit (V1 schematic, checked 2026-11-25): the cell's BAT -> R16 -> BAT_SENSE (U11.16 IO12, ADC) -> R17 -> GND,
C1 100 nF on BAT_SENSE; 1 M / 1 M (DESIGN.md 7): BAT_SENSE = VBAT / 2. Charging vs full is **not** detected and not
needed (user 2026-11-25: the CHG pin drives only the charging LED D1: V2 yellow, V1 a red 0603); USB power is PGOOD (tests/test006).

## Setup

Main firmware (then the setup firmware for step 6), the cell fitted, a multimeter on the cell's terminals (JB1 pin 2
BAT to pin 1 GND), USB-C 1 through the bench relay box (VBUS switched: on battery / on USB without hands). Console
`bat`: the raw ADC average, the reading in mV, the samples' spread, PGOOD.
A bench supply in place of the cell for step 3 (JB1 BAT/GND, current limit 0.5 A).

## Needs

Both firmwares: BAT_SENSE read on the ADC (IO12, channel per the BL616 ADC map), the `bat` console command, the
reading before the radio and the motor (main) / between advertisements (setup); `motor move` (test015).

## Steps

1. **The ADC set-up:** `bat` 20 times, 1 s apart, on battery, idle: spread of the readings <= 10 mV (64-sample mean,
   as LEAKCAM's K230 reading). The 1 M source against the ADC's sampling: if the first sample after the channel switch
   reads low (C1 not big enough for the sample cap), the firmware throws the first samples away: record how many.
2. **Accuracy against the meter:** the cell at its present charge: the reading within +-20 mV of the meter (the
   BL616's ADC with its eFuse calibration; the divider's 1 % resistors give +-1 %: ~+-40 mV worst at 4.2 V. If off by
   more: a per-board offset or gain from this step, kept in flash).
3. **Over the range (bench supply):** 3.0, 3.3, 3.5, 3.7, 3.9, 4.1, 4.2 V: reading vs meter at each, the error curve
   (linear? one gain + offset fits?). Below the BL616's brown-out the board resets: record where.
4. **Under load:** the motor's both windings on (`motor move 400` from home and back, VMOT ~2.5 A from the cell):
   readings during the move, and 1 s / 10 s after it: the sag and the recovery. The firmware reads **before** the
   radio and the motor start (DESIGN.md 7): confirm that reading equals the idle one, and record the sag (it decides
   the battery-low rule: the lowest rest voltage at which a feeding still completes).
5. **On USB power:** VBUS in (relay): the reading rises towards the charger's 4.2 V while charging; record it over
   10 min against the meter. Decide from it (DESIGN.md 7): kept as is, or the last reading on battery reported while
   on USB (LEAKCAM's rule).
6. **The setup firmware:** steps 1-2 again from the setup firmware (the same code, read between advertisements, not
   during a radio event): same accuracy.
7. **The divider's drain:** with the board unpowered except the divider (cell out, bench supply at 4.0 V on BAT):
   ~2 uA (4.0 V / 2 M); with the board asleep it is part of the floor (test122).
8. **Memory:** `mem` before and after 100 `bat` reads: no leak.

## Pass

Readings within +-20 mV of the meter (or calibrated to it) over 3.0-4.2 V, stable within 10 mV idle, taken before
the motor and the radio, on both firmwares; the sag under the motor recorded; the USB rule decided.

## Result

2026-11-27, the two cells in parallel, fully charged (user: "fully charged should be like this"), the board on the
cells alone (USB-C 1 out by the relay box), asleep between check-ins:

- **Step 2, against the meter:** the meter across the cells 4.18 V (user, 10 mV resolution); the board's readings in
  the twelve check-ins around it 4.165-4.167 V: **-14 mV** (-9 .. -19 with the meter's last digit). Inside +-20 mV;
  no per-board correction.
- **Step 1, stability:** those twelve readings (one per wake, before the radio) span 2 mV.
- **Step 4, under the motor** (from the feedings' own records, `bat_min`, the reading every 250 ms in a move): on
  the two cells alone 4.166 V at rest, 3.91 V at the lowest in a feeding (tests/test122) and 3.68 V from 3.95 V
  (tests/test133 HISTORY); on USB power 4.06-4.08 V at the lowest. With one cell that day: 3.1-3.5 V.
- **Step 5, on USB power:** 4.18-4.20 V in the check-ins while charging (the charger's voltage, not the cells').
- **Step 3, the range, against the supply's display** (0.1 V resolution, clip leads, ~50 mA; no meter: user's rule):
  display 4.0 / 3.8 / 3.6 / 3.4 / 3.3 / 3.2 / 3.1 / 3.0 / 2.9 / 2.8 / 2.7 / 2.6 V -> `bat` 3.974 / 3.771 / 3.566 /
  3.364 / 3.262 / 3.164 / 3.057 / 2.957 / 2.855 / 2.753 / 2.651 / 2.551 V: 26-49 mV under the display at every step,
  each 0.1 V step read as 97-107 mV: linear over the range (the offset is the display's and the leads', not judged).
- Steps 6, 7 and 8: not run.
- No more hand measurements for this test (user, 2026-11-27).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Reading error vs meter at 3.0 / 3.7 / 4.2 V (mV) | -14 at 4.18 (meter); -43 / -34 at 3.0 / 3.6 against the supply's display | - |  |
| Idle spread (mV) | **MISSING** | - |  |
| Sag with both windings on (mV), recovery time (s) | **MISSING** | - |  |
| Reading on USB vs meter (mV, after 10 min) | **MISSING** | - |  |
| ADC read time (ms) | **MISSING** | - |  |
| Divider drain (uA) | **MISSING** | - |  |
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

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the ADC set-up for BAT_SENSE to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

The read itself: the divider's ~2 uA (4.0 V / 2 M, from the circuit) always, the ADC's few ms per read; the motor's sag (step 4) feeds the battery-low rule. No battery-side current meter (LEAKCAM rule): step 7's drain from the circuit, not a meter in the cell lead.

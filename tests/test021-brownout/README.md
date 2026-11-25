# test021: brown-out - a falling supply in place of the cell: where the 3V3_SLEEP rail and the BL616 give up, no flash damage

Status: **planned, not run** (written 2026-11-25; from LEAKCAM test038 step 4 and 7, which waited for a lab supply).
Low level, optional (user 2026-11-25: "if quick"), on the main firmware's console; **needs a variable bench supply**
(LEAKCAM's bench had none: ask the user before planning a run). run.py open: the console on the supply needs USB-C 1
with VBUS cut and the data lines kept (relay K4 alone, tests/README.md Open). Bring-up order 21 (last).

The circuit (V1 schematic = git bad6f9c electronics/POWER.SchDoc, netlist checked 2026-11-25): the cell on JB1 (1 GND,
2 BAT) -> U1 BQ24072's battery FET -> OUT = net VBAT -> U5 TPS63802 (buck-boost, VIN = EN = VBAT, always on) ->
3V3_SLEEP -> the BL616 (U11.9 VDD33, U11.22 VDDIO). **The BL616 never sees the cell's voltage directly:** the
buck-boost holds 3.30 V while its input falls well below the cell's range (its datasheet: a 1.3 V minimum input
once running), so the BL616's own brown-out comes only when U5 stops regulating; the 604050's protection board (~2.4-
2.5 V, LEAKCAM bug-004: the BQ24072 has no discharge cut-off) normally cuts first. The firmware's guard is its own
(DESIGN.md 3.6: the lowest battery voltage). What can be damaged by a slow brown-out: a flash write in flight - every
main firmware start writes the boot guard's `main_starts` (DESIGN.md 3.3), easyflash holds the network, PIN and TLS
identity, and the partition table chooses the slot.

## Setup

- A variable bench supply (0-5 V, current limit 1 A) in place of the cell on JB1 (pin 2 +, pin 1 -), starting at
  3.70 V; a 10 k on JT (TS) as the NTC; the meter on VBAT (C15.1) and 3V3_SLEEP (C14.1 / PR1.6) with min/max hold.
- USB-C 1 with VBUS cut and D+/D- kept (relay K4 alone once cable.py has it; or a USB cable with its red VBUS wire
  cut), so the console runs on the supply's power; without it, the meter only and the console checks after USB is
  back.
- Main firmware, the bench network stored; the server running.

## Needs

Main firmware: `bat`, `metrics` (rst, vdd, boots), `slot`, `provision` (lengths and CRCs of the stored settings),
`evlog`, `crash`, `presence`. Bench: the supply (the user's), cable.py's K4-only cut (to add, tests/README.md Open).

## Steps

1. **Before:** `slot` (active 0, the table's age), `provision` (each stored item's length and CRC), `presence` (the
   network), `metrics` boots: recorded as the reference.
2. **Down in steps:** the supply from 3.70 V down in 100 mV steps, 10 s each, to 1.0 V: at each step VBAT, 3V3_SLEEP
   (meter) and, while the console answers, `bat` and `metrics` vdd. Recorded: the input where 3V3_SLEEP leaves 3.20-
   3.40 V, where it falls below 2.5 V, where the console stops (the BL616 resets or stops), and the supply's current
   at each step (rising as U5 boosts).
3. **Back up slowly:** 1.0 -> 3.70 V in 100 mV steps: where the BL616 starts again (the console back), whether it
   starts once or loops (each start writes `main_starts`); no latch-up (current at 3.70 V back to step 1's).
4. **10 brown-outs at the edge:** the supply set 50 mV above the step-2 reset point, then 10 x: down 200 mV for 2 s and
   back (the chip resets and boots near its edge each time). After the 10: `slot` the same table (or setup active, if
   the boot guard switched after 3 starts without a check-in: then `switch_to_main now` and record that), `provision`
   every CRC unchanged, `crash` no record (a brown-out is a reset, not a crash), `presence now` passes (the network
   intact), `evlog` shows the resets.
5. **The fast cut:** the supply switched off and on at 3.70 V (its output switch) 10 times: the same checks as step 4.

## Pass

3V3_SLEEP within 3.20-3.40 V down to the input recorded (expected far below the cell's 2.5 V protection); the BL616
restarts cleanly every time, no latch-up; after 20 brown-outs the slot table, every stored setting and the network are
intact and the board checks in.

## Result

Not run.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | the starts near the edge |
| This part's boot share | n/a: the brown-out adds no boot step | floor image | |
| Test run time | **MISSING** | - | |
| Speed against the top | n/a: a supply-limit check, no rate | skill feeder-test-metrics 3 | |
| Input where 3V3_SLEEP leaves 3.20-3.40 V / falls below 2.5 V (V) | **MISSING** | below 2.5 V (the cell's protection) | step 2 |
| Input where the BL616 stops / starts again (V) | **MISSING** | - | step 2, 3 |
| Supply current at 3.7 / 3.0 / 2.5 / 2.0 V (mA) | **MISSING** | - | step 2 |
| After 20 brown-outs: slot table, settings CRCs, network, check-in | **MISSING** | all intact | step 4, 5 |
| Current idle / during (min / avg / peak) | **MISSING** | - | the supply's meter |
| Voltage under load (min) | **MISSING** | - | VBAT and 3V3_SLEEP min hold |
| Power, energy per operation | n/a: a fault condition, not an operation | - | |
| Per day | n/a: as energy | - | |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | every brown-out a fresh heap: no verdict |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | n/a: no feature of its own | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: the starts near the edge (step 3, 4): reset -> shell over the K4-only USB.

## Battery energy

n/a: a fault condition; the cell's protection and the firmware's lowest-voltage guard (DESIGN.md 3.6) decide the real
end of a charge.

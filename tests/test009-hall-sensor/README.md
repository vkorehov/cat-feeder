# test009: the Hall sensor alone - DRV5032FA U2 on IO11, a hand magnet, both poles, the switch distance, 20 Hz

Status: **pass 2026-11-27: the magnet seen by hand (2026-11-25); the edges by the motor in tests/test015 (window ~720 steps, repeat within 10-23, on the 30 : 1 gears); pole and distance: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one chip), **assisted**: run.py tells the person when to
bring the magnet and take it away and detects each change itself (`hall`); on the main firmware's console (no test
firmware, user 2026-11-25). Bring-up order 9: before test015 (homing) uses it.

The circuit (V1 schematic = git bad6f9c electronics/HALL.SchDoc + WIFI.SchDoc, netlist checked 2026-11-25): U2
DRV5032FA (FA: omnipolar, push-pull, 20 Hz sampling) pin 1 VCC on 3V3_SLEEP with C4 100 nF to GND, pin 3 GND, pin 2
OUT on net HALL_IN = U11.15 IO11, no pull resistor (push-pull). **Low while a magnet of either pole is over it**
(operates at 4.8 mT at most), high otherwise; 1.6 uA typical (electronics/README.md, from the datasheet). The
firmware (motor.c `hall_on()`): `hall: on` = IO11 low. Sampled every 50 ms, so a change shows up to 50 ms late
(DESIGN.md 10: up to ~9 steps at `MOTOR_RATE`, 170 steps/s: 8.5 steps per 50 ms).

## Setup

Main firmware, USB-C 1 to the bench PC (console), the board on the bench with nothing over U2; the motor not needed.
A small neodymium magnet (the stop arm's, or any 5-10 mm disc), a ruler along the board's face over U2 (U2's position:
docs/v1-soldering-top.png). The person runs run.py and follows its lines.

## Needs

Main firmware: `hall` (motor.c: `hall: on|off`), `mem`, `metrics`. **To add:** `hall watch <ms>` (logs every HALL_IN
edge with its microsecond time for <ms>, then `hall: <n> edges`) for step 5's 20 Hz check; until then step 5 is by
hand from the person's view and not in run.py. Host: tools/test-runner harness (`r.hand`).

## Steps

1. **At rest:** no magnet: `hall: off` in 5 reads; the meter at U2.2 = 3V3_SLEEP (+- 0.1 V).
2. **One pole (run.py, assisted):** "hold the magnet with one face flat over U2, about 3 mm above" -> `hall: on` seen
   within the bound (the person's time + 50 ms: 30 s); "take it away, over 5 cm" -> `hall: off`. The meter at U2.2:
   < 0.1 V on.
3. **The other pole (omnipolar):** "turn the magnet over" -> `hall: on` again; away -> off. Pass: both faces switch it.
4. **Repeat:** 4 rounds of steps 2-3 (8 on/off cycles), a `mem` sample after each (a leak test over 8 cycles); every
   cycle seen, no stuck state, no bounce (5 reads after each change all the same).
5. **The 20 Hz sampling** (`hall watch`, to add): the magnet waved in and out quickly for 10 s: every on-pulse lasts a
   whole number of ~50 ms periods (48-52 ms steps, the sampling period), none shorter than one period. Until the
   command exists: by eye, a quick swipe under ~50 ms is sometimes missed (no `on` seen at all).
6. **Switch distance (run.py asks when it runs in a terminal):** the magnet on the ruler from 30 mm towards U2 until
   `hall: on`: the operate distance (mm); then back until `hall: off`: the release distance; the difference is the
   hysteresis. Both poles. Recorded for the stop arm's design (the magnet must clear U2 by more than the release
   distance when the discs are open, DESIGN.md 10 `HOME_CLEAR_STEPS`).
7. **Current:** 1.6 uA typical is below what the bench reads alone: it is part of test020's sleep floor (that test
   removes U2's share by budget, not by measurement).

## Pass

`off` at rest; `on` with either pole, `off` away, 8 of 8 cycles, no bounce; operate and release distances recorded for
both poles; (with `hall watch`) every pulse a whole number of ~50 ms periods; no memory leak over the cycles.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, by hand on the setup firmware's pin read: U2 reads high with no magnet and low with it; seen straight on and at 70 deg, not at 45 deg; on the mechanism the magnet engages over about +-20 deg of the main shaft.

Open: run.py (written; its one run, a batch 2026-11-27, failed only because nobody held the magnet: HISTORY.md;
batches skip it since) with a person at the bench: distances, both poles; the timing needs `hall watch` (not in the
firmware: `hall` prints the level only).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.80 / 7.80 s (median / max of 1); slowest: port gone 0.34 s, enumerated +3.38 s, shell +4.09 s (2026-11-27, run.py) | ~5.5 s | |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | |
| Test run time | 40 s automated (run.py, 2026-11-27), no setup | - | most of it the person's hand |
| Speed against the top | n/a: the 20 Hz sampling needs `hall watch` (to add), README step 5 (2026-11-27) | 20 Hz (50 ms), DRV5032FA | the sampling period seen (step 5) |
| On / off seen per cycle, both poles (of 8) | 0 on, 1 off of 8 each, both faces (2026-11-27) | 8 / 8 | step 2-4 |
| Operate / release distance per pole (mm) | n/a: not run in a terminal (the ruler's mm are typed in) (2026-11-27) | - | step 6 |
| Hand step: the person's change -> seen (s, max / mean) | 0.1 / 0.1 s over 1 (bound 30 s) (2026-11-27) | 30 s bound | `r.hand` |
| Current idle / during (min / avg / peak) | n/a: U2's 1.6 uA typical is below the bench's resolution; its share is test020's budget | - | |
| Voltage under load (min) | VBAT min 4104 mV (`bat`), VDD min 3348 mV over 4 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: U2 draws continuously (1.6 uA typ), no per-operation cost | - | |
| Per day | n/a: in test020's floor (1.6 uA x 24 h = 0.04 mAh/day by the datasheet) | - | |
| Temperature BL616 die (start / peak / end) | BL616 die 52.4 / 52.4 / 50.6 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243424 / min 213736 / 243396 B, blocks 65 -> 66, deleted 0; leak: n/a, 3 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-27) | no leak, no TCP left | 8 cycles, a sample after each |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) | |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell (port gone, enumerated, shell); the Hall adds no boot step (an input read).

## Battery energy

n/a: U2 draws 1.6 uA typical all the time (datasheet), part of the sleep floor in test020; no operation of its own.

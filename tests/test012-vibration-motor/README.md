# test012: the vibration motor - on, off, current, the flyback, never left on

Status: **dropped 2026-11-26** (user: the stepper alone shakes the granules enough, "eliminate vibration from code"): the
firmware has no `vib` command and the feeding cycle does not use the motor any more; IO30 is only parked low
(tests/test003). One 500 ms pulse spun it on 2026-11-25. The text below is the test as written for the removed
command (written 2026-11-25). Low level (one function), on the main firmware's console (no test
firmware, user 2026-11-25). The feeding cycle runs it during fill and empty (DESIGN.md 11, tests/test017).

The circuit (V1 schematic VIBRATOR.SchDoc, checked 2026-11-25): JB2 pin 2 to VBAT, pin 1 to Q6's drain (AO3400A,
source to GND), gate VIBRATOR_ON (IO30) with R18 100 k to GND (off while the BL616 is in reset or asleep); D7
(1N5819WS) across the motor (cathode on VBAT) for the turn-off spike, C5 10 uF on VBAT at the motor. The motor runs
from the cell directly (no regulator): its speed follows the cell's voltage. The motor: dia 29 x 6.3 coin type
(README.md; TODO.txt: a 24 mm one considered).

## Setup

Main firmware, USB-C 1 to the bench PC; then on the cell (VBUS out by the relay box) for steps 4-5. The vibration motor
on JB2, pressed into its ring on the lower part. A meter in series with JB2 pin 2 (or the bench supply in place of the
cell with its current display) for step 3. Console `vib on`, `vib off`, `vib pulse <ms>` (to add: firmware/bl616_main,
IO30; each `vib on` also ends by itself after `VIB_MAX_MS`, 30 s, so a lost console never leaves it running).

## Needs

Main firmware: the `vib` command (on / off / pulse, the safety limit), `bat`, `metrics`, `mem`. The feeding cycle's
own use of IO30 is built (feed.c).

## Steps

1. **Off at rest:** after a reset and after a firmware switch, IO30 low (parked) and the motor still: no buzz for 60 s.
2. **On / off:** `vib on` -> it runs at once (by ear and hand on the frame), `vib off` -> it stops within 0.2 s.
   20 cycles, 1 s on / 1 s off: every one starts and stops.
3. **Current:** on the cell voltage (bench supply 3.7 V): the start current (peak) and the running current; the
   charger's battery path must stay far from its ~2 A trip (DESIGN.md 2), also together with the stepper (step 6).
4. **Turn-off spike:** with the flyback diode D7 in place, 20 `vib pulse 200`: no BL616 reset, no brown-out record
   (`metrics` rst, `evlog`), no USB drop; `bat` before/after equal.
5. **Speed vs the cell:** on the cell at 4.1 V and at 3.5 V (bench supply): it still starts by itself at 3.5 V (a
   coin motor can stick at low voltage); record whether a short kick is needed (a fixed pulse only, no PWM: IO30 is a
   plain switch).
6. **With the stepper:** `feed novib` is the baseline; `vib on` during `motor move 1584` then back: both run, no reset,
   the Hall home found at the end (vibration does not shake the magnet or the count). The cell's sag (`bat` around
   it) recorded.
7. **The safety limit:** `vib on` and nothing more: it stops by itself at `VIB_MAX_MS` (30 s) with a console line.
8. **Asleep:** the board in HBN (test122's state, when built): R18 holds Q6 off, the motor still.
9. **Memory:** `mem` before and after 100 `vib pulse` cycles: no leak.

## Pass

The motor runs exactly while commanded and is off at rest, after resets, switches and in sleep; switching it never
resets the board; it starts at 3.5 V; its current with the stepper stays under the charger's limit; it never runs past
its safety limit.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, on USB power before assembly: `vib pulse 500` spins the motor (by eye)
and ends by itself; no reset, no crash record.

Open: every measured step (the current, VBAT under it, the 30 s limit, in the assembled feeder).

Open (test quality review, 2026-11-25): no run.py yet (`vib` exists since 2026-11-25: vib.c); step 1's 60 s of listening and step 2's "by ear and hand" are hand judgements (`r.hand` with a prompt and bound, or a current reading); steps 5-6 use the bench supply in place of the cell (hand); memory before / after 100 pulses only (a `mem` per batch, >= 8).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Vibration current start / running at 3.7 V (mA) | **MISSING** | - |  |
| Off -> stopped (s) | **MISSING** | - |  |
| Starts by itself at 3.5 V (yes / needs a kick) | **MISSING** | - |  |
| Cell sag with stepper + vibration (mV) | **MISSING** | - |  |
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

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds IO30's parking (R18 holds Q6 off) to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

The motor runs from the cell directly: its running current x VBAT x the fill and empty time per serving (test017) is part of the energy per feeding; the start peak against the charger's ~2 A battery path. Step 3 measures in JB2's lead (a battery-side reading, ruled out on LEAKCAM: the bench supply's current display in place of the cell is the allowed way).

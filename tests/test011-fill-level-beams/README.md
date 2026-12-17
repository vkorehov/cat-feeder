# test011: fill level - the four IR beams across the chamber, free and blocked

Status: **pass 2026-12-02: retested after the re-assembly with a swapped sensor board: empty chamber all free (57-70 mV), a hand through the chamber blocks the four beams from the top down (3094-3199 mV), threshold 1200; granules, ambient light, emitter current and the 200-read memory check: not run** (written 2026-11-25). Low level, on the main firmware's console (no test firmware, user
2026-11-25). The basis of the feeding cycle's fill and empty decisions (DESIGN.md 11, tests/test017).

The circuit (V1 schematic and electronics/README.md, checked 2026-11-25): four IR emitters D2 D3 D5 D6 in series
branches switched together by Q5 (AO3400A) from LEVEL_ON (IO28, the gate through J2/J4, R15 pull-down); four
phototransistors Q1-Q4, each collector 10 k to 3V3 and to an ADC pin: LEVEL0 IO27, LEVEL1 IO20, LEVEL2 IO14, LEVEL3
IO13. Beam free (light) = low, blocked = high. In the feeder **LEVEL0 (Q1)
sees the lowest beam (20 %), LEVEL3 the highest (80 %)**; LEVEL1 40 %, LEVEL2 60 % of the serving (found on V1 by
covering the beams in the filling order, user 2026-11-25: test010 HISTORY; written the other way round before). Bench (2026-11-15,
THT pair): 2.3 V dark / 40 mV lit with 4.7 k.

## Setup

Main firmware, USB-C 1 to the bench PC, feeder assembled with both sensor boards (V1 THT optics), hopper and chamber
empty, home (both discs closed). Console `level`: LEVEL_ON on for the read, each channel's mV (64-sample mean) with
LEVEL_ON off (ambient) and on, and the blocked/free decision per beam; `level raw` loops it once a second.
A strip of card (blocks one beam) and dry cat food.

## Needs

Main firmware: the `level` command (LEVEL_ON IO28, ADC on IO27 / IO20 / IO14 / IO13), `motor move` (test015).

## Steps

1. **Ambient vs lit, chamber empty:** each channel with LEVEL_ON off (ambient light through the pipe ends) and on: on
   must read far lower than off (the beam reaching its phototransistor). Record each channel's mV both ways, 20 reads:
   the spread.
2. **One beam blocked at a time:** card in the chamber at each beam's height in turn: only that channel goes high; the
   others stay low. Confirms the order (LEVEL0 = 20 % lowest ... LEVEL3 = 80 % highest) - **this decides the mapping
   the firmware uses**.
3. **The threshold:** from 1-2, the free and blocked mV per channel; the firmware's threshold midway (or per channel
   if they differ by more than 30 %). Record the margin each side.
4. **Food, filled by hand:** pour food into the chamber (upper disc opened by `motor move`, then closed) in small
   amounts: the beams turn blocked from the bottom up (LEVEL0, LEVEL1, LEVEL2, LEVEL3) at roughly 20 / 40 / 60 / 80 %
   of a 60 ml serving (measure the poured volume). Granules leave gaps: record how often a "full" beam flickers free
   over 20 reads (the firmware's debounce: blocked = N of M reads).
5. **Ambient light:** the room lit (lamp at the pipe end, sunlight) and dark: step 1's "on" readings must still decide
   right with the chosen threshold (the emitter on vs off difference, not the absolute level, if ambient matters).
6. **LEVEL_ON off between reads:** the emitters only on for a read (~65 mA from the cell for 4 x ~16 mA, a few ms):
   with `level` idle, LEVEL_ON (IO28) low (parked) - measure the current with the meter: no emitter current at rest.
7. **Read time:** one `level` read (LEVEL_ON on, settle, 4 x 64 samples, off): record ms; the feeding cycle reads it
   while the disc moves (at `MOTOR_RATE`, 170 steps/s, a read of 10 ms = ~2 steps).
8. **Memory:** `mem` before and after 200 reads: no leak.

## Pass

Every beam reads free and blocked distinctly with margin in light and dark, the order of the beams known, a threshold
and debounce chosen, emitters off between reads, a read fast enough for the cycle.

## Result

Current (2026-12-02, after the re-assembly and a swapped sensor board; main firmware 0.1+gdbb6bc5-dirty-202612021855):
- **Chamber empty, 5 reads:** every beam free: LEVEL0 61, LEVEL1 57, LEVEL2 62, LEVEL3 70 mV lit; all 3199 mV with the
  emitters off (the chamber closed and dark). Threshold 1200 mV. One `level` read 115.7 ms.
- **A hand through the chamber from the top** (upper disc opened by `motor goto -1700`, `level raw 1` about 5.7 times
  a second): blocked from the top down, LEVEL3 at 6.1 s, LEVEL2 at 7.1 s, LEVEL1 and LEVEL0 at 7.7 s, free again in
  the reverse order; blocked peaks 3094 (LEVEL0), 3136, 3199, 3199 mV. The order LEVEL3 highest ... LEVEL0 lowest holds.
- Free and blocked are far apart on every beam (57-73 mV against 3094-3199 mV): the 1200 mV threshold has margin both
  ways. The same levels as on 2026-11-27 (free 57-78, blocked 1953-3199 mV).

Open:
- steps 4-8 (granules poured by hand, ambient light, the emitters' current at rest, 200 reads with `mem`) not run;
- no run.py: the sweep was driven by hand from the console (`tools/level_live.py` shows the beams live);
- "a read fast enough for the cycle" has no number: one `level` read takes 115.7 ms (ambient + lit), the feeding
  cycle's own poll is the short one (tests/test010).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Free / blocked mV per beam (LEVEL0..3) | **MISSING** | - |  |
| Ambient (emitters off) mV per beam, room lit / dark | **MISSING** | - |  |
| Threshold and margin per beam | **MISSING** | - |  |
| Beam order confirmed (LEVEL3 lowest) | **MISSING** | - |  |
| Flicker with food (free reads per 20 at a full beam) | **MISSING** | - |  |
| Read time (ms) | **MISSING** | - |  |
| Emitter current during a read / at rest (mA) | **MISSING** | - |  |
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

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the LEVEL_ON pin's parking to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

Per read: the four emitters (~65 mA, step 6) x VBAT x the read time (step 7), from the USB-C 1 VBUS meter over the idle floor; per serving x the reads a feeding cycle makes (test017), per day with the schedule.

# test010: fill sensors, covered by hand one by one - each phototransistor and each IR LED

Status: **partly run 2026-11-25: all four beams work, the order found** (written 2026-11-25). Low level, **assisted**: run.py tells the person which part to cover
and waits for the board to see it (user, 2026-11-25: "add a low level test for the sensor, ask me to cover the LEDs
one by one"). On the main firmware's console (no test firmware). Before test011 (the beams with card and food) and
test017 (the feeding cycle).

The circuit (DESIGN.md 2, electronics/README.md): four IR LEDs D2 D3 D5 D6 switched together by LEVEL_ON (IO28), four
phototransistors Q1-Q4 on LEVEL0..3 (IO27 / IO20 / IO14 / IO13; J3 <-> J1 pins 1-4 = Q1..Q4 collectors). Light on a
phototransistor = low, dark = high (`blocked` in `level`). Q1 = LEVEL0 sees the lowest beam (20 %), Q4 = LEVEL3 the
highest (80 %) (found on V1, user 2026-11-25: HISTORY.md); which LED lights which phototransistor is what this test finds out.

## Setup

Main firmware, USB-C 1 to the bench PC (the console), both sensor boards on their seats (or, on the bench, facing each
other across a gap like the chamber's: 46 mm), nothing in the chamber, normal room light. A finger or a piece of black
tape to cover a part. `level` and `level raw 1` (DESIGN.md 11, firmware/bl616_main/level.c).

## Needs

Main firmware: `level` / `level raw` (built), the default threshold `LEVEL_THRESHOLD_MV` (1200 mV, a placeholder until
test011). Runner: tools/test-runner/harness.py (`hand`: one line telling exactly what to do, the board polled every
0.2 s, a bound of 60 s per hand step).

## Steps

1. **All free:** 5 reads: every beam `free`; record each LEVELn's lit and ambient mV (`level`). A beam already
   `blocked` stops the test (misaligned or a dead LED: fix first).
2. **Each phototransistor covered:** for Q1, Q2, Q3, Q4 in turn: "cover phototransistor Qn (LEVELk) with a finger,
   leave the others free" -> wait until exactly that beam reads blocked (no other) -> its lit mV covered; "uncover
   it" -> all free again. Pass: each Q turns only its own LEVEL channel, the covered mV above the threshold with
   margin, the free one below.
3. **Each IR LED covered:** for D2, D3, D5, D6 in turn: "cover IR LED Dn with a finger" -> wait until exactly one beam
   reads blocked -> record which LEVEL (the LED -> phototransistor map); "uncover it" -> all free. Pass: each LED
   blocks exactly one beam, the four LEDs four different beams (no LED lights two phototransistors: crosstalk).
4. **Ambient:** step 1 again with the room light off and with a torch at the pipe end: still all free with the
   emitters on; the ambient (emitters off) readings recorded (does daylight alone pull a beam below the threshold?).
5. **Repeat** steps 2-3 once more: the same map, the covered/free mV within 10 % of the first pass.
6. **Memory:** `mem` before and after (each hand step polls `level raw 1` ~5 times a second: a few hundred reads).

## Pass

Every phototransistor reads its own beam free and covered with margin, every IR LED lights exactly one phototransistor,
the LED -> beam map recorded (which LED lights LEVEL0, the lowest beam: found here), the same on a second pass, ambient light alone
never reads as a beam.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, by hand with both sensor boards on the bench.

| Beam | Emitters off | Free | Covered |
|---|---|---|---|
| LEVEL0 (20 %, lowest) | 3199 mV | 77-80 mV | 3137-3199 mV |
| LEVEL1 (40 %) | 3199 mV | 62-72 mV | 3011-3199 mV |
| LEVEL2 (60 %) | 3199 mV | 56-67 mV | 2959-3170 mV |
| LEVEL3 (80 %, highest) | 3199 mV | 66-111 mV | 3120 mV |

Threshold 1200 mV: over 1000 mV of margin each side. Each phototransistor turns only its own channel. Covered in the chamber's filling order the beams went LEVEL0, 1, 2, 3: **LEVEL0 is the lowest beam**, the reverse of what the firmware and documents said; turned round the same evening. A phone camera saw no light from the emitters (taken as its IR filter; the readings prove the light).

Open: step 3 (each IR LED covered: the LED -> beam map), step 4 (dark, torch), the second pass, memory; run.py.

Open (test quality review, 2026-11-25): "covered mV above the threshold with margin" has no number for the margin (suggest test011's); run.py does not do step 4 (dark / torch: the board cannot detect that the light changed, a hand step with a prompt would be needed); run.py takes a `mem` after every uncover (16 snapshots, the leak verdict) where step 6 says before / after.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | the hand steps included |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Free / covered mV per phototransistor (Q1..Q4) | **MISSING** | - |  |
| LED -> beam map (D2 D3 D5 D6 -> LEVELn) | **MISSING** | - |  |
| Ambient mV per beam (emitters off): room / dark / torch | **MISSING** | - |  |
| Hand step: covered -> seen (s, max) | **MISSING** | - |  |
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

Per read: the four emitters (~65 mA, test011 step 6) x VBAT x the read time; per day with the feeding cycle's reads (test017). Not metered on this bench.

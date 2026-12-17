# test010: fill sensors, covered by hand one by one - each phototransistor and each IR LED

Status: **pass 2026-11-27: four beams free / covered with margin, LEVEL0 the lowest (2026-11-25), the order again in the assembled feeder (tests/test011); the LED map: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level, **assisted**: run.py tells the person which part to cover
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
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.90 / 7.90 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.44 s, shell +4.10 s (2026-11-27, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 70 s automated (run.py, 2026-11-27), no setup | - | the hand steps included |
| Speed against the top | one `level` read 115.7 ms = 1157 % of the 10 ms budget (~2 steps at 170 steps/s, `MOTOR_RATE`) (2026-11-27) | skill feeder-test-metrics 3 | % of the top |
| Free / covered mV per phototransistor (Q1..Q4) | **MISSING** | - |  |
| LED -> beam map (D2 D3 D5 D6 -> LEVELn) | **MISSING** | - |  |
| Ambient mV per beam (emitters off): room / dark / torch | room: LEVEL0 3199 mV, LEVEL1 3199 mV, LEVEL2 3199 mV, LEVEL3 3199 mV; dark / torch: n/a, not in run.py (the board cannot tell the room's light changed: README step 4 by hand) | - |  |
| Hand step: covered -> seen (s, max) | 0.2 s max, 0.2 s mean over 1 (bound 60 s) | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4111 mV (`bat`), VDD min 3346 mV over 4 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 51.2 / 51.2 / 50.8 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243392 / min 213680 / 243416 B, blocks 66 -> 65, deleted 0; leak: n/a, 3 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-27) | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the LEVEL_ON pin's parking to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

Per read: the four emitters (~65 mA, test011 step 6) x VBAT x the read time; per day with the feeding cycle's reads (test017). Not metered on this bench.

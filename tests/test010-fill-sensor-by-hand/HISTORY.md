# test010-fill-sensor-by-hand: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder (no LEAKCAM original).

## Runs

- 2026-11-25 ~21:30-21:42 UTC, board 7C3E8262BA4F (V1), main 0.1+gb1a15e0-dirty-202611252131, USB power, both sensor
  boards on their cables on the bench (hand-soldered THT parts), room light. By hand, not run.py.
  All free, 3 x `level`: ambient (emitters off) 3199 mV on all four, lit 77-79 / 62-64 / 56-58 / 66-68 mV (LEVEL0..3):
  free with ~1130 mV to the 1200 mV threshold; dark with ~2000 mV above it. Read time 115.7 ms.
  Before the sensors were plugged in: the four inputs float (912 / 49 / 69 / 83 mV, then 2865 / 1730 / 1028 / 1280 mV).
  The user's phone camera saw no light from the emitters held on (`level on`, new that evening, 60 s limit): taken as
  the camera's IR filter (the LEDs' wavelength not checked against the datasheet); the readings prove the light.
  Covered one by one, cumulatively, about 2 s per stage (user; `level raw 1` about every 2 s):
  21:41:21 3137 72 57 68 (blocked 1), :23 3199 3011 67 67 (3), :26 3199 3149 2959 111 (7), :28 3199 3199 3170 3120
  (f), :33 uncovered 78 64 57 67 (0). Each covered beam 2959-3199 mV, each free one 57-111 mV: every phototransistor
  turns only its own channel (the 111 mV on LEVEL3 at stage 3: a neighbour's finger shading it a little). The order
  covered was LEVEL0, 1, 2, 3 = the chamber's filling order (user): **LEVEL0 is the lowest beam (20 %), LEVEL3 the
  highest (80 %)**, the reverse of what the firmware and the documents said; all turned round the same evening
  (level.h, `level`'s percent column, feed.c FILL_STOP_BEAM 2 -> 1 = still the 40 % beam, the READMEs). Not done: each IR LED covered alone (the LED -> beam map), dark / torch, the second
  pass, mem.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the documents and the firmware had the beam order upside down** (LEVEL0 = 80 %, the top beam). Found
  when the user covered the beams in the chamber's filling order and they answered LEVEL0, 1, 2, 3. Two files had
  disagreed all along (electronics/README.md "Q1 sees the highest", pcb_holes_stack.py "LEVEL0 = lowest in the
  feeder"). Fix: LEVEL0 = 20 % everywhere (level.h, `level`'s percent column, feed.c FILL_STOP_BEAM 2 -> 1, the
  READMEs, run.py); electronics/README.md's sentence on the receiver board's orientation marked to recheck.
- 2026-11-25, board 7C3E8262BA4F (V1): **the phone camera saw no light from the emitters**, and the user asked whether the IR LEDs' polarity was given
  wrong. Not a fault: with the emitters on every phototransistor reads 56-79 mV, off 3199 mV, and the two boards share
  no wire but ground. Taken as the camera's IR filter (the LEDs' wavelength not checked against the datasheet).
- 2026-11-25, board 7C3E8262BA4F (V1): **no command to hold the emitters on** for the camera (only on during a read). Fix: `level on|off` (level.c,
  off by itself after 60 s).
- 2026-11-25, board 7C3E8262BA4F (V1): **the first cover sequence was not recorded**: the live reading had been started for 170 s and had ended
  before the user covered the sensors (a wait on it was also interrupted). Fix: a 10 min reading started, the
  sequence repeated. About 2 s per reading: one line per stage only.
- 2026-11-25, board 7C3E8262BA4F (V1): before the boards were plugged in the four inputs float (different values at every read): not a result.

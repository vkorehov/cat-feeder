# test005-piezo-buzzer: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 ~21:30 UTC, board 7C3E8262BA4F (V1), main 0.1+gb1a15e0-dirty-202611252039: a first sound only (the user
  asked for a quiet one): `buzz 1000 100` -> "buzz: 1000 Hz 100 ms", heard (user: "works"). 1 kHz is far below the
  piezo's ~4 kHz resonance, so quiet. BZ1 and IO22's path work; the steps (resonance, timing, rhythms) not run.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the measured test could not start: the bench phone did not answer on adb.** Cause: its address had
  moved (192.168.1.142 recorded, .143 now) and adb_up() asked the relay app only at the recorded address. Fix (user:
  "use relay app to find adb port"): phone.py `_relay_found()` looks for the relay app's port on the /24 and asks it;
  the new address recorded.
- 2026-11-25, board 7C3E8262BA4F (V1): **this README said `buzz` was "to add"**: the tone command exists (beep.c); only `buzz failed | empty` is
  missing. Fix: the README corrected.
- 2026-11-25, board 7C3E8262BA4F (V1): **quiet wanted** (user, late evening) and the firmware has no volume: a tone far from the resonance
  (1 kHz, 100 ms) used. The resonance sweep and the rhythms are loud by nature: left for another time.
- Still missing for the test: the recording op in the app's test driver, the WAV script.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

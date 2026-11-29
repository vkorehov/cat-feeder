# test013-boost-vmot: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 ~21:25 UTC, board 7C3E8262BA4F (V1), main 0.1+gb1a15e0-dirty-202611252039, USB power, cell at 4160 mV
  (`bat`), no motor on J5. Step 2 (on, no load): `vmot on` -> "vmot: on, waited 4196 / 4362 / 4658 us before a move
  may start"; **VMOT 9.43 V** on C6 pad 1 and on C8 pad 1 (both caps, against C6 pad 2; user's meter; picture docs/v1-probe-5-vmot.png): 9.42 V
  nominal, +0.1 %, in 9.14-9.70 V, pass. Kept on ~4 min by re-arming every 20 s (the 30 s limit each time); no
  reset, no crash record. Step 1 (off) from test001 the same evening: VMOT 4.30 V at VBAT 4.36 V. Steps 3-10 (load,
  moving, the cell, limits) not run: no motor connected.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the boost was switched on the moment the user wrote "lets test boost"**, before the meter was on the
  board and without saying so first; the user's next message was "damn it" and the boost was switched off (about 20 s
  on; the board fine: `bat`, no crash record). Fix: say what switches on and where to measure, then switch.
- 2026-11-25, board 7C3E8262BA4F (V1): **`vmot on` ends by itself after 30 s**, too short for placing probes. Fix for the measurement: a loop
  re-arming it every 20 s for 4 min, then off.
- 2026-11-25, board 7C3E8262BA4F (V1): **this README said `vmot` and `motor hold` were "to add"**: both exist (motor.c). Fix: the README corrected.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

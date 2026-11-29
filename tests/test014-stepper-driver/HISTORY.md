# test014-stepper-driver: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 ~21:55 UTC, board 7C3E8262BA4F (V1), main 0.1+gb1a15e0-dirty-202611252144, USB power, the stepper on J5
  (the plug's winding resistances not told). A first run by console, not run.py:
  `motor hold 2000` -> "motor: hold 2000 ms", "motor: off"; `bat` 4154 mV before, 4153 mV after; no reset, no crash.
  `motor move 200 50` and `-200 50`: "moved 200 in 4071 ms" each; `motor move 200` and `-200` (184 steps/s): "moved 200
  in 1386 ms" each (expected ~1.33 s: +4 %, in +- 10 %); `motor: off` after every move; the shaft rotates (user, by
  eye); `bat` 4136 mV after, no crash record. **The motor was plugged in in the middle of this run** (user): the hold
  and the first moves may have run with nothing on J5, so only the second run counts for them.
  Second run, the motor on J5 throughout: the same four moves, 4071 / 4071 / 1386 / 1386 ms, `motor: off` after each,
  `bat` 4119 mV after (4154 -> 4136 -> 4119 mV over the two runs: on USB the cell helps the motor's peaks), no crash
  record. `motor hold 2000` repeated with the motor on: "hold 2000 ms", "off", no reset. The user: all ok (it turns,
  by eye; free by hand at rest, as designed). Not done: step 1 (resistances), 3 (each winding alone: `motor coil` to
  add), single steps and a full turn against a mark, the direction, the voltages on J5, memory. test013's load steps
  (VMOT under the hold and while moving) not measured either.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the motor was plugged into J5 in the middle of the first run** (user), with the driver being
  switched on and off: nothing broke, but the hold and the first moves ran with no load. Fix: the run repeated with
  the motor on throughout. Rule for the next time: plug the motor in with the board idle (`vmot`: off).
- 2026-11-25, board 7C3E8262BA4F (V1): step 1 (the plug's winding resistances) was asked for twice and not measured; the motor turning both ways
  shows the pairs are on 1-2 and 3-4.
- `motor coil` (each winding alone) is still to add; the single-step and full-turn checks against a mark were not
  done before the assembly.
- 2026-11-27 08:11-08:17, **torque by hand in the assembled feeder** (user braking the gear with a finger, the same
  force each run; `motor move` out and back, 300 steps for runs 2-3, 600 after; `motor accel`, test only), main
  0.1+gc049ebf-dirty-202611270612, ramp start 40 steps/s, USB power + the cell, hopper empty:
  | run | steps/s | ramp steps/s^2 | the user |
  |---|---|---|---|
  | 1 | 184 | 600 | "can hardly stop by hand" |
  | 2 | 100 | 600 | "was easier to stop" |
  | 3 | 60 | 600 | "hard to measure, disc barely moves" |
  | 4 | 250 | 600 | "was a bit easier to stop i think" |
  | 5 | 320 | 600 | "even easier" |
  | 6 | 184 | 300 | "better. harder to stop" |
  | 7 | 184 | 1500 | "stalled" |
  | 8 | 184 | 150 | not valid: the board lost power during it (below) |
  Result: 184 steps/s the strongest speed of those tried, a softer ramp stronger. User: "it was ramp which caused
  stall initially", "always use soft", "speed is not that important": ACCEL 600 -> 300, the speed stays 184.
  By feel only, one run each; no lost-step count per run (the runs were shortened on the user's word).
  - **OPEN, 08:17:39: the board lost all power during run 8** (the user: "stalled again", "by itself"): boots
    restarted at 1, the retained event log empty, rst=75; afterwards `bat` reads 56-181 mV (spread 750 mV) where it
    read 4057 mV at 07:52, on USB power. The cell is out of the circuit: its protection tripped (the stall of run 7
    just before) or its lead was knocked. With no cell the USB input alone cannot feed the motor. No motor moves
    until the cell is back.
  - Obstacle: the first form of the run (a homing before and after each, ~25 s) was too long for the user ("dont
    run that long"); and a tool call stopped while it ran loses its output: the runs log to a file.
  - To do once the cell is back: the homing set and `feed sim` again on the new ramp (the ramp-down is ~54 steps now,
    27 before: the park position and HOME_REST_STEPS 388 move with it).
  - 08:21, after the user checked ("battery is there", "usb plugged, and battery plugged"): `bat` 4066 mV, five reads
    within 4 mV, motor idle. The 56-181 mV readings were taken idle too, in the first minute after the power loss,
    so they are not a reading disturbed by the motor. Most likely the cell's protection opened (a stepper without
    current regulation draws its most when held: braked by hand it takes the full V/R, 2.2-2.7 A from the cell through
    the boost, DESIGN.md; the earlier `bat min` under load was 3379 mV) and the charger brought the cell back within
    about two minutes. **Not proven, and it does not fit everything:** the user: "before it was stalling long and no
    such effect, maybe battery got discharged because of long stalls" (2026-11-26 the discs were pushed against the
    ribs and a 20 steps/s move stood stalled for ~20 s with no power loss). Cause not known; the battery is now
    logged during every move and kept in flash (`motor bat`) to find out. No current or cell-side measurement. What it means if right: a pinch or a stall can
    switch the whole board off, also on USB power (the USB input alone cannot carry the motor). To settle on the
    bench supply (tests/test013, test021): the current at a stall and the level at which the cell cuts out.
- 2026-11-27 08:28-08:33, **the battery logged during every move** (`motor bat`, flash key bat_trace, read every
  250 ms), main 0.1+gc049ebf-dirty-202611270626 (ramp 40 -> 184 at 300), USB power, cell 4070 mV at rest:
  | move | before | lowest | at |
  |---|---|---|---|
  | free: homing leg, 303 steps | 3941 mV | 3616 mV | 0.26 s |
  | free: 0 -> -1700 | 4153 mV | 3608 mV | 9.6 s (the end) |
  | free: -1700 -> +1440 | 4153 mV | 3589 mV | 17.4 s (the end) |
  | free: park leg, 508 steps | 4068 mV | 3542 mV | 2.7 s |
  | braked to a stall, 184 at 1500: 600 out / 600 back | 4171 / 4159 mV | 3747 / 3784 mV | 3.3 s / 0.26 s |
  | braked, 184 at 150: 600 out / 600 back (the run of the power loss) | 4195 / 4182 mV | 3681 / 3672 mV | 3.8 s / 0.26 s |
  - A free run pulls the cell down ~0.5 V, slowly more over a long move. A stall under the hand ("it stalled and lost
    steps yes") pulls it no lower than a free run.
  - **The power loss of 08:17:39 is NOT reproduced** by the same two commands with the same braking: the board stayed
    up, lowest 3672 mV. So neither a stall nor these ramps explain it, and my guess (the cell's protection opening
    at the stall current) has nothing behind it. Still unexplained: the complete power loss and the 56-181 mV on
    BAT_SENSE for the minute after it. Not ruled out: the cell's lead or plug losing contact with a hand at the gears
    (the reading came back about when the user checked the plug), the cell's protection for another reason, the
    USB path through the relay box. The record in flash stays on for every move: the next time shows the battery
    at the last move.
  - With the 300 ramp `motor park` stands at 413-414 (388 at 600): HOME_REST_STEPS 388 -> 413.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

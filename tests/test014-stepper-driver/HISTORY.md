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

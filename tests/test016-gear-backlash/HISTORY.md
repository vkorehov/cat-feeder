# test016-gear-backlash: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

- 2026-11-26, board 7C3E8262BA4F (V1) (V1), feeder assembled (30 : 1, wide pinion), hopper empty, USB power, firmware
  0.1+gc049ebf-dirty-202611260619. Part A, steps 1-3, single steps (`motor move +-1 20`, 70 ms, then `hall`), 3 cycles
  per edge (not the 10 planned: ~0.3 s per step through the console).

  | Edge | Parked at (from home) | Back to off | Forward to on | B + h mean (min .. max) |
  |---|---|---|---|---|
  | upper-open side | -371 | 91, 105, 83 | 92, 95, 90 | 92.7 (83 .. 105) |
  | lower-open side | +199 | 139, 94, 143 | 107, 125, 141 | 124.8 (94 .. 143) |

  At 184 steps/s (test015 step 2) the same difference is 167-169 steps: ~45-75 more than with single steps, more
  than the sampling lag alone (2 x 9). Home after each: found, no crash record, `mem` free 245268 / 245284, blocks 68.

## Obstacles

- 2026-11-26: **B + h scatters widely on the lower edge** (94 .. 143 in six readings; upper edge 83 .. 105) and the two
  edges differ by 32 steps in the mean. Not explained (the field's slope at each edge, the train's play on different
  teeth, the arm). Three cycles are too few: the 10 per edge still to run, with a faster stepping command.
- 2026-11-26: a single step through the console takes ~0.3 s (move, 70 ms, `hall`): 10 cycles per edge would be ~10 min;
  a firmware command stepping until the sensor switches would make it seconds.
- 2026-11-27: part A not repeated. Its single steps are moves at the ramp's start speed (20 steps/s), the regime in
  which a constant 20 steps/s lost 446 of 700 steps the same morning (test015 HISTORY): the wide scatter of B + h on
  2026-11-26 (94 .. 143 on the lower edge) may be lost steps, not play. To decide before the next run: single steps
  with a hold after each, or the edges at 184 steps/s from both directions (the ~168 steps of test015 step 2).
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

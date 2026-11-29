# test011-fill-level-beams: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

None yet.

## Obstacles

None yet.
- 2026-11-27, in the assembled feeder, by hand (user), main 0.1+gc049ebf-dirty-202611262324, USB power, chamber
  empty, the lower disc opened to +1440 for access from the outlet; `level` polled ~3.5 times a second for 90 s:
  - free: lit 57-78 mV on all four (ambient 3199 mV), threshold 1200 mV;
  - an object pushed up from the outlet blocked them in the order LEVEL0, LEVEL1, LEVEL2, LEVEL3 (at 14.0, 16.6,
    17.7, 18.0 s), and they cleared from the top down: LEVEL0 is the lowest in the feeder, as the firmware has it;
  - blocked: lit 2831-3199 mV (LEVEL0), 2829-3071 (LEVEL1), 2600 (LEVEL2), 1953 (LEVEL3) with LEVEL2 passing 1672 on
    the way in: the margin to the 1200 mV threshold is large on the lower two and the smallest on LEVEL3 (750 mV);
  - one sweep, the beams not blocked one alone (not possible from the outlet).
  - Obstacle: the first recording was lost: the command was stopped while it ran and its output went with it (not
    written to a file). Recorded to a file in the background since.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

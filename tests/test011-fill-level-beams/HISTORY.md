# test011-fill-level-beams: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

- **2026-12-02, retest after the re-assembly** (user: "lets retest manual chamfer level sense", "after re-assembly"):
  pass after a sensor board was swapped; the figures in README Result. Not recorded before: the sweep of 2026-11-27
  (free 57-78 mV, blocked 1953-3199 mV; the Status line of that day).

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

- **2026-12-02: every beam read 0 mV lit and 62-100 mV with the emitters off, nothing detected** -> the receiver
  board's 6-pin plug was not seated after the re-assembly (inputs with no pull-up read near 0; a connected, dark
  phototransistor reads 3199 mV) -> the plug pushed home (user).
- **2026-12-02: LEVEL1 stuck at 3199 mV (blocked) in the empty chamber, the other three free**, through a restart,
  wiggling and a resoldered phototransistor -> not the input, wire, plug or pull-up (shorting the signal gave 0 mV)
  and not the phototransistor (lit, 13-15 mV, with the two boards held face to face): its beam did not cross the
  chamber; the exact part not found -> the sensor board swapped for a spare (user), all four beams then free and
  blocked as they should. The user's finding on the removed board: resistors good, 3V3 present, the phototransistor
  resoldered with no change: "fault most likely is failure in pcb traces" (a cracked track on that board, not a part).
- **2026-12-02: readings with the boards out of the housing misled twice** (two beams "dead" with the boards lying
  side by side: the nearer phototransistors catch stray infrared, the further ones none) -> judge only mounted, or
  face to face and close.
- **2026-12-02: the motor ran into the end rib** on a `motor home` after the user had turned the wheel by hand: the
  firmware homes from the side it remembers -> home only with `hall` on (the disc turned onto the magnet by hand
  first). Open: a console command that forgets the side.
- **2026-12-02: the motor started by itself under the user's hands** (the 22:00 scheduled feeding, the board powered
  and apart) -> the schedule switched off at the server while anyone works inside; restored after.
- **2026-12-02: a 40 s watch printed its result only at its end and was interrupted: the pass was lost** -> the watch
  writes every read to a file; `tools/level_live.py` for the user's own live view; only one reader on the console.

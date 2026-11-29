# test021-brownout: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

None yet.

## Obstacles

None yet.

## 2026-11-27: the sweep on the user's bench supply, over Wi-Fi

- First with the motor (4.0, 3.8, 3.6, 3.4 V on the display; the 3.9 V step left out by the user), then the
  electronics alone to 2.6 V. Results in the README.
- Obstacle: the recorder's first run (45 min) ended before the supply was connected; started again.
- Obstacle: the clip leads' ~0.5 ohm made the board see 1.1 V less in the move than at rest: the display's voltage says
  little about the motor; judged by `bat_min`.
- My mistake: I told the user the simulated chamber was lost with the power swap; `feed mode` is kept in flash
  (feed.c), the servings ran simulated.
- The user asked for a shorter test ("homing is enough to asses works not works"): no homing order exists over Wi-Fi
  and the console is out with USB; the serving (~1 min) stayed, the 2 min per level dropped to "as soon as it stops".
- `presence batoff off` right after the port opened was not taken (the first line after the plug); sent again, read
  back 3300.

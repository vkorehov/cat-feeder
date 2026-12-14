# test015 motor homing: the Hall home seen tripped and released from both sides, the clearance

Status: **to run again: the 48.1 : 1 gears fitted 2026-12-14; the firmware uses the 30 : 1 figures below geared by 77 / 48 (`motor.h` `GEARED()`), not measured on the new train.** On 30 : 1: **pass 2026-11-27: steps 1, 2, 4, 5, 6 (5 again on the 40 / 300 ramp: 10 of 10, -9 .. +7 steps), both end ribs and the travel limits; step 3 dropped; the count ~20 steps off after 3 swings on the new ramp (to watch); step 7 (magnet covered): hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one function), run on the **main firmware** through its
USB console: no separate test firmware (user, 2026-11-25: "we will not use separate test firmware, we will make them
in main firmware").

## Why

The feeder knows where its discs are only by counting steps from one home: the stop arm's magnet (dia 5 x 5, 16.51 mm
from the axis) over the Hall switch U2 (DRV5032FA, IO11 HALL_IN, low while the magnet is near) with both discs closed.
Every serving starts and ends there, the stall detection (TODO.txt SAFETY) checks that home comes back at the expected
step count, so the home must be found the same way every time, and the firmware must know how far to move so that the
magnet always leaves the sensor.

Rules this test proves (DESIGN.md, Motor and homing; user 2026-11-25):
- homing always ends moving in the direction that **seals the first (upper, hopper-side) valve**: from the upper-open
  (fill) side towards the centre;
- the motor at its best speed, **184 full steps/s**, both windings (tools/motor_bench.py FEED_RATE, chosen by ear
  2026-11-24), **ramped up and down on every move** (from 20 steps/s, 600 steps/s^2), homing included;
- the DRV5032FA updates its output only every 50 ms (datasheet: 20 Hz sampling), so at 184 steps/s an edge is seen up
  to ~9 steps late. Approaching from one side only keeps that lag in one direction; this test measures its spread.

## Setup

- V1 board with the main firmware, USB-C 1 to the bench PC (console `/dev/ttyACM0`; USB power, so both windings may run:
  on the cell they are only a short push, TODO.txt).
- Feeder assembled with the 48.1 : 1 train since 2026-12-14 (the runs so far: the 30 : 1 train of the V1 retrofit; a step
  count below x 1.604 is the same disc angle now), stepper on J5, magnet in the stop arm, hopper **empty** (no
  food: the test is about position, not cutting).
- Nothing in the discs' openings: the pinch force at 30 : 1 is up to ~114 N (TODO.txt SAFETY).

## Needs (main firmware console commands, to be added to firmware/bl616_main)

| Command | Does | Prints |
|---|---|---|
| `hall` | reads IO11 | `hall: on` (magnet over U2) / `hall: off` |
| `motor move <steps>` | a ramped move (20 -> 184 -> 20 steps/s, both windings, VMOT_EN on for the move and off after; negative = the other way); every Hall edge on the way logged with the step count from the move's start | `motor: edge on +<n>` / `motor: edge off +<n>` per edge, then `motor: moved <steps> in <ms> ms, hall on/off` |
| `motor home` | the homing below; the found home kept as position 0 | `motor: home at <n>, approach <dir>, clear <steps>` or `motor: home not found` |
| `motor off` | windings and VMOT_EN off | `motor: off` |

Constants the test produces for the firmware: `HOME_DIR` (+1 or -1: the step sign that moves from the upper-open side
towards the centre, i.e. closes the upper valve), `HOME_CLEAR_STEPS` (from home, the steps that always take the magnet
off the sensor, with headroom), `HOME_WINDOW_STEPS` (how wide "on" is), `HOME_BLIND_STEPS` (the longest search before
"not found").

## Steps

1. **Direction.** From the centre (home by hand: discs closed, `hall` = on), `motor move +200`, look into the pipe:
   which disc opened. Record the sign that opens the upper (hopper-side) disc: `HOME_DIR` is the opposite sign
   (moving with it from the upper-open side closes the upper valve). `motor move -200` back.
2. **Edges from both sides at speed.** From the centre: `motor move -700`, then `motor move +1400`, then `motor move
   -700` (the window is ~720 steps wide: 400 would not cross it) (back to the centre). Each pass crosses the magnet: record edge on / edge off with their step counts in both
   directions. 10 round trips.
   - Pass: every pass shows exactly one `on` and one `off` edge (no chatter, no missed edge), in both directions.
   - Record: the window width per direction (off - on), the spread (max - min) of each edge position over the 10 runs,
     and the hysteresis (the centre seen from + minus the centre seen from -).
3. **Edges slow: DROPPED 2026-11-27** (a constant 20 steps/s stalled the motor part-way, 446 of 700 steps lost:
   HISTORY.md; no move in the firmware runs that slowly). Was (only to understand the lag, not used by the firmware): the same with `motor move` at 20 steps/s
   (a rate argument for this step only) - 1 step per 50 ms sample. The difference between the slow and the 184 steps/s
   edges is the sampling lag; it must be <= 10 steps.
4. **Clearance.** From home, the largest distance at which the sensor still read `on` in any run of step 2, in either
   direction = `max_on`. `HOME_CLEAR_STEPS` = `max_on` + headroom (2 x the edge spread of step 2, at least 20 steps).
   Check it: 20 times `motor home`, `motor move +HOME_CLEAR_STEPS`, `hall` must say off; the same with
   `-HOME_CLEAR_STEPS`. Must stay far below the feed swing (1584 steps = 95 deg at the disc) and the end ribs.
5. **Homing from both sides.** Start positions: the centre (magnet on), 300 steps each side, 1000 steps each side
   (discs partly open). From each, `motor home`, 5 times each (40 runs):
   - starting on the magnet: first move off it by `HOME_CLEAR_STEPS` to the upper-open side, then approach;
   - starting on the closing side (lower-open side): move past home to the upper-open side by `HOME_CLEAR_STEPS`, then
     approach;
   - starting on the upper-open side: approach directly;
   - the approach always in `HOME_DIR` at 184 steps/s, ramped; after the `on` edge it decelerates; past the magnet's
     centre it moves back against `HOME_DIR` by the overshoot + `HOME_CLEAR_STEPS`, then the exact count in `HOME_DIR`
     to the edge position + half the window (the magnet's centre): the last move always in `HOME_DIR` (DESIGN.md 10).
   Pass: home found in all 40; the home position (step count of the `on` edge relative to a reference: the previous
   home) spread <= 2 x the step 2 spread; `hall` = on after every home; the upper valve visibly closed.
6. **Lost steps check.** From home, 10 feed swings (`motor move -1584`, `motor move +3168`, `motor move -1584`), then
   `motor move` towards home only: the `on` edge must come at the same count as before the swings +- the step 2
   spread. A larger difference = steps lost (mesh slip, stall).
7. **Search limit.** With the magnet taped over (or the arm off, no magnet), `motor home` must stop with `home not found`
   after `HOME_BLIND_STEPS` each way (rib to the window's edge, ramped) and switch the motor off; it must not grind on the end
   rib for long. Record the time.
8. **Memory.** `mem` before step 2 and after step 6: no leak over the repeated moves.

## Pass

Edges seen in both directions every time, homing from all start positions ends on the sealing side within the
spread, `HOME_CLEAR_STEPS` always clears the sensor, no lost steps over 10 swings, the search stops by itself.
Constants written into firmware/bl616_main and DESIGN.md.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-26 (readings in HISTORY.md).
- Step 1: `+` closes the upper disc: `HOME_DIR` +1.
- Step 2: ten round trips at 184 steps/s, one edge on and one off in every pass. Window **~720 steps (43 deg at the
  disc)**, each edge repeats within 10-23 steps; the same edge from the two directions differs by ~168 steps.
- Constants set in motor.h: `HOME_CLEAR_STEPS` 600, `HOME_WINDOW_STEPS` 716, `HOME_OFF_STEPS` 960, `HOME_BLIND_STEPS` 1450.
- Step 5 (5 starts x 5, 2026-11-26 evening; 5 x 3 before): home found in all 25, error -9 .. +5 steps, 6.1-15.5 s; also after a reset on the lower-open
  side (the side of home is kept in flash since the lower disc was driven against its rib by a blind search).
- Step 4 (19 towards +, 8 towards - over two runs): 600 steps from home always leave the sensor (off edge at 353-368
  towards +, 510-528 towards -).
- Step 6 (10 swings of +-1300): no steps lost (edge 346-347 before, 341-347 after).
  At the full swing since the limits (3 swings -1700 .. +1440): none lost (edge 337 before, 345 after, home 4 steps
  from the count).
- 184 steps/s kept: by microphone 172-196 steps/s are within 1 dB, louder outside.
- No leak, no crash record.

The - rib lies ~1750 steps from home (2026-11-26, HISTORY). Open: the + rib lies ~1486 steps from home, inside the 1584-step feed swing (where closed really is: by eye, with
the user); step 7 (step 3 dropped); step 5's 40 runs and step 6's 10 swings at the full swing (3 done); run.py.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot (power-on to console) | **MISSING** | - |  |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Edge spread at 184 steps/s (on / off, each direction) | **MISSING** | - |  |
| Window width (steps) | **MISSING** | - |  |
| Hysteresis (steps) | **MISSING** | - |  |
| Sampling lag 184 vs 20 steps/s (steps) | **MISSING** | - |  |
| HOME_CLEAR_STEPS | **MISSING** | - |  |
| Homing time from each start position | **MISSING** | - |  |
| Lost steps after 10 swings | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the motor and Hall pins' parking to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

Per move / per serving: the motor's current from the cell (both windings 2.2-2.7 A through the 9.4 V boost, DESIGN.md 2) x VBAT x the move time (`motor: moved N in <ms> ms`), over the idle floor; per day with the schedule's servings (skill feeder-test-metrics 4). The sag on the cell from `bat` during a move (Voltage under load row). No battery-side meter (LEAKCAM rule).

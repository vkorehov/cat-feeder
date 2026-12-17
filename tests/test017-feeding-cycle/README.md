# test017: the feeding cycle - home, fill to half, close, empty fully, home

Status: **simulated cycles pass 2026-11-27 (`feed sim`, 3 of 3 ok on the 40 / 300 ramp after 5 of 5 on 2026-11-26, the 30 : 1 gears at 184 steps/s); this test's steps with granules not run (real feedings run through the server since 2026-12-01: tests/test124)** (2026-11-27; written 2026-11-25). Low level (one function: one serving), on the main firmware's
console (no test firmware, user 2026-11-25). Run it on the bench before test124 (the same cycle driven by the server).

DESIGN.md 11 "One serving, the feeding cycle" (user, 2026-11-25: "first home, then open until the sensor sees half
the chamber, then close it back and move all the way until the chamber is empty (IR beams open); the vibration motor
on during the opening and during the emptying"; the vibration motor was dropped on 2026-11-26, user: the stepper
alone shakes the granules enough, so the firmware has none):

1. home (the last approach seals the upper valve);
2. fill: upper disc opening while the beams are read, stop when LEVEL0-LEVEL2 (three beams) are blocked in every
   reading of the last 0.5 s (feed.c FILL_BEAM_SMALL, FILL_AVG_*); fully open and nothing seen in `FILL_TIMEOUT_MS` ->
   `empty`. Small and big alike: **big is two such cycles** (the server's default portion);
3. close: one move across home to the lower-open position, the magnet checked in passing (`fill_before` read with the
   disc still open; under the beam: `short`, dropped all the same); a missed magnet: the cut retries (motor.h CUT_*);
4. empty: the lower disc stays open (already there after the close) until all four beams are free + `EMPTY_MARGIN_MS`;
   not empty in `EMPTY_TIMEOUT_MS` -> `nofood`;
5. no move back (since 2026-12-15): the shaft stays on the lower-open position, its side kept in flash, so the next
   feeding's fill crosses the magnet and homes in passing (test015); LEVEL_ON off, motor off, `fill_after` read.

Every move ramped at `MOTOR_RATE`, 170 steps/s (motor.h); only the cut retries at 100 (`CUT_RATE`).

## Setup

Main firmware with `feed [small | sim]` (one serving, logs every phase with its time and steps: `feed: home`, `feed: fill
open <steps> for <ms> from the first granule at <steps>, beams held|cap, at <ms>`, `feed: close`, `feed: level
reached|short`, `feed: empty open`, `feed: empty at <ms>`, `feed: ok|<reason>`), `level`, `motor`, `hall`. Needs test015 (homing constants), test016 (backlash),
test011 (beams, threshold, order) done. USB-C 1 to the bench PC (USB power). Feeder mounted at its working angle
(~45 deg, TODO.txt 2026-11-20), hopper filled with the cat's dry food, a bowl or bag under the outlet, a kitchen scale
(0.1 g), a phone video of the outlet for step 3.

## Needs

Main firmware: `feed` (the cycle, DESIGN.md 11), `level` (test011), `motor` / `hall`
(test015), the red LED patterns (DESIGN.md 9.2).

## Steps

1. **The phases in order:** `feed small` once: the log shows home -> fill (the upper disc opening, the stop
   beam blocked) -> close -> empty (the lower disc all the way open, all beams open), the shaft left on the lower-open
   side (LEVEL_ON off, motor off). Pass: `feed: ok`.
1a. **The motor unpowered while idle** (DESIGN.md 10, user 2026-11-25): in the cycle's log every move is followed by
   `motor: off` before the next phase's wait (the fill's beam wait with the disc open, the emptying's wait, the end);
   with the meter on VMOT (test013's point): VMOT at the off value during each wait; after the cycle the cell's
   current back to the floor (test020). The discs stay where the moves left them while unpowered (the next home is
   found within the test015 spread).
2. **The serving size:** 10 cycles, each serving weighed: mean and spread (g); `fill_before` (the beams after the
   close) per cycle: how full the chamber ended up (`feed small`: one cycle, `feed`: two). The stop beam is LEVEL2 now
   (feed.c FILL_BEAM_SMALL, the user's choice after two and four beams); repeat with LEVEL1 and LEVEL3: **pick the beam that gives a chamber about half full after the close** (the granules still falling while it
   closes) and the steadiest weight. Record the opening steps at which the beam blocked.
3. **Emptying is complete:** each cycle's `fill_after` all beams open; the video: nothing left falling after the
   disc closed; a look into the chamber after 3 cycles: no granules lodged on the lower disc. Record the time from
   "empty open" to "all beams open" and choose `EMPTY_MARGIN_MS` (2 x the longest trickle seen after the last beam
   opened).
4. (dropped 2026-11-26 with the vibration motor: it compared cycles with and without it.)
5. **Hopper empty -> `empty`:** hopper empty: `feed`: the disc opens fully, the stop beam never blocks, after
   `FILL_TIMEOUT_MS` -> close, `feed: empty`, the red LED blinks, no emptying phase (nothing to drop). Choose
   `FILL_TIMEOUT_MS` from step 2's longest fill time x 3.
6. **Last granules in the hopper:** a little food left (less than half a serving): `feed`: the fill times out with
   some beams blocked: decide and record what the firmware does (drop what is there and report `empty` with the
   servings 0 / partial); the result in the report.
7. **Stuck granules -> `nofood`:** a wad of food jammed above the lower disc (pressed in by hand, disc closed) so it
   does not fall: the emptying phase holds open until `EMPTY_TIMEOUT_MS`, then to the rest position, `feed: nofood`.
8. **Pinch on the closing edge -> `stall`:** a wooden stick (never a finger, TODO.txt SAFETY) across the upper opening
   during the close: the magnet not seen at the expected count -> the cut retries (motor.h CUT_*, at 100 steps/s), the
   reopen (feed.c UNJAM_*), then `feed: stall`,
   motor off, red LED fault. The force at the stick by feel only (a few N: the motor's both windings at 9.4 V).
9. **Repeat for drift:** 50 cycles in a row (food topped up): every one `ok`, the home edge within the test015 spread
   each time (the report's `home_err`) (no lost steps), the serving weight steady; the board's temperature (`metrics` tdie) and the motor's by
   hand after.
10. **On the cell:** 5 cycles on battery (VBUS out by the relay box): all `ok`; the cell's voltage before / after each
    (test007's sag); the charger's battery path did not trip (no reset, `metrics` rst).
11. **Memory:** `mem` before step 1 and after step 9: no leak over 60 cycles.

## Pass

Every cycle runs home -> fill to the chosen beam -> close -> empty until all beams are open; the serving steady within +-15 % of its mean; an empty hopper, stuck food and a
pinch each end in their named result with the motor off and home safe; no lost steps over 50 cycles; runs on the cell.
Chosen constants written into firmware/bl616_main and DESIGN.md 11.

## Result

No serving yet, board 7C3E8262BA4F (V1), 2026-11-26 (HISTORY.md): the first `feed` reset the board as the vibration
switched on (rst=01, not reproduced by hand; the vibration motor is out of the firmware since, user), the second (without it) opened the
upper disc 1440 steps, the 40 % beam never blocked in 20 s: `empty`, 40.3 s. Whether the hopper held food: not
confirmed. `feed sim` (the simulated chamber): 5 of 5 `ok` 2026-11-26, 3 of 3 2026-11-27 (35.6-35.7 s each, home err
-2 .. 7). The openings (30 : 1 steps, `GEARED()` since 2026-12-14): upper disc 1750 since 2026-12-06 (to its rib;
1700 from 2026-11-26), lower disc 1480 since 2026-12-05 (+ rib ~1486; 1440 before), test015. Everything here ran on
the 30 : 1 gears; the 48.1 : 1 cycle is only in the daily feedings' reports (test124).

Open (test quality review, 2026-11-25): no run.py yet; no time bound for one cycle (suggest 2-3x step 2's measured cycle); memory only before / after 60 cycles (a `mem` per cycle for mem_leak.py); step 10 on the cell has no console with USB-C 1 out (the relay's VBUS-only cut, which keeps D+/D- and the console, is not a cable.py step yet); steps 2-3, 5-8 are hand steps (scale, video, food, stick) with no prompt or bound.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Serving weight mean / spread (g), per stop beam LEVEL1 / 2 / 3 | **MISSING** | - |  |
| Chamber level after the close (beams) per stop beam | **MISSING** | - |  |
| Fill time / empty time (s) | **MISSING** | - |  |
| One whole cycle (s) | **MISSING** | - |  |
| FILL_BEAM_SMALL / FILL_TIMEOUT_MS / EMPTY_TIMEOUT_MS / EMPTY_MARGIN_MS chosen | **MISSING** | - |  |
| Lost steps over 50 cycles | **MISSING** | - |  |
| Cell voltage sag per cycle (mV), energy per serving (mAh) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The main firmware's start, timed by the harness's `reboot` (port gone, enumerated, shell); this test's part adds the LEVEL_ON and motor pins' parking to it (Metrics row "This part's boot share": n/a until a BL616 floor image exists).

## Battery energy

Per move / per serving: the motor's current from the cell (both windings 2.2-2.7 A through the 9.4 V boost, DESIGN.md 2) x VBAT x the move time (`motor: moved N in <ms> ms`), over the idle floor; per day with the schedule's servings (skill feeder-test-metrics 4). The sag on the cell from `bat` during a move (Voltage under load row). No battery-side meter (LEAKCAM rule). Energy per feeding = the whole cycle (home, fill, close, empty) with the beam reads (two cycles for big); step 10 on the cell gives the sag per cycle.

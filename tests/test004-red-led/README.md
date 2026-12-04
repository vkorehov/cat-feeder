# test004: the red LED D10 on IO21 - polarity, current, seen from the board's edge, off at rest, its two rhythms

Status: **pass 2026-11-27: lights and both rhythms seen (2026-11-25); current and brightness: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one part), on the main firmware's console (no test
firmware, user 2026-11-25); the rhythm's timing by the bench phone's camera (assisted). run.py open (`led` exists since 2026-11-25). Bring-up order 4: the simplest output, before anything that moves.

The circuit (V1 schematic = git bad6f9c electronics/BUZZ.SchDoc + WIFI.SchDoc, netlist checked 2026-11-25): U11.37
IO21 (net RED_LED) -> R26 100 R -> D10 pin 1 (A, anode); D10 pin 2 (K, cathode) to GND. **IO21 high = on.** V1's D10
is the THT 3 mm red **204-10SURD** (hand-soldered; V2: side-view XL-1606SURC at the board edge); Vf ~2.0 V, so about
(3.3 - 2.0) / 100 = ~13 mA if the pad holds 3.3 V; the firmware drives the pad at drive strength 0 (board_pins.c
`GPIO_DRV_0`), so the real current is measured, not assumed. Not to be confused with **D1**, the charger's LED (V1: a
red 0603 KT-0603R; V2 yellow): no firmware control.

What it shows (DESIGN.md 9.2): **failed feeding: fast, 100 ms on / 150 ms off (4 Hz)**; **out of granules: slow, 200 ms
on / 1800 ms off (0.5 Hz)**; failed wins when both hold; on USB power it blinks all the time, on the cell in a 10 s
burst at each 5 min beep wake and a flash at every other wake while the alarm is open (the check-ins, 15-20 s
apart; since 2026-12-03). The main firmware keeps it off without an alarm (beep.c led_task); the setup firmware keeps it off. Faults: a pattern of their own, not decided yet.

## Setup

Main firmware, USB-C 1 to the bench PC (console); the multimeter on DC V across R26 (I = V / 100 Ohm) and at IO21's end
of R26; the board in the feeder's enclosure (or flat) for step 4; the bench phone on adb (skill android-bench-phone),
its camera app at 60 fps on a stand 20 cm from D10 for step 5, video pulled to the host and read by a frame-brightness
script (to write, tools/: ffmpeg frames -> the mean brightness of D10's region per frame -> on/off runs).

## Needs

Main firmware: `led [on | off | fast | slow | auto]` (beep.c: holds the LED on, off or in a rhythm until `led auto`
or a reset, `auto` = the alarm decides; no argument: the state; each change logged `led: on|off|fast|slow`, DESIGN.md 9.2); `slot`,
`switch_to_setup`, `switch_to_main`, `mem`, `metrics`. Host: the frame script (to write); adb. The setup firmware
(off at rest).

## Steps

1. **Off at rest:** in reset (PR1.5 to GND), in the setup firmware, `led off` in the main firmware: across R26 < 10 mV
   (< 0.1 mA), D10 dark.
2. **On:** `led on`: IO21's end of R26 and across R26 recorded: the current = V(R26) / 100 Ohm, expected 8-14 mA (drive
   strength 0 may limit it; if under 5 mA and dim, a stronger drive is the firmware's fix, not the board's); D10 lit.
3. **Polarity:** step 2 lights it (anode on R26 as drawn: the board's soldering matches the symbol; a reversed THT LED
   stays dark with ~3.3 V across it and no current).
4. **Seen from the board's edge (by eye):** in the enclosure, room light, 1 m: `led on` / `led off` 3 times, the person
   answers "seen" each time from where the USB plug goes in; then `led slow` in daylight by a window: still seen.
5. **The rhythms' timing (assisted):** `led fast` -> a 10 s 60 fps video of D10; the frame script: on 100 +- 17 ms, off
   150 +- 17 ms (one frame), at least 30 periods, none missed; `led slow`: on 200 +- 17 ms, off 1800 +- 17 ms, 5 periods;
   the console's `led: fast` / `led: slow` lines at the start. Without the video: by eye with the log (4 Hz flicker vs
   a short flash every 2 s) and the stopwatch over 10 slow periods (20 s +- 0.5 s).
6. **Failed wins:** with `led slow` running, `led fast`: fast within one period; `led off`: dark at once (< 250 ms).
7. **Never left on:** `reboot` while `led on`: dark during the reset and after the boot (until a command); a slot switch
   to setup while on: dark in setup.
8. **Memory:** `mem` after each of 8 `led fast` / `led off` cycles: no leak (the rhythm is a task or a timer).

## Pass

Dark at rest, in reset and in setup; 8-14 mA when on (or a dim reading explained); seen from the edge at 1 m; fast 100 /
150 ms and slow 200 / 1800 ms within one 60 fps frame; fast replaces slow at once; never left on through a reset or a
switch; no leak.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25. D10 lights on `led on`, blinks on `led fast` and flashes on `led slow` (by eye), and is off in `led auto` without an alarm. It stayed dark at first: R26 was open, cracked by the cutters when D10's legs were trimmed (1.6 mm from D10's anode hole); replaced by another 100 Ohm. D10's polarity as soldered is right (anode in the hole next to R26).

Open: steps 2 (the current), 4-8 (seen from the edge, the rhythms' timing, failed wins, resets, memory).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | |
| Test run time | **MISSING** | - | |
| Speed against the top | n/a: an indicator, no rate (its rhythm's accuracy is its own row) | skill feeder-test-metrics 3 | |
| D10 current on (mA), IO21 pad voltage on (V) | **MISSING** | 8-14 mA | V(R26) / 100 Ohm |
| Rhythm fast on / off, slow on / off (ms, mean and worst of the periods) | **MISSING** | 100 / 150, 200 / 1800 +- 17 ms | 60 fps video |
| Seen from the board's edge at 1 m, room / daylight | **MISSING** | seen | by eye |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB meter: LED off / on |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per slow period: ~13 mA x 3.3 V x 0.2 s (from the measured current) |
| Per day | **MISSING** | - | the out-of-granules burst: 10 s each 5 min on the cell (DESIGN.md 9.2) |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | 8 rhythm cycles |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `led` |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell (port gone, enumerated, shell); the LED adds no boot step (parked low first in main()).

## Battery energy

**MISSING**: the LED's current x VBAT x its on-time: per slow period (0.2 s on), per 10 s burst (5 periods), per day
while out of granules on the cell (a burst every 5 min = 288 a day, plus one 0.2 s flash per check-in wake since
2026-12-03).

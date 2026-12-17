# test128: the server lost - one serving every 7 hours until out of granules (whole product flow)

Status: **pass** (2026-12-03, run.py, 10/10 checks, 225 s; on USB power; not run since the 48.1 : 1 gears).

DESIGN.md 3.3 and 11 (user, 2026-11-25: "switch to setup and back, same design as with LEAKCAM, if cannot reach the
server 3 times. In contrast to LEAKCAM, we should keep feeding every 7 hours, hardcoded, until out of granules";
"if we lose the server, we switch from the setup firmware to the main firmware every 7 hours for that briefly"):
- three failed server contacts in a row -> the setup firmware (reason `lost`), BLE advertising;
- every 7 h (`FALLBACK_FEED_S`, from the last feeding) setup -> main (reason `fallback`): home, a big portion (two cycles), the result
  kept as an offline record, one server try; not answered -> back to setup at once;
- an empty fill level ends the fallback feedings (`feed_empty`) until food is seen or the server answers;
- the server answering again: the main firmware stays, sends every offline record (each with its own `at`), the
  server's schedule takes over.

## Setup

Main (feeding) firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with the
Feeder app, USB-C 1 on the bench relay box, the cell fitted (the setup firmware asleep between advertisements, as in
the field). Feeder on the bench, the 48.1 : 1 train (since 2026-12-14; the runs so far on 30 : 1), homed, food for two servings in the hopper (so the third fallback finds
it empty). **The 7 h period shortened for the test** to 90 s with the console override `fallback period 90` (RAM only:
a reset or a real board keeps 7 h; step 8 checks that). Check-in interval 20 s.

## Needs

Main firmware: the three-contact rule, reason `fallback` (home, a big portion, one try, back), the offline records (more
than one), the fill level, `feed_empty`. Setup firmware: the 7 h fallback timer from the last feeding (HBN RAM, RTC),
`fallback` status and the RAM-only `fallback period <s>` override. Server: `/feed` taking late records in order.

## Steps

1. **Server lost -> setup:** `ssh pi@192.168.1.159 sudo systemctl stop feeder-server`. The main firmware's console
   counts its failed contacts 1, 2 (still main), 3 -> `slot: 0 -> 1`, reason `lost` (as test119). The app's Setup
   screen sees the board advertising within 10 s.
2. **First fallback feeding:** 90 s after the last feeding: setup -> main (`fallback`), home, a big portion (the moves
   ramped, `MOTOR_RATE` 170 steps/s), the fill level read before and after, the record kept, one check-in tried and failed, back to
   setup (`lost`) at once. Record: the time in the main firmware (switch to switch) and the feeding's start error.
3. **Second fallback feeding:** the same 90 s later; the hopper now runs empty: the fill level after the serving reads
   empty -> `feed_empty` stored.
4. **No more feedings when empty:** the next 90 s: setup -> main checks the fill level only, **no motor move**, back to
   setup. Two more periods the same (`motor` never moved: the step counter in the console unchanged).
5. **Food back:** refill the hopper. At the next period the fill level reads food: `feed_empty` cleared, one serving
   fed, back to setup.
6. **A phone holds the switch:** connect the app over BLE (Setup screen) just before a period ends: the switch to the
   main firmware waits until the phone leaves, then runs.
7. **Server back:** `sudo systemctl start feeder-server`. On the cell the next fallback's check-in is answered; on USB
   power (run.py) the setup firmware's own check-in at the server's interval is answered first, with no feeding:
   it stays in main, sends all offline records (steps 2-5: each its own `at`, results ok / empty, servings), the
   server keeps them once each in order; `GET /v1/devices/<id>` shows them; from now the server's schedule drives
   (its `"feed"` answer), the check-ins at 20 s, no more fallback.
   The empty episode of step 3 also reached the phone as an alarm when the records arrived (DESIGN.md 11: `empty`),
   once, not once per period.
8. **The period is really 7 h without the override:** reset the board (the override gone) in setup with the server
   stopped: `fallback` on the console reports the next fallback 7 h (25 200 s) after the last feeding, +- 1 s.
   Started at that point, nothing else is waited for.

## Pass

Three failed contacts and no fewer switch to setup; the board feeds one serving per period while the server is away,
stops when the hopper is empty and starts again when food is back; a BLE phone is never cut off; every fallback
feeding reaches the server once with its real time when it returns; the hardcoded period is 7 h.

## Result

Pass 2026-12-03 (10 of 10 checks), on USB power: there the setup firmware's own check-in returns to the main firmware
with no third feeding, so the run expects 2 feedings (run.py's header).

Open: the run on the cell (no console there) and step 5's refill by hand are not in run.py.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.87 / 7.87 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.40 s, shell +4.10 s (2026-12-02, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 261 s automated (run.py, 2026-12-02), no setup | - |  |
| Speed against the top | n/a: no speed in this test (waits set by the fallback period and the check-in interval) | skill feeder-test-metrics 3 | % of the top |
| Contacts failed before the switch (must be 3) | 3 by the firmware's rule; the count itself is not read: the switch came 37 s after the server stopped at a 10 s check-in | - |  |
| Fallback round trip setup -> main -> setup (s) | 34 / 41 s in the main firmware (home, one serving, one try at the server) | - |  |
| Fallback start error vs the period (s) | -28 / -2 s to the switch seen from the host (period 40 s set just before; 1 s polls) | - |  |
| Offline records delivered / kept once | 2 delivered of 2 made, each once, in order | - |  |
| BLE advertising back after each fallback (s) | n/a: not read by run.py (the phone's scan is not part of this run) | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4183 mV (`bat`), VDD min 3342 mV over 1 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 35.5 / 35.5 / 35.5 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 242640 / min 213708 / 242640 B, blocks 68 -> 68, deleted 0; leak: n/a, 1 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-12-02) | no leak, no TCP left | BL616 `mem`; per round trip (setup and main), leak |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

Every fallback is two switches (setup -> main -> setup, step 2's round trip, timed switch to switch); step 8's reset to read the 7 h period.

## Battery energy

Per move / per serving: the motor's current from the cell (both windings 2.2-2.7 A through the 9.4 V boost, DESIGN.md 2) x VBAT x the move time (`motor: moved N in <ms> ms`), over the idle floor; per day with the schedule's servings (skill feeder-test-metrics 4). The sag on the cell from `bat` during a move (Voltage under load row). No battery-side meter (LEAKCAM rule). Per fallback: the switch round trip + one serving + one failed check-in; per day x 24 / 7 h.

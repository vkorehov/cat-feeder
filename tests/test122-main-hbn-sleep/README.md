# test122: the main firmware sleeps in HBN between its events, woken by the RTC and the USB plug only (whole product flow)

Status: **fail 2026-12-03 (run.py, 11 of 13): one check-in 30 s after the one before in step 3, cause open; passed 13 of 13 on 2026-11-27** (written 2026-11-25; from LEAKCAM test141, the full firmware's battery HBN sleep).

DESIGN.md 6.2 (user, 2026-11-25: "same HBN sleep in main firmware, wake by RTC only"): once nothing runs (no move, no
check-in, no feeding report) and the next event is 10 s or more away, the main firmware on battery enters HBN level 0
until the earliest of the next check-in and the next feeding (DESIGN.md 11), **woken by the RTC and the USB plug only**
(PGOOD on ACOMP0; no GPIO, not the Hall sensor; the plug wake itself: tests/test006). Every wake is a reset: the next check-in and feeding, the motor's
position (always home before the sleep), the wall clock and the metrics' ages are kept in HBN RAM against the RTC. A
wake counts as `hbnw` in the check-in, not as a boot. On USB power it does not sleep.

## Setup

Main firmware in slot 0, setup in slot 1, a network stored, the server on the Pi (feeder-server), USB-C 1 on the bench
relay box (tools/test-runner/cable.py), the cell fitted and charged. Hands-free (`run.py`): the device's check-in
interval 20 s for the run (`PUT /v1/devices/<id>/intervals`; 300 s while the feeding waits), the chamber simulated
(`feed mode sim 50`), a feeding planned for the whole minute ~150 s ahead (`PUT /v1/devices/<id>/schedule`), USB-C 1
out (sleep allowed) and back; the schedule put back at the end. The BL616's console disappears while it sleeps (its USB device sleeps with it).

## Needs

Main firmware (all built): hbn_sleep.c (the RTC and PGOOD on ACOMP0 only; `hbn`: this boot's wake source, `hbnw`),
rtc_clock.c, wall_clock.c, the check-in and the feeding on the RTC schedule, the motor's position, direction and phase
in HBN RAM (motor_restore()), `hbnw` / `usbw` in the check-in's metrics, `feed mode sim`. Server: the schedule route
and `/feed` (DESIGN.md 11), `hbnw` kept.

## Steps

1. **On USB it stays awake:** USB-C 1 in, 60 s: the console stays, `hbnw` does not grow, check-ins every 20 s.
2. **Asleep on the cell:** USB-C 1 out: the console gone within one check-in interval (the motor homed and off, the
   check-in done).
3. **Check-ins through the sleep:** the server sees check-ins 20 s +- 2 s apart; each carries `hbnw` growing by one
   and the same `boots`; the wall clock in the board's report within 5 s of the server's.
4. **The feeding wake:** the planned time told at a check-in (`next_feed`); at it the board wakes by its RTC, feeds
   (the simulated chamber; the motor moves and parks on the rest position), reports `POST .../feed` with result ok
   within 60 s of the planned time (the feeding itself included), sleeps again.
5. **No other wake:** while asleep, a magnet held near the Hall sensor does not wake it: the check-in times stay on
   the 20 s grid (only the RTC and the USB plug wake it). A hand step, not in `run.py`.
6. **The USB plug wakes it at once:** USB-C 1 in mid-interval: the console back within 8 s (not at the next check-in
   time), `hbn` says this boot a wake by USB, `usbw` 1 in the next check-in, and from then the board stays awake
   (step 1's state).
7. **Position kept:** after step 6, `motor home` is the short homing from the rest position (`motor: home (short)
   at <n>`): the sensor's edge came where the count kept through the sleeps says (within HOME_REST_LIMIT).

## Pass

On the cell the board sleeps whenever nothing runs, wakes only on the RTC for every check-in and every feeding on the
server's times and on the USB plug at once, keeps its schedule, position, counters and clock through every wake; on USB it stays awake.

## Result

Last run 2026-12-03 (run.py, 421 s): 11 of 13. Steps 1, 2, 4 and 7 pass (step 7 since the rest-edge move went back to
100 steps/s, 2026-12-02; at 170 since 2026-12-17 with the rest at 620, not re-run yet); the wake by USB and `usbw` pass after `hbn` is asked until answered (a stray
byte on the fresh port, HISTORY.md). Step 3 fails one gap in three of the last five runs: a check-in 30 s (2026-12-03)
or 43 s (2026-12-02, one failed contact, recovered at the next wake) after the one before, the others 21-23 s; the
cause is not known (no console on the cell). Passed 13 of 13 on 2026-11-27.

Open: the awake time of the last wake as a check-in metric (to find step 3's long gaps); step 5 (a magnet near the
Hall sensor) is a hand step with no prompt or bound, not in run.py; the sleep current cannot be metered on USB-C 1
(USB in keeps it awake) and the battery lead is ruled out: how to measure it is open. Not run since the 48.1 : 1 gears
(2026-12-14) and the homing in one pass.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot (RTC wake -> check-in sent) | `reboot` -> shell 7.86 / 7.86 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.40 s, shell +4.09 s (2026-11-27, run.py) | - |  |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 421 s automated (run.py, 2026-12-03), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Check-in through the sleep (spacing, hbnw) | gaps [23, 23, 30, 22, 23, 22] s at a 20 s interval (2026-12-03, run.py) | - |  |
| Feeding wake time error vs the planned time | planned -> reported +39 s (the feeding itself ~50 s), bat_min 3913 mV on the cells (2026-11-27) | - |  |
| USB plug -> console back (s) | **MISSING** | - |  |
| Current asleep / awake | n/a: no meter hands-free (LEAKCAM floor 36 uA) | - |  |
| Voltage under load (min) | VBAT min 4187 mV (`bat`), VDD min 3334 mV over 1 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 24.7 / 24.7 / 24.7 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: every wake is a reset (no heap carried) | - |  |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

Every HBN wake is a reset: the main firmware's boot to the check-in sent (Boot row: RTC wake -> check-in, from the server's times), the USB plug wake to the console (step 6, <= 2 s).

## Battery energy

The point of the test: asleep (LEAKCAM HBN floor 35-36 uA) vs awake per check-in and per feeding wake, per day with the 20 s test interval scaled to the product's; a meter run on USB-C 1 cannot see the sleep (USB in = awake), so the sleep current needs the user's measurement plan (no battery-side meter rule): open.

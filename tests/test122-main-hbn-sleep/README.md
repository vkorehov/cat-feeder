# test122: the main firmware sleeps in HBN between its events, woken by the RTC and the USB plug only (whole product flow)

Status: **planned, not run** (written 2026-11-25; from LEAKCAM test141, the full firmware's battery HBN sleep).

DESIGN.md 6.2 (user, 2026-11-25: "same HBN sleep in main firmware, wake by RTC only"): once nothing runs (no move, no
check-in, no feeding report) and the next event is 10 s or more away, the main firmware on battery enters HBN level 0
until the earliest of the next check-in and the next feeding (DESIGN.md 11), **woken by the RTC and the USB plug only**
(PGOOD on ACOMP0; no GPIO, not the Hall sensor; the plug wake itself: tests/test006). Every wake is a reset: the next check-in and feeding, the motor's
position (always home before the sleep), the wall clock and the metrics' ages are kept in HBN RAM against the RTC. A
wake counts as `hbnw` in the check-in, not as a boot. On USB power it does not sleep.

## Setup

Main firmware in slot 0, setup in slot 1, a network stored, the server on the Pi (feeder-server), USB-C 1 on the bench
relay box (tools/test-runner/cable.py), the cell fitted and charged. Hands-free: the device's check-in interval 20 s
for the run (`PUT /v1/devices/<id>/intervals`), a feeding planned 70 s ahead (`PUT /v1/devices/<id>/schedule`), USB-C 1
out (sleep allowed) and back. The BL616's console disappears while it sleeps (its USB device sleeps with it).

## Needs (build features)

Main firmware: HBN sleep (from LEAKCAM bl616_full/hbn_sleep.c: the RTC and PGOOD on ACOMP0 only), rtc_clock.c, wall_clock.c, the
check-in and the feeding on the RTC schedule, the motor's state in HBN RAM, `hbnw` in metrics.c, a `motor` status
command. Server: the schedule route and `/feed` (DESIGN.md 11), `hbnw` kept.

## Steps

1. **On USB it stays awake:** USB-C 1 in, 60 s: the console stays, `hbnw` does not grow, check-ins every 20 s.
2. **Asleep on the cell:** USB-C 1 out: the console gone within one check-in interval (the motor homed and off, the
   check-in done).
3. **Check-ins through the sleep:** the server sees check-ins 20 s +- 2 s apart; each carries `hbnw` growing by one
   and the same `boots`; the wall clock in the board's report within 5 s of the server's.
4. **The feeding wake:** at the planned time (+- 2 s, the RTC) the board wakes, feeds (empty hopper: the result is
   whatever the fill level says; the motor moves and comes home), reports `POST .../feed`, sleeps again; the next
   check-in after it keeps the 20 s rhythm.
5. **No other wake:** while asleep, a magnet held near the Hall sensor does not wake it: the check-in times stay on
   the 20 s grid (only the RTC and the USB plug wake it).
6. **The USB plug wakes it at once:** USB-C 1 in mid-interval: the console back within 2 s (not at the next check-in
   time), `usbw` +1 in the next check-in, and from then the board stays awake (step 1's state).
7. **Position kept:** after step 6, `motor` (status) says home, position 0, the last direction kept; one `motor home`
   finds the Hall edge within the test015 spread (nothing lost through the sleeps).

## Pass

On the cell the board sleeps whenever nothing runs, wakes only on the RTC for every check-in and every feeding on the
server's times and on the USB plug at once, keeps its schedule, position, counters and clock through every wake; on USB it stays awake.

## Result

Not run.

Open (test quality review, 2026-11-25): no run.py yet; HBN sleep in the main firmware is not built; step 5 (a magnet held near the Hall sensor) is a hand step with no prompt or bound; the sleep current cannot be metered on USB-C 1 (USB in keeps it awake) and the battery lead is ruled out: how to measure it is open.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot (RTC wake -> check-in sent) | `reboot` -> shell 7.86 / 7.86 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.40 s, shell +4.09 s (2026-11-27, run.py) | - |  |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 665 s automated (run.py, 2026-11-27), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| HBN cycle (check-in spacing asleep, hbnw) | **MISSING** | - |  |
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

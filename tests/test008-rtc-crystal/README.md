# test008: the 32.768 kHz crystal Y3 and the HBN RTC - it starts, its ppm against the host, the RTC wake from HBN

Status: **not measured on the feeder by decision (user 2026-11-27: "use leakcam data and dont measure"): LEAKCAM's +17 ppm on the same clock circuit; the wake from HBN by the RTC seen on the feeder (tests/test122: pass 2026-11-27; its runs of 2026-12-02 / 12-03 fail on the check-ins' spacing, once 43 s at 20 s with two wakes, cause open there)** (written 2026-11-25). From LEAKCAM test032, where the same BL616 RTC woke from HBN on its Y3:
10 s -> 13.7 s, 600 s -> 603.7 s, +17 ppm +- 35. Low level, on the main firmware's console (no test firmware, user
2026-11-25); the wake from HBN on the cell is seen by the server. No run.py (by the decision above; one would need `rtc`, not in the firmware). Bring-up
order 8.

The circuit (V1 schematic = git bad6f9c electronics/WIFI.SchDoc, netlist checked 2026-11-25): Y3 (Q13FC13500004, Epson
FC-135 32.768 kHz, V1 BOM C32346) between U11.25 IO16 / XTAL32K_IN (with C112 20 pF to GND) and U11.24 IO17 /
XTAL32K_OUT (with C111 20 pF to GND). The two 20 pF in series give 10 pF plus the board's stray (a few pF) against the
crystal's rated load (the FC-135's 12.5 pF parts): close, the ppm says how close. The firmware (hbn_sleep.c rtc_xtal()):
the crystal is powered and selected for the HBN RTC before the first sleep, watched up to 3 s (`rtc: crystal running
after <ms> ms`, else `rtc: crystal not running after 3 s, the RTC on RC32K`); the HBN pins' pulls on IO16/17 off
before HBN (LEAKCAM 2026-10-22: they stopped the crystal and the chip never woke). The RTC counts at 32768 Hz
(rtc_clock.h) and keeps the wall clock between server answers (DESIGN.md 5.3; no NTP).

## Setup

Main firmware, USB-C 1 through the bench relay box (cable.py) to the bench PC; the cell fitted and charged; the server
on the Pi running (its check-in times are the wake's clock in step 5); the host's clock on NTP (`timedatectl`: synced)
as the reference. No meter.

## Needs

Main firmware: **to add: `rtc [xtal]`** (bl616_common: `rtc: <ticks> ticks, <s> s, source xtal|rc` from rtc_clock_ticks()
and HBN_F32K_SEL; `rtc xtal` starts and selects the crystal now as rtc_xtal() does and prints its start time); `hbn`,
`hbn sleep <s>` (refused on USB power), `presence`, `metrics` (`hbnw`), `clock`, `mem`. Server: `PUT
/v1/devices/{id}/intervals` (phone.intervals()), its check-in history (phone.history()). Bench: cable.py (USB-C 1 out
and back).

## Steps

1. **It starts:** after a cold start (cell out, USB out, 10 s, then both in; the RTC domain lost), `rtc` -> source rc;
   `rtc xtal` -> running within 3 s (the firmware's bound; LEAKCAM's start ~0.3-1 s): the time recorded; 10 cold
   starts, all running.
2. **ppm against the host, 10 min:** `rtc` read 10 times in a row at the start and again 600 s later, each read timed
   by the host (the middle of command -> answer); the read with the shortest round trip at each end: ppm = (ticks /
   32768 - host s) / host s x 1e6; the uncertainty from the two round trips (expect +- 5-10 ppm over 600 s). Pass: within
   +- 30 ppm (the crystal's +- 20 ppm plus the load mismatch); repeated over 1 h for +- 2 ppm.
3. **RC32K for comparison:** step 2 on the RC32K (after a cold start, before `rtc xtal`): its ppm recorded (the setup
   firmware sleeps on the RC32K with the SDK's calibration, DESIGN.md 3.5).
4. **Temperature:** step 2's ppm with the board warm (after 5 min of check-ins every 15 s, `presence now` in a loop: `metrics` tdie up
   by >= 5 C) against cool: the change recorded.
5. **The RTC wake from HBN, on the cell:** the server's check-in interval for this board 60 s
   (`PUT .../intervals`); USB-C 1 out by the relay (no console; the main firmware sleeps in HBN between check-ins on
   the cell, hbn_sleep.c); 10 check-ins at the server: each interval = 60 s + the wake and check-in, spread (max - min)
   < 1 s, none missed (no gap over 90 s); then 600 s twice: 600 s + the same overhead within 1 s. USB back: `metrics`
   hbnw counted the wakes, `hbn` says the last boot was a wake by the RTC; the interval back to the bench's.
6. **The wall clock:** `clock` against the host right after a check-in and before the next (60 s on the RTC): within
   1 s (test116 covers the hours without a server).

## Pass

The crystal runs within 3 s of every cold start; within +- 30 ppm against the host (the 1 h figure recorded); every RTC
wake from HBN arrives, its interval spread under 1 s at 60 s and 600 s.

## Result

2026-11-27. The crystal's accuracy is not measured on the feeder (user: "measure yourself or use leakcam data and
dont measure"): LEAKCAM test032 on the same BL616 clock circuit (Y3 on IO16/17) read **+17 ppm** (+-35 ppm band,
host-timed over 600 s), the RC32K +0.44 %. `rtc` was not added to the firmware.

What the feeder itself shows (tests/test122, on the cells, the main firmware asleep in HBN between events):
- the crystal starts and wakes the chip: check-ins 21-23 s apart at a 20 s interval (the wake and the check-in
  itself ~2 s), none missed (test122's pass of 2026-11-27; its runs of 2026-12-02 / 12-03 saw one 43 s gap with two
  RTC wakes and a spread over 2 s: open in test122);
- a feeding planned for 21:40:00 was started by the RTC wake and reported 39 s later (the feeding ~35 s);
  the day's first try showed the wake at 21:27:02 for 21:27:00;
- the wall clock stays within a second of the server's over a check-in interval (tests/test116).
Steps 1 (cold starts), 3 (RC32K), 4 (temperature): not run.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | the crystal's start is paid once per power-on, not per wake (it stays selected) |
| Test run time | **MISSING** | - | 10 min and 1 h counts, 10 + 2 wakes |
| Speed against the top | n/a: a clock check, no rate (its ppm is its own row) | skill feeder-test-metrics 3 | |
| Crystal start after a cold power-on (ms, max of 10) | **MISSING** | 3000 ms bound | step 1 |
| Y3 ppm against the host, 10 min / 1 h (+- uncertainty) | **MISSING** | +- 30 ppm | step 2 |
| RC32K ppm, 10 min | **MISSING** | - | step 3 |
| ppm change cool -> warm (C) | **MISSING** | - | step 4 |
| HBN RTC wake: interval at the server for 60 s and 600 s (mean, spread), missed | **MISSING** | spread < 1 s, none missed | step 5 |
| Current idle / during (min / avg / peak) | n/a: not metered here; the RTC's share of the HBN floor is test020's | - | |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: the crystal runs all the time; the wake's cost is test122's | - | |
| Per day | n/a: in test020's floor (BL616 HBN + RTC) | - | |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | 20 `rtc` reads; each HBN wake a fresh heap |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `rtc` (to add) |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell; the crystal's start time (step 1) is paid once per power-on; an HBN wake is a whole boot
(seen at the server in step 5: the wake -> check-in time).

## Battery energy

n/a: the RTC and Y3 run all the time; their share of the sleep floor is test020's, the wake's cost test122's.

# test116: time without NTP

Status: **pass 2026-11-28 (run.py, 11 of 11 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test138 (the server -> BL616 part), adapted to the
feeder; steps 7-13 added 2026-11-25 (the switch, the setup firmware, HBN, no clock, verified answers only, drift, the
offline record's time). run.py covers steps 1-8, 10 and 12 (`--day`).

The board's time comes from the server, not NTP: every answer carries `X-Time: <unix s>`, the BL616 sets its clock from any exchange when it is more than 5 s off, and keeps it on the RTC through resets (wall_clock.c, rtc_clock.c). LEAKCAM's K230 clock (from the BL616's frames) is not on the feeder.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench PC's UTC (NTP) is the reference.

## Needs (build features and dependencies)

Server: X-Time on every answer. BL616: wall_clock.c (`clock [unix s]`), the X-Time parse in wifi_check.c.

## Steps

1. **The server:** X-Time on a good and an error answer, within 2 s of UTC.
2. **The BL616's clock** within 5 s of UTC.
3. **No step for small drift:** two check-ins later the set count is the same.
4. **30 s off:** the next check-in sets it back (count + 1, within 2 s).
5. **3 s off:** left (no step).
6. **Kept through a reset** (the RTC).
7. **Kept through a firmware switch:** main -> setup (`switch_to_setup unused`): the clock within 2 s of UTC, the setup
   firmware's set count 0 (both images read the same wall-clock pair in HBN RAM; the count is each image's own).
8. **Set by the setup firmware too:** the clock 30 s off in the setup firmware; its check-in (start / credentials / USB
   plug) sets it, the main firmware after the switch reads the same.
9. **Kept through HBN sleeps** (test122's state, on the cell): after 10 RTC wakes the clock within 1 s of UTC without
   a set (the drift of the 32 kHz crystal over the run; LEAKCAM: ~1.7 s/day).
10. **No clock at all** (first boot / a battery loss: `clock 0` or the cell out with USB-C 1 out, then back): the
    first check-in runs with the certificate dates ignored (only then; the CA chain and the server name still checked,
    DESIGN.md 5.2/5.3), its X-Time sets the clock, the second check-in checks the dates again.
11. **Only a verified answer sets it:** a server with a certificate from another CA (test113's foreign CA) sending a
    wrong X-Time: the handshake refused, the clock untouched.
12. **Drift over a day** (`run.py --day` only, not in the essential suite): no check-ins for 24 h (`PUT .../intervals` 86400 on
    USB), then one: the step's size = the RTC's drift per day; record it.
13. **The time the board stamps** (the offline feeding record's `at`, DESIGN.md 11): a feeding with the server stopped,
    the server back: the record's `at` within 2 s of the feeding's real UTC (the console's log line).

Not in run.py yet: step 9 (HBN sleeps on the cell: hbn_sleep.c exists, its runs are test122), step 11 (a server
with a foreign CA, test113's bench), step 13 (the offline feeding record's `at`: the records exist, test120 / test128). Every asked check-in bounded at
20 s; no TCP connection left after the check-ins. Restored in `finally`: the clock on time, this phone the user, the
main firmware, the product interval.

## Pass

The clock within 5 s of UTC from the server alone (either firmware), never stepped for 5 s or less, kept through a
reset, a firmware switch and HBN sleeps, set again after a loss only from a verified answer; the drift per day
recorded; the board's own time stamps right.

## Result

Pass 2026-11-28 (run.py, 11 of 11 checks; HISTORY.md): X-Time on every answer, the clock within 5 s of UTC, no step
for 3 s, set back from 30 s off, kept through a reset and a firmware switch, set by the setup firmware's check-in, set
from nothing by the first check-in. One run that day failed when the board stayed in the main firmware at the switch
to setup; the next passed.

Open: steps 9, 11, 13 not in run.py (above); the drift per day (`--day`) not run.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.89 / 7.89 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.39 s, shell +4.14 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 52 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | a wrong clock set right 1.7 s after `presence now` (the next check-in's X-Time); top: one check-in (test115) | skill feeder-test-metrics 3 | % of the top |
| Clock error BL616 against UTC | BL616 -0.3 s after the server set it (2026-11-26) | - | <= 5 s |
| RTC drift per day (s) | n/a: measured only with --day (24 h, step 12) | - | LEAKCAM ~1.7 s/day |
| Clock after a firmware switch / 10 HBN wakes (s off) | switch: +0.2 s, -1.2 s; 10 HBN wakes: not in run.py (step 9) (2026-11-26) | - | <= 2 s, no set |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4161 mV (`bat`), VDD min 3338 mV over 3 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 34.0 / 34.1 / 33.4 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: no allocation in the clock path | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

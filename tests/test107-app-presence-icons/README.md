# test107: the app's Feeders row follows presence (Wi-Fi icon, red)

Status: **pass 2026-11-27 (run.py, 3 of 3 checks, a fake board)** (written 2026-11-25): copied from LEAKCAM test118, adapted to the feeder.

The Feeders list's row for a board: the Wi-Fi icon while it is present at the server, the row red when it has no presence (offline after three missed check-ins). The app logs every redraw ("row <id> wifi 0|1 red 0|1"). No board: a fake Feeder checks in from the bench over mTLS. LEAKCAM's Bluetooth-icon steps are gone (its test firmware's `pt_ble adv`; the Feeders list has no Bluetooth icon).

## Setup

The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). The feeder server on the Pi.

## Needs (build features and dependencies)

App: the Feeders list (presence every 10 s, 3x faster with feeder_fast_timing). Server: presence, intervals.

## Steps

1. Present: the app opened -> the row with the Wi-Fi icon, not red, under 15 s (user-facing).
2. Check-ins stop: within three intervals (3 x 10 s) + 10 s no Wi-Fi icon, red (the server's timer: no trigger).
3. A check-in at once: the Wi-Fi icon, not red, within 10 s (one app refresh, 10 s / 3 in the fast timing, + margin).
4. **End (also after a failure):** the fake Feeder off this phone, the app stopped.

## Pass

Every change in the row within its bound; the first draw under 15 s.

## Result

Pass 2026-11-27 (run.py, 3 of 3 checks in the last four runs; HISTORY.md): the row with the Wi-Fi icon at the start,
red with no icon after three missed check-ins, back within one app refresh (Metrics).

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: no board (a fake Feeder checks in from the bench) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no board (a fake Feeder checks in from the bench) | floor image | what this test's part adds to the boot |
| Test run time | 45 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | a check-in -> the row back 2.8 s against one app refresh (10 s / 3 = 3.3 s): 83 % (2026-11-26) | one app refresh (10 s / 3) | a check-in -> the row back |
| Each change -> its icon | presence -> row: start 1.7 s, gone 29.9 s, back 2.8 s (check-in every 10 s, offline after three missed) (2026-11-26) | the server's 3 missed intervals + one app refresh | start, gone, back |
| Current idle / during (min / avg / peak) | n/a: no board (a fake Feeder checks in from the bench) | - | USB-C 1 VBUS meter |
| Voltage under load (min) | n/a: no board (a fake Feeder checks in from the bench) | - |  |
| Power, energy per operation | n/a: no board (a fake Feeder checks in from the bench) | - |  |
| Per day | n/a: no board (a fake Feeder checks in from the bench) | - |  |
| Temperature BL616 die (start / peak / end) | n/a: no board | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: no board | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | n/a: the app only | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | n/a: the app only | smallest code (rule) |  |
| Features over the minimal image | n/a: no board (a fake Feeder checks in from the bench) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: no board

## Battery energy

n/a: an app test.

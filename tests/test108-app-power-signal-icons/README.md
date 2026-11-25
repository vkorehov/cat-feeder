# test108: the app shows the board's power and signal as icons

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test129, adapted to the feeder.

The setup firmware advertises its USB power in the flags byte (bit 1) and the battery in 20 mV steps; the Setup list's row shows the battery icon (green on USB power), the signal as 1-4 bars (>= -60 dBm 4, >= -70 3, >= -80 2, else 1), the dB value on a long press ("dbm <n>" in the log).

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`).

## Needs (build features and dependencies)

Setup firmware: ble_pairing.c (flags, battery byte), setup_sleep.c (PGOOD). App: the setup row, barCount, the long press.

## Steps

1. The board held in setup (no user): the app opens on Setup.
2. USB power: the row's `power plug` within 15 s of the app's start (user-facing); the bars match the dB value
   (>= -60 4, >= -70 3, >= -80 2, else 1).
3. A long press on the row: the dB value logged (`dbm <n>`, -110..0) within 3 s.
4. `--battery`: USB-C 1 out (relay box) -> `power battery` within 15 s; back in, the board's own USB edge seen.
5. Restored in `finally`: the main firmware again (this phone a user, `switch_to_main now`), within 60 s.

## Pass

The plug and battery icons each within 15 s of the change, the bars matching the dB value, the dB value on a long
press, the board back on the main firmware with this phone its user.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Each change -> its icon | **MISSING** | 15 s a person waits (target 10 s) |  |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | **MISSING** | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

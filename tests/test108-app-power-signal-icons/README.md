# test108: the app shows the board's power and signal as icons

Status: **pass 2026-11-28 (run.py, 5 of 5 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test129, adapted to the feeder.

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

Pass 2026-11-28 (run.py, 5 of 5 checks; HISTORY.md): `power plug` on USB, the bars matching the dB value, the dB
value on a long press, the board back on the main firmware. One run of 2026-11-28 failed at its start (the board did
not go to the setup firmware: still main); the next passed.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.88 / 7.88 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.37 s, shell +4.14 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 51 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | slowest icon 1.4 s against the 15 s a person waits (target 10 s) = 9 % of the budget | skill feeder-test-metrics 3 | % of the top |
| Each change -> its icon | plug 1.4 s (app open / unplug -> the row's icon) (2026-11-26) | 15 s a person waits (target 10 s) |  |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4153 mV (`bat`), VDD min 3338 mV over 3 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 30.9 / 31.6 / 31.6 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 151284 / min 121628 / 244804 B, blocks 107 -> 66, deleted 0; leak: n/a, 3 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-26) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

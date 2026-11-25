# test110: more than one Feeder: one device ID everywhere, presence through the server

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test111, adapted to the feeder.

Each Feeder is known by its device ID, the BL616's factory MAC: its USB serial number, its BLE advertisement (manufacturer data) and its check-ins carry the same 12 hex digits. The app lists this phone's Feeders from the server, online or offline as the server sees them; a delete reaches the server first; a board with no phone left gets 410 and goes back to the setup firmware.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). A second Feeder simulated: an ID no board has, checked in from the bench over mTLS with its own test certificate (tools/pki/feeder_pki.py `device <id>`).

## Needs (build features and dependencies)

As test102, plus the server's users and presence, the 410, the app's Feeders list and Delete.

## Steps

Every setup: app opened -> its result **under 15 s** (op bound 30 s); every app reopen -> the list with each Feeder's
line under 15 s; every delete under 15 s.

1. **One ID:** no user: the main firmware's check-in asked now gets 410 -> the setup firmware within 20 s; the USB serial
   number = the ID the app read from the advertisement during a setup; the PIN entered by the app (no system dialog);
   the app keeps no list of its own; the server lists the board for this phone.
2. **Check-in:** after the setup the main firmware within 20 s, online at the server within 30 s; a check-in asked now
   ends (`[WCHK]`) within 10 s and leaves no TCP connection.
3. **App:** the board listed, online, its network shown.
4. **Second Feeder:** "not seen yet"; online after one check-in; offline after three intervals (the server's timer,
   bound 3 x 5 + 10 s); the board online throughout; deleted from the phone, the board still listed.
5. **The board deleted:** no user left at the server; it stays out after a reopen; its own next check-in's 410 -> the
   setup firmware within 3 x 5 + 10 s; set up again -> the main firmware within 20 s.
6. **End (also after a failure):** the bench interval, the fake Feeder off this phone, this phone a user, the main
   firmware with the bench network.

## Pass

Every check above: every channel shows the same ID; the app shows each Feeder as the server sees it; a delete with no
phone left sends the board back to setup; every user-facing step under 15 s; the bench restored.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Setup Done -> online at the server | **MISSING** | the first check-in at once | and Done -> the main firmware |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem` + lwip; the leak verdict n/a: no operation on the board repeats (the check-in's leak test: test114) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | **MISSING** | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

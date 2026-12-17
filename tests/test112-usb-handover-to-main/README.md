# test112: the setup firmware hands over to the main firmware on a USB plug, only after its check-in passed

Status: **pass 2026-11-27 (run.py, 10 of 10 checks, board 7C3E8262BA4F; the server-down plug step failed in 2 of 4 runs on 2026-11-26, cause open: HISTORY.md)** (written 2026-11-25): copied from LEAKCAM test127 (the USB handover to the full firmware), adapted to the feeder.

The setup firmware asleep on the cell; USB-C 1 plugged (test101's wake) -> its check-in (join, address, the server's answer over mTLS); it switches only when that passed and slot 0 holds an intact main firmware. Every other outcome keeps the setup firmware, awake on USB and advertising, its reason in `switch_to_main`.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). (the scans only). The runner stops the server for step 2.

## Needs (build features and dependencies)

Setup firmware: switch_to_main.c (the plug, the check-in, the switch, `switch_to_main [now]`), setup_sleep.c (PGOOD wake), ota.c's `main_ok`.

## Steps

1. Held in setup, USB-C 1 out (asleep, found by the phone's scan within 30 s), this phone a user again, USB-C 1 in:
   the main firmware within 40 s; plug -> the main console timed.
2. The same with the server stopped: `switch_to_main` says "check-in failed" within 30 s, the setup firmware stays,
   awake and advertising (the phone's scan finds it); no TCP connection left (`mem` lwip lines).
3. No user (410): `switch_to_main now` -> "410, no phone left: setup stays" within 30 s; no TCP left.
4. No network stored: "no network stored: setup stays". Restored in `finally`: the bench network set again from
   the app (under 15 s), this phone a user, the main firmware with the bench network.

## Pass

Only a passing check-in hands over (plug -> main within 40 s); every failure keeps the setup firmware awake and
reachable, its reason named in `switch_to_main`; no TCP connection left after a check-in; the bench restored.

## Result

Pass 2026-11-27 (run.py, 10 of 10 checks in two runs; HISTORY.md): the plug hands over to the main firmware only
after a passing check-in; with the server down, with no user (410) and with no network stored the setup firmware
stays, awake and advertising, its reason in `switch_to_main`; no TCP left.

Open: on 2026-11-26 the server-down plug step failed in 2 of 4 runs (the main firmware's shell 4 s after the plug,
then the setup firmware advertising): not reproduced by hand, cause open (HISTORY.md).

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.96 / 7.96 s (median / max of 1); slowest: port gone 0.40 s, enumerated +3.44 s, shell +4.11 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 111 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | plug -> main 10.4 s against the 15 s a person waits (target 10 s) = 70 % of the budget | skill feeder-test-metrics 3 | % of the top |
| USB plug -> the main firmware's console | 10.4 s (wake, check-in, switch, the VM's USB attach) (2026-11-26) | 15 s a person waits (target 10 s) | wake, check-in, switch, the VM's USB attach |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4162 mV (`bat`), VDD min 3334 mV over 6 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 26.9 / 28.7 / 28.7 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244800 / min 121576 / 244804 B, blocks 66 -> 66, deleted 0; leak: n/a, 6 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 2 network ops: none (2026-11-26) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

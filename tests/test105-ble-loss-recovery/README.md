# test105: setup app recovery from losses during a setup

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test110, adapted to the feeder.

Every case of test102's setup with a loss from outside, as it comes to a person: the phone's Bluetooth off for 4 s before the save and during the check, the board reset during the check. The app either recovers by itself or names a failure in time, and never contradicts what the board stored.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`).

## Needs (build features and dependencies)

As test102; adb `cmd bluetooth_manager` for the phone-side loss.

## Steps

Every setup: app opened -> its result **under 15 s** (the user's limit; a fault case too: a person waits the same),
op bound 30 s (a fault case 45 s, so a slow result is still timed). The board's network is erased before each.

1. **Baseline:** a setup, Done, the network stored.
2. **Phone Bluetooth off 4 s before the save** / **during the check**; **the board reset during the check**: the fault
   happens (the app logged the step it waits for); a result named; the app and the board agree (Done only with the
   network stored; "cannot tell whether the network was stored" is honest either way); `mem` after each; when the board
   stayed in the setup firmware, no TCP connection left.
3. After every case not Done: a clean setup, Done.
4. **End (also after a failure):** Bluetooth on, this phone a user, the main firmware with the bench network.

## Pass

Every check above: every result named under 15 s, none with the app and the board disagreeing, every case followed by
a working setup; the bench restored.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Recovery: per case the app's result and time | **MISSING** | 15 s user limit |  |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem` + lwip after each case; the leak verdict n/a: 4 setups, each Done a switch (a fresh heap) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | **MISSING** | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

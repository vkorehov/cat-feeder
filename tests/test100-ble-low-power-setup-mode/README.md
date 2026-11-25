# test100: the BLE low-power setup mode (PDS + lpfw advertising)

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test120, adapted to the feeder.

The setup firmware asleep in PDS while the SDK's low-power firmware (lpfw, CONFIG_LPAPP) sends connectable advertisements every 2 s; a phone connecting wakes it; USB-C 1 plugged wakes it (PGOOD, IO3). LEAKCAM proved it on its setup test bed (`lp_boot`, `wakeup_timer`, `lp_sleepstat`: test-only commands the feeder has no firmware for: user 2026-11-25, low-level tests on the product firmwares only). On the feeder it is checked through the product setup firmware with the relay box (all its commands exist: `evlog`, `blecore`, `mem`): no run.py yet.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). The cell charged. No meter on the cell's lead (no battery-side readings: LEAKCAM user rule 2026-10-30).

## Needs (build features and dependencies)

Setup firmware: setup_sleep.c (PDS, the BLE-idle veto, the wedge detector), setup_boot.c, ble_pairing.c; the evlog's sleep / adv events.

## Steps

1. **Found asleep:** held in setup (no user), USB-C 1 out (the relay box); the phone scans 10 times back to back (each
   scan bound 6 s = 3 advertising periods): found 10 of 10; median and max time to find, against one period (2 s).
2. **The sleeps logged:** USB-C 1 in: the board's own plug edge within 15 s; `evlog`: the sleeps (`sleep ends, N
   advertising wakes`), N > 0, no WEDGE (`blecore` clean).
3. **A phone connecting wakes it:** test103's setup on battery (not repeated here).
4. **8 unplug / plug cycles** (the leak test): each found within 6 s, each plug edge within 15 s; `mem` at each plug,
   mem_leak.py over the 8: no leak; `crash` none after the last.
5. **End:** USB-C 1 in, this phone a user, the main firmware with the bench network.

## Pass

Every check above: the phone finds the sleeping board every time within three advertising periods; no wedge; no leak
over the cycles.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Advertising interval -> discovery time (phone) | **MISSING** | one period (2 s) | median / max of 10 |
| Current idle / during (min / avg / peak) | n/a: asleep on the cell only, and no battery-side readings on the bench (LEAKCAM user rule 2026-10-30); LEAKCAM's 428-540 uA at 2 s advertising (DESIGN.md 6.2) | - | USB-C 1 VBUS meter |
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

The setup mode per day: PDS floor + 2 s advertising, to ENERGY figures once metered.

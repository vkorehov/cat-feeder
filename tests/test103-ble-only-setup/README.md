# test103: the whole setup over BLE alone, no USB

Status: **pass 2026-11-27 (run.py, 16 of 16 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test116, adapted to the feeder.

A Feeder set up from the app on its cell, USB-C 1 unplugged by the relay box: the setup firmware asleep in PDS, advertising every 2 s; the app finds it, pairs, sets the network and the server's address (DESIGN.md 3.4b, since 2026-12-15); the main firmware checks in. On battery the board has no console (USB-C 1 carries it): the phone's scan and the server tell its state. LEAKCAM's "erased on battery" step becomes "no user left on battery" (the server's 410): a console command cannot reach the cell.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The cell charged. The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`).

## Needs (build features and dependencies)

As test102: BLE provisioning, the check, the main firmware's check-in and its 410; setup_sleep.c (the unplug path, PDS), setup_boot.c (BLE started before any sleep).

## Steps

A setup on the cell may take over 15 s (the user's one exception, LEAKCAM 2026-11-08): op bound 45 s, its time logged.

1. The setup firmware (held: no user), `provision erase`: `provision` shows no network.
2. USB-C 1 out: the phone finds it asleep within 20 s of the unplug (advertising every 2 s); set up on battery: Done,
   the main firmware present at the server within 30 s.
3. Configured, on battery: silent (an 8 s scan = 4 advertising periods finds nothing).
4. No user left (410) on battery: the setup firmware starts on the cell; found within 3 check-ins + 15 s; set up again.
5. USB-C 1 back in: the board's own plug edge (evlog) within 15 s; the main firmware, the network stored, silent,
   present; a check-in asked now ends within 10 s and leaves no TCP connection.
6. **End (also after a stop):** USB-C 1 in, this phone a user, the main firmware with the bench network.

## Pass

Every check above: a new board is set up from the app over BLE alone, on its battery, found within the bounds; the
bench restored.

## Result

Pass 2026-11-27 (run.py, 16 of 16 checks in three runs; HISTORY.md): set up on the cell from the app alone, silent
once configured, the 410 on the cell brings the setup firmware back and it is set up again, the plug edge logged by
the main firmware. The setups on the cell took 16.3-27.9 s (the user's exception to the 15 s limit; bound 45 s).

Open: not run since the server's address became a setup parameter (2026-12-15).

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.86 / 7.86 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.39 s, shell +4.11 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 108 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | found 3.9 s after the unplug = 1.9 advertising periods of 2 s (top: one); setup on the cell 14.1 s against the 15 s user limit (the cell is its one exception) (2026-11-26) | skill feeder-test-metrics 3: one advertising period | found after the unplug |
| Setup on battery: unplug -> found -> Done | found 3.9 s after the unplug, 8.6 s after the user left (410 -> setup); app opened -> Done 14.1, 10.2 s (2026-11-26) | found: one advertising period (2 s) | Done: the user's battery exception |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4190 mV (`bat`), VDD min 3336 mV over 2 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 26.8 / 27.2 / 27.2 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244828 / min 215144 / 244804 B, blocks 65 -> 66, deleted 0; leak: n/a, 2 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-26) | no leak, no TCP left | BL616 `mem` + lwip on USB; the leak verdict n/a: each switch is a fresh boot (no heap carries over), on battery no console |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

The setup itself on battery: not metered on the hands-free bench (the setup firmware asleep: test100).

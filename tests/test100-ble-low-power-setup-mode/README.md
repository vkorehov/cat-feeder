# test100: the BLE low-power setup mode (PDS + lpfw advertising)

Status: **fail 2026-12-03 (run.py, 7 of 8 checks: the sleeping board found in 6 of 10 scans within 6 s; the bench phone hears ~40 % of the adverts while its own 2.4 GHz Wi-Fi is on; open: the user's decision on 2 s or 1 s advertising)** (written 2026-11-25): copied from LEAKCAM test120, adapted to the feeder.

The setup firmware asleep in PDS while the SDK's low-power firmware (lpfw, CONFIG_LPAPP) sends connectable advertisements every 2 s; a phone connecting wakes it; USB-C 1 plugged wakes it (PGOOD, IO3). LEAKCAM proved it on its setup test bed (`lp_boot`, `wakeup_timer`, `lp_sleepstat`: test-only commands the feeder has no firmware for: user 2026-11-25, low-level tests on the product firmwares only). On the feeder it is checked through the product setup firmware with the relay box (all its commands exist: `evlog`, `blecore`, `mem`): `run.py` (written 2026-12-02, run 2026-12-02 and 12-03).

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). The cell charged. No meter on the cell's lead (no battery-side readings: LEAKCAM user rule 2026-10-30).

## Needs (build features and dependencies)

Setup firmware: setup_sleep.c (PDS, the BLE-idle veto, the wedge detector), setup_boot.c, ble_pairing.c; the evlog's sleep / adv events. Console: `evlog`, `blecore`, `mem`, `metrics`, `provision` / `provision erase`, `slot`; main firmware: `switch_to_setup unused`, `presence now`. App test driver: `scan`, `app` (the setup that restores the network). Server: the phone removed and registered as the board's user. Relay box: USB-C 1 out / in.

## Steps

1. **Found asleep:** held in setup with nothing stored (no user, then `provision erase`: with no network the setup
   firmware makes no check-in and no fallback feeding, so only a phone or the plug ends the sleep and the motor cannot
   move), USB-C 1 out (the relay box); 3 s for the sleep to begin (PGOOD is read once a second while awake, the sleep
   starts 1 s after the 2 s advertising: until then the board still advertises every 100 ms); the phone scans 10 times,
   the scan starts 7 s apart (Android gives an app's 6th scan start within 30 s no results), each scan bound 6 s = 3
   advertising periods: found 10 of 10; median and max time to find, against one period (2 s).
2. **The sleeps logged:** USB-C 1 in: the board's own plug edge within 15 s; `evlog` since the unplug: `sleep begins`
   and `sleep ends, N advertising wakes`, N > 0; no WEDGE in the evlog, `blecore` clean.
3. **A phone connecting wakes it:** test103's setup on battery (not repeated here).
4. **8 unplug / plug cycles** (the leak test): each found within 6 s, each plug edge within 15 s, each sleep in the
   evlog with N > 0; `mem` before the first and at each plug, mem_leak.py over them: no leak; no WEDGE after the last;
   the crash record none at the end (the harness).
5. **End:** USB-C 1 in, this phone a user, the network set again from the app (open -> Done under 15 s), the main
   firmware with the bench network, one check-in with no TCP connection left.

## Pass

Every check above: the phone finds the sleeping board every time within three advertising periods; no wedge; no leak
over the cycles.

## Result

Run on the feeder 2026-12-02 and 12-03: **fail** on the one criterion "found in 10 of 10 scans within 6 s" (7 and 6
of 10); the sleep itself is right (one advertising wake per 2 s in the evlog, no WEDGE, the plug edge in 3.7 s).
Found with a probe on 2026-12-03 (HISTORY.md): the board's adverts are the same asleep and awake (-30 to -38 dBm, all
three channels), and the bench phone hears about four in ten of them in either state, so three 2 s adverts in a row
are missed in about one scan of four.

Cause proven 2026-12-03 22:45: the phone's own 2.4 GHz Wi-Fi shares its radio with the BLE scan. Wi-Fi on: 76-91 of
~190 adverts heard in 20 s (gaps up to 1.6 s); Wi-Fi off: 151 (longest gap 0.44 s). The relay box's BLE link makes no
difference (77-91 with the relay app stopped). The board sends every advert.

Open: the user's decision. A phone on 2.4 GHz Wi-Fi is a normal user's case, so about 40 % heard is what the product
gets: with the sleeping board's 2 s interval a 10 s scan misses it 8 % of the time, with 1 s 0.6 % (at the cost of
the sleep current's advertising part doubling). Until then this test and test101 fail about one run in three.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.97 / 7.97 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.45 s, shell +4.16 s (2026-12-02, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 136 s automated (run.py, 2026-12-02), no setup | - | setup separately |
| Speed against the top | found in median 1.69 s = 0.84 advertising periods of 2 s (top: one period), max 4.03 s (2026-12-02) | skill feeder-test-metrics 3 | % of the top |
| Advertising interval -> discovery time (phone) | found in 7 of 10 scans, median 1.69 s, max 4.03 s (asleep on the cell, advertising every 2 s) (2026-12-02) | one period (2 s) | median / max of 10 |
| Current idle / during (min / avg / peak) | n/a: asleep on the cell only, and no battery-side readings on the bench (LEAKCAM user rule 2026-10-30); LEAKCAM's 428-540 uA at 2 s advertising (DESIGN.md 6.2) | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4193 mV (`bat`), VDD min 3336 mV over 3 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 35.9 / 35.9 / 33.1 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 151256 / min 121600 / 243372 B, blocks 106 -> 66, deleted 0; leak: n/a, 2 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 1 network ops: none (2026-12-02) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

The setup mode per day: PDS floor + 2 s advertising, to ENERGY figures once metered.

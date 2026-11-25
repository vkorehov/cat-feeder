# test102: Wi-Fi setup from the phone, end to end

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test106, adapted to the feeder.

The installation as a person meets it: a new Feeder on USB power, the Feeder app finds it (the setup firmware advertises), pairs with the PIN from the server, sends the Wi-Fi network; the board checks it up to the server and stores it, then switches to the main firmware. `--battery` does the same with USB-C 1 out: the setup firmware asleep in PDS, advertising every 2 s.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). The network from ~/.feeder_wifi (else the bench's ~/.leakcam_wifi): never on a command line.

## Needs (build features and dependencies)

Setup firmware: ble_pairing.c, provision.c, wifi_check.c (the check up to the API), switch_to_main.c. Main firmware: the check-in, the 410, `switch_to_setup unused`, `presence now`, `provision`. App: the Setup screen, BleOp `app`, `scan`. Server: the PIN route, the phone's users.

## Steps

Every setup: app opened -> its result **under 15 s** (the user's limit, target 10 s; on the cell the one exception),
op bound 30 s; Done -> the main firmware answering within 20 s.

1. **First setup:** the board held in the setup firmware (no user: phone.hold_setup), `provision erase`: `provision`
   shows no network; the app from opening to Done; the network stored (`provision`: length + CRC = the bench's); the
   main firmware; its check-in asked now (`presence now`) ends (`[WCHK]` line within 10 s) and leaves no TCP
   connection (`mem` lwip lines).
2. **Failures named, nothing stored:** a wrong passphrase: "refused the password", no Save without checking, the old
   network kept, no TCP left in the setup firmware; a network not in the air: "cannot see", Save without checking
   offered, the old network kept.
3. **Save without checking:** a missing network stored unchecked (`provision` = it); the setup firmware's check-in asked
   now (`switch_to_main now`) fails within 30 s and it stays in setup (LEAKCAM: the full firmware lost its presence
   instead), no TCP left; a checked setup replaces it (`provision` = the bench's).
4. **Repeats:** 1 setup (8 with `--stress`): every one Done; `mem` after each.
5. **Reset (bond lost):** `reboot` in the setup firmware (timed: the Boot row), the setup firmware back; the app
   removes its stale bond and pairs anew: Done.
6. **`--battery`:** USB-C 1 out; per round the server's 410 (this phone removed) sends the main firmware to setup on the
   cell; the phone finds it asleep within 3 check-ins + 15 s; Done; the main firmware online at the server within
   30 s; silent (8 s scan finds nothing).
7. **End (also after a failure):** this phone a user, USB-C 1 on the bench, the main firmware with the bench network
   (set up again from the app if not).

## Pass

Every check above: every setup Done in one go and under 15 s on USB; every failure named and nothing stored; the board
on the main firmware after each Done; no TCP connection left after a check-in; on battery found within the bound and
Done; the bench restored.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Setup time: app open -> Done; Done -> the main firmware | **MISSING** | 15 s user limit (target 10 s) | first, repeats, the switch |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem` + lwip; the leak verdict n/a: each setup ends in a switch (a fresh heap) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | **MISSING** | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

Setup on the cell (`--battery`): the setup firmware's PDS sleep with 2 s advertising (test100), not metered on the hands-free bench.

# test117: crash records reach the server at the first check-in

Status: **pass 2026-11-27 (run.py, 7 of 7 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test128, adapted to the feeder.

A crash record (exception, watchdog hang, assert, stack overflow, malloc failure) is sent by the first firmware that reaches the server after it, with the build that wrote it (POST /v1/devices/<id>/crash over mTLS); the board clears it only once the server confirmed it. Nothing over BLE or USB.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The kept ELFs (~/.cache/feeder-elf, `make flash` / `make publish`) for tools/crash_decode.py.

## Needs (build features and dependencies)

crash_rec.c (`crash test|hang|clear`), api.c's crash upload in both firmwares; the server's crash routes; tools/crash_decode.py.

## Steps

0. No crash record before the run (harness.Run stops on one: not this test's). The check-in interval 5 s.
1. `crash test` in the main firmware -> at the server within 30 s of the console's return (`presence now`), cleared on
   the board, decoded (mepc in cmd_crash); no TCP connection left after the upload.
2. `crash hang` -> the same, a watchdog hang.
3. The server stopped at that check-in: kept (`presence` shows a missed check-in); sent within 30 s once it is back,
   one copy.
5. A crash, then the setup firmware before any check-in (server stopped across both): the setup firmware's check-in sends the main firmware's record, then the hand-over.
7. Two crashes before a send: one record, count 2 (two starts only: the boot guard counts three).
8. Restored in `finally`: the product interval, this phone the user, the main firmware; no crash record left on the
   board (Run.finish checks: a record left = FAIL, run_tests.py decodes and clears it and stops the batch).

## Pass

Every crash reaches the server once, with its build, at the first contact; cleared only after the server confirmed it.

## Result

Pass 2026-11-27 (run.py, 7 of 7 checks; HISTORY.md): an exception and a watchdog hang reach the server at the next
check-in, decoded, cleared only after the server confirmed; kept while the server is down and sent once when it is
back; the setup firmware sends the main firmware's record; two crashes one record with count 2. Runs that day also
failed once on step 7 and once on the harness's TCP check (no lwIP line in `mem`): HISTORY.md.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.87 / 7.87 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.38 s, shell +4.12 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 124 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | median 0.6 s from the console back to the record at the server, sent at the first check-in (`presence now`); top: that one check-in (test115's scan + join + DHCP + mTLS) | skill feeder-test-metrics 3 | % of the top |
| Crash -> record at the server | 0.1 / 0.6 / 0.6 s (min / median / max of 2) after the console was back (2026-11-26) | one check-in (test115) | after the console was back |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4193 mV (`bat`), VDD min 3338 mV over 6 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 34.5 / 34.5 / 33.9 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: each step one crash and one reset (the heap starts fresh) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

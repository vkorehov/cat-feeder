# test115: every metric in every check-in

Status: **pass 2026-11-27 (run.py, 20 of 20 checks; the reset cause after `reboot` is 00 on this chip, HISTORY.md)** (written 2026-11-25): copied from LEAKCAM test136 (its BL616 part), adapted to the feeder.

Every check-in is `POST /v1/poll?id=<id>` with a form of the board's metrics (firmware/bl616_common/metrics.c): USB power, die temperature, supply, uptime, boots, the reset cause, crashes, the heap, this check-in's Wi-Fi, the failed check-ins and switches since the last good one; plus `bat` and the slot versions. The server keeps the last (`GET /v1/devices/{id}` -> `metrics`) and appends each to FEEDER_METRICS (/home/pi/feeder-server/metrics.jsonl). LEAKCAM's AHT20, probe and K230 keys are not on the feeder.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The runner reads the history over ssh.

## Needs (build features and dependencies)

metrics.c (both firmwares), api.c's form; the server's check-in and its key list.

## Steps

1. **The form:** `metrics` prints every key; the server keeps them, integers as numbers; the history line names the image and slot 0's version.
2. **Ranges:** tdie 10-70 C, vdd 3200-3400 mV, on USB `chg` 1 and a battery reading.
3. **Wi-Fi:** rssi, ch, scan + join + dhcp.
4. **Uptime, boots, reset cause** across a `reboot`.
5. **Counters:** the switch to setup and back: `sw` in the next good check-ins, 0 after.
6. **The server:** an unknown key dropped, a GET check-in refused (405), no check-in on the plain port.
7. **Leak test:** 8 check-ins in a row (`presence now`), `mem` after each: mem_leak.py's verdict no leak, no TCP
   connection left after any (`mem` lwip lines), the heap at the server steady (free within 4 KB); every check-in a
   history line.
8. Restored in `finally`: this phone the user, the main firmware, the product interval.

Every check-in waited for at most 20 s (`presence now` every 5 s).

## Pass

Every key in every check-in with plausible values; the counters follow the board's state; the server keeps the last and the history; no leak over 8 check-ins, no TCP left.

## Result

Pass 2026-11-27 (run.py, 20 of 20 checks; HISTORY.md): every key in every check-in, in range, the counters following
the switches, the server's history, no leak, no TCP left. The reset cause after the shell's `reboot` and after a
firmware switch reads 00 on this chip (08 after a watchdog reset, 7d after a power-on or a wake): the check expects 00.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.85 / 7.85 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.35 s, shell +4.13 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 98 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | scan + join + DHCP 911 ms against 6730 ms on the same radio = 739 % of the top speed | skill feeder-test-metrics 3 | % of the top |
| Check-in Wi-Fi: scan + join + DHCP | scan 622 + join 239 + DHCP 50 = 911 ms (2026-11-26) | 6.73 s (LEAKCAM test100: scan 2.93 + join/DHCP 3.8) |  |
| Sensor read | <= 165 ms (the whole `metrics` command over the console) | - | the `metrics` command over the console |
| Form size | 160 B metrics | - |  |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4162 mV (`bat`), VDD min 3334 mV over 11 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 30.8 / 31.7 / 30.6 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244804 / min 215064 / 244804 B, blocks 66 -> 66, deleted 0; no leak (mem_leak.py, 10 snapshots); lwIP heap used 60 -> 60 B (max 4384), err 0, tcp seg err 0; TCP left after 9 network ops: none (2026-11-26) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

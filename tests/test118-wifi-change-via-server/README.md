# test118: a Wi-Fi change through the server

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test134, adapted to the feeder.

The person types a new network in the app (Change Wi-Fi), which sends it to the server; the main firmware takes it from its next check-in's answer, tests it with a whole check-in on it and stores it only when it passes, else keeps the old one; the result in the next check-in (`wchg`) and at the server (`wifi_change`).

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). No phone (the PUT from the runner).

## Needs (build features and dependencies)

Main firmware: the Wi-Fi change in main.c, `wchg` in metrics.c. Server: wifi.go.

## Steps

1. **A wrong passphrase:** state 0x11 within 30 s of `presence now`, the old network kept, `wifi_change` failed
   at the server within 20 s, still online; no TCP connection left.
2. **The right one:** state 0x04 (stored) within 15 s of the check-in, `wifi_change` saved, back on the run's 5 s
   check-in within 15 s; no TCP left.
3. Restored in `finally`: the product interval; the bench network the stored one (`provision`: length + CRC).

## Pass

Both results as above; the board online all the time; nothing of the passphrase printed.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| PUT -> the board's result | **MISSING** | 15 s | the check-in asked at once |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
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

n/a: nothing boots in this test

## Battery energy

n/a: on USB power at the bench.

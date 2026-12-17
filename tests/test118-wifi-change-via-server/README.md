# test118: a Wi-Fi change through the server

Status: **pass 2026-11-28 (run.py, 8 of 8 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test134, adapted to the feeder.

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

Pass 2026-11-28 (run.py, 8 of 8 checks in every run since 2026-11-27, ~14 s; HISTORY.md): a wrong passphrase fails
with the old network kept and the board online, the right one is stored; nothing of the passphrase printed.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.92 / 7.92 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.42 s, shell +4.13 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 22 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | right passphrase stored 2.9 s after the check-in against the 15 s budget = 20 % of it | skill feeder-test-metrics 3 | % of the top |
| PUT -> the board's result | wrong passphrase 6.2 s, right 2.9 s (the check-in asked at once) (2026-11-26) | 15 s | the check-in asked at once |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4196 mV (`bat`), VDD min 3340 mV over 4 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 34.5 / 34.9 / 34.8 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244828 / min 215080 / 244828 B, blocks 65 -> 65, deleted 0; leak: n/a, 4 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 2 network ops: none (2026-11-26) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: nothing boots in this test

## Battery energy

n/a: on USB power at the bench.

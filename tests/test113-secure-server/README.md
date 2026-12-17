# test113: secure server (mTLS, device identity, the date rule)

Status: **pass 2026-11-28 (run.py, 9 of 9 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test109 (its BL616 part), adapted to the feeder.

Every board request goes over mTLS to port 8444: the feeder's own CA (tools/pki/feeder_pki.py), the server certificate `feeder-server`, each board's certificate with CN = its device ID stored at flash time (tools/provision_tls.py). The date rule: without a clock the first exchange ignores only the certificate dates and its X-Time sets the clock; with a clock the dates are checked.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). .secrets/pki holds the CA and the board's certificate and key (the test compares length + CRC with the board's flash, never the bytes).

## Needs (build features and dependencies)

tls_link.c (mbedTLS, TLS 1.3), wall_clock.c, `provision`, `clock`, `presence now` (main firmware). Server: mtls.go (403 for another ID).

## Steps

Every check-in is asked now (`presence now`) and read to its end (`[WIFI_CHK]` line) within 10 s; after each, `mem`: no TCP
connection left (TIME_WAIT only), lwIP err not rising.

1. **Provisioned:** `provision` tls_ca, tls_crt, tls_key = .secrets/pki (length + CRC).
2. **A check-in is TLS 1.3**, ECDHE + AES-GCM: the `tls:` line, handshake time, session heap.
3. **The server's side:** no answer without a device certificate (5 s socket bound); another device's certificate
   cannot report for this board (403).
4. **The date rule:** `clock 0` -> taken, dates not checked, the clock set within 5 s of the host's; `clock 2500000000`
   -> the server's certificate refused, the clock not moved; `clock 0` again -> taken, the clock set.
5. **10 sessions:** every one up, the free heap after the last three within 1 KB of the first; mem_leak.py over the 10:
   no leak.
6. **End (also after a failure):** a 2049 clock or none left by a stop is cleared and set from the server again.

## Pass

Every check above; no session without both certificates; no TCP connection left; no leak over the sessions.

## Result

Pass 2026-11-28 (run.py, 9 of 9 checks in every run since 2026-11-27; HISTORY.md): TLS 1.3 check-ins, no answer
without a device certificate, 403 for another device's certificate, the date rule, no TCP left, no leak over the
sessions.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 6.91 / 6.91 s (median / max of 1); slowest: port gone 0.38 s, enumerated +3.41 s, shell +3.11 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 34 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | TLS 1.3 handshake avg 305 ms over 10 check-ins against a 310 ms mTLS check-in measured on the same BL616: 98 % (2026-11-26) | LEAKCAM mTLS check-in 310 ms, same BL616 (2026-11-10) | handshake avg |
| Handshake | TLSv1.3 TLS1-3-AES-128-GCM-SHA256: handshake 305 ms, session heap 15920 B | - | version, suite, ms, session heap |
| Handshake times | 10 check-ins: handshake min 301 / avg 305 / max 311 ms (TLS 1.3, P-256, the BL616's ECC/AES/SHA hardware) | - | 10 check-ins: min / avg / max |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4164 mV (`bat`), VDD min 3336 mV over 15 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 30.3 / 31.8 / 31.7 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244804 / min 215116 / 244828 B, blocks 66 -> 65, deleted 0; no leak (mem_leak.py, 11 snapshots); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 14 network ops: none (2026-11-26) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: nothing boots in this test

## Battery energy

n/a: on USB power at the bench.

# test113: secure server (mTLS, device identity, the date rule)

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test109 (its BL616 part), adapted to the feeder.

Every board request goes over mTLS to port 8444: the feeder's own CA (tools/pki/feeder_pki.py), the server certificate `feeder-server`, each board's certificate with CN = its device ID stored at flash time (tools/provision_tls.py). The date rule: without a clock the first exchange ignores only the certificate dates and its X-Time sets the clock; with a clock the dates are checked.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). .secrets/pki holds the CA and the board's certificate and key (the test compares length + CRC with the board's flash, never the bytes).

## Needs (build features and dependencies)

tls_link.c (mbedTLS, TLS 1.3), wall_clock.c, `provision`, `clock`, `presence now` (main firmware). Server: mtls.go (403 for another ID).

## Steps

Every check-in is asked now (`presence now`) and read to its end (`[WCHK]` line) within 10 s; after each, `mem`: no TCP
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

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | LEAKCAM mTLS check-in 310 ms, same BL616 (2026-11-10) | handshake avg |
| Handshake | **MISSING** | - | version, suite, ms, session heap |
| Handshake times | **MISSING** | - | 10 check-ins: min / avg / max |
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

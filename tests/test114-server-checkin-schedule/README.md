# test114: the server drives the main firmware's check-in interval

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test108, adapted to the feeder.

Every check-in answer carries `"checkin":<s>` (5 s - 1 h, the server's FEEDER_CHECKIN_S by default, the bench deploy 60 s); `PUT /v1/devices/<id>/intervals` changes it per device (0 = the default); the board takes it with its next check-in. LEAKCAM's leak-check interval is not on the feeder.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). No phone.

## Needs (build features and dependencies)

Main firmware: the check-in loop and its interval from the answer (kept in HBN RAM across a reset), `presence [now]`. Server: the intervals route.

## Steps

1. **The default:** `presence` says `check-in every 60 s` within 15 s of PUT 0.
2. **Per device:** PUT 5 s, the check-in asked at once: the board on 5 s within 15 s; its next 3 check-ins 4-15 s apart
   (the server's last_seen_s, bound 30 s).
3. **8 check-ins asked now** (`presence now`): each ends (`[WCHK]` line) within 10 s; after each `mem`: no TCP
   connection left, lwIP err not rising; mem_leak.py over the 8: no leak.
4. **Across a reset with the server down:** `reboot` (timed: the Boot row); `presence` shows 5 s within 10 s (the
   interval in HBN RAM, presence.c); the server back: the main firmware on 5 s within 30 s, a check-in ends, no TCP left.
5. **Back to the default:** PUT 0: 60 s within 15 s; the free heap within 1 KB of the start.
6. **End (also after a failure):** the server running, the interval the bench default.

## Pass

Every check above: the interval follows the server per device within one check-in, kept across a reset; no TCP left
after any check-in; no leak over 8 check-ins.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3: one check-in | check-in asked -> ended |
| Interval taken: PUT -> the board on it | **MISSING** | the next check-in, asked at once | and the check-in gaps |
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

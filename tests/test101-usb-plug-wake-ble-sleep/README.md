# test101: USB plugged in wakes the setup firmware from BLE sleep

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test121, adapted to the feeder.

The low-level proof that the setup firmware notices USB-C 1 plugged in while it sleeps in PDS with BLE advertising: VBUS feeds the charger, whose PGOOD (IO3, SOFTWARE.md "Pins") goes low; the PDS IO wake on its falling edge. Only the detection here: the handover after it is test112, which runs this path every time (no run.py of its own).

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The cell charged.

## Needs (build features and dependencies)

Setup firmware: setup_sleep.c (PGOOD as the PDS wake, the unplug back to the sleep), the evlog's usb events.

## Steps

1. Held in setup (no user), USB-C 1 out (the relay box): asleep (the phone finds it within 6 s = 3 advertising periods
   of 2 s).
2. USB-C 1 in: the console back and `evlog` showing `usb plugged` as the latest USB event within 15 s (2-3x the BL616's
   re-enumeration through the VM, ~5.5 s on LEAKCAM).
3. With USB in: no sleep: `evlog` gains no `sleep` event over 10 s while the console answers every poll.
4. Out again: asleep again (found by the phone within 6 s).
5. **8 plug cycles** (steps 2-4, the leak test): `mem` at each plug, mem_leak.py over the 8: no leak; `crash` none after
   the last.
6. **End:** USB-C 1 in, this phone a user, the main firmware with the bench network.

## Pass

Every plug during BLE sleep wakes the board within 15 s and is logged as a USB plug; no sleep with USB in; no leak over
the cycles.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Plug -> the console back | **MISSING** | ~5.5 s re-enumeration through the VM (LEAKCAM) | the VM's USB attach included |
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

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

# test101: USB plugged in wakes the setup firmware from BLE sleep

Status: **fail 2026-12-03 (run.py, 59 of 60 checks: every plug woke the board, cycle 8's "asleep, found within 6 s" failed: the phone's advert reception, as test100)** (written 2026-11-25): copied from LEAKCAM test121, adapted to the feeder.

The low-level proof that the setup firmware notices USB-C 1 plugged in while it sleeps in PDS with BLE advertising: VBUS feeds the charger, whose PGOOD (IO3, SOFTWARE.md "Pins") goes low; the PDS IO wake on its falling edge. Only the detection here: the handover after it is test112, which runs this path every time. `run.py` written 2026-12-02, run 2026-12-02 and 12-03.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone) with the debug app com.feeder.setup and its androidTest driver: its scan finds the sleeping board (on the cell there is no console). The cell charged.

## Needs (build features and dependencies)

Setup firmware: setup_sleep.c (PGOOD as the PDS wake, the unplug back to the sleep), the evlog's usb and sleep events. Console: `evlog`, `usb` (power, wake, edges), `metrics` (usbw: the PDS wakes by PGOOD's edge), `blecore`, `mem`, `provision` / `provision erase`, `slot`; main firmware: `switch_to_setup unused`, `presence now`. App test driver: `scan`, `app` (the setup that restores the network). Server: the phone removed and registered as the board's user. Relay box: USB-C 1 out / in.

## Steps

1. Held in setup with nothing stored (no user, then `provision erase`: with no network the plug starts no check-in and
   no handover, and no fallback feeding can end the sleep), USB-C 1 out (the relay box), 3 s for the sleep to begin
   (PGOOD is read once a second while awake, the sleep starts 1 s after the 2 s advertising): asleep (the phone finds
   it within 6 s = 3 advertising periods of 2 s; scan starts at least 7 s apart: Android's 5 scan starts in 30 s).
2. USB-C 1 in: the console back and `evlog` showing `usb plugged` as the latest USB event within 15 s (2-3x the BL616's
   re-enumeration through the VM, ~5.5 s on LEAKCAM); `usb`: power, wake `usb`, one more unplug and one more plug edge
   than before the unplug; `metrics` usbw risen (the wake came from PGOOD's edge in PDS); the evlog since the unplug
   has `sleep begins` and `sleep ends, N advertising wakes`, N > 0 (it was asleep when plugged).
3. With USB in: no sleep: over 3 s (one 2 s advertising period of the sleep + 1 s, three of the firmware's 1 s looks at
   PGOOD) the console answers every `usb` poll with power and the evlog gains no `sleep begins` after the plug.
4. Out again: asleep again (found by the phone within 6 s): the next cycle's step 1.
5. **8 plug cycles** (steps 1-3, the leak test): `mem` before the first and at each plug, mem_leak.py over them: no
   leak; no WEDGE in the evlog and `blecore` clean after the last; the crash record none at the end (the harness).
6. **End:** USB-C 1 in, this phone a user, the network set again from the app (open -> Done under 15 s), the main
   firmware with the bench network, one check-in with no TCP connection left.

## Pass

Every plug during BLE sleep wakes the board within 15 s, is logged as a USB plug and counted as a PDS wake by PGOOD;
no sleep with USB in; no leak over the cycles.

## Result

Run on the feeder 2026-12-02 and 12-03 (HISTORY.md): the wake by the plug works: in the last run cycles 1-7 passed
every check (plug -> console back 3.7 s, `usb plugged` in the evlog, usbw risen, the sleep logged with its advertising
wakes, no sleep with USB in), no WEDGE. **Fail** on the phone's side only: in cycle 8 (and cycle 3 of the run before)
the phone did not find the sleeping board within 6 s: the bench phone hears ~40 % of the adverts while its own 2.4 GHz
Wi-Fi is on (test100's cause, proven 2026-12-03). The first run's plug took 15.6 s against the 15 s bound once (not
seen again).

Open: with test100, the user's decision on the sleeping board's advertising interval (2 s now, 1 s would make a 6 s
scan miss it far less often); until then this test fails about one run in three. The 8 cycles' leak verdict needs one
run through all 8.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.95 / 7.95 s (median / max of 1); slowest: port gone 0.38 s, enumerated +3.42 s, shell +4.16 s (2026-12-02, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 76 s automated (run.py, 2026-12-02), no setup | - | setup separately |
| Speed against the top | plug -> console median 3.7 s against 5.5 s (the BL616's re-enumeration through the VM) = 150 % of the top speed (2026-12-03) | skill feeder-test-metrics 3 | % of the top |
| Plug -> the console back | min / median / max 3.7 / 3.7 / 3.7 s over 3 plugs during the BLE sleep (the relay's switch -> the evlog read) (2026-12-03) | ~5.5 s re-enumeration through the VM (LEAKCAM) | the VM's USB attach included |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4192 mV (`bat`), VDD min 3336 mV over 3 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 33.4 / 33.6 / 33.2 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 151236 / min 121580 / 243400 B, blocks 107 -> 65, deleted 0; leak: n/a, 2 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 4372), err 0, tcp seg err 0; TCP left after 1 network ops: none (2026-12-02) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

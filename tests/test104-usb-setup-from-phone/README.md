# test104: full setup from the phone app over a USB-C cable (whole product flow)

Status: **planned, not run** (written 2026-11-25; from LEAKCAM test113, which passed 15/15 on 2026-11-08 through the
K230's relay; the feeder's setup firmware is the USB device itself).

DESIGN.md 3.4a (user, 2026-11-25: "same design on provisioning over USB as with LEAKCAM"): the phone on the board's
USB-C 1 sets the board up with no Bluetooth: the plug opens the app's Setup with the board on the cable, the same PIN
and checks as over BLE, Done, the board switches to the main firmware and checks in. Low level: test019.

  phone app (USB host) --USB-C 1--> BL616 setup firmware, CDC port 1: the setup lines

## Setup

Setup firmware in slot 1 and a main firmware in slot 0, **no network stored**, the board on the cell, the feeder server
on the Pi, the bench phone on adb with the Feeder app, USB-C 1 on the bench relay box. Bluetooth on the phone OFF for
steps 1-9 (the cable only).

## Needs

Setup firmware: the second CDC port with LEAKCAM's setup lines (from LEAKCAM usb_setup.c, without the K230), the
provisioning shared with BLE. Main firmware: port 1 with `ID` and `SETUP`. App: the USB link back (LEAKCAM UsbLink.kt,
the device filter ffff:fee0), the USB and plug icons.

## Steps

1. Relay box: USB-C 1 to the phone; the board in setup, asleep.
2. **The plug:** the setup firmware wakes on PGOOD, attaches; the app opens on Setup by itself with the cable's board
   picked (USB first); time from the plug.
3. **The row:** the board's serial, the USB link icon (not the plug); the battery from `ID`.
4. **PIN:** the app fetches the PIN from the server (the phone becomes a user) and sends `PIN` over the cable; a wrong
   PIN (the driver's) is refused and named.
5. **Wi-Fi over USB:** SSID, passphrase, commit; STATUS joining -> address -> internet -> API -> saved; the app shows
   Done and goes to Feeders with the board picked; the default schedule is written (test123 step 8).
6. **The switch:** the setup firmware -> the main firmware (the USB device goes and comes back as the main's); the main
   firmware checks in; the app lists the board online within one check-in.
7. **Failures as over BLE:** a wrong password named, a network not seen named; the board keeps no network; the app
   takes its registration back (the board stays new: step 3's row comes back for the retry).
8. **The cable pulled during the check:** plugged back, STATUS for the attempt read (test105's rule), the app shows the
   true outcome.
9. **A set-up board on the cable is not listed:** the board on the main firmware and on this phone's list; replug:
   the app opens, the board answers `ID ... main`, no Setup row for it (its network changes through the server).
10. **Another phone's board, set up again over the cable:** registration removed (`DELETE .../phones/<phone>`) so the
    board is new to this phone: the app sends `PIN` + `SETUP` to the main firmware, it switches to setup (`cable`),
    the device comes back, the app asks `ID` (`setup`) and completes as step 5.
11. **The setup in the metrics:** the credential check of step 5 is a check-in from the setup firmware: `chg=1`,
    `usbw=1`; the main firmware's first check-in after step 6: `sw=1`, `usbw=0`.
12. Relay box: USB-C 1 back to the bench PC; Bluetooth back on.

## Pass

The plug alone opens the setup with the board, the whole setup runs over the cable to Done with no Bluetooth, the
board ends on the main firmware online; failures are named and leave the board new; a set-up board is not offered;
every user-facing step under 15 s.

## Result

Not run.

Open (test quality review, 2026-11-25): no run.py yet (LEAKCAM's cable driver not copied); the steps have no per-step bounds beyond the Pass's 15 s; memory: each switch is a fresh heap (no leak verdict), the setup firmware's heap before / after the failed attempts of step 7 is the leak test (>= 8 attempts).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Plug -> Setup open with the board (s) | **MISSING** | - |  |
| Commit -> Done (s) | **MISSING** | - |  |
| Done -> online at the server (s) | **MISSING** | - |  |
| Steps over 15 s (must be none) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks) |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The setup firmware's wake from PDS on the plug, then the switch to the main firmware after Done (timed to its first check-in); a reset in step 10's switch back to setup.

## Battery energy

On the phone's 5 V the cell is charged, not drained: the setup's cost is the phone's; not metered.

# test019: the phone sees the board's USB device and talks to its setup port (low level: the cable link the app uses)

Status: **planned, not run** (written 2026-11-25; from LEAKCAM test044, where the device was the K230's).

DESIGN.md 3.4a: USB-C 1 is the BL616's own USB. The setup firmware is a composite USB device, ID ffff:fee0, serial =
the device ID: CDC port 0 the shell, CDC port 1 the setup lines. The phone is the USB host (OTG) and powers the board.

## Setup

Setup firmware in slot 1 (no network stored), the board on the cell, USB-C 1 on the bench relay box
(tools/test-runner/cable.py: bench PC or phone), the bench phone on adb over Wi-Fi.

## Needs

Setup and main firmware: the composite USB device (ffff:fee0, serial = device ID), CDC port 1 with `ID` / `SETUP` (firmware/bl616_setup/usb_setup.c), `evlog`, `version`; tools/99-feeder.rules (/dev/feeder-bl616, /dev/feeder-setup); the relay box (cable.py `phone` / `bench`). App: the USB_DEVICE_ATTACHED filter and the USB link; its androidTest driver for the `ID` round trips.

## Steps

1. **From the bench PC first:** relay to the PC: `lsusb` shows ffff:fee0 with the device ID as serial; two ACM ports;
   `/dev/feeder-bl616` (udev, port 0) answers the shell (`version`); port 1 answers `ID` with
   `ID <id> 0 <mV> 1 setup`. No credentials or PIN ever echoed on port 0.
2. **The plug from the phone:** relay to the phone. The board wakes from PDS on PGOOD (VBUS from the phone), attaches;
   the phone lists the device (`adb shell dumpsys usb` / the app's USB log). Time from the relay switch to the listing.
3. **The app opens by itself** on the plug (USB_DEVICE_ATTACHED filter on ffff:fee0), at most one Android permission
   dialog (the fewest dialogs, LEAKCAM rule); the app's log has the device ID read over port 1.
4. **Echo:** 200 `ID` round trips from the app's driver over port 1: no lost or garbled answer; time per round trip.
5. **Pull and replug** 5 times: each re-attach seen, port 1 answering within 2 s of the listing; the board back in
   PDS after each pull (the console from the PC side: `evlog` shows the sleep).
6. **The main firmware's device:** with a main firmware in slot 0 and the board on it (on USB): the same ID, port 1
   answers `ID ... main` and nothing but `ID` and `SETUP`.
7. Relay back to the bench PC.

## Pass

The phone sees the board's USB device on every plug, the app opens by itself and reads the ID over the setup port, no
answer lost over 200 round trips, the console port never carries setup data.

## Result

Not run.

Open (test quality review, 2026-11-25): no run.py yet; steps 2 and 3 have no time bound (suggest 15 s: user-facing); 5 replugs give no leak verdict (>= 8 needed); the 200 `ID` round trips need a driver op that does not exist yet.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Relay switch -> phone lists the device (s) | **MISSING** | - |  |
| Plug -> app opened with the ID (s) | **MISSING** | - |  |
| ID round trip (ms, median / max) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after the replugs (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The setup firmware's wake from PDS on the plug and its USB attach (step 2: relay -> the phone lists the device); a slot switch for step 6, timed to the shell.

## Battery energy

On the phone's 5 V: the board's draw is the phone's, not the cell's; the PDS sleep between replugs is test100's. Not metered.

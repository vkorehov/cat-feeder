# test019: the phone sees the board's USB device and talks to its setup port (low level: the cable link the app uses)

Status: **pass 2026-12-03 (run.py, 27/27 checks, 226 s)** (written 2026-11-25). From LEAKCAM test044, where the device was the K230's.

DESIGN.md 3.4a: USB-C 1 is the BL616's own USB. The setup firmware is a composite USB device, ID ffff:fee0, serial =
the device ID: CDC port 0 the shell, CDC port 1 the setup lines. The phone is the USB host (OTG) and powers the board.

## Setup

Setup firmware in slot 1 (no network stored), the board on the cell, USB-C 1 on the bench relay box
(tools/test-runner/cable.py: bench PC or phone), the bench phone on adb over Wi-Fi. run.py makes that state itself from
the suite's start state (`phone.hold_setup()`, `provision erase`) and sets the bench network again from the app at
step 6. No network stored matters: with one stored every plug starts a check-in, and a pull during it puts the sleep
off until the check-in ends (setup_sleep.c `setup_sleep_begin`). USB-C 1 is the board's only console: on the phone its
state comes from the phone (`dumpsys usb`) and the app; its event log and heap are read at each bench visit.

## Needs

Setup and main firmware: the composite USB device (ffff:fee0, serial = device ID), CDC port 1 with `ID` / `SETUP` (firmware/bl616_setup/usb_setup.c), `evlog`, `version`; tools/99-feeder.rules (/dev/feeder-bl616, /dev/feeder-setup); the relay box (cable.py `phone` / `bench`). App: the USB_DEVICE_ATTACHED filter and the USB link (UsbLink.kt); its androidTest driver's `usb` op for the `ID` round trips (BleOp.kt: count, secs -> up, ms_up, id_line, answered, lost, ms_median, ms_max). Server: the board's PIN (`GET /v1/devices/<id>/pin`) for step 6.

## Steps

1. **From the bench PC first:** relay to the PC: USB ffff:fee0 with the device ID as serial and two ACM ports (sysfs,
   what `lsusb` prints); `/dev/feeder-bl616` (udev, port 0) answers the shell (`version`); port 1
   (`/dev/feeder-setup`) answers `ID` with `ID <id> 0 <mV> 1 setup`. Nothing of port 1 on port 0: a setup line before
   `PIN` gets `ERR AUTH`, a wrong PIN `ERR PIN`, and port 0 shows only the firmware's own `usb_setup: wrong PIN (n of
   5)`, neither the line nor the PIN.
2. **The plug from the phone:** relay to the phone. The board wakes from PDS on PGOOD (VBUS from the phone), attaches;
   the phone lists the device (`adb shell dumpsys usb`: vendor 65535, product 65248 under host_manager) within 10 s of
   the relay switch (the time recorded), as host and power source.
3. **The app opens by itself** on the plug (USB_DEVICE_ATTACHED filter on ffff:fee0) within 15 s (user-facing), at
   most one Android permission dialog (the fewest dialogs, LEAKCAM rule; run.py ticks "always"); the app's log has the
   device ID read over port 1 (`screen setup`, `usb board <id> creds 0`).
4. **Echo:** 200 `ID` round trips from the app's driver over port 1 (`op usb count=200`): 200 answered, 0 lost (a
   garbled answer counts as lost); time per round trip (median / max).
5. **Pull and replug** 8 times (the leak verdict needs 8): each pull takes USB-C 1 out for 3 s and then onto the bench
   PC, where `evlog` shows the sleep (`sleep begins` after the last `usb unplugged`, before the plug) and `mem` is
   sampled; then to the phone again: the device left the phone's list and is listed again, port 1 answers within 2 s
   of the driver opening the link (`op usb`: ms_up + its round trip).
6. **The main firmware's device** (from the bench PC, after step 7; the bench network first, set from the app over
   Bluetooth): the same serial, port 1 answers `ID <id> 1 <mV> 1 main`; a setup line before `PIN` gets `ERR AUTH`;
   after `PIN` (the server's) `SSID`, `STATUS` and `COMMIT` get `ERR CMD` (nothing but `ID` and `SETUP`; `SETUP`
   itself is test104 step 10). A `reboot` then ends the PC's authenticated session and times the boot.
7. Relay back to the bench PC (in the run before step 6).

## Pass

The phone sees the board's USB device on every plug, the app opens by itself and reads the ID over the setup port, no
answer lost over 200 round trips, the console port never carries setup data.

## Result

Pass 2026-12-03 (27 of 27 checks, also 08:09 alone): the phone lists the board's USB device after each plug, 8 replugs
without a leak, the `ID` round trips through the driver's `usb` op.

Known: right after an app reinstall Android asks twice for the USB device (HISTORY 2026-12-03).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.91 / 7.91 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.39 s, shell +4.15 s (2026-12-02, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 208 s automated (run.py, 2026-12-02), no setup | - |  |
| Speed against the top | plug -> the app open with the ID 13.9 s against the 15 s a person waits (target 10 s) = 93 % of the budget | skill feeder-test-metrics 3 | % of the top |
| Relay switch -> phone lists the device (s) | 1.00 / 1.33 s (median / max of 9 plugs; wake from PDS, attach) (2026-12-02) | 10 s (bound) | step 2 and every replug of step 5 |
| Plug -> app opened with the ID (s) | 13.95 s (relay switch -> `usb board <id>` in the app's log) (2026-12-02) | 15 s, target 10 s (user-facing) | step 3 |
| ID round trip (ms, median / max) | 9 / 37 ms over 200 (BleOp op usb) (2026-12-02) | - | step 4, 200 round trips |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4179 mV (`bat`), VDD min 3334 mV over 10 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 32.5 / 32.8 / 32.8 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 151256 / min 121600 / 151220 B, blocks 106 -> 106, deleted 0; no leak (mem_leak.py, 8 snapshots); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-12-02); the heap and the verdict are the setup firmware's over the 8 replugs | no leak, no TCP left | BL616 `mem`; before / after the replugs (free, lowest, blocks), leak |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The setup firmware's wake from PDS on the plug and its USB attach (step 2: relay -> the phone lists the device); a `reboot` of the main firmware in step 6, timed to the shell (the Boot row).

## Battery energy

On the phone's 5 V: the board's draw is the phone's, not the cell's; the PDS sleep between replugs is test100's. Not metered.

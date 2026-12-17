# test104: full setup from the phone app over a USB-C cable (whole product flow)

Status: **pass 2026-12-03 09:03 (run.py, 68/68 checks, 220 s)** (written 2026-11-25; from LEAKCAM test113; the feeder's setup firmware is the USB device itself). Not run since the cable setup got its `SERVER <hex>` line (2026-12-15, DESIGN.md 3.4b).

DESIGN.md 3.4a (user, 2026-11-25: "same design on provisioning over USB as with LEAKCAM"): the phone on the board's
USB-C 1 sets the board up with no Bluetooth: the plug opens the app's Setup with the board on the cable, the same PIN
and checks as over BLE, Done, the board switches to the main firmware and checks in. Low level: test019.

  phone app (USB host) --USB-C 1--> BL616 setup firmware, CDC port 1: the setup lines

## Setup

Setup firmware in slot 1 and a main firmware in slot 0, **no network stored**, the board on the cell, the feeder server
on the Pi, the bench phone on adb with the Feeder app, USB-C 1 on the bench relay box. run.py makes that state itself
from the suite's start state (`phone.hold_setup()`, `provision erase`, the phone's list emptied) and restores it.
**Bluetooth on the phone stays on**: the relay box is switched over it (cable.py), and the app's Setup screen asks to
switch Bluetooth on when it is off (MainActivity `ready()`), a system dialog the driver would accept. That the cable
did the setup is read from the app itself: the cable row's help text shown, no pairing text, no pairing PIN entered.
USB-C 1 is the board's only console: on the phone the board's state comes from the app, the phone and the server; what
it stored (`provision`) and its heap are read at the bench visits (after the failed setups, after Done).

## Needs

Setup firmware: the second CDC port with the setup lines (firmware/bl616_common/setup_port.c `ID`, `PIN`;
bl616_setup/usb_setup.c `SSID`, `PSK`, `COMMIT`, `STATUS`, `SETUP`), the provisioning shared with BLE; `provision
[erase]`, `switch_to_main`, `mem`, `metrics`. Main firmware: port 1 with `ID` and `SETUP` (presence.c), `presence now`,
`switch_to_setup unused`. App: the USB link (UsbLink.kt, the device filter ffff:fee0), its log lines `screen setup`,
`usb board <id> creds <0|1>`, `usb board <id> switching to / on its setup firmware`, `row <id> wifi 1`, `default
schedule <id>`; the driver's `app` and `usb` ops (BleOp.kt). Server: the PIN, the phones' list, the schedule, the
check-in history (metrics.jsonl on the Pi). The relay box (cable.py `phone`, `bench`, `unplugged`).
`provision pin` (the wrong-PIN step stores a wrong PIN on the board and puts its own back).

## Steps

1. Relay box: USB-C 1 to the phone; the board in setup, asleep.
2. **The plug:** the setup firmware wakes on PGOOD, attaches; the app opens on Setup by itself with the cable's board
   picked (USB first); time from the plug.
3. **The row:** the board's serial once (the cable's row, no second one from its advertising), picked; `ID` says no
   network, the battery (mV), USB power, `setup` (the driver's `usb` op). The icons themselves (the USB link, not the
   plug; the battery) are one drawable on the row, not in the view tree: looked at on a screenshot when the row
   changes (skill leakcam-app-ux), not by run.py.
4. **PIN:** the app fetches the PIN from the server (the phone becomes a user) and sends `PIN` over the cable; a wrong
   PIN is refused (`ERR PIN`: run.py sends one from the bench PC on the same port) and named by the app. The app only
   ever has the server's PIN, so for the app's half the BOARD gets a wrong one (`provision pin` from the console; the
   setup port reads it at every `PIN` line): the app says "did not accept its setup code", the registration is taken
   back, nothing is stored; then the board's own PIN back on the bench, checked on the setup port (`OK`), also in
   `finally`. The wrong tries are counted per plug (`PIN_TRIES`), so they do not lock the later steps.
5. **Wi-Fi over USB:** SSID, passphrase, the server's address (`SERVER`, since 2026-12-15: not yet checked by run.py), commit; STATUS joining -> address -> internet -> API -> saved; the app shows
   Done and goes to Feeders with the board picked; the default schedule is written (test123 step 8).
6. **The switch:** the setup firmware -> the main firmware (the USB device goes and comes back as the main's: step 9
   reads its `ID ... main`); the main firmware checks in (its first check-in in the server's history after Done:
   under 15 s, user-facing); the app, opened, lists the board online (`row <id> wifi 1`) within 15 s. Then on the
   bench: the network stored (`provision`), the main firmware, a check-in with no TCP left.
7. **Failures as over BLE** (in the run before step 5): a wrong password named, a network not seen named; the board
   keeps no network (read on the bench after them: `provision`, still the setup firmware, no TCP left); the app
   takes its registration back within 5 s (the board stays new: step 3's row comes back for the retry). `--stress`:
   8 failed setups, the heap sampled on the bench after each (the leak verdict).
8. **The cable pulled during the check** (a new board again; the relay box pulls when the app logs "now joining" and
   plugs back): the app claims nothing ("unplugged before it confirmed the network", no Done) and keeps the phone the
   board's user; the board finishes the check alone: the main firmware checks in within 45 s. (The app does not read
   STATUS again after the replug as it does over BLE, test105's rule: over the cable the link's loss ends the send,
   MainActivity `onUsbUp`. Corrected here 2026-12-02 to what the app does, as LEAKCAM test113 step 8.)
9. **A set-up board on the cable is not listed:** the board on the main firmware and on this phone's list; replug:
   the app opens, the board answers `ID ... main`, no Setup row for it (its network changes through the server).
10. **A deleted board, set up again over the cable:** taken off the server's list (`DELETE /v1/devices/<id>`) so the
    board is new: the app sends `PIN` + `SETUP` to the main firmware, it switches to setup (`cable`),
    the device comes back, the app asks `ID` (`setup`) and completes as step 5 (bound 45 s; the app's log names both
    halves of the switch). The removal is made when no check-in of the main firmware is due within 15 s (the server's
    `next_checkin`; one due is waited for): a check-in without a user gets 410 and would switch the board by itself.
11. **The setup in the metrics:** the credential check of step 5 is a check-in from the setup firmware: `chg=1`,
    `usbw>=1` (every plug's wake since the last good check-in counts, metrics.c: the failed setups' plugs too); the
    main firmware's first check-in after step 6: `sw=1`, `usbw=0`.
12. Relay box: USB-C 1 back to the bench PC; the bench network, this phone a user, the main firmware.

## Pass

The plug alone opens the setup with the board, the whole setup runs over the cable to Done with no Bluetooth pairing
(the cable's help texts, no pairing text or PIN entry), the board ends on the main firmware online; failures are named
and leave the board new; a set-up board is not offered; every user-facing step under 15 s.

## Result

Pass 2026-12-03: 68 of 68 checks. Plug -> Setup open, the row, a wrong PIN named by the app, wrong password / unseen
network named over the cable, the setup to Done and the main firmware's check-in, the cable pulled during the check
(the board finishes alone), a set-up board not offered, a set-up board set up again over the cable to Done.

Found and fixed by this test (2026-12-03): a set-up board sent to its setup firmware over the cable (`SETUP`,
`setup_why=cable`) still had its old network stored, so the setup firmware's own start check-in succeeded and switched
back to the main firmware 1.7 s into the phone's new setup; the app then reported the cable as unplugged. The setup
firmware now holds its own check-ins after a `cable` start (switch_to_main.c `CABLE_SETUP_S`): until the phone's
credentials are checked, the cable leaves, an explicit `switch_to_main now`, or 120 s.

Open: the row's icons (step 3) are not checked by run.py. The first main check-in is found in the server's history by
its time against this machine's clock: the Pi's clock has to agree within a few seconds. Memory: each switch is a
fresh heap; the leak test is the setup firmware's heap over 8 failed setups, `--stress` only (a regular run does 2 and
samples once).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.91 / 7.91 s (median / max of 1); slowest: port gone 0.38 s, enumerated +3.38 s, shell +4.14 s (2026-12-02, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 198 s automated (run.py, 2026-12-02), no setup | - |  |
| Speed against the top | slowest user-facing step 8.5 s against the 15 s a person waits (target 10 s) = 57 % of the budget | skill feeder-test-metrics 3 | % of the top |
| Plug -> Setup open with the board (s) | 5.01 s (relay switch -> `usb board <id>` in the app's log) (2026-12-02) | 15 s, target 10 s | step 2 |
| Commit -> Done (s) | 3.7 s (the board picked, the fields, Send -> Done; app opened -> Done 5.5 s) (2026-12-02) | 15 s, target 10 s | step 5: the board picked -> Done, and app opened -> Done |
| Done -> online at the server (s) | 7.4 s (Done -> the main firmware's first check-in in the server's history) (2026-12-02) | 15 s | step 6: the main firmware's first check-in |
| Steps over 15 s (must be none) | none of 10 (2026-12-02) | none | every `r.user_step` of the run |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4179 mV (`bat`), VDD min 3334 mV over 5 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 34.3 / 35.2 / 34.0 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 151244 / min 121604 / 243400 B, blocks 106 -> 65, deleted 0; leak: n/a, 0 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 4384), err 0, tcp seg err 0; TCP left after 2 network ops: none (2026-12-02) | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks) |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The setup firmware's wake from PDS on the plug, then the switch to the main firmware after Done (timed to its first check-in); a reset in step 10's switch back to setup.

## Battery energy

On the phone's 5 V the cell is charged, not drained: the setup's cost is the phone's; not metered.

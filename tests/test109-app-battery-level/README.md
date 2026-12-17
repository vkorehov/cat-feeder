# test109: the battery level on every channel and the app's icon (high level: firmware + server + app)

Status: **app part pass 2026-12-03 (run.py, 10/10 checks); the board part (steps with the real board, the meter and the relay box) not run** (written 2026-11-25). From LEAKCAM test131, where the K230 measured; here the BL616's
BAT_SENSE reading, tests/test007.

DESIGN.md 7 (from LEAKCAM 5.3.9): the board reports its level on every channel - the check-in (`bat=<mV>&chg=<0|1>`;
the server's `battery_mv` / `charging` in `GET /v1/devices/{id}`), the BLE advertisement (battery byte, 20 mV steps,
0xFF none; the USB-power flag), the USB cable's `ID` line (`ID <id> <stored> <mV> <usb> setup|main`). The app shows one
battery icon per feeder: filled to the charge (1-cell Li-ion curve), green on USB power, red at 15 % and below, only
the outline with no level; the percent on a long press. No "charging finished" anywhere (user 2026-11-25: not needed).

## Setup

The bench phone with the Feeder app, the server on the Pi, both firmwares, a network stored, the cell fitted, USB-C 1
through the bench relay box, a meter on the cell (JB1).

## Needs

Firmware: BAT_SENSE read and reported (DESIGN.md 7), the advertisement byte, the `ID` line (DESIGN.md 3.4a). Server:
`bat`/`chg` kept (built). App: the battery icon (built), the USB link (DESIGN.md 3.4a).

## Steps

1. **Server channel, on battery:** VBUS out; the main firmware's next check-in carries `bat` within 20 mV of the meter
   and `chg=0`; `GET /v1/devices/<id>` the same; the app's Feeders row: grey icon filled to the percent, the long press
   "Battery <n> %". The app's row log: `row <id> ... bat <percent> chg 0`.
2. **Server channel, on USB:** VBUS in; the next check-in `chg=1` (the plug checks in at once: within 5 s), the icon
   green; the level per test007's USB rule.
3. **BLE only:** the board in the setup firmware (delete it from the app, or `slot switch`), the phone's Wi-Fi off:
   the Setup screen's row takes the level from the advertisement byte; matches the meter within 20 mV (+ the byte's
   20 mV step).
4. **USB cable only:** the phone on USB-C 1 (relay), Bluetooth and Wi-Fi off: the `ID` line's mV and `usb 1`; the
   row's icon green, filled to the level.
5. **Low:** the bench supply in place of the cell at 3.6 V (15 % by the app's curve, BatteryIcon): the icon red on all three channels.
6. **No reading yet:** a fresh boot before its first reading (or the firmware's `bat` forced to none for the test):
   the outline only, the long press "battery not measured yet".
7. **Redraw only on change** (LEAKCAM rule): with the level steady, the app's row is not redrawn per advertisement or
   per refresh (the app log's redraw count).

## Pass

The same level (within 20 mV + the channel's step) on the server, BLE and the cable, matching the meter; the icon's
fill, colour and text right on battery, on USB, low and unknown.

## Result

App part (`run.py`, a fake board at the Pi's server, the bench phone): **10/10 checks pass**, 2026-12-02 and 2026-12-03: no percent
before a reading; the percent by the app's curve at 4180 / 3950 / 3700 / 3450 / 3200 mV with the battery icon; on USB
power the plug in place of the battery icon; no row redraw over three identical check-ins (found and fixed that day:
the rows were rebuilt each time the minute of "Last check-in" changed, HISTORY.md).

The board part (the real board's reading on each channel against a meter, plug / unplug through the relay box) is not
run.

Open (test quality review, 2026-11-25): run.py covers the server channel with a fake board only (the board's own reading: tests/test007, tests/test122); steps 3 and 4 switch the phone's Wi-Fi / Bluetooth off and delete the board from the app with no restore step; step 5's bench supply in place of the cell is a hand step; step 7's "not redrawn" needs the app's redraw count in its log.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.82 / 7.82 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.34 s, shell +4.11 s (2026-11-27, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 79 s automated (run.py, 2026-11-27), no setup | - |  |
| Speed against the top | n/a: no speed in this test (the row follows the check-in at the app's next refresh, timed in HISTORY.md) | skill feeder-test-metrics 3 | % of the top |
| Server / BLE / cable reading vs meter (mV) | n/a: the board part, a hand run with a meter; run.py is the app part with a fake board | - |  |
| Plug -> `chg=1` at the server (s) | n/a: the board part (relay box), not in run.py | - |  |
| Unplug -> `chg=0` at the server (s) | n/a: the board part (relay box), not in run.py | - |  |
| App memory (PSS) start / end | n/a: not read by run.py | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4119 mV (`bat`), VDD min 3342 mV over 1 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 43.4 / 43.4 / 43.4 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243392 / min 213724 / 243392 B, blocks 66 -> 66, deleted 0; leak: n/a, 1 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-27) | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

A plug or unplug re-sends the level at a check-in at once (step 2); no boot of its own beyond the main firmware's.

## Battery energy

The reading itself is test007's; the check-ins and advertisements that carry it are their own tests'. Not metered.

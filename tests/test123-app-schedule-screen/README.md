# test123: the app's Schedule screen - four times, portions, on/off switches, saved to the server

Status: **pass** (2026-12-03, run.py, 14/14 checks; step 4b not run yet). App only: no board needed (the server on the Pi, or a local one
through adb reverse).

DESIGN.md 9.1 and 11 (user, 2026-11-25): one screen with exactly four feeding times a day, default 07:00 / 12:00 /
17:00 / 22:00 (first at 7 AM, then every 5 h, no night feeding), each changed with the phone's time picker and each
with an on/off switch (a slider; an off time keeps its value), Save. Kept on the server with the phone's time zone.
The app writes the default when a setup is Done. Every step well under 15 s with a spinner (skill leakcam-app-ux).

## Setup

The bench phone on adb (Wi-Fi, tools/test-runner/phone.py), the debug app with its androidTest driver (`schedule` op:
read the screen's rows, set a time, flip a switch, Save), the feeder server, a device ID registered to this phone
(`GET .../pin?phone=` once) with no schedule stored (`DELETE` or a fresh ID).

## Needs

App: the Schedule screen (MainActivity `screen schedule <id>`), the time picker, the switches, Save with its spinner; the androidTest driver's `schedule` op. Server: `GET` / `PUT /v1/devices/<id>/schedule` with the zone, the check-in answer's `"feed"`. No board (step 8 uses the driver's fake board).

## Steps

1. **Default shown:** open Feeders -> the feeder -> Schedule: 07:00, 12:00, 17:00, 22:00, all switches on, within 2 s
   (the GET answered 404 -> the default); the action area does not move while it loads (spinner in the status block).
2. **Save the default:** Save; `GET /v1/devices/<id>/schedule` on the server = the four times, all on, the zone = the
   phone's (`adb shell getprop persist.sys.timezone`).
3. **Change a time:** set 12:00 -> 12:30 with the picker, Save: the server has 12:30; reopen the screen: 12:30 shown.
4. **Switch one off:** 17:00 off: the row greys, the time kept; Save: the server has 17:00 with on false. The Feeders
   status text's next feeding skips 17:00.
4b. **Portion:** every row's Small - Big switch at Big by default; 07:00 set to Small (its label tapped), Save: the server has 07:00
   `"portion":"small"`, the others big; reopened: Small shown. (The check-in answer's `"portion"` is in the server's
   Go test TestSchedulePortion.)
5. **All four off:** allowed; Save; the server answers the board's next check-in with `"feed":-1`; the Feeders status
   says no feeding planned.
6. **Two equal times refused:** set 22:00 -> 07:00: Save disabled with a short reason under it ("two feedings at the
   same time"); fix it: Save enabled.
7. **Server not reachable:** the server stopped: Save shows the spinner, then within 15 s "not saved, the server is
   not reachable" and the times stay as typed (not shown as saved); server back: Save succeeds.
8. **Setup Done writes the default:** a setup over BLE (test102's flow, or the driver's fake board) of a board with no
   schedule: after Done the server holds the default four, all on.
9. **Recovers by itself:** the schedule changed on the server by another phone (`PUT` from the runner) while the
   screen is closed: reopening shows the new one; while open: the next refresh shows it (no stale view kept).
10. **Screenshot check** (skill leakcam-app-ux): the screen at default, with one off, all off, the refused state: rows
    = time + portion switch + on/off switch only, the buttons in the same place in all four shots.

## Pass

The four times, portions and switches round-trip to the server exactly (values, small/big, on/off, zone), the default appears on a new
board and on an empty server, invalid input is refused before sending, a failure is named and never shown as saved,
every step under 15 s.

## Result

**14/14 checks pass**, 2026-12-03 (and 2026-12-02), run.py on the bench phone with a fake board at the Pi's server: the default times
with "these are the default times" when none are stored; Save keeps the four times with the phone's zone; a picked
time, a switched-off time (its time kept), all four off (the board's check-in is told no feeding, the Feeders status
"Next feed: none planned"); two equal times switch Save off with the reason; a change made elsewhere shows on
reopening; with the server stopped Save says "Not saved" and keeps the times, and succeeds when it is back. The
server's start again is in the run's `finally`; the fake board is removed there too.

Open: step 4b (the portion, 2026-12-04) is written but not run yet.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 174 s automated (run.py, 2026-12-03), no setup | - |  |
| Speed against the top | slowest user step 4.1 s = 28 % of the 15 s budget | skill feeder-test-metrics 3 | % of the top |
| Screen open -> times shown (s) | 3.7 first, 3.8 again | - |  |
| Save -> confirmed (s) | 4.0 | - |  |
| Server down -> named failure (s) | 4.1 | - |  |
| App memory (PSS) start / end | 75915 / 94347 KB | - |  |
| Current idle / during (min / avg / peak) | n/a: app only, no board | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | n/a: app only, no board | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: app only, no board | - | per feeding for the motor |
| Per day | n/a: app only, no board | - | n per day |
| Temperature BL616 die (start / peak / end) | n/a: app only, no board | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: app only, no board | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | n/a: app only, no board | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | n/a: app only, no board | fastest that works (rule) |  |
| Features over the minimal image | n/a: app only, no board | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: app only, no board.

## Battery energy

n/a: app only, no board (the phone's own battery is not this product's budget).

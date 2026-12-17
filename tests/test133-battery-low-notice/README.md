# test133: battery low - told beforehand, again with every serving, the card with how to charge

Status: **pass 2026-11-27: UI part (run.py) and end to end on the real feeder on the two cells with the faked battery reading (e2e.py 133, 10 of 10); the bench-supply steps: not done** (written 2026-11-26). Whole product flow, in two parts: the app's screens with a fake board
(`run.py`), and end to end on the real feeder (`tools/test-runner/e2e.py`, the simulated chamber; the hand steps named under Steps).

DESIGN.md 9.3 case 4 (user, 2026-11-26: "Battery low and soon shutdown notification. beforehand and repeat
notifications with each serving on low battery"). The board's check-in battery at or under the server's `BatLowMV`
(3400 mV idle, `BatLoadLowMV` 3200 mV under load since 2026-12-14; 3900 / 3605 from 2026-12-11, 4100 / 3805 from 2026-12-06) on the cell is the notice "battery
low", once; **every serving after it sends the notice again** until the feeder is on USB power or reads 100 mV more.
On Feeders the card "Battery low" gives the level and how to charge; nothing to tap.

## Setup

**UI part** (`run.py`, no board): the bench phone on adb, the debug app as a throwaway phone (`feeder_phone_id`), a
fake board that exists only as its calls to the server with a test certificate (tools/test-runner/appui.py). The
server's push is the bench's broadcast `com.feeder.setup.TEST_ALERT` (the Pi's server has its Firebase key since 2026-12-02; the UI part keeps the broadcast); the alarm is
quiet (`feeder_quiet`). The server: the Pi's, or one on this machine through `adb reverse`
(`FEEDER_LOCAL_SERVER=8093,8444`, the app built with `-PfeederServer=http://127.0.0.1:8093`).

**End-to-end part** (by hand and console, the real feeder): the assembled feeder on its main firmware, set up from
this phone, the server on the Pi with the Firebase key (the real push), the phone locked on the table. The bench supply in place of the cell (as tests/test021).

## Needs

App: the card, the `battery_low` notification. Server: `battery_low`, the notice per serving (`FEEDER_BAT_LOW_MV`).
End to end: the feeding report with `bat_min` (feedlog.c, built), `bat fake <mV>` on the console; e2e.py 133.

## Steps

UI part (`run.py`):

1. **A good battery:** check-in 3950 mV: no card.
2. **Low:** check-in 3350 mV on the cell: the server's `battery_low`; the card "Battery low - <id>" with the percent
   and volts, "told again with every serving", how to charge; no button; the alert icon.
3. **The notice:** the `battery_low` push: a notification "Feeder <id>: battery low" with the percent, no alarm screen.
4. **With each serving:** an OK feeding report on the low battery: the card stays (the server pushes again: its Go
   test `TestBatteryLow`); the status shows the feeding.
5. **Charging:** a check-in on USB power: the card and the icon go.

End to end (the real feeder):

6. **The supply turned down** to the notice voltage: the next check-in brings the notice to the locked phone; the card.
7. **A serving on it:** Feed now: it feeds, the notice comes again with the serving's lowest voltage (`bat_min`).
8. **How many servings between the notice and the motor's limit** (about 3.1 V at the cell, bugs/bug-001; the board
   has no shutdown of its own): at least one day's four; else `BatLowMV` goes up. Into DESIGN.md 3.6 and the
   server's constant.

## Pass

The notice comes with at least a day of servings left before the motor's limit, again with every serving; the card says how to charge and goes when charging starts.

## Result

UI part (`run.py`): **11/11 checks pass**, 2026-11-27, the bench phone, a fake board, the push as the bench's
broadcast, the alarm quiet.

End to end (`tools/test-runner/e2e.py 133`, the real feeder on its cells with the battery reading faked by `bat fake`):
**10 of 10**, 2026-11-27 15:44 UTC: battery low at the server after a check-in on the cell, the card, a serving on it
with `bat_min` in the report, still low after it, gone on USB power.

Both ran with 3450 mV, under the server's level of then (3900-4100 mV idle). Since 2026-12-14 the level is 3400 mV idle
/ 3200 mV under load (server/watch.go), so run.py and e2e.py fake 3350 mV now (changed 2026-12-17, not run again).

Open: the bench-supply steps 6-8 (the real notice voltage, the servings left before the motor's limit).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 119 s automated (run.py, 2026-11-26), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step (s) | low -> card 6.3 s; app -> Feeders 1.5 s, low -> card 6.3 s, charging -> card gone 3.2 s (2026-11-26) | 15 s | every step a person waits for |
| App memory (PSS) start / end | **MISSING** | - |  |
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

n/a: app only, no board.

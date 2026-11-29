# test131: out of granules - told at every feeding time until refilled, the card on the main screen

Status: **pass 2026-11-27: UI part (run.py) and end to end on the real feeder with the simulated chamber (e2e.py 131, 13 of 13); real granules at the very end** (written 2026-11-26). Whole product flow, in two parts: the app's screens with a fake board
(`run.py`), and end to end on the real feeder (by hand; parts of the firmware are not built yet, named under Needs).

DESIGN.md 9.3 case 2, the most important failure (user, 2026-11-26: "end of granules notification, attempt to feed by
schedule and send again and again notification and add on main screen. most important error case"). The fill beam
never trips: the feeding ends `empty`. The feeder goes on trying at every scheduled time, and **every failed attempt
is the full-screen alarm again**; the card "Out of food" stays on Feeders until a feeding succeeds (no Dismiss),
counting the feedings not given, with **Feed now** for after the refill.

## Setup

**UI part** (`run.py`, no board): the bench phone on adb, the debug app as a throwaway phone (`feeder_phone_id`), a
fake board that exists only as its calls to the server with a test certificate (tools/test-runner/appui.py). The
server's push is the bench's broadcast `com.feeder.setup.TEST_ALERT` until the Firebase project exists; the alarm is
quiet (`feeder_quiet`). The server: the Pi's, or one on this machine through `adb reverse`
(`FEEDER_LOCAL_SERVER=8093,8444`, the app built with `-PfeederServer=http://127.0.0.1:8093`).

**End-to-end part** (by hand and console, the real feeder): the assembled feeder on its main firmware, set up from
this phone, the server on the Pi with the Firebase key (the real push), the phone locked on the table. The food container empty.

## Needs

App: the card (no Dismiss, Feed now), the count. Server: every failed feeding pushed, also with the alarm open; `missed_feeds`.
End to end: the firmware's feeding by the answer and its report: **not built yet**.

## Steps

UI part (`run.py`):

1. **The first empty feeding:** the board reports `empty`: the alarm "Out of food - <id>"; the card: "The feeding at
   HH:MM was not given.", the refill steps, Feed now only (no Dismiss); the alert icon.
2. **Again at the next feeding time:** a second `empty` report: the server has `missed_feeds` 2 and the alarm's time
   moved; the push again: the alarm screen again; the card: "2 feedings in a row were not given, the last at HH:MM".
3. **It cannot be dismissed:** no Dismiss button; the card is still there after the app is restarted.
4. **Refilled:** Feed now -> the board's check-in is told to feed -> OK report: the card and the icon go, the status
   says "Last feed: HH:MM".

End to end (the real feeder):

5. **Really empty:** container empty, a scheduled feeding (the schedule set two minutes ahead): the upper disc opens
   fully, the timeout, `empty`; the phone rings; the feeder beeps 1 x 800 ms every 5 min, the LED blinks slowly.
6. **The next scheduled feeding** (another time two minutes on): it tries again, the phone rings again, the card
   counts 2.
7. **Refill and Feed now:** granules in, Feed now: one serving drops, everything closes; the motor energy of an
   empty attempt recorded (ENERGY.txt: it costs a fill move each time).

## Pass

Every feeding not given for lack of food rings the phone; the card stays on Feeders with the count until a feeding succeeds; Feed now after the refill closes it.

## Result

UI part (`run.py`): **not passed yet**, 2026-11-26, the bench phone SM-G715FN on USB, a server on this machine, a fake board. The card, its texts, its buttons and the server's states passed every check in a run with the phone unlocked, but there the alarm came as a heads-up notification, not the full screen (the harness's "alarm screen under 15 s" failed). Triggered from a dark screen the full-screen alarm did appear with the right title and reason (read from the screen), but the script looked for its button by a text in the wrong case and so failed every later step; fixed (the button by its id `alert_ack`), **not run again: the phone left adb** (USB disconnect) during that run. HISTORY.md has the runs.

End to end: not run (the real feeder was not on the bench; firmware parts under Needs are not built).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 161 s automated (run.py, 2026-11-26), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step (s) | restart -> card 3.7 s; app -> Feeders 1.6 s, I see it -> card 3.3 s, restart -> card 3.7 s, Feed now 3.5 s, OK feeding -> card gone 3.2 s (2026-11-26) | 15 s | every step a person waits for |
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

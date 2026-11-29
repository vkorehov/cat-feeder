# test130: a stuck feeder - the alarm, the card with how to clean it, Retry

Status: **pass 2026-11-27: UI part (run.py) and end to end on the real feeder with the simulated chamber (tools/test-runner/e2e.py 130, 12 of 12); the real stall and the cleaning text by hand: not done** (written 2026-11-26). Whole product flow, in two parts: the app's screens with a fake board
(`run.py`), and end to end on the real feeder (by hand; parts of the firmware are not built yet, named under Needs).

DESIGN.md 9.3 case 1 (user, 2026-11-26: "stucked feeder. button to retry, instruction how to clean it"). A feeding
that ends `stall`, `home` or `nofood` is the full-screen alarm "Feeder stuck"; on Feeders the feeder's row carries the
alert icon and its card says what failed, which feeding was not given, how to clean the feeder in three steps, with
**Retry** (one serving at its next check-in; the board homes first) and **Dismiss**.

## Setup

**UI part** (`run.py`, no board): the bench phone on adb, the debug app as a throwaway phone (`feeder_phone_id`), a
fake board that exists only as its calls to the server with a test certificate (tools/test-runner/appui.py). The
server's push is the bench's broadcast `com.feeder.setup.TEST_ALERT` until the Firebase project exists; the alarm is
quiet (`feeder_quiet`). The server: the Pi's, or one on this machine through `adb reverse`
(`FEEDER_LOCAL_SERVER=8093,8444`, the app built with `-PfeederServer=http://127.0.0.1:8093`).

**End-to-end part** (by hand and console, the real feeder): the assembled feeder on its main firmware, set up from
this phone, the server on the Pi with the Firebase key (the real push), the phone locked on the table. A wooden stick to block the disc.

## Needs

App: the problem card (MainActivity drawAlarm), FeedAlarm's title per case. Server: the alarm, `feed-again`, `clear`.
End to end: the firmware's feeding report (`POST .../feed`) and the feeding told by the answer (`"feed":0`): **not built yet**.

## Steps

UI part (`run.py`):

1. **Healthy:** a fake board that checks in: no card, no alert icon on its row.
2. **The alarm:** the board reports `stall`; the push: the full screen "Feeder stuck - <id>", "The motor stalled.".
3. **The card:** I see it -> Feeders with the feeder picked: title, "The motor stalled. The feeding at HH:MM was not
   given.", the three cleaning steps, Retry and Dismiss; the alert icon on the row; the status's "Last feed ... failed".
4. **Retry:** reaches the server, the button off and "Feed one serving" in the pending list while it waits; the
   board's next check-in is told `"feed":0`; its OK report closes the card and the icon.
5. **Dismiss:** a second failure (`nofood`): the card again with its own words; Dismiss closes it and the server's alarm.

End to end (the real feeder):

6. **A real stall:** the disc blocked with the stick, `Feed now`: the board tries, backs off, retries three times, reports
   `stall`; the push rings the locked phone within 15 s of the report; the feeder beeps 3 x 200 ms and its LED blinks fast.
7. **Clean and Retry:** the stick out, the cleaning steps followed as written on the card (are they right and
   complete for this mechanism? fix the text if not), Retry: the feeder homes, feeds one serving, the card and the
   beeps go at the OK report.
8. **Nothing dropped:** the chamber's outlet taped shut: `nofood` and its words on the card.

## Pass

The alarm and the card name the case, the failed feeding and the cleaning steps; Retry feeds once at the next check-in and an OK feeding closes everything; Dismiss closes the alarm; every wait under 15 s.

## Result

UI part (`run.py`): **not passed yet**, 2026-11-26, the bench phone SM-G715FN on USB, a server on this machine, a fake board. The card, its texts, its buttons and the server's states passed every check in a run with the phone unlocked, but there the alarm came as a heads-up notification, not the full screen (the harness's "alarm screen under 15 s" failed). Triggered from a dark screen the full-screen alarm did appear with the right title and reason (read from the screen), but the script looked for its button by a text in the wrong case and so failed every later step; fixed (the button by its id `alert_ack`), **not run again: the phone left adb** (USB disconnect) during that run. HISTORY.md has the runs.

End to end: not run (the real feeder was not on the bench; firmware parts under Needs are not built).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 200 s automated (run.py, 2026-11-26), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step (s) | OK feeding -> card gone 6.4 s; app -> Feeders 1.5 s, I see it -> card 3.2 s, OK feeding -> card gone 6.4 s (2026-11-26) | 15 s | every step a person waits for |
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

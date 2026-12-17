# test130: a stuck feeder - the alarm, the card with how to clean it, Retry

Status: **pass 2026-11-27: UI part (run.py) and end to end on the real feeder with the simulated chamber (tools/test-runner/e2e.py 130, 12 of 12); the real stall and the cleaning text by hand: not done** (written 2026-11-26). Whole product flow, in two parts: the app's screens with a fake board
(`run.py`), and end to end on the real feeder (`tools/test-runner/e2e.py`, the simulated chamber; the hand steps named under Steps).

DESIGN.md 9.3 case 1 (user, 2026-11-26: "stucked feeder. button to retry, instruction how to clean it"). A feeding
that ends `stall`, `home` or `nofood` is the full-screen alarm "Feeder stuck"; on Feeders the feeder's row carries the
alert icon and its card says what failed, which feeding was not given, how to clean the feeder in three steps, with
**Retry** (one serving at its next check-in; the board homes first) and **Dismiss**.

## Setup

**UI part** (`run.py`, no board): the bench phone on adb, the debug app as a throwaway phone (`feeder_phone_id`), a
fake board that exists only as its calls to the server with a test certificate (tools/test-runner/appui.py). The
server's push is the bench's broadcast `com.feeder.setup.TEST_ALERT` (the Pi's server has its Firebase key since 2026-12-02; the UI part keeps the broadcast); the alarm is
quiet (`feeder_quiet`). The server: the Pi's, or one on this machine through `adb reverse`
(`FEEDER_LOCAL_SERVER=8093,8444`, the app built with `-PfeederServer=http://127.0.0.1:8093`).

**End-to-end part** (by hand and console, the real feeder): the assembled feeder on its main firmware, set up from
this phone, the server on the Pi with the Firebase key (the real push), the phone locked on the table. A wooden stick to block the disc.

## Needs

App: the problem card (MainActivity drawAlarm), FeedAlarm's title per case. Server: the alarm, `feed-again`, `clear`.
End to end: the firmware's feeding report (`POST .../feed`), the feeding told by the answer (`"feed":0`), `feed mode sim` (all built); e2e.py 130.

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

UI part (`run.py`): **20/20 checks pass**, 2026-11-27 (53 s), the bench phone, a fake board: the full-screen alarm
from a dark screen, the card with its texts, Retry (off while the feeding waits) and Dismiss, the server's states.

End to end (`tools/test-runner/e2e.py 130`, the real feeder on the simulated chamber with nothing leaving it): **12 of
12**, 2026-11-27 18:31 UTC: Feed now -> `nofood`, the alarm open, the card Feeder stuck with Retry; Retry closes the
alarm as soon as the server takes it, one serving `ok`, the card gone.

Open: steps 6-8 by hand (a real stall with the stick, the cleaning text checked on the mechanism, the outlet taped).
Not run since 2026-11-27: e2e.py still expects one serving for Retry, while a big portion is two cycles since
2026-12-05 (feed.c cycles()); not run on the 48.1 : 1 gears.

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

# test136: the feeder and the server reconcile - a lost report, a restart in a feeding

Status: **pass (e2e.py 136 on the real feeder, 17 of 17 checks; rerun after the home-search fix, no rib contact)** (2026-11-27). Whole product flow on the real feeder with the simulated chamber
(`tools/test-runner/e2e.py 136`).

DESIGN.md 11.1 (user, 2026-11-27: "board should ack all commands and eventually consistent state should be
achieved", "device should sync its state with server always if sync misses presence check should reconcile", "so
maximum reliability"). Every feeding is a numbered record in the board's flash (`feedlog`); its report is sent again
until the server's `ack` covers its number; an order from the app carries a number the board feeds for once only; a
record left open by a restart is closed as `reset` and reported.

## Setup

The feeder on USB-C 1 with the main firmware, the chamber simulated (`feed mode sim 50`: no granules), the bench
phone on adb with the debug app, the server on the Pi. The motor runs three feedings (the second is cut by the
restart).

## Needs

The feeding log and the acknowledged reports (firmware/bl616_main/feedlog.c, presence.c `send_reports()`,
`take_answer()`), the server's `ack`, `order` and the check-in's `fseq` / `ford` (server/feed.go `checkInSync()`),
the console's `wifi off|on` (every contact fails as out of range) and `reboot`. The server's side alone: Go test
`TestFeedSync`.

## Steps

1. **A report that cannot be sent:** Feed now in the app; as soon as the board is told (`sent` in the pending list)
   `wifi off`. The feeding runs; `presence` says "a report waits"; the server holds no report, the order stays open
   and Feed now stays greyed (a feeding in progress).
2. **It arrives later, once:** `wifi on`, a check-in: one report `ok` with its number; the order closed, Feed now
   back. Two more check-ins: no second report, no second feeding.
3. **A restart in a feeding:** Feed now; 5 s into the feeding `reboot`. After the start the board reports the
   feeding as `reset` (0 servings); the server opens the alarm and closes the order; the app's card says "The feeder
   restarted during the feeding." with Retry.
4. **Not repeated by the board:** its next check-in feeds nothing. Retry on the card: the card goes at once, the
   board homes and feeds, the OK report closes the alarm.

## Pass

No report lost and none stored twice, no order fed twice, the feeding cut by the restart shown on the phone and
repeated only on the user's Retry; no crash record.

## Not covered

- An order told a second time by the server while the board already fed for it (presence.c: "order N is in the log
  already: not fed again"): the board names its last order in every check-in, so the server closes the order before
  it could tell it again; the case needs a server that ignores `ford`. Covered at the server by `TestFeedSync` only.
- A power loss in a feeding (the same path as the restart: the open record in flash).

## Result

Last run 2026-11-27 18:57 UTC (e2e.py 136), the feeder on USB-C 1 and its cells, the server on the Pi: 17 of 17
checks, 162 s (three passes that day, one fail at 15:59 UTC: the late report came after the check's wait, HISTORY.md).

- The report held back by `wifi off` (feeding 7) stayed in the board ("a report waits"); the server kept the order
  as `sent` and Feed now off. 3 s after `wifi on` and a check-in it arrived, once, with its number; the order closed
  and Feed now came back. Two more check-ins: no second report, no second feeding.
- The `reboot` 5 s into feeding 8: reported as `reset` right after the start (0 servings); the alarm `reset` opened
  and the order closed; the card "The feeder restarted during the feeding." with Retry.
- The board fed nothing by itself at its next check-in. Retry: the card went at once, the board homed and fed in
  43 s, the OK report closed the alarm (home_err 8; -7 and -11 in the runs before; 57 in the first run of the day,
  before the home-search fix).
- Not run since 2026-11-27: not on the 48.1 : 1 gears nor with the homing in one pass (2026-12-14); e2e.py still
  expects one serving per report, while a big portion is two cycles since 2026-12-05 (feed.c cycles()).
- No crash record.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step (s) | **MISSING** | 15 s | every step a person waits for |
| App memory (PSS) start / end | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | **MISSING** | the faster one stays |  |

## Boot time

**MISSING**

## Battery energy

**MISSING**

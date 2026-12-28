# test135: the feeder's state machine drives the app - the card, the buttons and the notifications

Status: **pass (run.py, 24 of 24 checks, against the Pi and against a server on this machine)** (2026-11-28). Whole product flow, app + server with a fake board (`run.py`); the same
states on the real feeder are run by tools/test-runner/e2e.py (tests/test130, 131, 133, 136).

DESIGN.md 9.4 (user, 2026-11-27: "drive UI buttons from server", "base on device state machine", "feed now should be
disabled if feeder self-shutdown and not presence", "if feeding already in progress, should disable as well",
"implement test cases for that and design"). The server gives every feeder one state (`empty`, `stuck`, `short`,
`offline`, `battery_low`, `mechanical` (2026-12-28, covered by the server test TestMechanicalNotice only, not by this test), `ok`, `new`: server/main.go `deviceState()`) and the actions offered in it (`feed`, `dismiss`, `setup`); the app shows the
card, enables its buttons and keeps its notifications from these alone.

## Setup

The bench phone on adb with the debug app (the alert permissions granted and the alarm quiet by phone.ready()), the
server on the Pi; no board. The app runs as a throwaway phone id with a fake board that checks in and reports from
the test (tools/test-runner/appui.py).

## Needs

The server with `state` and `actions` in the device answer (server/main.go `deviceState()`), the app that reads them
(`devState`, `devActions`). The server's own table: Go test `TestDeviceState`.

## Steps

1. **new:** registered, never checked in: state `new`, no action.
2. **ok:** checking in: no card, Feed now enabled (`feed`).
3. **A feeding ordered:** Feed now tapped and confirmed: no `feed` offered, Feed now greyed; still none after the
   check-in that hands it over (in progress); the board's OK report brings it back.
4. **stuck:** a `stall` report: the card with Retry and Dismiss, its notification posted (`feed`, `dismiss`).
   Dismiss: the card gone within 6 s, the server back to `ok`, the notification gone.
5. **empty:** an `empty` report: the card with Feed now only (`feed`, no `dismiss`). Feed now on the card: the card
   gone within 6 s, the alarm closed, no second feed offered; an `empty` again brings the card back; an OK one ends it.
6. **Not present:** three check-ins missed at a 10 s interval: no `feed`, Feed now greyed; the next check-in brings it
   back.

## Pass

In every state the server's `state` and `actions` are as DESIGN.md 9.4's table, and the app shows exactly them; a
command accepted by the server takes the card (and the notification) within 6 s.

## Result

2026-11-28 (two runs) and 2026-11-27, against the Pi and against a server on this machine: 24 of 24 checks. The
`short` state (a feeding that gave less than its portion, `feed` and `dismiss`) and `offline` by `noreport` (`feed`,
`setup`, `dismiss`) came after: in the server's Go test, not in run.py.
The first run found one fault: after Dismiss the card stayed as "The feeding failed ()" until the next refresh (the
app kept the old state); the command's answer now carries the new state and actions and the app applies them at once.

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

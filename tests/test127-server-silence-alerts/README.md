# test127: the server tells the phone when a feeder goes silent - a missed check-in, an unconfirmed feeding

Status: **fail, step 8 open** (2026-12-03, three runs, 31 of 36 checks in the last; steps 1-7 have each passed). The
server's part is covered by its Go tests (server/, `go test -run 'TestWatch'`); this test runs it with the real
board, server and phone.

DESIGN.md 11 (user, 2026-11-25: "server should send a notification to the phone if no check-in at the expected time
happened, or no report about an OK feeding reached it"):
- a planned feeding + 10 min with no `POST .../feed` -> the failed-feeding alarm, reason `noreport` (push, full-screen
  alert, the back-off check-ins); a later OK report closes it, a later failure keeps it with its own reason;
- a check-in overdue (last + the interval told + 2 min, and silent at least 1 h since 2026-12-12: watch.go
  OfflineAfter, OfflineSilence) -> one notification `offline` ("has not checked in since
  HH:MM"), not the alarm screen; one `online` when it checks in again; once per silence.

## Setup

Main (feeding) firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with the
Feeder app (user of the board), USB-C 1 on the bench relay box. Feedings on the simulated chamber (`feed mode sim`),
ordered by `POST .../feed-again` (planned "now": the server watches it as a scheduled one); `run.py` homes first.

**Silencing the board:** `wifi off` on its console (main firmware, RAM only: every contact fails as out of range until
`wifi on` or a reset). **Such a silence lasts under three check-in intervals:** the third failed contact sends the
main firmware to the setup firmware (presence.c MISSED_MAX), whose own check-in works again (tests/test132: no console
way to break the network of both firmwares). So `run.py` picks the check-in interval from the server's watch times
(the rule's time must pass within two intervals), bounds every silent wait by that limit and turns the radio on again
8 s before it.

**The server's watch times must be its test timing:** the server takes them only at its start (`FEEDER_WATCH_S`,
`FEEDER_OFFLINE_AFTER_S`, `FEEDER_OFFLINE_SILENCE_S`, `FEEDER_NOREPORT_AFTER_S`: main.go; no route changes them).
`run.py` reads them from the server's start log on the Pi. With the product's times (30 s, 2 min, 1 h since
2026-12-12, 10 min) only step 1 runs; the steps that wait for a rule fail at once with that reason (no long wait in a
test). For the run: `FEEDER_WATCH_S=2`, `FEEDER_OFFLINE_AFTER_S=10`, `FEEDER_OFFLINE_SILENCE_S=10`,
`FEEDER_NOREPORT_AFTER_S=75` (above a simulated serving's ~45 s) in
/home/pi/feeder-server/env, then a restart; removed again after it.

**The pushes:** the server has its Firebase key since 2026-12-02 (.secrets/fcm.json, project cat-feeder-ace438; a
direct push reached the phone that day, app in the background and with its process ended). Each push is counted by the server's own log line (`journalctl -u feeder-server` on the Pi: every
push has one, watch.go / feed.go) and the phone's side is the app's card (the app open as the board's user). With a
the key the app's log (`push <type> <id>`) is checked too; without it the run says so in one failed check.

## Needs

Server: the watchdog (DESIGN.md 11) with its test timing, push types `offline` / `online`, `noreport`, its log on the
Pi. Main firmware: `wifi off|on` (RAM only, for tests), `presence` (missed count, "a report waits"), `presence now`,
the feeding log's late report, `feed mode sim`. App: the cards (Feeder offline, the failed feeding's), the push
handling for `offline` / `online` (a normal notification) and `feed_failed` (the alarm, test125).

## Steps

1. **Quiet case:** a feeding told, fed and reported in time: over the feeding and one tick of the server's watch after
   its report no alarm, no `offline_since`, no unconfirmed feeding at the server, no push line in its log, no card.
2. **Check-in missed:** a check-in, then `wifi off`. At the last check-in + the interval + the server's offline time,
   within one watch tick: `offline_since` at the server, state `offline`, no alarm open; the app's card "Feeder
   offline - <id>", no alarm screen (with a Firebase key: one `offline` push). Two watch ticks later still one
   `offline` line in the server's log (once per silence).
3. **Back online:** `wifi on` and a check-in: one `online` in the server's log, `offline_since` cleared, the card
   gone, the board's missed count 0.
4. **Feeding not confirmed:** a feeding told to the board, then `wifi off` (the board feeds, cannot report; `presence`:
   "a report waits"). At the feeding's time + the server's report time, within one watch tick: the alarm `noreport`,
   `unconfirmed_feed` set, the app's card; the check-in is overdue too (`offline_since`).
5. **The late report closes it:** `wifi on`: the record (`ok`) arrives; the alarm closes on the server, the app's
   card goes within 15 s.
6. **A late failure keeps it:** step 4 again on a chamber nothing leaves (`nofood`; a stall with a stick: by hand);
   `wifi on`: the record arrives: the alarm stays open, its reason now `nofood`; one `noreport` and no second alarm
   line for that feeding in the server's log.
7. **No user, no push:** silent, and this phone removed as the board's user at the server: no `offline` two watch
   ticks past the rule's time. (The board itself is not told inside the silence; its 410 and the switch to the
   setup firmware are tests/test110's.) The phone a user again, the radio on: a check-in, still the main firmware.
8. **Server restart:** the server restarted while the board is silent and told offline: it keeps its watch state
   (state.go: alarms, last check-ins, `offline_since`), so nothing is pushed again for the same silence at its first
   watch tick; the board's next check-in ends it with one `online`.

Restored at the end, whatever stopped the run: `wifi on`, this phone a user, the main firmware, the alarm cleared,
the chamber mode and the check-in interval as found.

## Pass

Silence of either kind reaches the phone within the rule's time, once; an unconfirmed feeding is an alarm, a missed
check-in a notification; a late report settles the alarm by its result; nothing is pushed for a quiet, healthy board
or a board with no user.

## Result

Run three times on 2026-12-03 with the server's test timing on the Pi (put back to the product's times after).
Steps 1-7 pass: nothing for the phone while all is well; `offline` at the interval + 10 s within one watch tick, one
push, a notice and not the alarm; `online` at the next check-in; `noreport` 75 s after an unconfirmed feeding, the late
report closes it or names its real reason; no `offline` for a board with no user. The pushes reach the phone within a
second.

Found and fixed by this test: the server lost a change made in the second before a stop (state.go now saves at
SIGTERM); run.py read the pushes under the wrong log tag.

Open:
- Step 8 (the server restarted inside a silence): "the same silence is kept, nothing pushed again" passes, but the run
  ends there twice because the board's USB device leaves the VM during the silence (HISTORY 2026-12-03): cause not
  found, the run hangs until its timeout.
- Step 6 after step 5: a check-in is needed after the alarm closes so the board has the run's interval again (the
  new guard in `silence()` fails the step otherwise).
- The Pi's server runs with the product's watch times: the run needs the three test values in its env and a restart
  (a per-device route like the intervals' would make that a call).
- A silence longer than three check-in intervals (the `offline` notice while the board sits in the setup firmware)
  needs the router's Wi-Fi changed by hand (tests/test132).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 8.02 / 8.02 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.49 s, shell +4.17 s (2026-12-02, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 122 s automated (run.py, 2026-12-02), no setup | - |  |
| Speed against the top | the late report -> the card gone 6.8 s = 45 % of the 15 s budget (2026-12-03) | skill feeder-test-metrics 3 | % of the top |
| Check-in due + 2 min -> offline push on the phone (s) | +1.7 s from the rule's time (the last check-in + the 37 s interval + the server's 10 s), watch tick 2 s; in the server's log and the app (2026-12-03, run.py) | - |  |
| Back online -> online push (s) | 6.2 s from `wifi on` (the check-in asked at once) to offline_since cleared and the `online` log line (2026-12-03, run.py) | - |  |
| Feeding + 10 min -> noreport alarm on the phone (s) | +1.4 s from the rule's time (the feeding told + the server's 75 s), watch tick 2 s: the server's alarm `noreport` (2026-12-03, run.py) | - |  |
| Late OK report -> alarm closed in the app (s) | 6.8 s from `wifi on` to the card gone in the app (2026-12-03, run.py) | - |  |
| Pushes for a healthy board (must be 0) | 0 over 79 s: one feeding told, fed and reported, then one tick of the server's watch (30 s) (2026-12-02, run.py) | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4179 mV (`bat`), VDD min 3336 mV over 4 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 32.2 / 34.8 / 33.5 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243372 / min 213668 / 243388 B, blocks 66 -> 66, deleted 0; leak: n/a, 4 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 1 network ops: none (2026-12-02) | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The board stays awake on USB through the test; no boot of its own (a `reboot` timed by the harness at the end).

## Battery energy

The silence is the board's absence: no cost of its own; the 60 s check-ins are the product's (test114). Not metered.

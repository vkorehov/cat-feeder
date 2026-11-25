# test127: the server tells the phone when a feeder goes silent - a missed check-in, an unconfirmed feeding

Status: **planned, not run** (written 2026-11-25). The server's part is covered by its Go tests (server/,
`go test -run 'TestWatch'`); this test runs it with the real board, server and phone.

DESIGN.md 11 (user, 2026-11-25: "server should send a notification to the phone if no check-in at the expected time
happened, or no report about an OK feeding reached it"):
- a planned feeding + 10 min with no `POST .../feed` -> the failed-feeding alarm, reason `noreport` (push, full-screen
  alert, the back-off check-ins); a later OK report closes it, a later failure keeps it with its own reason;
- a check-in overdue (last + the interval told + 2 min) -> one notification `offline` ("has not checked in since
  HH:MM"), not the alarm screen; one `online` when it checks in again; once per silence.

## Setup

Main (feeding) firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with the
Feeder app (user of the board, FCM token sent), USB-C 1 on the bench relay box, the cell fitted. Check-in interval 60 s
for the run. Ways to silence the board without touching the server: the access point's MAC filter is not available
on the bench, so the board's Wi-Fi is cut by `wifi off` on its console (main firmware, RAM only: the radio off until
`wifi on` or a reset) - or, on the cell, by the relay box cutting VBUS and the board's network removed with
`provision erase` beforehand (hands-free variants; pick the first while USB is in).

## Needs

Server: the watchdog (DESIGN.md 11), push types `offline` / `online`, `noreport`. Main firmware: `wifi off|on` (RAM
only, for tests), the offline feeding record. App: the push handling for `offline` / `online` (a normal notification)
and `feed_failed` (the alarm, test125).

## Steps

1. **Quiet case:** a feeding planned 60 s ahead, the board feeds and reports in time: no push of any kind on the
   phone for 15 min (the app's push log empty), the device view shows no alarm, no `offline_since`.
2. **Check-in missed:** `wifi off`. At the expected check-in + 2 min (within the server's watch tick, 10 s) the phone
   gets one `offline` notification ("Feeder <serial> has not checked in since HH:MM", the phone's time) - a normal
   high-priority notification, no alarm screen. Nothing more over the next 10 min (once per silence).
3. **Back online:** `wifi on`: at the board's next check-in one `online` notification; `offline_since` cleared.
4. **Feeding not confirmed:** a feeding planned 60 s ahead; just before it, `wifi off` (the board feeds, cannot
   report; it keeps the offline record). At the feeding time + 10 min: the alarm (`noreport`): full-screen alert over
   the lock screen, the sound until acknowledged (test125's checks), the device view `alarm open noreport`. Also the
   `offline` notification of step 2 (both silences are true).
5. **The late report closes it:** `wifi on`: the offline record (`result=ok`, `at` = the feeding's time) arrives; the
   alarm closes on the server, the app's alarm panel goes, `online` notification.
6. **A late failure keeps it:** step 4 again with a wooden stick in the lower opening (a stall); `wifi on`: the record
   `stall` arrives: the alarm stays open, its reason now `stall` (no second alarm push for the same feeding).
7. **No user, no push:** the board deleted from the app (410 -> setup), then silent: no `offline` push for it.
8. **Server restart:** the server restarted while the board is silent: no old alarm or offline push replayed; the
   watch re-arms from the board's next check-in.

## Pass

Silence of either kind reaches the phone within the rule's time, once; an unconfirmed feeding is an alarm, a missed
check-in a notification; a late report settles the alarm by its result; nothing is pushed for a quiet, healthy board
or a board with no user.

## Result

Not run.

Open (test quality review, 2026-11-25): no run.py yet; the rule's times (check-in + 2 min, feeding + 10 min) and step 1's 15 min quiet period are long fixed waits: the server needs test-time overrides for them (as the intervals route), else one run is over 40 min; restore (`wifi on`, the phone a user again after step 7, the alarm closed) not stated.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Check-in due + 2 min -> offline push on the phone (s) | **MISSING** | - |  |
| Back online -> online push (s) | **MISSING** | - |  |
| Feeding + 10 min -> noreport alarm on the phone (s) | **MISSING** | - |  |
| Late OK report -> alarm closed in the app (s) | **MISSING** | - |  |
| Pushes for a healthy board over 15 min (must be 0) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The board stays awake on USB through the test; no boot of its own (a `reboot` timed by the harness at the end).

## Battery energy

The silence is the board's absence: no cost of its own; the 60 s check-ins are the product's (test114). Not metered.

# test125: the app's failed-feeding alarm, emergency style (from LEAKCAM test133, the leak alert)

Status: **pass** 2026-12-03 (run.py, 37/37 checks, 104 s). App only: no board (the trigger is the debug build's broadcast,
then the server's push).

DESIGN.md 11 (user, 2026-11-25: "failed feeding produces alarm on phone, same as with leaks"): a failed feeding
(`stall`, `home`, `empty`, `battery`, `nofood`) is a full-screen alert over the lock screen, an alarm sound repeating
until acknowledged, vibration, through silent mode and Do Not Disturb; "I see it" stops it and opens the feeder with
**Feed again** and **All clear**.

## Setup

The bench phone on adb, the debug app (phone.ready() installs it and grants notifications, full-screen intent, DND
access), the FCM token sent to the server (`PUT /v1/phones/<phone>/token`). Triggers: the debug broadcast
`com.feeder.setup.TEST_ALERT` (reason, device ID) for steps 1-4; the server's push (`POST .../feed` with a failure from
the runner, using a test device certificate) for steps 5-7. A test alarm rings no longer than 0.5 s, then the runner
acknowledges (`TEST_ACK`) (LEAKCAM user rule).

## Needs

App: the alert (LEAKCAM LeakAlert.kt / AlertActivity.kt brought back as the feeding alarm), FCM, the alert
permissions asked at setup Done, Feed again / All clear. Server: push, feed-again, clear (DESIGN.md 11).

## Steps

1. **Locked:** phone locked, screen off; trigger `stall`; from the logs: the alert posted, the full screen over the
   lock screen within 15 s, a USAGE_ALARM player started; the screen names the feeder, the time and the reason in
   words ("the motor stalled"); nothing left after the acknowledgement.
2. **The channel:** importance high, bypasses Do Not Disturb (`feed_alarm_dnd` once access is granted, LEAKCAM's
   channel-ID rule), the alarm sound.
3. **Silent mode** and **Do Not Disturb (priority)**: step 1 again, the sound still plays.
4. **Each reason's text:** `home`, `empty` ("out of food"), `battery`, `nofood`: the right words, one alert each.
5. **Through the server:** the runner posts a failed feeding for a registered device: push -> full screen on the
   locked phone, app closed; record report -> full screen.
6. **I see it -> Feed again:** stops the sound, opens the app on that feeder with the reason on top; Feed again ->
   `POST .../feed-again` reaches the server (the next check-in answer would carry `"feed":0`); the button shows a
   spinner and then "feeding at the next check-in (within 15 s)".
7. **All clear:** a second alarm, I see it -> All clear -> `POST .../clear`; the server's alarm closed; the app's panel
   gone; no new alert for the same record (the resend of the same record pushes nothing).
8. **Screenshot check:** the alert screen and the feeder's alarm panel (skill leakcam-app-ux: emergency look,
   buttons fixed).

## Pass

Every reason: the full screen within 15 s over the lock screen, the sound until acknowledged also in silent / DND,
gone after it; Feed again and All clear reach the server; one alert per failure.

## Result

Pass 2026-12-03 (37 of 37 checks): every reason shows the full-screen alarm from a dark screen in 4.4-5.2 s, names the
feeder and the reason, and nothing is left after the acknowledgement.

The run takes the app's notifications away at its start (`ui.ack_all()`): test124's real `empty` push, left on the
phone, was read as this test's alarm once (HISTORY 2026-12-03).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 99 s automated (run.py, 2026-11-27), no setup | - |  |
| Speed against the top | slowest user step 5.0 s = 34 % of the 15 s budget | skill feeder-test-metrics 3 | % of the top |
| Trigger -> full screen (s) | 4.5 to 5.0 over 8 reasons | - |  |
| Server report -> full screen (s) | n/a: the alarm is raised by the bench's broadcast here; the server's push is tests/test127's | - |  |
| Feed again -> server has it (s) | n/a: not a step of run.py (tests/test130 presses Retry) | - |  |
| App memory (PSS) start / end | n/a: not read by run.py | - |  |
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

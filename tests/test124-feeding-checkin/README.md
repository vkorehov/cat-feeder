# test124: feeding driven by the server - an OK feeding and a failed one, the phone's alarm (whole product flow)

Status: **pass, steps 1-5** (2026-12-03 22:25, 9/9 checks, 612 s; run.py simulates the hopper with `feed mode sim`,
no hand step). Steps 6-7 are not in run.py yet. The server's part is also covered by its Go tests (server/,
`go test -run TestFeed`).

DESIGN.md 11 (user, 2026-11-25): the server drives the feeding through the check-in answer (`"feed"`, `"servings"`);
**every feeding ends with `POST /v1/devices/{id}/feed`, OK or failed**, whose answer sets the next feeding and
check-in; **a failed feeding is an alarm on the phone, the same as a LEAKCAM leak** (push, full-screen alert,
vibration until acknowledged, no sound since 2026-12-10), and the board checks in every 15 s while it is open.

## Setup

Main firmware (feeding firmware) in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with
the Feeder app (registered user of the board, FCM token sent), USB-C 1 on the bench relay box. Feeder on the bench with
the 48.1 : 1 train (since 2026-12-14; the runs so far on 30 : 1), homed; food in the hopper for step 2. Check-in interval 20 s for the run.

## Needs

Main firmware: the feeding (DESIGN.md 10 and 11), stall detection, fill level, the `feed` answer fields, `POST .../feed`,
the offline record. Server: schedule, `/feed`, alarm + back-off, push (FCM credentials on the Pi), feed-again / clear.
App: push token, the alert screen and sound, Feed again, All clear (brought back from LEAKCAM's leak alert).

## Steps

run.py (steps 1-5, hands-free): the hopper and the chamber are simulated by the firmware (`feed mode sim <fill> [<after>]`:
the fill level before and after the move), the motor really turns at `MOTOR_RATE` (170 steps/s since 2026-12-15; 320 in the runs of 2026-12-02/03). Check-in interval 20 s
for the run; the schedule, the interval, the alarm and the phone's notifications are put back at the end.

1. **The plan reaches the board:** one of the schedule's times moved to the minute after next (`PUT
   /v1/devices/<id>/schedule`), `presence now`; the board's `presence` names the feeding within 5 s of the planned time.
2. **OK feeding** (`feed mode sim 50`): fed at the planned time, `POST .../feed` with `result=ok`, a big portion (servings 2, the
   server's default), the report's end at most 240 s after the planned time; no alarm, the next feeding from the schedule.
3. **Failed feeding** (`feed mode sim 50 0`: nothing leaves the chamber): reported `nofood`, the alarm open with that
   reason at the server (a real push goes to the bench phone); the check-ins come every 15 s while it is open.
4. **Feed again** (`POST .../feed-again`, the app's button is test130's): fed at the next check-in, `ok`, the alarm
   closed, the order off the list; the check-ins back at 20 s.
5. **Out of granules** (`feed mode sim 0`): reported `empty`, 0 servings, the alarm `empty`.

Not in run.py yet:

6. **Server unreachable at the feeding time:** the server stopped (`ssh pi@192.168.1.159 sudo systemctl stop
   feeder-server`) 10 s before a planned feeding: the board feeds at the time it was told, keeps the result in flash,
   tries its check-ins; the server started again: the record arrives (`at` = the feeding's time, not the arrival's),
   and only then the next feeding is planned. No second feeding happened while the server was down.
7. **A resend is one record:** the board reset right after a `POST .../feed` before it stored the answer (console
   `reboot` at the logged moment): the record sent again is kept once on the server and no second push goes out.

## Pass

Every feeding reaches the server (OK and failed, online and late), the server's answer drives the next one, a failure
alarms the phone like a leak and speeds the check-ins until Feed again or All clear, a server outage costs no feeding
and causes no extra one.

## Result

Pass 2026-12-03, steps 1-5: the plan reached the board, the OK feeding's report ended 28 s after the planned minute,
`nofood` opened the alarm and the check-ins came every 17 s, Feed again fed at the next check-in and closed it, an
empty hopper was reported `empty` with 0 servings.

Open: steps 6-7 (the server stopped at the feeding time, the resend) are not in run.py. Not run since a big portion
became two cycles (feed.c cycles(), 2026-12-05) and the 48.1 : 1 gears: run.py's step 2 expects the big default
(servings 2, at most 240 s: 2x the live big feedings' 112-117 s awake, 2026-12-17). The phone's side of the alarm
(push, full screen, sound) is not read here: test125 and test130. The run sends real pushes to the bench phone
(`nofood`, `empty`): it takes their notifications away at its end (they showed up in test125's first case before).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 6.90 / 6.90 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.43 s, shell +3.09 s (2026-11-27, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 612 s automated (run.py, 2026-12-03), no setup | - |  |
| Speed against the top | the motor at `MOTOR_RATE` = 100 % of the chosen speed (320 steps/s in the run of 2026-12-03; 170 since 2026-12-15) | skill feeder-test-metrics 3 | % of the top |
| Feeding start error vs the planned time (s) | n/a: the report carries the feeding's end time only (row Planned feeding: end - planned) | - |  |
| One serving's motor time (s) | n/a: the motor's own lines are not read by this run (the report has steps, no time) | - |  |
| Report -> push on the phone (s) | n/a: this run does not read the phone (test125 times the alarm screen) | - |  |
| Feed again -> feeding started (s) | POST feed-again -> the ok report at the server within 42 s (the wait for the check-in + the feeding itself; from the log of 2026-12-03, run.py records it from the next run) | - |  |
| Offline record delivered after the server's restart (s) | n/a: steps 6-7 (server stopped at the feeding time, resend) are not in run.py yet | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4196 mV (`bat`), VDD min 3344 mV over 1 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 43.3 / 43.3 / 43.3 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243420 / min 213736 / 243420 B, blocks 65 -> 65, deleted 0; leak: n/a, 1 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-27) | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak over the feedings |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

A feeding wake on the cell is a reset (HBN, test122); on USB the main firmware stays awake: no boot per feeding. Step 7's `reboot` timed to the shell.

## Battery energy

Per move / per serving: the motor's current from the cell (both windings 2.2-2.7 A through the 9.4 V boost, DESIGN.md 2) x VBAT x the move time (`motor: moved N in <ms> ms`), over the idle floor; per day with the schedule's servings (skill feeder-test-metrics 4). The sag on the cell from `bat` during a move (Voltage under load row). No battery-side meter (LEAKCAM rule). Per feeding: the serving's moves + the report check-in; per day x the schedule's servings.

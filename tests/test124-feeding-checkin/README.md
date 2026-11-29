# test124: feeding driven by the server - an OK feeding and a failed one, the phone's alarm (whole product flow)

Status: **planned, not run** (written 2026-11-25). The server's part is covered by its Go tests (server/,
`go test -run TestFeed`); this test runs the whole loop: server -> board -> motor -> server -> phone.

DESIGN.md 11 (user, 2026-11-25): the server drives the feeding through the check-in answer (`"feed"`, `"servings"`);
**every feeding ends with `POST /v1/devices/{id}/feed`, OK or failed**, whose answer sets the next feeding and
check-in; **a failed feeding is an alarm on the phone, the same as a LEAKCAM leak** (push, full-screen alert, alarm
sound until acknowledged), and the board checks in every 15 s while it is open.

## Setup

Main firmware (feeding firmware) in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with
the Feeder app (registered user of the board, FCM token sent), USB-C 1 on the bench relay box. Feeder on the bench with
the 30 : 1 train, homed; food in the hopper for step 2. Check-in interval 20 s for the run.

## Needs

Main firmware: the feeding (DESIGN.md 10 and 11), stall detection, fill level, the `feed` answer fields, `POST .../feed`,
the offline record. Server: schedule, `/feed`, alarm + back-off, push (FCM credentials on the Pi), feed-again / clear.
App: push token, the alert screen and sound, Feed again, All clear (brought back from LEAKCAM's leak alert).

## Steps

1. **The plan reaches the board:** `PUT /v1/devices/<id>/schedule` with a feeding 40 s ahead, 1 serving. The next
   check-in's answer carries `"feed"` <= 40 and `"servings":1`; the board's console logs the planned time.
2. **OK feeding:** at the planned time (+- 2 s) the board feeds one serving: home -> upper open (fill) -> home -> lower
   open (drop) -> home, every move ramped, at 184 steps/s. Then at once `POST .../feed` with `result=ok`,
   `servings=1`, the step counts and the fill level. Pass: the server keeps it (`GET /v1/devices/<id>` last feed ok),
   its answer carries the next feeding from the schedule, **no push** reaches the phone, the next check-in comes at the
   normal 20 s.
3. **Failed feeding (stall):** a wooden stick through the lower disc's opening (TODO.txt SAFETY: never a finger), a
   feeding 30 s ahead. The stall detection stops the motor (Hall home not reached at the expected count), backs off
   ramped, retries its few times, gives up, motor off, the red LED shows the fault. Then `POST .../feed` with
   `result=stall`. Pass:
   - the server keeps it and opens the alarm (`GET /v1/devices/<id>`: alarm open, reason stall, since);
   - the phone: the full-screen alert over the lock screen within 10 s of the report, the alarm sound repeating, also
     with the phone silent / Do Not Disturb (the app's driver reads the alert screen; the sound by the media volume
     state);
   - the board's next check-ins come every 15 s (`checkin` 15 in the answer).
4. **Feed again from the phone:** remove the stick; on the alert "I see it" (stops the sound), then **Feed again**. The
   next check-in's answer carries `"feed":0`, the board feeds at once, reports `ok`; the alarm closes on the server,
   the check-ins go back to 20 s, the app's alert is gone.
5. **Out of granules:** hopper empty, a feeding 30 s ahead. The fill level reads empty before the move: no move (or
   the move, then `nofood`: whichever the feeding firmware decides; record it), `result=empty`, the red LED blinking,
   the alarm on the phone as step 3. **All clear** in the app closes it; the red LED keeps blinking until food is seen.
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

Not run.

Open (test quality review, 2026-11-25): no run.py yet; no restore step (the schedule, the 20 s interval, an open alarm left on the server); step 3's stick is a hand step with no prompt or bound; the 15 s check-ins while an alarm is open have no bound on their count.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 6.90 / 6.90 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.43 s, shell +3.09 s (2026-11-27, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 588 s automated (run.py, 2026-11-27), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Feeding start error vs the planned time (s) | **MISSING** | - |  |
| One serving's motor time (s) | **MISSING** | - |  |
| Report -> push on the phone (s) | **MISSING** | - |  |
| Feed again -> feeding started (s) | **MISSING** | - |  |
| Offline record delivered after the server's restart (s) | **MISSING** | - |  |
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

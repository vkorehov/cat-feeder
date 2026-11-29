# test129: low battery - the board raises the battery alert and shuts itself down before the supply gives up (whole product flow)

Status: **partial 2026-11-27: step 1 (the lowest working voltage on a bench supply) and the shutdown itself with its last check-in ran once; the threshold's choice and the other steps: not run** (written 2026-11-26; user: "add test case for self shutdown with alert setting on low
battery", "need to find lowest brownout voltage still", "can test on bench, instead of battery", "design test to communicate
over wifi to board", "will find out lowest working voltage, then will add 10% and will self-shutdown and send final
battery alert").

DESIGN.md 3.6 and 7 leave the feeder's own battery-low rule open ("no feeding below a voltage the stepper still turns
at, tell the user"); `battery` is already one of the failed-feeding reasons of DESIGN.md 9.2 / 11. The rule this test
proves, **to be built** (values from tests/test021 and step 1 here):
- the main firmware reads the cell on every wake (`bat`, tests/test007). At or below `BAT_SHUTDOWN_MV`, seen on
  `BAT_LOW_READS` (3, user 2026-11-26: several in a row) readings in a row and never while a move draws from the cell (the reading sags under the motor), it
  **sets the alert**: one last check-in with the alarm reason `battery` (the server opens the alarm and pushes it to
  the phones, as a failed feeding does), the failed-feeding beep once and the red LED's rhythm;
- then it **shuts itself down**: no feeding, no beeps, no check-ins, every output parked, HBN with **no RTC wake**:
  only the USB plug (PGOOD) wakes it. What stays is the sleep floor (tests/test020), so the cell's protection board
  is not reached for weeks;
- a USB plug wakes it; it feeds again only above `BAT_RESUME_MV` (hysteresis) or on USB power, and its next check-in
  closes the alarm;
- **`BAT_SHUTDOWN_MV` = the lowest working voltage + 10 %** (user 2026-11-26). The lowest working voltage is the
  highest of: where a serving's moves still run without lost steps or a reset (step 1), and where 3V3_SLEEP / the
  BL616 brown out (tests/test021: still to be found).

## Setup

Bench, not the cell (user 2026-11-26): a variable bench supply (0-5 V, current limit 3 A: the stepper draws up to
2.7 A from the cell side) in place of the cell on JB1 (pin 2 +, pin 1 -), starting at 4.0 V; a meter on JB1. **No USB
cable at all**: USB would power the board and hide the low supply. The feeder assembled and homed (on USB, before the
cable comes off), hopper empty. Main firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench
phone with the Feeder app (user of the board).

**The test talks to the board over Wi-Fi only, through what the product already has** (no console, no test channel in
the firmware):
- reads: every check-in carries `bat`, `vdd`, `up`, `boots`, `rst`, `crash`, `free` (DESIGN.md 5), kept by the server:
  `GET /v1/devices/{id}`; a feeding's result and steps come as its report (`POST /v1/devices/{id}/feed`, read back
  from the server's feed log); crash records `GET /v1/devices/{id}/crashes`;
- commands: `PUT /v1/devices/{id}/intervals` (check-in every 20 s for the test: one answer per 20 s at most),
  `POST /v1/devices/{id}/feed-again` (a serving now: on the empty hopper it homes, opens the upper disc fully and
  comes home: the move this test needs, result `empty`), `POST /v1/devices/{id}/clear`;
- the user sets the supply's voltage by hand at each step (the runner asks and waits for the next check-in's `bat` to
  confirm it); a missing check-in for 3 intervals = the board is down.
The console is read only afterwards, with USB back (step 10).

## Needs

Main firmware (to add): the rule above (`BAT_SHUTDOWN_MV`, `BAT_RESUME_MV`, `BAT_LOW_READS`), the alarm reason `battery`
in the check-in, the shutdown state kept across resets (a flash key, read at boot: a board woken by a reset below the
threshold must not start feeding), HBN without the RTC wake (test122's sleep with the wake left out); **the feeding on
the server's `feed` answer and its report, which the firmware does not have yet** (DESIGN.md 11, tests/test124), the
report carrying `home_err` and `bat_min` (the lowest `bat` seen during its moves) and the metrics, to judge step 1
without a console (the server takes them since 2026-11-26). Server
and app: the alarm `battery` (the failed-feeding alarm's path, built for the other reasons: tests/test124, test125).
Bench: the supply (the user's). tests/test007 and tests/test021 first: the reading's error and the lowest brown-out
voltage.

## Steps

1. **The lowest working voltage** (run before the rule is built, or with `BAT_SHUTDOWN_MV` built
   low for this step): from 4.0 V down in 0.1 V steps (0.05 V near the end); at each a serving by `feed-again` and two
   check-ins. Working = the report says `empty` (not `stall` / `home`), its home error within test015's spread, `boots`
   and `crash` unchanged, `rst` unchanged, check-ins on time. Record the lowest such voltage and the supply's peak
   current there; the brown-out voltage from tests/test021. **`BAT_SHUTDOWN_MV` = the higher of the two x 1.10**;
   `BAT_RESUME_MV` = `BAT_SHUTDOWN_MV` + 0.2 V (user 2026-11-26).
2. **No false alarm above the threshold:** the supply 0.1 V above `BAT_SHUTDOWN_MV`, 10 check-ins and 3 servings'
   moves: no alarm at the server, the check-ins' `bat` within test007's error of the meter.
3. **Not fooled by the motor's sag:** at 0.15 V above the threshold a full swing (the reading dips during the move):
   no alert; the reading taken with the motor off decides.
4. **The alert, then the shutdown:** the supply to 0.05 V below the threshold, idle. Within `BAT_LOW_READS` wakes:
   one last check-in carrying `battery` with the `bat` read (the server's log: **the final battery alert**), the
   phone's alarm within 15 s of it (the user-wait rule), one beep and the LED's rhythm at the feeder, then no more
   check-ins. The supply's current falls to the sleep floor (test020's HBN figure) and stays there.
5. **It stays down:** 10 min at that voltage (the check-in interval is 20 s, a feeding is planned inside the window):
   no check-in at the server, no move, no beep; the server marks the board with the open `battery` alarm, not as a
   plain `offline`.
6. **A reset does not undo it:** the supply off and on again at the same low voltage (a power-on reset): the board
   boots, reads the kept shutdown state and the voltage, makes no move and no feeding, and goes down again (one
   repeated alert at most).
7. **The server unreachable:** the same as step 4 with the server stopped: the alert cannot be sent (one try, no retries that drain the
   cell), the board still shuts down; the beep and LED still show it at
   the feeder; the alert goes out with the first check-in after the USB plug.
8. **Recovery:** USB in (PGOOD wakes it): check-ins come back, the feeding stays blocked while the supply is below
   `BAT_RESUME_MV` and USB is out again; with the supply above `BAT_RESUME_MV` (or on USB power) a `feed` runs and the
   next check-in closes the alarm in the app.
9. **Slow fall, as a real cell:** the supply down from 0.3 V above the threshold at about 0.05 V per minute, the board
   on its normal cycle with a feeding due: exactly one alert, the shutdown before any reset (`boots` unchanged, no
   crash record), no feeding started below the threshold.
10. **Flash unharmed and the log** (USB back, the console): `evlog` shows `bat: low <mV>, alert sent|not sent` and
    `bat: shutdown` for each run of steps 4-9; `provision` (lengths and CRCs), `slot`, `evlog`, `crash`: the settings, both
    slots and the logs as before (as test021's check).
11. **Memory:** the check-ins' `free` / `minfree` before step 2 and after step 8: no leak.

## Pass

Above the threshold nothing happens; below it the phone gets the `battery` alarm once and the board shuts itself down
before any brown-out reset, stays down through resets, feeds nothing until it is charged or on USB, and recovers by
itself on the USB plug; without the server it still shuts down and reports later; the stored settings survive.

## Result

2026-11-27, the user's bench supply (limit 5 A) in place of the two cells on its clip leads, USB-C 1 out by the relay
box, the board commanded and read over Wi-Fi alone (check-in every 10 s, one simulated serving per level ordered at
the server, `presence batoff 2600` for the run, back to the default 3300 after it):

| Supply's display (V) | Board at rest, `bat` (V) | Lowest in the serving's moves, `bat_min` (V) | Supply's peak current (A, user) | Serving | `home_err` (steps) |
|---|---|---|---|---|---|
| 4.0 | 3.974 | 2.884, 2.885 | 2.0-2.3 | ok, ok | -4, -5 |
| 3.8 | 3.771 | 2.756 | - | ok | -7 |
| 3.6 | 3.566 | 2.648 | 1.75 | reported ok | -15 |
| 3.4 | 3.364 | 2.546 | 1.55 | reported ok; the user saw steps missed, then a complete stall | 0 |

- **The supply's leads cost about 0.5 ohm** (1.09 V lost at about 2 A; nothing limited: 2.3 A against 5 A). The two
  soldered cells: about 0.12 ohm (4.166 V at rest, 3.93 V in the move). The display's voltages are therefore not the
  cells' rest voltages; the board's own `bat_min` is the number to judge by.
- **The motor works to about 2.75 V at the board in the move, loses steps at 2.65 V, stalls at 2.55 V.** The supply's
  current falls with the voltage (2.3 -> 1.55 A): the boost no longer holds the motor's voltage there.
- `BAT_LOST_MV` 2500 (DESIGN 10) lies under the stall: it never tripped in the sweep.
- **Open: the 3.4 V serving reported `ok` with `home_err` 0 while it stalled** - not reproduced on the console yet,
  no cause named.
- **The electronics alone, no motor** (display 3.4 -> 2.6 V in 0.1 V steps, ~20 s each): a check-in at every step,
  `bat` 3.364 / 3.262 / 3.164 / 3.057 / 2.957 / 2.855 / 2.753 / 2.651 / 2.551 V, **3V3 (`vdd`) 3.334-3.340 V at all of
  them**, boots 1, no reset, no crash record. The board never gave up by itself down to 2.55 V; the firmware's
  switch-off (set to 2600 mV for the run) ended it there: the last check-in, the server's state `shutdown` with the
  alarm open, then silent; back at 4.0 V it stayed off (it wakes by the USB plug alone), and woke on the cells + USB.
- Not reached: the voltage where the rail or the BL616 really stops (under 2.55 V: the console is needed to move the
  switch-off lower, and USB cannot be in with the supply on the cell's terminals), the 20 brown-outs with the flash
  check, the supply's current per voltage (50 mA awake at 4.0 V, user).
- **The shutdown (step 4, once):** at `bat` 2.551 V, under the run's 2600 mV, the board sent its last check-in and
  slept; the server: state `shutdown`, the alarm open with the reason `shutdown`. The phone's alarm was not looked at.
- **The threshold is not chosen from this sweep:** the motor's limit is the voltage in the move (2.75 V works), and what
  rest voltage gives that depends on the source's resistance (cells 0.12 ohm, these leads 0.5 ohm). User in the run:
  "we should not even go to 2.6V". `BAT_OFF_MV` stays 3300 until decided.
- **Decided by the user after the run:** this sweep on the simulated chamber is not repeated ("it was clar we will not
  be able to serve even with 3.2V because gears become super weak"); the threshold comes from a run with real granules:
  "will find real minimum voltage which produce no jam".

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Lowest working voltage: serving's moves / brown-out (test021) (V) | 2.75 in the move (2.65 loses steps, 2.55 stalls) / under 2.55 | - | step 1 |
| `BAT_SHUTDOWN_MV` (lowest working + 10 %) / `BAT_RESUME_MV` (mV) | **MISSING** | - | step 1 |
| Below the threshold -> the final alert's check-in (s) | **MISSING** | `BAT_LOW_READS` wakes | step 4 |
| Alert check-in -> the phone's alarm (s) | **MISSING** | 15 s |  |
| Current after the shutdown (uA) | **MISSING** | test020's HBN floor | the supply's meter |
| False alerts above the threshold / alerts per event | **MISSING** | 0 / 1 | steps 2, 3, 9 |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | `bat_min` 2.546 V (stall); vdd 3.334 V | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

**MISSING**: the BL616's start (reset -> shell: port gone, enumerated, shell) in this test, and this part's share.

## Battery energy

**MISSING**: current -> power -> energy per operation and per day (skill feeder-test-metrics 4).

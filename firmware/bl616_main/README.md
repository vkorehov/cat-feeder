# Feeder BL616 main firmware (slot 0)

The feeding firmware: the server's feedings, the fallback feeding, the alarm. The red LED D10 (IO21, high = on: R26 to the anode, cathode to
GND on the V1 and V2 schematics) is off while nothing is wrong and blinks the alarm's rhythm (below). The low-level tests run on it through its USB
console (user 2026-11-25: no separate test firmware). The rest keeps the board reachable and lets the firmware be
replaced without the programming header (SOFTWARE.md "Check-in and OTA"; LEAKCAM's full firmware's presence.c):

- the mTLS check-in on the stored network (the BL616's own station, `bl616_common/wifi_sta.c`) at the start and every
  `checkin` s from the answer (60 s until the server gives one), the next one kept in HBN RAM;
- **HBN sleep on the cell** (`hbn_sleep.c`, LEAKCAM's bl616_full/hbn_sleep.c; DESIGN.md 6.2, tests/test020, test122):
  with PGOOD high (no USB power), nothing running (no check-in, motor move or hold, `vmot on`, feeding,
  beep or LED burst) and the next event (the check-in, an open alarm's next beep) 10 s or more away: every output
  parked low, HBN level 0, woken only by the RTC and PGOOD on ACOMP0. A wake is a reset: the next check-in, the motor's
  position, last direction and phase are kept in HBN RAM (the interval, the fails count, the wall clock, the fallback
  clock and the alarm in their own records); it counts as `hbnw` in the check-in, not as a boot. Not done yet: homing
  the motor before the sleep (not done; every feeding ends on the lower-open position or the rest position, kept in
  flash as `motor_side`, and the motor is off between moves anyway); the next feeding the server told is an event too;
- an offer in the answer (`main` differing from its own version) -> `setup_why=ota` and the switch to the setup firmware,
  which downloads it into slot 0;
- 410 -> `setup_why=unused`; failed server contacts for an hour and three in a row at least (`LOST_AFTER_S` 3600,
  `MISSED_MAX` 3, counted in HBN RAM, since 2026-12-12) -> `setup_why=lost`; no network stored -> the switch;
- `main_why=fallback` (the setup firmware's 7 h fallback feeding): one serving as any other (the portion last told,
  kept in HBN RAM; big without one), kept in the feeding log, its report sent with the first answered contact; it
  restarts the 7 h clock (`bl616_common/fallback.c`; a switch with `lost` and no feeding recorded yet starts the 7 h
  count); then one check-in: answered -> it stays, not -> straight back (`lost`);
- the feedings the server tells (`"feed"`, `"servings"`, `"portion"`, the app's `"order"`), each logged in flash at
  its start and its end (`feedlog.c`, key `feed_log`, the last 4) and reported (`POST .../feed`) until the server's
  `ack` covers it; an order found in the log is not run again; a feeding cut by a reset is reported `reset`;
- the USB cable (DESIGN.md 3.4a): port 1 answers `ID` (ending `main`), `PIN` and `SETUP` -> `setup_why=cable` and the
  switch, so the app sets the board up over the cable in the setup firmware;
- a Wi-Fi change in the answer (`"wifi":{"ssid","psk"}`, the app's PUT .../wifi): a whole check-in on the new network,
  stored only when it passes; the result (`wchg=`, 0x04 = stored) in a check-in right after;
- the boot guard: each start counts in flash (`main_starts`), a check-in that reaches the server clears it; a start
  after three without one -> `setup_why=guard` and the switch (the setup firmware then keeps this version out of
  slot 0 until a different one is offered);
- the crash recorder (sent to the server at the first API contact), the watchdog and `isp`, the USB console.

The outputs are parked low first thing in `main()` (`board_pins_park()`); only the feedings, the LED, the console
commands (`motor`, `vmot`, `level`, `feed`, `buzz`) and the alarm drive anything.

## Console commands

| Command | Does |
|---|---|
| `hall` | IO11: `hall: on` (low, the magnet over U2) / `hall: off` |
| `motor move <steps> [rate]` | **Steps on this page are those of the 30 : 1 train, as motor.h keeps them; the firmware gears them by 77 / 48 for the 48.1 : 1 train fitted 2026-12-14 (`motor.h` `GEARED()`, the table in DESIGN.md 10). Rates are the motor's steps/s, not geared.** RAW: exactly the steps (once homed, cut short at the travel limits `MOTOR_LIMIT_FILL` 1750 (the rib, since 2026-12-06) / `MOTOR_LIMIT_EMPTY` 1480 steps from home (1460 measured 2026-11-26; 1480 since 2026-12-05, user, ~6 steps before the rib): `motor: limit, to <n> instead of <m>`; the same for every other move but a homing's own) (negative = the other way), counted in full steps, driven in 8 microsteps per full step at 141 % gain (PWM at 25 kHz on AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15; `motor micro`), ramped 40 -> rate (default `MOTOR_RATE` 170, at most 600) -> 40 steps/s (40 since 2026-11-27, tests/test015 HISTORY) at 300 steps/s^2 (600 until 2026-11-27; a short move is a triangle), VMOT_EN on 5 ms before and off after; `motor: edge on|off +<n>` per Hall edge, then `motor: moved <steps> in <ms> ms, hall on|off` |
| `motor goto <position>` | the feeding moves' entry point: to a position (steps since this boot), `BACKLASH_STEPS` added inside the same ramped move when the direction turns round (0 until tests/test016 measures it); then `motor: at <position>` |
| `motor bat` | the battery during the last move, from flash (key `bat_trace`; user 2026-11-27): the reading before the move, the lowest during it (read every 250 ms) and when, the last one, and whether the move ended - `DID NOT END` after a power loss or a reset in a move. Written before and after every move; during a move only below 3300 and 3000 mV, once each (a flash write holds the step timer) |
| `motor settle [ms]` | test only: both windings held this long before a move's first step and after its last one (default 0, 0-1000; until a reset): the turn-round comparison of DESIGN.md 10 |
| `motor accel [steps/s^2]` | test only: every ramp's acceleration (default 300; until a reset), for the torque-by-hand runs of tests/test014 |
| `motor v0 [steps/s]` | test only: the speed every ramp starts and ends at (default 40; until a reset), to find a start speed that does not stall (tests/test015 HISTORY 2026-11-27) |
| `motor home` | homing (DESIGN.md 10): the approach in `HOME_DIR`, decelerating after the Hall edge; past the magnet's centre it goes back against `HOME_DIR` by the overshoot + `HOME_CLEAR_STEPS`, then the exact count in `HOME_DIR` to edge + half the window, so the last move is always in `HOME_DIR` (also the stall retry's return home); `motor: home at <n>, approach <dir>, clear <steps>` or `motor: home not found`. With the magnet not seen it goes towards home from the side kept in flash (key `motor_side`: `0`, `+`, `-`, `?`; written when it changes), so it does not search towards the nearer end rib; only with no side kept it searches blind (`motor: side not known, blind search`), `HOME_DIR` first, `HOME_BLIND_STEPS` (1450) at most each way. `HOME_DIR` +1, `HOME_CLEAR_STEPS` 600, `HOME_WINDOW_STEPS` 716, `HOME_OFF_STEPS` 960 measured in tests/test015 2026-11-26 (motor.h) |
| `motor park` | from home to the rest position (just past the edge where the sensor turns off in `HOME_DIR`, at `HOME_REST_RATE` 100 steps/s); `motor home` from there is the short homing |
| `motor micro [n] [gain %]` | test only, until a reset: n microsteps per full step (1, 2, 4, 8, 16, 32; 1 = plain full steps) and their gain (50-400 %); default 8 at 141 %, the cut drive 200 % (`CUT_GAIN`) |
| `motor hold <ms>` | both windings on in the current full step, no stepping, at most 5000 ms (refused above), then off (tests/test013: the full load) |
| `motor off` | windings and VMOT_EN off |
| `vmot`, `vmot on`, `vmot off` | VMOT_EN (IO29) with the DRV8833's outputs all low: the boost alone; `on` logs the settle wait before a move may start and ends by itself after 30 s with `vmot: off (limit)` (tests/test013) |
| `buzz [hz] [ms]` | the piezo (IO22): a square wave from timer1, default 4000 Hz 200 ms, ends by itself (tests/test005) |
| `beep`, `beep period <s>` | the failed feeding's alarm: state and next beep; the period RAM only (tests/test126) |
| `led`, `led on\|off\|fast\|slow\|auto` | the red LED's state: `fast` (a failed feeding), `slow` (out of granules), `off`; a mode named holds it (test), `auto` gives it back to the alarm |
| `hbn`, `hbn sleep <s> [noacomp]` | this boot's wake source (reset / RTC / USB), `hbnw`, why it is awake, the next check-in; `sleep`: HBN now for s seconds (test only; `noacomp`: the RTC alone wakes it). Not `sleep <s>`: the SDK's shell has its own `sleep` (a delay) |
| `level`, `level raw [n]`, `level on\|off` | the fill-level beams (LEVEL_ON IO28 on only for a read; LEVEL0..3 on IO27/IO20/IO14/IO13, LEVEL0 the lowest (20 %), LEVEL3 the highest (80 %); blocked = high): ambient and lit mV per beam, the decision, the read's time; `raw`: n lit reads a second apart; `on` / `off`: the emitters held on (a look with a camera, tests/test010), off by themselves after 60 s. `LEVEL_THRESHOLD_MV` placeholder until tests/test011 |
| `feed [small]`, `feed sim [rate]` | one serving (feed.c; DESIGN.md 10 and 11, tests/test017): `feed small` or a small serving one cycle, `feed` or a big serving two. Every move at `MOTOR_RATE` 170 steps/s (one speed since 2026-12-15; 100 only in the cut retry). **No homing move** when the shaft stands beyond the magnet on the lower-open side (where every emptied cycle leaves it, flash key `motor_side`): the opening to the fill crosses the magnet and takes the position from its edge (`motor_run_fill()`, since 2026-12-14; a big portion's second cycle the same way); anywhere else (a first run, after a failure, the sensor on) a full homing first, not found -> `home`. **Fill by the averaged beams:** the upper disc opens towards `MOTOR_FILL_STEPS` 1750 (the rib) in one move at one speed (`FILL_SLOW_RATE` = `MOTOR_RATE`); the beams LEVEL0 to LEVEL2 (three, `FILL_BEAM_SMALL` 2) are read every `FILL_AVG_PERIOD_MS` 30 ms (`level_beam_blocked()`, ~7 ms a beam) and the opening ends, the disc turning back at once, when each was blocked in `FILL_AVG_PCT` 100 % of its readings of the last 0.5 s (`FILL_AVG_N` 17; 1.0 s until 2026-12-15); at the latest `FILL_OPEN_MAX_MS` 20 s after the disc stood fully open; fully open and no granule for `FILL_TIMEOUT_MS` 20 s: back to rest, `empty`. The time from the first granule is the report's `open_ms`. **Close and empty in one move** (`motor_close_through()`, since 2026-12-15): the level read with the disc still open (the beam under the portion's, `FILL_OK_BELOW` 1, not blocked: the food is dropped all the same, reported `short`; no top-ups since 2026-12-11), then across home to `MOTOR_EMPTY_STEPS` 1480 on the lower-open side with no stop, on the normal drive, the Hall edge checked in passing (it sets the count). That move missing the magnet: the old close on the cut drive with its retries (below), a jammed close reopening `UNJAM_STEPS` 200 and homing fully, `UNJAM_TRIES` 5 times at most, then `stall`; the settled reading after `FILL_SETTLE_MS`, then the emptying as its own move. **Empty:** the lower disc stays open until all beams are free + `EMPTY_MARGIN_MS` (1 s); still blocked `EMPTY_TIMEOUT_MS` 20 s after fully open -> to the rest position, `nofood`; emptied: the shaft **stays on the lower-open position** (no move back since 2026-12-15), the upper disc sealed. The result line `feed: ok\|short\|home\|empty\|nofood\|stall, servings <n>, fill <steps>, empty <steps>, beams before <x> after <x>, <ms>, home err <steps>, bat min <mV>, tries <n> (pushes, saw strokes, back-offs, reopens; freed by ...; jam at <steps>)`: the feeding report's fields (`home_err`, `bat_min`, `tries`, `how`, `jam_at`); the phase lines `feed: fill open <steps> for <ms> from the first granule at <steps>, beams held\|cap, at <ms>`, `feed: level reached\|short (the disc still open)`, `feed: empty at <ms>`. `feed sim [rate]` (test only, user 2026-11-26): the beams read from a simulated chamber: nothing flows over a disc's seal (`SIM_SEAL_STEPS` 240), then the flow grows with the square of the opening up to `rate` %/s of a serving at fully open (default 50; out through the lower disc twice as fast); LEVELn blocked at 20 % x (n + 1); the cycle's code is otherwise the same, it ends with `feed: simulated level: peak .., at the end ..`. No vibration motor (user 2026-11-26: the stepper shakes the granules enough; IO30 only parked low). `FILL_TIMEOUT_MS`, `EMPTY_TIMEOUT_MS`, `EMPTY_MARGIN_MS`, `FILL_SETTLE_MS` placeholders until test017 |
| `feedlog`, `feedlog clear` | the feeding log in flash (`feedlog.c`, key `feed_log`, the last 4 feedings: number, result, order, servings, steps, beams, home err, bat min, time) and the newest number and last order; `clear` test only |
| `feed mode sim <in %/s> [out x]`, `feed mode real`, `feed mode` | test only, in RAM until a reset (an HBN wake included): every feeding the server orders runs on the simulated chamber (in 0: `empty`; out 0: `nofood`) until `feed mode real`. Kept in flash 2026-11-27 .. 12-04; the start deletes that key (user 2026-12-04: "remove simulated feeding", real granules) |
| `bat fake <mV>`, `bat fake off` | test only, kept in flash: the battery reading replaced in the check-in and the reports, so the server's low-battery notice shows (tests/test133, test134) |
| `presence`, `presence now`, `presence lostafter <s>` | the device ID, the server address in use, `check-in every N s`, the next feeding told (and whether a report waits), the last check-in's state and `missed N (lost at 3 and 3600 s)`: to setup after an hour of failed contacts, three at least (since 2026-12-12); `now`: a check-in now; `lostafter <s>` (test only, until a reset): the hour shortened. Each answer's feeding (`"feed"`, `"servings"`, `"portion"`, the app's `"order"`) runs at its time, then `POST .../feed` (kept until the server has it) |
| `switch_to_setup lost\|unused\|guard` | to the setup firmware as on those triggers (`guard`: as the boot guard's last start; tests/test121) |
| `wifi off`, `wifi on` | RAM only: every contact fails as out of range until `wifi on` or a reset (tests/test127) |
| `usb`, `pgood`, `bat`, `fallback`, `provision [erase \| server <host[:port]> \| ...]`, `pins` | PGOOD (ACOMP0 at 1.65 V) and its edges; PGOOD on the ADC (2000 samples: min, max, mean); the battery; the fallback clock; the stored credentials and the server address (`server` sets it by hand, flash key `api_addr`); every GPIO's configuration and level |
| `slot`, `version`, `crash`, `evlog`, `metrics`, `clock`, `mem`, `isp` | as the setup firmware |

**The motor is de-energised whenever it is not moving** (DESIGN.md 10): AIN/BIN and VMOT_EN low at once after every
move's ramp down, between the feeding's phases (a disc stays open unpowered), after a stall, on `motor off`; `motor:
off` logged each time; the phase and the position kept (through HBN too), so the next move starts in the same phase.

**The alarm** (`beep.c`, DESIGN.md 9.2 and 11): a failed feeding (stall, home, nofood, short) beeps
3 x 200 ms with the LED fast (100 ms on / 150 ms off); out of granules (`empty`) 1 x 800 ms with the LED slow (200 /
1800 ms); the failure wins over empty. The beeps at once and every `BEEP_PERIOD_S` (300 s), the open alarm and the next
beep kept in HBN RAM (a reset keeps them) and an RTC wake on the cell; the LED all the time on USB power, a 10 s burst
after each beep on the cell; `led: fast|slow|off` on each change. Closed by a check-in answer `"alarm":0` (All clear)
or the board's own next OK feeding.

The steps are timed by timer0's compare interrupt (1 MHz); the interrupt computes in floating point and keeps the interrupted code's FPU state itself (`step_isr()`, since 2026-12-07: a step interrupt in the Wi-Fi task with the FPU off crashed the 05:00 feeding); the shell task only waits and prints the edges; a stop (the
Hall edge while homing, the stop beam while filling) shortens the move to its ramp-down. Every return home has the
stall check of TODO.txt SAFETY: the Hall must come at the expected count; from the upper-open side a late or early edge
sets the count from it (lost steps, 2026-12-04), no edge -> the cut retry (`CUT_RATE` 100 steps/s since 2026-12-14, 50
before: `CUT_TRIES` 5 x back 150 + push 250 + 3 saw strokes back 80 / on 100 (60 / 160 and 20 / 40 until 2026-12-13),
the pushes stopping on the magnet). The close that falls back to this path runs on the cut drive (`motor_cut_drive()`:
the 8 microsteps at 200 % gain, 95 % of the full steps' torque, 15 dB quieter) at `MOTOR_CLOSE_RATE` (= `MOTOR_RATE`),
and every retry after the first miss in plain full steps; the one-move close of a normal feeding is on the normal drive
(since 2026-12-15). Only then stop, a ramped back-off, release, up to 3 tries (`STALL_TRIES`), then `stall` with the
motor off.

| File | Does |
|---|---|
| main.c | the start, PGOOD on ACOMP0 and its `usb:` lines |
| hbn_sleep.c | the HBN sleep on the cell; `hbn` |
| beep.c | the piezo, the alarm's beeps and the red LED's rhythms; `buzz`, `beep`, `led` |
| presence.c | the check-ins, the feedings the server tells and their reports, the boot guard, the Wi-Fi change, the fallback run, the cable's `SETUP`, every switch to setup, the server's hold and homing orders (test only, server/hold.go, home.go) |
| motor.c | the stepper and the Hall sensor: ramped moves on timer0, position and direction, homing, the stall check; `hall`, `motor` |
| level.c | the fill-level beams; `level` |
| feed.c | one serving, the feeding cycle; `feed` |
| feedlog.c | the feeding log in flash (DESIGN.md 11.1): numbers, results, the reports until the server's `ack`; `feedlog` |
| defconfig, FreeRTOSConfig.h, lwipopts_user.h | the setup firmware's build without the low-power firmware, tickless and BLE |

## Build and publish

```
make          # build/build_out/feeder_main_bl616.bin
make publish  # scp to pi@192.168.1.159:feeder-server/images/bl616_main.bin (temporary name, then renamed)
make push     # publish, then `presence now` on the bench board's console: the OTA at once
make usb      # publish, then straight into slot 0 over USB-C 1 (the bench's way)
```

No `make flash`: slot 0 is written by the setup firmware's OTA, or on the bench by `make push` (the same OTA, at once)
and `make usb` (straight into slot 0 over USB-C 1; firmware/README.md "Publish a main firmware").

# Feeder BL616 main firmware (slot 0): PLACEHOLDER

The placeholder growing into the feeding firmware. The red LED D10 (IO21, high = on: R26 to the anode, cathode to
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
  the motor before the sleep (not done; every feeding ends at home and the motor is off between moves anyway);
- an offer in the answer (`main` differing from its own version) -> `setup_why=ota` and the switch to the setup firmware,
  which downloads it into slot 0;
- 410 -> `setup_why=unused`; three failed server contacts in a row (counted in HBN RAM) -> `setup_why=lost`; no network
  stored -> the switch;
- `main_why=fallback` (the setup firmware's 7 h fallback feeding): the feeding hook (placeholder: it only restarts the
  7 h clock, `bl616_common/fallback.c`; a switch with `lost` and no feeding recorded yet starts the 7 h count), then one check-in: answered -> it stays, not -> straight back (`lost`);
- the USB cable (DESIGN.md 3.4a): port 1 answers `ID` (ending `main`), `PIN` and `SETUP` -> `setup_why=cable` and the
  switch, so the app sets the board up over the cable in the setup firmware;
- a Wi-Fi change in the answer (`"wifi":{"ssid","psk"}`, the app's PUT .../wifi): a whole check-in on the new network,
  stored only when it passes; the result (`wchg=`, 0x04 = stored) in a check-in right after;
- the boot guard: each start counts in flash (`main_starts`), a check-in that reaches the server clears it; a start
  after three without one -> `setup_why=guard` and the switch (the setup firmware then keeps this version out of
  slot 0 until a different one is offered);
- the crash recorder (sent to the server at the first API contact), the watchdog and `isp`, the USB console.

The outputs are parked low first thing in `main()` (`board_pins_park()`); only the LED and the console commands (`motor`, `vmot`, `level`, `feed`, `buzz`) and the alarm drive
anything.

## Console commands

| Command | Does |
|---|---|
| `hall` | IO11: `hall: on` (low, the magnet over U2) / `hall: off` |
| `motor move <steps> [rate]` | **Steps and rates on this page are those of the 30 : 1 train; the firmware gears them by 77 / 48 for the 48.1 : 1 train fitted 2026-12-14 (`motor.h` `GEARED()`, the table in DESIGN.md 10).** RAW: exactly the steps (once homed, cut short at the travel limits `MOTOR_LIMIT_FILL` 1750 (the rib, since 2026-12-06) / `MOTOR_LIMIT_EMPTY` 1480 steps from home (1460 measured 2026-11-26; 1480 since 2026-12-05, user, ~6 steps before the rib): `motor: limit, to <n> instead of <m>`; the same for every other move but a homing's own) (negative = the other way), full steps on both windings (motor_bench.py's sequence on AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15), ramped 40 -> rate (default 100) -> 40 steps/s (40 since 2026-11-27, tests/test015 HISTORY) at 300 steps/s^2 (600 until 2026-11-27; a short move is a triangle), VMOT_EN on 5 ms before and off after; `motor: edge on|off +<n>` per Hall edge, then `motor: moved <steps> in <ms> ms, hall on|off` |
| `motor goto <position>` | the feeding moves' entry point: to a position (steps since this boot), `BACKLASH_STEPS` added inside the same ramped move when the direction turns round (0 until tests/test016 measures it); then `motor: at <position>` |
| `motor bat` | the battery during the last move, from flash (key `bat_trace`; user 2026-11-27): the reading before the move, the lowest during it (read every 250 ms) and when, the last one, and whether the move ended - `DID NOT END` after a power loss or a reset in a move. Written before and after every move; during a move only below 3300 and 3000 mV, once each (a flash write holds the step timer) |
| `motor settle [ms]` | test only: both windings held this long before a move's first step and after its last one (default 0, 0-1000; until a reset): the turn-round comparison of DESIGN.md 10 |
| `motor accel [steps/s^2]` | test only: every ramp's acceleration (default 300; until a reset), for the torque-by-hand runs of tests/test014 |
| `motor v0 [steps/s]` | test only: the speed every ramp starts and ends at (default 40; until a reset), to find a start speed that does not stall (tests/test015 HISTORY 2026-11-27) |
| `motor home` | homing (DESIGN.md 10): the approach in `HOME_DIR`, decelerating after the Hall edge; past the magnet's centre it goes back against `HOME_DIR` by the overshoot + `HOME_CLEAR_STEPS`, then the exact count in `HOME_DIR` to edge + half the window, so the last move is always in `HOME_DIR` (also the stall retry's return home); `motor: home at <n>, approach <dir>, clear <steps>` or `motor: home not found`. With the magnet not seen it goes towards home from the side kept in flash (key `motor_side`: `0`, `+`, `-`, `?`; written when it changes), so it does not search towards the nearer end rib; only with no side kept it searches blind (`motor: side not known, blind search`), `HOME_DIR` first, `HOME_BLIND_STEPS` (1450) at most each way. `HOME_DIR` +1, `HOME_CLEAR_STEPS` 600, `HOME_WINDOW_STEPS` 716, `HOME_OFF_STEPS` 960 measured in tests/test015 2026-11-26 (motor.h) |
| `motor hold <ms>` | both windings on in the current full step, no stepping, at most 5000 ms (refused above), then off (tests/test013: the full load) |
| `motor off` | windings and VMOT_EN off |
| `vmot`, `vmot on`, `vmot off` | VMOT_EN (IO29) with the DRV8833's outputs all low: the boost alone; `on` logs the settle wait before a move may start and ends by itself after 30 s with `vmot: off (limit)` (tests/test013) |
| `buzz [hz] [ms]` | the piezo (IO22): a square wave from timer1, default 4000 Hz 200 ms, ends by itself (tests/test005) |
| `beep`, `beep period <s>` | the failed feeding's alarm: state and next beep; the period RAM only (tests/test126) |
| `led` | the red LED's state: `fast` (a failed feeding), `slow` (out of granules), `off` |
| `hbn`, `hbn sleep <s> [noacomp]` | this boot's wake source (reset / RTC / USB), `hbnw`, why it is awake, the next check-in; `sleep`: HBN now for s seconds (test only; `noacomp`: the RTC alone wakes it). Not `sleep <s>`: the SDK's shell has its own `sleep` (a delay) |
| `level`, `level raw [n]` | the fill-level beams (LEVEL_ON IO28 on only for a read; LEVEL0..3 on IO27/IO20/IO14/IO13, LEVEL0 the lowest (20 %), LEVEL3 the highest (80 %); blocked = high): ambient and lit mV per beam, the decision, the read's time; `raw`: n lit reads a second apart. `LEVEL_THRESHOLD_MV` placeholder until tests/test011 |
| `feed [small]`, `feed sim [rate]` | **Since 2026-12-15 the opening is one move at `MOTOR_RATE` (no slow part: `FILL_SLOW_RATE` = `MOTOR_RATE`); the close and the emptying are one move across home with no stop on the magnet, on the normal drive (`motor_close_through()`, the cut drive only on retries); no move back to rest after an emptied cycle (DESIGN.md 10).** **Since 2026-12-14:** the fast part's `FILL_START_STEPS` count from home (they counted from the move's start on the rest position: the slow part began ~374 steps early); a big portion's second cycle starts on the lower-open position with no homing, the count set from the magnet on the way (`motor_count_from_crossing()`, DESIGN.md 10). **Slow fill since 2026-11-27 (user):** fast to `FILL_START_STEPS` 780 (the upper disc's first gap at 280, one granule fits, + 2 x 15 deg: user, "otherwise too slow", "can be moved 15 degrees more"), then on at `FILL_SLOW_RATE` 40 steps/s in the same move (ramped down to it by 780, no stop: `motor_run_slow()`, 2026-12-05) until the first granule is seen (`MOTOR_FILL_STEPS` 1750 at most, the rib, since 2026-12-06); the simulated seal is 240 steps. `feed sim` (test only, user 2026-11-26: "bypass real sensor reading with fake, which depends on motor position + time in that position", "simulate realistically"): the beams read from a simulated chamber: nothing flows over a disc's seal (183 steps), then the flow grows with the square of the opening up to `rate` %/s of a serving at fully open (default 50; out through the lower disc twice as fast), integrated over time; LEVELn blocked at 20 % x (n + 1). The cycle's code is otherwise the same; it ends with `feed: simulated level: peak, at the end`. One serving, no vibration motor (user 2026-11-26: the stepper alone shakes the granules enough; out of the firmware, IO30 only parked low). **Quick cycle since 2026-11-26 (user: faster; close as soon as the stop beam is tripped; a timeout only with no granules), run with real granules since 2026-12-01 (the feeding reports in the server's feeds.jsonl):** a full homing at the start of every serving (user: "better home at start"); after a serving the shaft parks on the rest position (`motor park`: just past the edge where the sensor turns off in `HOME_DIR`, the upper disc further closed; DESIGN.md 10), from where the next homing is short (~3 s); while the upper disc opens the stop beam alone is read every 20 ms (`level_beam_blocked()`, ~7 ms instead of a full read's 115 ms) and the disc turns back at once; the returns go by the step count (`motor_return_home()`: one move from the upper-open side, 200 steps past home and back from the lower-open side) with the Hall edge checked at its count (+-40 steps), a full homing only when that fails. One cycle (DESIGN.md 11, tests/test017; `feed small` or a small serving: one, `feed` or a big serving: two): home, fill **by the averaged beams** (since 2026-12-04: the opening goes on until the three beams LEVEL0 to LEVEL2 (two until 2026-12-06, four for some feedings that day, then user: "change feed to 3 beams") were each blocked in `FILL_AVG_PCT` 100 % of its readings of the last 1.0 s (1.5 s 2026-12-06 to 12-11, 0.3 s before) (one every `FILL_AVG_PERIOD_MS` 30 ms, `FILL_AVG_N` 33), then closes at once (`FILL_OPEN_MAX_MS` 20 s after the disc stood fully open (15 s and 10 s from the first granule before, 2026-12-06) at most; each round's time from the first granule goes into the report as `open_ms`); the closed chamber's settled reading decides: more than one beam under the third (the second beam free; one beam less is enough since 2026-12-06) -> the food is dropped and the feeding reported `short` (no top-ups since 2026-12-11, user: "with retries it is not needed"; up to two before); a jammed close reopens 200 steps and homes fully, `UNJAM_TRIES` 5 times at most (since 2026-12-07), then `stall`; the result line's `tries`: 1 + the extra attempts to get home, the report's `tries`; since 2026-12-13 also by kind (pushes, saw strokes, back-offs, reopens), which kind freed it and `jam at <steps>`, the report's `how` / `jam_at`, with `motor: freed by ...` and `motor: the jam was at ...` lines as it happens), empty until all beams are free + `EMPTY_MARGIN_MS` (the limit counted from fully open; `nofood` only when still blocked at rest), then straight to the rest position (no homing at the end); `feed: ok\|short\|home\|empty\|nofood\|stall` (no `over` since 2026-12-05: upright every normal serving fills all four beams; `short`: under the portion's beam after the fill) and the phase lines (`feed: fill open <steps> for <ms> from the first granule at <steps>, beams held\|cap, at <ms>`, `feed: level reached\|short`). The result line also gives `home err <steps>` (where the last return found home against the step count) and `bat min <mV>` (the lowest battery reading during the moves, one read per 500 ms): the feeding report's `home_err` / `bat_min`. `FILL_TIMEOUT_MS`, `EMPTY_TIMEOUT_MS`, `EMPTY_MARGIN_MS` placeholders until test017 |
| `feed mode sim <in %/s> [out x]`, `feed mode real`, `feed mode` | test only, in RAM until a reset (an HBN wake included): every feeding the server orders runs on the simulated chamber (in 0: `empty`; out 0: `nofood`) until `feed mode real`. Kept in flash 2026-11-27 .. 12-04; the start deletes that key (user 2026-12-04: "remove simulated feeding", real granules) |
| `bat fake <mV>`, `bat fake off` | test only, kept in flash: the battery reading replaced in the check-in, the reports and the low-battery rule (tests/test133, test134) |
| `presence`, `presence now`, `presence lostafter <s>` | Since 2026-11-27 it also runs the feeding the answer told (`"feed"`, `"servings"`, the app's `"order"` named back in the report), then `POST .../feed` (kept until the server has it); `presence` prints the next feeding.  the check-in state (`check-in every N s`, `missed N (lost at 3 and 3600 s)`: to setup after an hour of failed contacts, three at least, since 2026-12-12), a check-in now; `presence lostafter <s>` (test only, until a reset): the hour shortened |
| `switch_to_setup lost\|unused\|guard` | to the setup firmware as on those triggers (`guard`: as the boot guard's last start; tests/test121) |
| `wifi off`, `wifi on` | RAM only: every contact fails as out of range until `wifi on` or a reset (tests/test127) |
| `usb`, `pgood`, `bat`, `fallback`, `provision [erase]` | PGOOD (ACOMP0 at 1.65 V) and its edges; PGOOD on the ADC (2000 samples: min, max, mean); the battery; the fallback clock; the stored credentials |
| `slot`, `version`, `crash`, `evlog`, `metrics`, `clock`, `mem`, `isp` | as the setup firmware |

**The motor is de-energised whenever it is not moving** (DESIGN.md 10): AIN/BIN and VMOT_EN low at once after every
move's ramp down, between the feeding's phases (a disc stays open unpowered), after a stall, on `motor off`; `motor:
off` logged each time; the phase and the position kept (through HBN too), so the next move starts in the same phase.

**The alarm** (`beep.c`, DESIGN.md 9.2 and 11): a failed feeding (stall, home, nofood, short, reset) beeps
3 x 200 ms with the LED fast (100 ms on / 150 ms off); out of granules (`empty`) 1 x 800 ms with the LED slow (200 /
1800 ms); the failure wins over empty. The beeps at once and every `BEEP_PERIOD_S` (300 s), the open alarm and the next
beep kept in HBN RAM (a reset keeps them) and an RTC wake on the cell; the LED all the time on USB power, a 10 s burst
after each beep on the cell; `led: fast|slow|off` on each change. Closed by a check-in answer `"alarm":0` (All clear)
or the board's own next OK feeding.

The steps are timed by timer0's compare interrupt (1 MHz); the interrupt computes in floating point and keeps the interrupted code's FPU state itself (`step_isr()`, since 2026-12-07: a step interrupt in the Wi-Fi task with the FPU off crashed the 05:00 feeding); the shell task only waits and prints the edges; a stop (the
Hall edge while homing, the stop beam while filling) shortens the move to its ramp-down. Every return home has the
stall check of TODO.txt SAFETY: the Hall must come at the expected count; from the upper-open side a late or early edge
sets the count from it (lost steps, 2026-12-04), no edge -> the cut retry (full steps at 100 steps/s since 2026-12-14, 50 before: 5 x back 150 + push 250 + 3 saw strokes back 80 / on 100 (60 / 160 and 20 / 40 until 2026-12-13), the pushes stopping on the magnet; the close itself on the 8 microsteps at 200 % gain at `MOTOR_CLOSE_RATE` 120 since 2026-12-13 (95 % of the full steps' torque, 15 dB quieter; full steps 12-11 to 12-13 and still on every retry)); only then
stop, a ramped back-off, release, up to 3 tries, then `stall` with the motor off. Not built yet: the offline records,
and the fallback
run's real feeding (presence.c's hook only restarts the 7 h clock until the homing constants are measured).

| File | Does |
|---|---|
| main.c | the start, PGOOD on ACOMP0 and its `usb:` lines |
| hbn_sleep.c | the HBN sleep on the cell; `hbn` |
| beep.c | the piezo, the alarm's beeps and the red LED's rhythms; `buzz`, `beep`, `led` |
| presence.c | the check-ins, the boot guard, the Wi-Fi change, the fallback run, the cable's `SETUP`, every switch to setup |
| motor.c | the stepper and the Hall sensor: ramped moves on timer0, position and direction, homing, the stall check; `hall`, `motor` |
| level.c | the fill-level beams; `level` |
| feed.c | one serving, the feeding cycle; `feed` |
| defconfig, FreeRTOSConfig.h, lwipopts_user.h | the setup firmware's build without the low-power firmware, tickless and BLE |

## Build and publish

```
make          # build/build_out/feeder_main_bl616.bin
make publish  # scp to pi@192.168.1.159:feeder-server/images/bl616_main.bin (temporary name, then renamed)
```

No `make flash`: slot 0 is written only by the setup firmware's OTA.

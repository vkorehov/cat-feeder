# Feeder BL616 main firmware (slot 0): PLACEHOLDER

The placeholder growing into the feeding firmware. The red LED D10 (IO21, high = on: R26 to the anode, cathode to
GND on the V1 and V2 schematics) is off while nothing is wrong and blinks the alarm's rhythm (below). The low-level tests run on it through its USB
console (user 2026-11-25: no separate test firmware). The rest keeps the board reachable and lets the firmware be
replaced without the programming header (SOFTWARE.md "Check-in and OTA"; LEAKCAM's full firmware's presence.c):

- the mTLS check-in on the stored network (the BL616's own station, `bl616_common/wifi_sta.c`) at the start and every
  `checkin` s from the answer (60 s until the server gives one), the next one kept in HBN RAM;
- **HBN sleep on the cell** (`hbn_sleep.c`, LEAKCAM's bl616_full/hbn_sleep.c; DESIGN.md 6.2, tests/test020, test122):
  with PGOOD high (no USB power), nothing running (no check-in, motor move or hold, `vmot on`, feeding, vibration,
  beep or LED burst) and the next event (the check-in, an open alarm's next beep) 10 s or more away: every output
  parked low, HBN level 0, woken only by the RTC and PGOOD on ACOMP0. A wake is a reset: the next check-in, the motor's
  position, last direction and phase are kept in HBN RAM (the interval, the fails count, the wall clock, the fallback
  clock and the alarm in their own records); it counts as `hbnw` in the check-in, not as a boot. Not done yet: homing
  the motor before the sleep (the homing constants are placeholders; the motor is off between moves anyway);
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

The outputs are parked low first thing in `main()` (`board_pins_park()`); only the LED and the console commands (`motor`, `vmot`, `level`, `feed`, `vib`, `buzz`) and the alarm drive
anything.

## Console commands

| Command | Does |
|---|---|
| `hall` | IO11: `hall: on` (low, the magnet over U2) / `hall: off` |
| `motor move <steps> [rate]` | RAW: exactly the steps (negative = the other way), full steps on both windings (motor_bench.py's sequence on AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15), ramped 20 -> rate (default 184) -> 20 steps/s at 600 steps/s^2 (a short move is a triangle), VMOT_EN on 5 ms before and off after; `motor: edge on|off +<n>` per Hall edge, then `motor: moved <steps> in <ms> ms, hall on|off` |
| `motor goto <position>` | the feeding moves' entry point: to a position (steps since this boot), `BACKLASH_STEPS` added inside the same ramped move when the direction turns round (0 until tests/test016 measures it); then `motor: at <position>` |
| `motor home` | homing (DESIGN.md 10): the approach in `HOME_DIR`, decelerating after the Hall edge; past the magnet's centre it goes back against `HOME_DIR` by the overshoot + `HOME_CLEAR_STEPS`, then the exact count in `HOME_DIR` to edge + half the window, so the last move is always in `HOME_DIR` (also the stall retry's return home); `motor: home at <n>, approach <dir>, clear <steps>` or `motor: home not found`. **`HOME_DIR`, `HOME_CLEAR_STEPS`, `HOME_WINDOW_STEPS`, `HOME_SEARCH_STEPS` are placeholders until tests/test015** (motor.h) |
| `motor hold <ms>` | both windings on in the current full step, no stepping, at most 5000 ms (refused above), then off (tests/test013: the full load) |
| `motor off` | windings and VMOT_EN off |
| `vmot`, `vmot on`, `vmot off` | VMOT_EN (IO29) with the DRV8833's outputs all low: the boost alone; `on` logs the settle wait before a move may start and ends by itself after 30 s with `vmot: off (limit)` (tests/test013) |
| `buzz [hz] [ms]` | the piezo (IO22): a square wave from timer1, default 4000 Hz 200 ms, ends by itself (tests/test005) |
| `beep`, `beep period <s>` | the failed feeding's alarm: state and next beep; the period RAM only (tests/test126) |
| `led` | the red LED's state: `fast` (a failed feeding), `slow` (out of granules), `off` |
| `hbn`, `hbn sleep <s> [noacomp]` | this boot's wake source (reset / RTC / USB), `hbnw`, why it is awake, the next check-in; `sleep`: HBN now for s seconds (test only; `noacomp`: the RTC alone wakes it). Not `sleep <s>`: the SDK's shell has its own `sleep` (a delay) |
| `level`, `level raw [n]` | the fill-level beams (LEVEL_ON IO28 on only for a read; LEVEL0..3 on IO27/IO20/IO14/IO13, LEVEL0 the lowest (20 %), LEVEL3 the highest (80 %); blocked = high): ambient and lit mV per beam, the decision, the read's time; `raw`: n lit reads a second apart. `LEVEL_THRESHOLD_MV` placeholder until tests/test011 |
| `feed`, `feed novib` | one serving (DESIGN.md 11, tests/test017): home, fill with the vibration (IO30) until `FILL_STOP_BEAM` (the 40 % beam) blocks, close, empty with the vibration until all beams are free + `EMPTY_MARGIN_MS`, home; `feed: ok\|home\|empty\|nofood\|stall` and the phase lines. `FILL_TIMEOUT_MS`, `EMPTY_TIMEOUT_MS`, `EMPTY_MARGIN_MS` placeholders until test017; `novib` test only |
| `vib`, `vib on`, `vib off`, `vib pulse <ms>` | the vibration motor (IO30, tests/test012): every `vib on` ends by itself after `VIB_MAX_MS` (30 s) with `vib: off (limit)`; `vib` alone the state |
| `presence`, `presence now` | the check-in state (`check-in every N s`, `missed N of 3`), a check-in now |
| `switch_to_setup lost\|unused` | to the setup firmware as on those triggers |
| `wifi off`, `wifi on` | RAM only: every contact fails as out of range until `wifi on` or a reset (tests/test127) |
| `usb`, `pgood`, `bat`, `fallback`, `provision [erase]` | PGOOD (ACOMP0 at 1.65 V) and its edges; PGOOD on the ADC (2000 samples: min, max, mean); the battery; the fallback clock; the stored credentials |
| `slot`, `version`, `crash`, `evlog`, `metrics`, `clock`, `mem`, `isp` | as the setup firmware |

**The motor is de-energised whenever it is not moving** (DESIGN.md 10): AIN/BIN and VMOT_EN low at once after every
move's ramp down, between the feeding's phases (a disc stays open unpowered), after a stall, on `motor off`; `motor:
off` logged each time; the phase and the position kept (through HBN too), so the next move starts in the same phase.

**The alarm** (`beep.c`, DESIGN.md 9.2 and 11): a failed feeding (stall, home, nofood; later battery, noreport) beeps
3 x 200 ms with the LED fast (100 ms on / 150 ms off); out of granules (`empty`) 1 x 800 ms with the LED slow (200 /
1800 ms); the failure wins over empty. The beeps at once and every `BEEP_PERIOD_S` (300 s), the open alarm and the next
beep kept in HBN RAM (a reset keeps them) and an RTC wake on the cell; the LED all the time on USB power, a 10 s burst
after each beep on the cell; `led: fast|slow|off` on each change. Closed by a check-in answer `"alarm":0` (All clear)
or the board's own next OK feeding.

The steps are timed by timer0's compare interrupt (1 MHz); the shell task only waits and prints the edges; a stop (the
Hall edge while homing, the stop beam while filling) shortens the move to its ramp-down. Every return home has the
stall check of TODO.txt SAFETY: the Hall must come at the expected count, else stop, a ramped back-off, release, up to
3 tries, then `stall` with the motor off. Not built yet: the report to the server (`POST .../feed`), the server-driven
schedule, the offline records, and the fallback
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
| vib.c | the vibration motor on its own; `vib` |
| defconfig, FreeRTOSConfig.h, lwipopts_user.h | the setup firmware's build without the low-power firmware, tickless and BLE |

## Build and publish

```
make          # build/build_out/feeder_main_bl616.bin
make publish  # scp to pi@192.168.1.159:feeder-server/images/bl616_main.bin (temporary name, then renamed)
```

No `make flash`: slot 0 is written only by the setup firmware's OTA. Not yet run on a feeder board.

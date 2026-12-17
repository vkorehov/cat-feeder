# Feeder board tests

One folder per test (001-099: one function on the main firmware's console commands; 100+: the product's whole flow).
The tests 1xx copied from LEAKCAM on 2026-11-25 keep LEAKCAM's numbers, so each stays traceable to its source
(k230d-hw `LEAKCAM/tests/testNNN-*`); each README says which one. The table below is generated from each test's Status
line (`tools/test-runner/check_tests.py --index`), so the two always agree.

**Layout (as LEAKCAM, user 2026-10-29: "record only current findings"):**
- `testNNN-*/README.md`: only what is current - Status line, Setup, Needs, Steps, Pass, `## Result`, Metrics,
  Boot time, Battery energy.
- `testNNN-*/HISTORY.md`: the runs and every obstacle (problem -> cause -> fix), newest first. The copied tests start
  empty: no LEAKCAM result is a feeder result.
- `run.py`: the automated run on `tools/test-runner/harness.py`; `run.log` its last output.

**Standard:** one for every test, low level and high level alike (user 2026-11-25: "measure all metrics always"):
`tools/test-runner/check_tests.py` checks every README's sections and the 14 metric rows of skill feeder-test-metrics
plus the test's own rows. A value is measured, `n/a: <reason>`, or `**MISSING**`; after a run `check_tests.py testNNN`
must pass before the run is reported. See "Rules" below.

**Automated runs:** `tools/test-runner/run_tests.py [testNNN ...]` runs them one after another (each in its own
process, its output in `run.log`), reboots the BL616 between tests, checks the crash record and the BLE core wedge
before the batch and after every test (either stops it). Never touch the board while a run is going.

**The bench:** the feeder's USB-C 1 through LEAKCAM's bench relay box (skill leakcam-bench-relays; tools/test-runner/
cable.py unplugs, plugs and moves it to the phone), wired to the BL616 as on LEAKCAM (D+/D-, CC, VBUS). The BL616's
USB is the board's only console: port 0 `/dev/feeder-bl616` (the shell), port 1 `/dev/feeder-setup` (the USB cable
setup's lines, DESIGN.md 3.4a), USB ffff:fee0 (tools/99-feeder.rules). **On battery (USB-C 1 out) the board has no
console**: the phone's BLE scan (the setup firmware advertises, the main firmware does not) and the server tell its
state. The bench phone on adb (skill android-bench-phone), the server on the Pi (`ssh pi@192.168.1.159 sudo systemctl
stop|start feeder-server`, data in /home/pi/feeder-server). The bench files: `~/.feeder_wifi`, `~/.feeder_phone`,
`~/.feeder_phone_pin`, `~/.feeder_relay_token`; while one does not exist the LEAKCAM bench's `~/.leakcam_*` is read (the
same phone, relay box and network). **Holding the setup firmware:** with a network stored and a user at the server the
setup firmware checks in at its start and switches straight back to the main firmware; a test that needs it to stay
removes the bench phone as the board's user first (`phone.hold_setup()`: its check-ins get 410).

## Rules (user 2026-11-25: "copy same rules to tests to measure all metrics always and check test quality")

LEAKCAM's test rules, adapted to the feeder (BL616 only), in two skills: **feeder-test-metrics** (what every run
records) and **feeder-test-speed** (how every test is written and run). In short:
- **All metrics always, one standard:** every README's Metrics table has the 14 rows - boot (reset -> shell, broken
  down), this part's boot share, test run time, speed against the top (the motor's 170 steps/s, `MOTOR_RATE`; the 15 s user wait,
  ...), current idle / during, voltage under load, energy per operation (per feeding for the motor), per day, BL616
  die temperature, memory start / min / end with the leak and TCP verdict, image sizes, compile flags, features over
  the minimal image, optimised build - then the test's own rows. No short form. `harness.py` fills what it can by
  itself; nothing stays MISSING after a run.
- **Crash record and BLE wedge checked before and after** every test (harness.Run and run_tests.py); a record or a
  wedge stops the batch. Stop on any issue.
- **Every step measurable**, every wait polled with a bound of 2-3x its measured time, triggers (`presence now`,
  `switch_to_main now`, `fallback period`) instead of waiting for periods, no waits for what cannot happen, user-facing
  steps fail above 15 s (the setup on the cell excepted), hand steps through the relay box or told exactly
  (`r.hand`), every repeated operation a leak test (>= 8 cycles), `r.tcp_check` after every network operation, the
  board's state restored in `finally`.
- README = current state only; HISTORY.md = runs and every obstacle.

**LEAKCAM's figures where the circuit or code is the same** (user 2026-11-26: "use figures from leakcam where possible
please, dont try to measure similar metrics again"): such a value is cited (LEAKCAM test number and date) instead of
measured again or left MISSING, after checking the circuit really is the same; measured here is only what is the
feeder's own (motor, gears, fill beams, boost, the feeding's energy). First use: test001's charge currents.

**Re-home before each test** (user 2026-11-26): every test that moves the motor starts with `motor home` (`Run.home()` in
tools/test-runner/harness.py), also after an interrupted or stalled run; never from a position carried over from the
test before. On 2026-11-26 a homing run started at +1000 steps searched in + and pushed the lower disc against its
end rib (test015 HISTORY).

## Essential suite (run after every change)

`tools/test-runner/run_tests.py --essential` (user, 2026-11-27: "create essential suite", "dont run long tests
anymore", "stability runs should be separate"): the server's Go tests, then the short runs below, one pass each, a few
minutes in all. From the suite's start state (USB-C 1 on the bench, the bench phone a user, the main firmware with the
bench network). The motor does not move; no hands, no meter, no cell needed.

| Test | Why it is essential | Last run |
|---|---|---|
| test118 Wi-Fi change via server | the only way to change a set-up board's network | ~40 s |
| test114 server check-in schedule | the check-in interval the server sets | ~55 s |
| test111 firmware slot switch | the main <-> setup switch every flow rides on | ~45 s |
| test116 clock without NTP | the wall clock from the server's answers | ~50 s |
| test113 secure server | the check-in over mTLS, the date rule, no answer without a device certificate | ~35 s |
| test108 setup list icons | the setup firmware seen from the app: power, signal bars | ~50 s |
| test135 state machine drives the app | the server's state and actions, the card, the buttons, the notifications (fake board) | ~200 s |

The feeding itself, when the motor may run (a working cell fitted): `tools/test-runner/e2e.py 130 136` (one failed and
one good feeding ordered from the app, a lost report, a restart in a feeding; the simulated chamber; ~5 min).

## Full suite (before a release)

`tools/test-runner/run_tests.py --full`: the Go tests, then every automatic whole-flow run once, about half an hour.
The essential ones above and:

| Test | Why |
|---|---|
| test106 app screens | every screen and flow of the app (fake board): Feeders, Setup, Change Wi-Fi, Schedule, pending |
| test117 crash record to server | a crash on either firmware reaches the server |
| test102 setup over Bluetooth | the setup a person does: Done, wrong password, network not seen, save without checking |
| test110 several boards, delete | the phone's list from the server, delete -> 410 -> setup firmware |
| test119 presence lost | three failed contacts -> setup, the server back -> main by itself |
| test102 --battery | the setup on the cell (the setup firmware asleep, 2 s advertising) |
| test119 --battery | presence lost on the cell: found asleep, set up again |
| test108 --battery | the battery icon after the unplug |
| test103 BLE-only setup | the whole setup with no USB, and the setup firmware started on the cell (LEAKCAM bug-006's path) |
| test112 USB handover to main | the plug wakes the sleeping setup firmware, the check-in, the switch |
| test121 OTA of the main firmware | the only way a new main firmware reaches a board (its second firmware build: kept aside or made by the test itself) |
| test130-133 (run.py) | the failure cards of the app with a fake board: stuck, out of food, offline, battery low |

## Stability runs (apart from both)

`tools/test-runner/run_tests.py --stress [tests]`: the repeats (test102's 8 setups, test111's 10 round trips, ...).
Never part of the essential or the full suite; run on their own when a flow's stability is the question.


Not in it: repeats (`--stress`: test102's 8 setups, test111's 10 round trips); test105 (losses during a setup,
recovery cases, a few minutes), test115 (every metric), test107 (presence icons, ~2 min of waiting); test100, test101
and test120 (test100 / test101: open on the phone's advert reception, their HISTORY 2026-12-03; test120 passes since
2026-12-03 and moves the motor: one serving per cycle on the simulated chamber) and the low-level tests.

## Low level (001-099), on the main firmware

User 2026-11-25: the low-level tests run on the **main firmware's** console commands, no separate test firmware;
test001 (meter only) and test002 (the first flash through PR1) come before any firmware.

Bring-up order from the simplest to the most complex (user 2026-11-25: "order low level tests from simplest first");
since the renumbering of 2026-11-25 the test number is the order (low level 001-021, high level 100-128 then;
130-133, 135 and 136 added 2026-11-26/27; 129 and 134, the battery self-stop tests, removed with that feature,
git 3e6bfd1). "Needs before": the earlier tests whose result this one relies on.

| Order | Test | Needs before | Status |
|---|---|---|---|
| 1 | [test001 power and charging (rails, charger, NTC, CC; no firmware)](test001-power-and-charging/README.md) | nothing: the first power-on | pass 2026-11-27: every rail in band, charge start and end seen (2026-11-25); the hand-measured currents not done (user decision) |
| 2 | [test002 first flash through PR1, the console, flashes over USB-C, main by OTA](test002-first-flash-and-console/README.md) | 001 (rails in band) | pass 2026-11-27 (run.py): flashed over USB-C 1 without BOOT, both firmwares run |
| 3 | [test003 every BL616 pin at boot and in each state, nothing switched on](test003-bl616-pins-parked/README.md) | 002 (a firmware to boot) | pass 2026-11-27: `pins` in the setup (2026-11-25, two parking faults fixed) and main firmware; the meter checks of the reset state not done (user decision) |
| 4 | [test004 red LED D10: current, polarity, its two rhythms](test004-red-led/README.md) | 003 (IO21 parked) | pass 2026-11-27: lights, both rhythms seen (R26 cracked by hand, replaced); current and brightness not done (user decision) |
| 5 | [test005 piezo buzzer BZ1: resonance, loudness, its two rhythms](test005-piezo-buzzer/README.md) | 003 (IO22 parked) | pass 2026-11-27: a 1 kHz tone heard; resonance, loudness, current not done (user decision) |
| 6 | [test006 USB plug seen on PGOOD](test006-usb-plug-pgood/README.md) | 001 (PGOOD level), 002 | pass 2026-11-27: plug and unplug seen and waking on the setup and the main firmware; hand-measured steps not done (user decision) |
| 7 | [test007 battery level on BAT_SENSE](test007-battery-level/README.md) | 001 (BAT_SENSE = BAT / 2), 006 (USB / cell state) | pass 2026-11-27 for the reading (-14 mV against the meter) and the range on a bench supply; steps 6-8 not run |
| 8 | [test008 the 32.768 kHz crystal Y3, its ppm, the RTC wake from HBN](test008-rtc-crystal/README.md) | 002 (network for the wake's check-ins), 006 | not measured by decision (user 2026-11-27): LEAKCAM's +17 ppm cited; the RTC wake from HBN in test122 |
| 9 | [test009 Hall sensor U2 alone, a hand magnet](test009-hall-sensor/README.md) | 003 (IO11 an input) | pass 2026-11-27: magnet seen by hand; the edges by the motor in test015; pole and distance not done (user decision) |
| 10 | [test010 fill sensors covered by hand](test010-fill-sensor-by-hand/README.md) | 003 (LEVEL_ON parked, LEVELn inputs) | pass 2026-11-27: four beams free / covered with margin, LEVEL0 = lowest found; LED map not done (user decision) |
| 11 | [test011 fill level beams across the chamber](test011-fill-level-beams/README.md) | 010 (each beam's part works) | pass 2026-12-02: the four beams free / blocked by hand after the re-assembly, threshold 1200; granules, ambient, memory not run |
| 12 | [test012 vibration motor](test012-vibration-motor/README.md) | 003 (IO30 parked), 007 (VBAT read) | dropped 2026-11-26: the vibration motor is out of the firmware (one 500 ms pulse spun it 2026-11-25) |
| 13 | [test013 the stepper's supply: boost VMOT](test013-boost-vmot/README.md) | 003 (VMOT_EN parked), 007 (VBAT under load) | pass 2026-11-27: 9.43 V unloaded; under the full load held down to 3.5 V at the board (scope, bench supply, 2026-12-13) |
| 14 | [test014 stepper driver DRV8833: each winding, single steps, 200 per turn](test014-stepper-driver/README.md) | 013 (VMOT 9.42 V) | pass 2026-11-27: holds and turns 200 steps both ways (1386 ms at the then 184 steps/s); step checks against a mark open (`motor coil` to add) |
| 15 | [test015 motor homing](test015-motor-homing/README.md) | 009 (Hall), 014 (steps and direction) | to run again on the 48.1 : 1 gears (2026-12-14); on 30 : 1 pass 2026-11-27 (steps 1, 2, 4-6) |
| 16 | [test016 gear backlash](test016-gear-backlash/README.md) | 015 (home found) | pass 2026-11-27 on the Hall figure (~168 steps play + hysteresis on 30 : 1); to run again on 48.1 : 1 |
| 17 | [test017 feeding cycle](test017-feeding-cycle/README.md) | 015, 016 (constants), 011 (beams) | `feed sim` cycles pass 2026-11-27 (30 : 1); this test's steps with granules not run |
| 18 | [test018 Wi-Fi and BLE radio across the band (board transmits, phone measures)](test018-rf-wifi-ble/README.md) | 002 (both firmwares, network) | fail 2026-12-02 (run.py, 5 of 9): `wifi ap`, `ble chan` still to add |
| 19 | [test019 phone USB link](test019-phone-usb-link/README.md) | 002 (the setup port), 006 | pass 2026-12-03 |
| 20 | [test020 sleep current](test020-sleep-current/README.md) | 003 (parked asleep), 008 (RTC wake), 006 (PGOOD wake), every part above | pass 2026-11-27 on the one reading: 350 uA asleep in setup (PDS, advertising); HBN floor not done (user decision) |
| 21 | [test021 brown-out on a bench supply (optional)](test021-brownout/README.md) | 001, 002 (settings to check), 007 | partly run: 2026-12-13 the board works over Wi-Fi down to 2.0 V on the battery plug, silent at 1.9 V (motor off); 2026-11-27 servings down to 2.55 V at the board, no reset; the way back up, the brown-outs and cuts open (run.py 2026-12-02: hand steps on the bench supply, not run yet) |

## Renumbering of 2026-11-25

User: "renumber all tests to not have gaps", "low level first, simplest first", "keep the convention: high level 1xx". Old -> new (the old numbers appear only in the git history before this date; "from LEAKCAM testNNN" keeps LEAKCAM's own number): 013->004 014->005 035->006 023->007 032->008 005->009 009->010 008->011 011->012 004->013 012->014 006->015 007->016 010->017 042->018 044->019 031->020 038->021 120->100 121->101 106->102 116->103 113->104 110->105 135->106 118->107 129->108 131->109 111->110 126->111 127->112 109->113 108->114 136->115 138->116 128->117 134->118 117->119 125->120 130->121 141->122 172->123 170->124 173->125 175->126 174->127 171->128.

## Index

| Test | Date | Result |
|---|---|---|
| [test001 power and charging - the rails with no firmware, the charger with the 604050 cell, its NTC, USB-C CC](test001-power-and-charging/README.md) | written 2026-11-25 | **pass 2026-11-27: every rail in band, charge start and end seen (2026-11-25); hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: From LEAKCAM test001, which passed 2026-10-25 on the same charger and |
| [test002 first flash through PR1 and the console, then flashes over USB-C, the device ID, the main firmware by OTA](test002-first-flash-and-console/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, board 7C3E8262BA4F)**: From LEAKCAM test002, which passed 2026-10-25 through the same PR1 |
| [test003 every BL616 pin at boot and in each state - outputs parked low, inputs as drawn, no back-feed](test003-bl616-pins-parked/README.md) | written 2026-11-25 | **pass 2026-11-27: `pins` in the setup firmware (2026-11-25, two fixes) and in the main firmware (2026-11-27: the outputs parked, the unused pins floating inputs off); the meter checks of the reset state: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: From LEAKCAM test033, which passed 2026-10-25: every pin as its table |
| [test004 the red LED D10 on IO21 - polarity, current, seen from the board's edge, off at rest, its two rhythms](test004-red-led/README.md) | written 2026-11-25 | **pass 2026-11-27: lights and both rhythms seen (2026-11-25); current and brightness: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one part), on the main firmware's console (no test |
| [test005 the piezo buzzer BZ1 on IO22 - its resonance near 4 kHz, loudness, current, silent at rest, its two rhythms](test005-piezo-buzzer/README.md) | written 2026-11-25 | **pass 2026-11-27: the tone heard (2026-11-25); resonance, loudness, current: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one part), on the main firmware's console (no test |
| [test006 USB plug detection - PGOOD on IO3, awake, from PDS (setup) and from HBN (main)](test006-usb-plug-pgood/README.md) | written 2026-11-25; from LEAKCAM test035, which passed 2026-10-22 on the same circuit | **pass 2026-11-27: plug and unplug seen on the setup firmware (2026-11-25) and on the main firmware (2026-11-27: the plug in the event log after the battery tests 102, 103, 112, also as the wake from HBN); hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** |
| [test007 battery level - the cell's voltage on BAT_SENSE (IO12) against a meter](test007-battery-level/README.md) | written 2026-11-25 | **pass 2026-11-27 for the reading at the present charge (step 2: -14 mV against the meter at 4.18 V) and its stability; the range on a bench supply against its display (step 3: 3.97-2.55 V, 2026-11-27); step 7, the setup firmware (6) and the memory step (8): not run**: Low level, on the product firmwares' console (no test firmware, |
| [test008 the 32.768 kHz crystal Y3 and the HBN RTC - it starts, its ppm against the host, the RTC wake from HBN](test008-rtc-crystal/README.md) | written 2026-11-25 | **not measured on the feeder by decision (user 2026-11-27: "use leakcam data and dont measure"): LEAKCAM's +17 ppm on the same clock circuit; the wake from HBN by the RTC seen on the feeder (tests/test122: pass 2026-11-27; its runs of 2026-12-02 / 12-03 fail on the check-ins' spacing, once 43 s at 20 s with two wakes, cause open there)**: From LEAKCAM test032, where the same BL616 RTC woke from HBN on its Y3: |
| [test009 the Hall sensor alone - DRV5032FA U2 on IO11, a hand magnet, both poles, the switch distance, 20 Hz](test009-hall-sensor/README.md) | written 2026-11-25 | **pass 2026-11-27: the magnet seen by hand (2026-11-25); the edges by the motor in tests/test015 (window ~720 steps, repeat within 10-23, on the 30 : 1 gears); pole and distance: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one chip), **assisted**: run.py tells the person when to |
| [test010 fill sensors, covered by hand one by one - each phototransistor and each IR LED](test010-fill-sensor-by-hand/README.md) | written 2026-11-25 | **pass 2026-11-27: four beams free / covered with margin, LEVEL0 the lowest (2026-11-25), the order again in the assembled feeder (tests/test011); the LED map: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level, **assisted**: run.py tells the person which part to cover |
| [test011 fill level - the four IR beams across the chamber, free and blocked](test011-fill-level-beams/README.md) | written 2026-11-25 | **pass 2026-12-02: retested after the re-assembly with a swapped sensor board: empty chamber all free (57-70 mV), a hand through the chamber blocks the four beams from the top down (3094-3199 mV), threshold 1200; granules, ambient light, emitter current and the 200-read memory check: not run**: Low level, on the main firmware's console (no test firmware, user |
| [test012 the vibration motor - on, off, current, the flyback, never left on](test012-vibration-motor/README.md) | user: the stepper alone shakes the granules enough, "eliminate vibration from code" | **dropped 2026-11-26**: the |
| [test013 the stepper's supply - the MT3608 boost (VMOT), its voltages idle, under load and off](test013-boost-vmot/README.md) | written 2026-11-25 | **pass 2026-11-27: 9.43 V with no load (2026-11-25); under load the motor runs every move from it and the cell sags ~0.5 V (tests/test014, `motor bat`); VMOT itself under the full load measured 2026-12-13 on the scope (the second V1 board, bench supply on short leads): held from 4.4 V down to 3.5 V at the board, 13 % down at 3.0 V; the other hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one chip), on the main firmware's console (no test |
| [test014 the stepper driver DRV8833 - each winding alone, its polarity and current, single full steps, 200 per turn](test014-stepper-driver/README.md) | written 2026-11-25 | **pass 2026-11-27: holds and turns (2026-11-25), torque by hand, the ramp's start 40 steps/s and 300 steps/s^2 chosen (at the then 184 steps/s), the battery logged per move; OPEN: one power loss in a braked run not reproduced (HISTORY.md); marks and currents: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one chip), partly **assisted** (the person watches a mark on |
| [test015 motor homing: the Hall home seen tripped and released from both sides, the clearance](test015-motor-homing/README.md) | 2026-11-27; written 2026-11-25 | **to run again on the 48.1 : 1 gears fitted 2026-12-14: the firmware uses the 30 : 1 figures below geared by 77 / 48 (`motor.h` `GEARED()`), not measured on the new train; on 30 : 1 pass 2026-11-27: steps 1, 2, 4, 5, 6 (5 again on the 40 / 300 ramp: 10 of 10, -9 .. +7 steps), both end ribs and the travel limits; step 3 dropped; the count ~20 steps off after 3 swings on the new ramp (to watch); step 7 (magnet covered): hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level (one function), run on the **main firmware** through its |
| [test016 gear backlash: measured from the Hall edges and by hand, at home and at both open ends](test016-gear-backlash/README.md) | 2026-11-27; written 2026-11-25 | **pass 2026-11-27 on the Hall figure: the same edge from the two directions ~168 steps apart at the then 184 steps/s on the 30 : 1 gears (play + the sensor's hysteresis, tests/test015 step 2); part A's single steps on hold (they run at the speed that stalled); part B by eye: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now"); to run again on the 48.1 : 1 gears fitted 2026-12-14 (a new first stage, other play)**: Low level, **unassisted** (user 2026-11-25: "no manual assist needed": the Hall |
| [test017 the feeding cycle - home, fill to half, close, empty fully, home](test017-feeding-cycle/README.md) | 2026-11-27; written 2026-11-25 | **simulated cycles pass 2026-11-27 (`feed sim`, 3 of 3 ok on the 40 / 300 ramp after 5 of 5 on 2026-11-26, the 30 : 1 gears at 184 steps/s); this test's steps with granules not run (real feedings run through the server since 2026-12-01: tests/test124)**: Low level (one function: one serving), on the main firmware's |
| [test018 Wi-Fi and BLE radio - the antenna across the 2.4 GHz band, the board transmitting, the bench phone measuring](test018-rf-wifi-ble/README.md) | written 2026-11-25 | **fail 2026-12-02 (run.py, 5 of 9 checks): the firmware has no `wifi ap` and no `ble chan`, the hand step (phone to 5 m) not done in 90 s**: From LEAKCAM test042, where the same module's receive path was level |
| [test019 the phone sees the board's USB device and talks to its setup port (low level: the cable link the app uses)](test019-phone-usb-link/README.md) | written 2026-11-25 | **pass 2026-12-03 (run.py, 27/27 checks, 226 s)**: From LEAKCAM test044, where the device was the K230's. |
| [test020 sleep current - the board's floor on the cell, part by part, kept minimal](test020-sleep-current/README.md) | written 2026-11-25; from LEAKCAM test031, its sleep floor 35 uA | **pass 2026-11-27 on the one reading: 350 uA asleep in setup (2026-11-25), LEAKCAM's floor 35 uA on the same circuit cited; the HBN floor of the main firmware: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")**: Low level, on the |
| [test021 brown-out - a falling supply in place of the cell: where the 3V3_SLEEP rail and the BL616 give up, no flash damage](test021-brownout/README.md) | written 2026-11-25; from LEAKCAM test038 step 4 and 7, which waited for a lab supply; run.py written 2026-12-02, not run yet | **partial 2026-12-13: with the motor off the board works over Wi-Fi down to 2.0 V on the battery plug (3V3 at 3.34 V) and is silent at 1.9 V; 2026-11-27: servings on a falling supply down to 2.55 V at the board (3V3 steady, no reset); the way back up, the starts near the edge and the 20 brown-outs: not run** |
| **High level (100+): the product's whole flow** | | |
| [test100 the BLE low-power setup mode (PDS + lpfw advertising)](test100-ble-low-power-setup-mode/README.md) | written 2026-11-25 | **fail 2026-12-03 (run.py, 7 of 8 checks: the sleeping board found in 6 of 10 scans within 6 s; the bench phone hears ~40 % of the adverts while its own 2.4 GHz Wi-Fi is on; open: the user's decision on 2 s or 1 s advertising)**: copied from LEAKCAM test120, adapted to the feeder. |
| [test101 USB plugged in wakes the setup firmware from BLE sleep](test101-usb-plug-wake-ble-sleep/README.md) | written 2026-11-25 | **fail 2026-12-03 (run.py, 59 of 60 checks: every plug woke the board, cycle 8's "asleep, found within 6 s" failed: the phone's advert reception, as test100)**: copied from LEAKCAM test121, adapted to the feeder. |
| [test102 Wi-Fi setup from the phone, end to end](test102-wifi-setup-from-phone/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 23 of 23 checks, board 7C3E8262BA4F; `--battery` passed 2026-11-26, 7 of 7)**: copied from LEAKCAM test106, adapted to the feeder. |
| [test103 the whole setup over BLE alone, no USB](test103-ble-only-setup/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 16 of 16 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test116, adapted to the feeder. |
| [test104 full setup from the phone app over a USB-C cable (whole product flow)](test104-usb-setup-from-phone/README.md) | written 2026-11-25; from LEAKCAM test113; the feeder's setup firmware is the USB device itself | **pass 2026-12-03 09:03 (run.py, 68/68 checks, 220 s)**: Not run since the cable setup got its `SERVER <hex>` line (2026-12-15, DESIGN.md 3.4b). |
| [test105 setup app recovery from losses during a setup](test105-ble-loss-recovery/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 13 of 13 checks; the board restarting inside the setup takes 17-19 s: the user's exception to the 15 s limit, bounded at 23 s)**: copied from LEAKCAM test110, adapted to the feeder. |
| [test106 the app's screens, status block and pending list](test106-app-screens/README.md) | written 2026-11-25 | **pass on the feeder 2026-11-27 (run.py, 47 of 47 checks, board 7C3E8262BA4F, the Pi)**: copied from LEAKCAM test135, adapted to the feeder. |
| [test107 the app's Feeders row follows presence (Wi-Fi icon, red)](test107-app-presence-icons/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 3 of 3 checks, a fake board)**: copied from LEAKCAM test118, adapted to the feeder. |
| [test108 the app shows the board's power and signal as icons](test108-app-power-signal-icons/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 5 of 5 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test129, adapted to the feeder. |
| [test109 the battery level on every channel and the app's icon (high level: firmware + server + app)](test109-app-battery-level/README.md) | written 2026-11-25 | **app part pass 2026-12-03 (run.py, 10/10 checks); the board part (steps with the real board, the meter and the relay box) not run**: From LEAKCAM test131, where the K230 measured; here the BL616's |
| [test110 more than one Feeder: one device ID everywhere, presence through the server](test110-multi-device/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 27 of 27 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test111, adapted to the feeder. |
| [test111 the slot switch between the main and the setup firmware, both ways](test111-firmware-slot-switch/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 21 of 21 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test126, adapted to the feeder. |
| [test112 the setup firmware hands over to the main firmware on a USB plug, only after its check-in passed](test112-usb-handover-to-main/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 10 of 10 checks, board 7C3E8262BA4F; the server-down plug step failed in 2 of 4 runs on 2026-11-26, cause open: HISTORY.md)**: copied from LEAKCAM test127 (the USB handover to the full firmware), adapted to the feeder. |
| [test113 secure server (mTLS, device identity, the date rule)](test113-secure-server/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 9 of 9 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test109 (its BL616 part), adapted to the feeder. |
| [test114 the server drives the main firmware's check-in interval](test114-server-checkin-schedule/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 16 of 16 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test108, adapted to the feeder. |
| [test115 every metric in every check-in](test115-checkin-metrics/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 20 of 20 checks; the reset cause after `reboot` is 00 on this chip, HISTORY.md)**: copied from LEAKCAM test136 (its BL616 part), adapted to the feeder. |
| [test116 time without NTP](test116-clock-without-ntp/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 11 of 11 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test138 (the server -> BL616 part), adapted to the |
| [test117 crash records reach the server at the first check-in](test117-crash-record-to-server/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 7 of 7 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test128, adapted to the feeder. |
| [test118 a Wi-Fi change through the server](test118-wifi-change-via-server/README.md) | written 2026-11-25 | **pass 2026-11-28 (run.py, 8 of 8 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test134, adapted to the feeder. |
| [test119 presence lost brings BLE back](test119-presence-loss-ble/README.md) | written 2026-11-25 | **pass 2026-11-27 (run.py, 19 of 19 checks, board 7C3E8262BA4F)**: copied from LEAKCAM test117, adapted to the feeder. |
| [test120 the fallback feeding switch from setup (replaces LEAKCAM's 6 h retry)](test120-presence-retry/README.md) | written 2026-11-25 | **pass 2026-12-03 (run.py, 43/43 checks, 298 s)**: copied from LEAKCAM test125, adapted to the feeder. |
| [test121 OTA of the main firmware: published on the server, downloaded by the setup firmware into slot 0](test121-ota-main-firmware/README.md) | 2026-11-25 | **pass 2026-11-27 (run.py, 10 of 10; the second firmware kept or built by the test; the boot guard's action through `switch_to_setup guard`, its counting of starts not reached on the bench)**: copied from LEAKCAM test130 (rewritten for the feeder's OTA), adapted to the feeder. |
| [test122 the main firmware sleeps in HBN between its events, woken by the RTC and the USB plug only (whole product flow)](test122-main-hbn-sleep/README.md) | written 2026-11-25; from LEAKCAM test141, the full firmware's battery HBN sleep | **fail 2026-12-03 (run.py, 11 of 13): one check-in 30 s after the one before in step 3, cause open; passed 13 of 13 on 2026-11-27** |
| [test123 the app's Schedule screen - four times, portions, on/off switches, saved to the server](test123-app-schedule-screen/README.md) | 2026-12-03, run.py, 14/14 checks; step 4b not run yet | **pass**: App only: no board needed (the server on the Pi, or a local one |
| [test124 feeding driven by the server - an OK feeding and a failed one, the phone's alarm (whole product flow)](test124-feeding-checkin/README.md) |  | **pass, steps 1-5** (2026-12-03 22:25, 9/9 checks, 612 s; run.py simulates the hopper with `feed mode sim`, |
| [test125 the app's failed-feeding alarm, emergency style (from LEAKCAM test133, the leak alert)](test125-app-feeding-alarm/README.md) | 2026-12-03, run.py, 37/37 checks, 104 s | **pass**: App only: no board (the trigger is the debug build's broadcast, |
| [test126 a failed feeding or empty hopper beeps and blinks at the feeder, each its own rhythm, every 5 minutes (whole product flow)](test126-failed-feed-buzzer/README.md) | written 2026-11-25 | **fail 2026-12-02 (run.py, 34 of 36); both failed checks changed in run.py / harness.py since, not run again** |
| [test127 the server tells the phone when a feeder goes silent - a missed check-in, an unconfirmed feeding](test127-server-silence-alerts/README.md) | 2026-12-03, three runs, 31 of 36 checks in the last; steps 1-7 have each passed | **fail, step 8 open**: The |
| [test128 the server lost - one serving every 7 hours until out of granules (whole product flow)](test128-fallback-feeding-without-server/README.md) | 2026-12-03, run.py, 10/10 checks, 225 s; on USB power; not run since the 48.1 : 1 gears | **pass** |
| [test130 a stuck feeder - the alarm, the card with how to clean it, Retry](test130-stuck-feeder/README.md) | written 2026-11-26 | **pass 2026-11-27: UI part (run.py) and end to end on the real feeder with the simulated chamber (tools/test-runner/e2e.py 130, 12 of 12); the real stall and the cleaning text by hand: not done**: Whole product flow, in two parts: the app's screens with a fake board |
| [test131 out of granules - told at every feeding time until refilled, the card on the main screen](test131-out-of-food/README.md) | written 2026-11-26 | **pass 2026-11-27: UI part (run.py) and end to end on the real feeder with the simulated chamber (e2e.py 131, 13 of 13); real granules at the very end**: Whole product flow, in two parts: the app's screens with a fake board |
| [test132 a feeder that stopped checking in - the notice, the card with how to set it up again](test132-feeder-offline/README.md) | written 2026-11-26 | **UI part pass 2026-11-27 (14 of 14 checks; it found the "back online" notice taken away with the "offline" one, fixed); end to end not run: a feeder silent for 2 min needs the router's Wi-Fi changed by hand (no console way to break the network of both firmwares)**: Whole product flow, in two parts: the app's screens with a fake board |
| [test133 battery low - told beforehand, again with every serving, the card with how to charge](test133-battery-low-notice/README.md) | written 2026-11-26 | **pass 2026-11-27: UI part (run.py) and end to end on the real feeder on the two cells with the faked battery reading (e2e.py 133, 10 of 10); the bench-supply steps: not done**: Whole product flow, in two parts: the app's screens with a fake board |
| [test135 the feeder's state machine drives the app - the card, the buttons and the notifications](test135-state-machine-buttons/README.md) | 2026-11-28 | **pass (run.py, 24 of 24 checks, against the Pi and against a server on this machine)**: Whole product flow, app + server with a fake board (`run.py`); the same |
| [test136 the feeder and the server reconcile - a lost report, a restart in a feeding](test136-sync-faults/README.md) | 2026-11-27 | **pass (e2e.py 136 on the real feeder, 17 of 17 checks; rerun after the home-search fix, no rib contact)**: Whole product flow on the real feeder with the simulated chamber |

## Copied from LEAKCAM: what was left out

Every test of the setup / presence / slot / OTA / crash / clock use case (LEAKCAM test106, 108-111, 116-118, 120,
121, 125-130, 134-136, 138) was copied; none was skipped whole. Cut from them: every K230 step (its console, boot,
memory, die temperature, session, clock, image OTA), the leak check, humidity, pictures, video, push alerts, and the
LEAKCAM test-firmware commands (`pt_*`, `lp_*`). test100, test101 and test120 had no run.py in LEAKCAM; theirs are
written for the feeder (2026-12-02, on the product firmwares' own commands; test120 for the 7 h fallback feeding);
test121 is rewritten for the feeder's OTA; test107 runs on a
fake board (its BLE icon steps needed LEAKCAM's test firmware). The cable setup through the K230 (LEAKCAM test113 and
its tools/test-runner/cable.py setup part) is not copied: the feeder's own test104 is written anew for its USB cable
setup.

## Open (2026-11-25)

- No BL616 floor image (console + crash recorder + `mem` only, as LEAKCAM's test008): until one is built, every
  test's "This part's boot share" and "Features over the minimal image" are `n/a` (harness.py FLOOR_NA).
- No meter on the hands-free bench: current, energy and per day are `n/a: not metered` until a meter run (skill
  feeder-test-metrics 4); the cell's capacity (604050) is not in DESIGN.md, so no "share of the cell".
- A VBUS-only relay cut (K4 alone: on the cell with D+/D- and the console kept, LEAKCAM test116's observation) is not a
  cable.py step: test017, test007 and test128 read the console on the cell and need it (test021 reads the board
  over Wi-Fi on its supply instead: tools/test-runner/supply.py).
- The main firmware's HBN sleep (hbn_sleep.c, `hbn`): test122 passed 2026-11-27 and fails since 2026-12-02 on the
  check-in spacing (one gap of 30-43 s in six, cause open; its HISTORY).
- Console commands the low-level tests need (listed 2026-11-25, checked against the firmware's command registrations
  2026-12-02). There now: `pins` (both firmwares: every GPIO's config and pad level; test003), `led on|off|fast|slow|
  auto` (test004), `buzz [hz] [ms]` (test005; the failed-feeding rhythm is `beep`, there is no `buzz failed|empty`).
  **Still to add:** `rtc [xtal]` (ticks, source, the crystal's start; test008), `hall watch <ms>` (HALL_IN edges with
  us times; test009 step 5; `hall` prints the level only), `motor coil a+|a-|b+|b- <ms>` (one winding alone; test014),
  `wifi ap <channel> [secs]` (main, a test SoftAP; test018), `ble chan 37|38|39|all` (setup, the advertising channel
  map; test018); and in the app's test driver a recording op (`op record secs`, test005) and an op that sends a wrong
  PIN over the cable (test104 step 4). test018's and test104's run.py fail those parts at once, by name, until they
  exist; test001 is meter only, test021 needs a bench supply.
- V1 board facts the tests use (V1 schematic git bad6f9c and its BOM): JB1 is 2-pin (GND, BAT) and the cell's NTC goes
  to the separate 2-pin JT (JT.1 = TS; V2: JB1.3); D1 is a red 0603 KT-0603R (V2: yellow); D10 is the THT 3 mm
  204-10SURD; R22 is 510 k in the BOM (511 k on the sheet).
- test127 needs the server's watch times shortened (check-in + 2 min, feeding + 10 min): the server takes them only
  at its start (`FEEDER_WATCH_S`, `FEEDER_OFFLINE_AFTER_S`, `FEEDER_NOREPORT_AFTER_S`); its run.py (2026-12-02) reads
  them from the server's start log and, on the product's times, runs only the quiet case and fails the rest at once
  with that reason. A per-device route (as the intervals') would make it a call instead of a restart of the Pi's
  server.
- test021, test126 and test127 have a run.py since 2026-12-02: test126 ran 2026-12-02 (34 of 36, fail), test127
  2026-12-02/03 (fail, step 8 open); test021's run.py has not run (its sweeps of 2026-11-27 and 2026-12-13 were by
  hand). test021 is a hand test on the user's bench supply (tools/test-runner/supply.py: each step told in one line
  and detected from the board's next check-in).
- test100, test101 and test120 have a run.py since 2026-12-02: test120 passes (2026-12-03); test100 and test101 fail
  about one run in three on the phone's advert reception (2 s or 1 s advertising asleep: the user's decision, test100
  Result). `fallback period <s>` does
  not wake the setup firmware's check-in task (it takes the new period at its next wake): test120 follows it with
  `switch_to_main now`, one failed check-in per cycle that a notify in the command would save. test018, test019 and
  test104 have a run.py since 2026-12-02 as well: test019 and test104 pass (2026-12-03), test018 fails on the console
  commands still to add (2026-12-02). Without a run.py: test001 (meter only), test003-008, test011-017 (012 dropped), test020
  and test136 (run by e2e.py); where a README's Result still lists quality gaps ("Open (test quality review,
  2026-11-25)") they stand until its run.py is written.
- Helper wanted in tools/test-runner: one `checkin_done()` (`presence now` and its `[WIFI_CHK]` line) and one
  `restore_bench()`: the same lines are repeated in several run.py files now.

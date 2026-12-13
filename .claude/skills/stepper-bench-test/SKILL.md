---
name: stepper-bench-test
description: Drive and test a 4-wire bipolar stepper (cat-feeder motor) from this Linux VM through the FT2232H board (channel A as GPIO) and a TB6612FNG breakout - wiring, the motor_bench.py modes (hold, run, swing, --accel ramps, --wave, --half), how to get maximum torque from a driver without current regulation, and the faults met on 2026-11-20. Use before any stepper torque/speed/sound test or when a bench stepper rocks, stalls or draws no current.
---

# Stepper bench test (cat-feeder)

Script: `~/cat-feeder/tools/motor_bench.py`, run with `~/.local/opt/ftdi-venv/bin/python` (pyftdi).

```
motor_bench.py off                         # all outputs low
motor_bench.py hold 30                     # both windings on (holding torque)
motor_bench.py swing 400 300 --accel 600   # out and back with ramps: the shaft ends where it started
motor_bench.py run 200 100                 # one way only
   --wave  one winding at a time (feeder battery mode, ~70 % torque)    --half  half steps (400 / turn)
```

**Always `swing`, never a one-way run** (user, 2026-11-20): the motor must end at its starting position.
Every run starts and ends on STEPS[0].

## Wiring (picture: tb6612_wiring.png drawn from the chip; check the board's own labels)

ADBUS0 AIN1, ADBUS1 AIN2, ADBUS2 BIN1, ADBUS3 BIN2. **VCC, STBY, PWMA and PWMB all to 3.3 V**; GNDs common;
VM = bench supply 9.6 V (the board's MT3608 gives 9.4). AO1/AO2 = one winding, BO1/BO2 = the other.
FTDI board: "ADBUS" pads = channel A (skill leakcam-bench-relays section 4).

## Maximum torque (TB6612 / DRV8833 with ISEN to GND: no current regulation)

- Winding current = VM / R. Test motor: 26 ohm per winding -> 0.37 A at 9.6 V (supply showed 330 mA per winding).
  More torque only from a higher VM or a lower-resistance motor, never from software.
- Both windings on (full step, two phase) = full torque; `--wave` = one winding, about 70 %.
- **Microsteps by PWM cost little torque when the gain is high** (no current regulation, each winding clipped at the full
  voltage): the cos/sin drive takes one winding through 0 there, as full steps do at every step. Simulated mean
  pull-out torque at 120 steps/s (`tools/motor_model.py`): full steps 6.63 N.cm, gain 141 % 90 % of it, 200 % 95 %,
  400 % 99 %; the lowest torque inside a step is the same for all (the "29 % less torque" noted here until 2026-12-13
  was that lowest value). Noise on the feeder by microphone (`tools/sound_sweep.py`, the close at 120): full steps
  -43.8 dB, 200 % -58.4, 400 % -52.2. The feeder firmware runs the close that cuts granules at 200 % gain
  (`motor_cut_drive()`, user 2026-12-13: full steps too loud), full steps only on its retries, 120 steps/s (160 and
  240 ring), the cut retry at 50.
- **Choosing a full-step rate by calculation** (user 2026-12-11: not by ear): resonance f0 = 1/2pi sqrt(T_hold x 50 /
  J) (~300 Hz for this motor unloaded, 250-290 loaded); full steps excite it at 1x, 2x and 3x the rate, so pick a rate
  whose multiples miss the band, then the highest torque from the rate table (feeder close: 120).
- More voltage: the DRV8833 is rated to 10.8 V, so VMOT can rise from 9.4 V to about 10.5 V at most (+12 %), never
  the motor's 12 V.
- Torque falls with step rate (inductance + back EMF): ~100 steps/s strong, 200 audibly weaker (user).
  The feeder needs no speed: run slow-ish.
- **Ramps**: start at 20 steps/s and accelerate/decelerate (`--accel 300-600`). Without a ramp a step to
  100 steps/s from rest stalled half way and the motor buzzed; with a 600 steps/s^2 ramp it reached 300 steps/s
  and the user judged the sound better. Slow constant full steps sound harsh and "too low" (user).
- Firmware later: trapezoid ramps on every move, both windings for the push, the same rules.

## Faults met (2026-11-20)

- **Rocks back and forth, never turns, 0 A on one coil**: PWMA was not connected (channel A disabled).
  Test each winding alone (bits 0b0001 / 0b0100) and read the supply current: each must draw V/R.
- **Supply current limit / OCP at 350 mA**: switched the output off as both windings started (0 A, nothing moves).
  Limit 1 A.
- **FTDI missing from lsusb**: `journalctl -k | grep hub_ext_port_status` -> reset xhci (memory
  vmware-usb-connect-prompt); no errors and still missing -> the Mac did not pass it (VMware USB menu, Connect).
- An interrupted script can leave the last pattern latched in the FTDI: send `off`.
- `GpioMpsseController.read()` returns a tuple, not an int.

## The motor: ACT 16HS2405L20 (label in ~/cat-feeder/docs/photos/20261114_194649.jpg)

ACT catalogue: 1.8 deg, 12 V, 0.48 A, 25 ohm (26 measured), **22 mH**, 10 N.cm holding at 0.48 A, rotor 11 g.cm2.
At 9.6 V: 0.37 A, tau = L/R = 0.88 ms, holding 7.7 N.cm both windings / 5.4 one. Torque vs full-step rate
(L/R roll-off + back EMF): 100 steps/s 94 %, 150 91 %, 200 87 %, 300 79 %, 400 71 %. Unloaded resonance ~300 steps/s
(also sub-harmonics ~150 / 100: the rough sound at a constant 100); the gear load lowers it.
**Chosen (user, 2026-11-20, "sounds good"): 100 steps/s, ramp 300 steps/s^2 from 20 = the script default.** Best for torque: 100-150 steps/s (>= 90 %), ramped from 20.** Disc 7.5 : 1 = 1500 steps per disc turn -> 10-15 s.

**V1 with the 30 : 1 train (2026-11-24, user by ear):** feed swing at **184 full steps/s** (183 close second) (`FEED_RATE`, the `feed` default), ramp 600. Half steps lost torque (one winding alone on every other step, no current control); slower (80-160) and faster (220-280, 366) sounded worse.
**Since 2026-12-01 the firmware runs 100 steps/s** (`MOTOR_RATE`, user; 140 first, still resonant by ear): on the assembled V1 with the full top part and
8 microsteps, a microphone sweep 80-300 found 140 the quietest and 184 the only speed with a 2-8 kHz whine (DESIGN.md 10).

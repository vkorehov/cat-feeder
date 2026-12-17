# test003: every BL616 pin at boot and in each state - outputs parked low, inputs as drawn, no back-feed

Status: **pass 2026-11-27: `pins` in the setup firmware (2026-11-25, two fixes) and in the main firmware (2026-11-27: the outputs parked, the unused pins floating inputs off); the meter checks of the reset state: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). From LEAKCAM test033, which passed 2026-10-25: every pin as its table
in 5 states. Low level, on both product firmwares (no test firmware, user 2026-11-25); a meter on each pin's pad or
test point. run.py open; `pins` exists since 2026-11-25 (board_pins.c). Bring-up order 3: before anything drives a motor, a MOSFET or the
boost.

The pins (V1 schematic = git bad6f9c, every sheet's netlist checked 2026-11-25; firmware/bl616_common/board_pins.h):

| Pin (U11) | Net | Goes to | Pull on the board | Expected (both firmwares, every state below) | Meter point |
|---|---|---|---|---|---|
| IO29 (42) | VMOT_EN | U3.4 MT3608 EN, U4.1 DRV8833 nSLEEP | R25 100 k to GND | out low: VMOT = VBAT - D8 | R25, U3.4; VMOT on C6.1 |
| IO30 (43) | VIBRATOR_ON | Q6.1 gate (vibrator low side) | R18 100 k to GND | out low: JB2.1 at VBAT (Q6 off) | R18 |
| IO28 (41) | LEVEL_ON | J2.2 -> J4.2 -> Q5 gate (emitter board) | R15 100 k G-S on the emitter board only | out low: emitters off | J2.2 |
| IO0 (13) | AIN1 | U4.16 | none | out low | U4.16 |
| IO1 (6) | AIN2 | U4.15 | none | out low | U4.15 |
| IO10 (14) | BIN1 | U4.9 | none | out low | U4.9 |
| IO15 (19) | BIN2 | U4.10 | none | out low | U4.10 |
| IO22 (38) | BUZZ | BZ1.1 (piezo, BZ1.2 GND) | none (no DC path) | out low | BZ1.1 |
| IO21 (37) | RED_LED | R26 100 R -> D10 anode, cathode GND | through D10 + R26 (not a pull) | out low, D10 off (the main firmware blinks it: low between blinks, `led off` once added) | R26 |
| IO3 (7) | PGOOD | U1.7 (open drain) | R23 100 k to 3V3_SLEEP | analog in (ACOMP0): 3V3_SLEEP without USB, < 0.2 V with | R23 |
| IO11 (15) | HALL_IN | U2.2 DRV5032FA OUT (push-pull) | none (U2 drives it) | in: 3V3_SLEEP, ~0 V with a magnet | U2.2 |
| IO12 (16) | BAT_SENSE | R16 1 M from BAT, R17 1 M + C1 100 nF to GND | the divider | analog in: BAT / 2 | C1.1 |
| IO27 (39) / IO20 (40) / IO14 (18) / IO13 (17) | LEVEL0..3 | J1.1..4 -> J3.1..4 -> Q1..Q4 collectors, R2/R6/R11/R14 10 k to 3V3_SLEEP on the receiver board | 10 k up, only with the receiver board on | analog in: near 3V3_SLEEP dark (emitters off) | J1.1..4 |
| IO16 (25) / IO17 (24) | XTAL32K in / out | Y3, C112 / C111 20 pF | - | crystal (test008); not driven | - |
| IO2 (45) | AI_BOOT | PR1.4 | R35 100 k to GND | low at every reset (boot from flash) | PR1.4 |
| EN (12) | AI_EN | PR1.5 | R38 100 k to 3V3_SLEEP | high | PR1.5 |
| DP (27) / DM (28) | AI_D_P / AI_D_N | USBC1 D+/D-, PR1.1/.2, D4/D9 ESD | - | USB | - |
| NC pins 4, 5, 8, 10, 11, 21, 23, 29, 30, 32, 34, 35, 44; VDD11 26 | - | unconnected (netlist) | - | the module's own; not used | - |

Not every chip is on an always-on rail: 3V3_SLEEP, VBAT and VMOT (VBAT through L1/D8 when the boost is off) are always
up with a cell or USB, so no BL616 output can back-feed an unpowered part on this board; the parts a pin could wrongly
switch on are the boost + driver (VMOT_EN, AIN/BIN), the vibrator (Q6), the emitters (Q5), the piezo and D10. The
back-feed check is therefore the other way: with the BL616 in reset (EN low, every pad floating) nothing switches on.

## Setup

USB-C 1 to the bench PC (console), the board with its stepper (J5), vibration motor (JB2) and both sensor boards (J1/J2)
as in the product; a multimeter on DC V (the pads in the table's last column, GND at PR1.3). States:
1. **in reset**: PR1.5 held to PR1.3 (EN low) by a wire;
2. **setup firmware, after boot** (`switch_to_setup unused` from main, or right after `make flash`);
3. **main firmware, after boot** (`reboot`);
4. **after a switch** (main -> setup -> main: `switch_to_setup unused`, `switch_to_main now`);
5. **main firmware asleep in HBN** (on the cell, USB-C 1 out: no console; `hbn sleep 120` given just before the relay
   cut is refused on USB power, so the main firmware's own sleep on the cell, test122's state, or `hbn sleep` with the
   VBUS-only relay cut once cable.py has it: tests/README.md Open);
6. **setup firmware asleep in PDS** on the cell (USB-C 1 out).

## Needs

Both firmwares: board_pins_park() and `pins` (bl616_common/board_pins.c, both firmwares; from LEAKCAM's `pt_pins`):
for every GPIO 0-34 the GLB_GPIO_CFGn word decoded (function, ie / oe / pu / pd / drive / smt, output value) and the
pad's level read back (input buffer on for one read), one line per pin, ending with `pins: 35`. Host: a pin table
check like LEAKCAM's pin_check.py (to write with run.py, against this README's table). `slot`, `switch_to_setup`,
`switch_to_main`, `hbn`, `metrics`, `mem`. Bench: cable.py for USB-C 1 out (states 5, 6).

## Steps

1. **Configuration from the code:** a script over board_pins.h / board_pins.c and every `bflb_gpio_init` in both
   firmwares: each pin's function, pull and drive against the table (every output parked by board_pins_park() before
   board_init(); IO3 analog; IO11 input; IO12 and LEVEL0..3 analog; nothing else touched): 0 pins off the table.
2. **In reset (state 1):** with the meter, every output pin's pad: VMOT_EN < 0.1 V (R25), VIBRATOR_ON < 0.1 V (R18),
   LEVEL_ON < 0.1 V (R15, sensor boards on), AIN1/AIN2/BIN1/BIN2/BUZZ/RED_LED recorded (floating: whatever the meter
   reads, it must switch nothing on): **VMOT = VBAT - D8** (boost off), J5's pins floating (no winding current: the
   USB meter at the board's idle), the vibrator still, the emitters dark (the phone camera sees 940 nm: no glow), D10
   off, BZ1 silent. Hold EN low 10 s: nothing changes.
3. **Each firmware after boot (states 2, 3):** `pins` and the meter: every output low (< 0.1 V), every input as the
   table; the pin check script reports 0 pins off. The time from reset to board_pins_park() is not measurable without
   an oscilloscope (bench limit): instead, the meter on VMOT (min/max hold) through 10 resets shows no rise above
   VBAT (the boost never started) and the vibrator never twitches.
4. **After a switch (state 4):** the same as step 3 in both firmwares after each switch.
5. **Asleep (states 5, 6), meter only:** VMOT_EN, VIBRATOR_ON, LEVEL_ON, AIN/BIN, BUZZ, RED_LED all < 0.1 V (the HBN
   sleep re-parks them, hbn_sleep.c enter(); the pins are not held in HBN: their pull-downs and the parts' own inputs
   decide, so the floating ones are recorded); PGOOD at 3V3_SLEEP; HALL_IN at 3V3_SLEEP (U2 still powered and
   sampling).
6. **Inputs read back:** with USB in / out (`usb`), the magnet on / off U2 (`hall`), the cell's voltage (`bat`), the
   beams dark (`level raw 1`): each command agrees with the meter at the pin (PGOOD, HALL_IN, BAT_SENSE, LEVELn).

## Pass

0 pins off the table in every state; in reset and asleep nothing switches on (VMOT = VBAT - D8, no winding current, no
vibration, emitters and D10 dark, no sound); every input reads what the meter reads.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, with the new `pins` command (every GPIO's configuration and pad level). State 2 (setup firmware awake) matches the table. Two firmware faults found and fixed: the Hall input read low at the reset default pin function (now configured as an input), and after a PDS sleep all nine parked outputs were high impedance (now parked again at every wake, setup_sleep.c lp_exit; checked after an unplug / replug).

Main firmware, 2026-11-27 (`pins`): LEVEL_ON (28), VMOT_EN (29) and VIBRATOR_ON (30) outputs parked low
(board_pins_park()), LEVEL0 (27) and the unnamed pins 25, 26, 31-34 with input and output off, no pull.

Open: state 1 (held in reset, by eye), the main firmware's states 4-5, the meter checks (no hand measurements, user 2026-11-27).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | board_pins_park() runs first in main() |
| Test run time | **MISSING** | - | |
| Speed against the top | n/a: a pin check, no rate | skill feeder-test-metrics 3 | |
| Pins off the table per state (reset, setup, main, after switch, HBN, PDS) | **MISSING** | 0 each | `pins` + the check script; the meter in reset and asleep |
| VMOT in reset and over 10 resets (min / max hold, V) | **MISSING** | <= VBAT, no boost start | step 2, 3 |
| Floating outputs in reset / asleep (AIN1, AIN2, BIN1, BIN2, BUZZ, RED_LED; V) | **MISSING** | switch nothing on | step 2, 5 |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB meter: in reset vs running (nothing switched on) |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: no operation; the parked state's cost is the sleep floor (test020) | - | |
| Per day | n/a: as energy (test020) | - | |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | `pins` run once per state: no leak verdict |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `pins` |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell of each firmware (port gone, enumerated, shell) and the switch times of step 4.

## Battery energy

n/a: no operation of its own; what the parked pins cost asleep is test020's floor (and a pin left on would show there).

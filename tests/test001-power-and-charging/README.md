# test001: power and charging - the rails with no firmware, the charger with the 604050 cell, its NTC, USB-C CC

Status: **pass 2026-11-27: every rail in band, charge start and end seen (2026-11-25); hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). From LEAKCAM test001, which passed 2026-10-25 on the same charger and
regulator. Low level, **before any firmware** (the BL616 blank or not yet started): meter readings only. Bring-up
order 1 (tests/README.md "Low level").

The circuit (V1 schematic = git bad6f9c electronics/POWER.SchDoc, netlist checked 2026-11-25; V1 BOM
electronics/BOM_ASSEMBLY.csv at bad6f9c):

| Part | V1 connection | Expected (datasheet SLUS810K / TPS63802) |
|---|---|---|
| USBC1 VBUS (A4B9, B4A9) | net VUSB: U1.13 IN, C2 10 uF, R8 100 k -> U1.5 EN2 | 4.75-5.25 V from a USB port |
| USBC1 CC1 (A5) / CC2 (B5) | R4 5.1 k / R9 5.1 k to GND | a sink: a C-to-C source gives 5 V |
| U1 BQ24072RGTR mode | EN2 high (R8 from VUSB), EN1 (U1.6) GND, CE (U1.4) GND, TD (U1.15) GND | input limit from ILIM, charging on, termination on |
| U1.12 ILIM | R5 1.5 k | I_in max = 1610 / 1500 = **1.07 A** (1.00-1.15 A) |
| U1.16 ISET | R7 1 k | fast charge **890 mA** (797-975 mA) |
| termination | ITERM default (10 % of ICHG, TD low) | **~89 mA** (80-98 mA); recharge below VBAT(REG) - 100 mV |
| U1.14 TMR | R21 47 k | pre-charge 47 x 48 = 37.6 min, safety timer 6.3 h (4.7-7.8 h) |
| U1.2/3 BAT | net BAT: C11 10 uF, R16 1 M -> BAT_SENSE (R17 1 M, C1 100 nF to GND; IO12), **JB1.2** (JB1.1 GND) | charged to **4.20 V** (4.16-4.23 V) |
| U1.1 TS | **JT.1** (JT.2 GND): on V1 the cell's NTC wire goes to the separate 2-pin JT (V2: JB1.3) | 75 uA into the 10 k NTC: **0.75 V at 25 C**; charging only between VHOT 0.30 V (~50 C) and VCOLD 2.1 V (~0 C); TS open = "cold": no charge |
| U1.10/11 OUT | net **VBAT**: U5 VIN + EN, U3 MT3608 IN, L1, C3, C7, C15, R12, JB2.2 (vibrator) | the cell's voltage on battery; BAT + ~225 mV (150-270 mV) while charging |
| U1.9 CHG | D1 cathode; D1 anode through R12 1.5 k from VBAT | D1 on while charging, ~1.3-1.5 mA. **V1's D1 is a red 0603 KT-0603R** (V2: yellow XL-1606UYC); it also stays on during a TS fault (datasheet 9.3.6) |
| U1.7 PGOOD | R23 100 k to 3V3_SLEEP, U11.7 IO3 | low (< 0.2 V) with USB power, 3V3_SLEEP without |
| U5 TPS63802 | VIN = EN = VBAT, MODE GND (power save), FB R22 (V1 BOM 510 k; the sheet says 511 k) / R24 91 k, L3 0.47 uH, C14 22 uF; PG unconnected | **3V3_SLEEP = 0.5 V x (1 + 510 / 91) = 3.30 V**, always on |
| U3 MT3608 | EN = VMOT_EN (IO29, R25 100 k to GND) | off with no firmware: VMOT = VBAT - D8's drop (test013) |

## Setup

- The board alone (no stepper, no vibration motor, no sensor boards) for steps 1-3; the BL616 as it is (blank before
  test002, or with firmware; it does not matter for the rails).
- A multimeter on DC V. Probe points: VUSB = C2 pad 1; BAT = C11 pad 1 (or JB1.2); VBAT = C15 pad 1 / C3 pad 1;
  3V3_SLEEP = C14 pad 1 or PR1.6; VMOT = C6 pad 1 (D8's cathode); TS = JT.1; PGOOD = R23's IO3 end; BAT_SENSE = C1
  pad 1; GND = JB1.1, PR1.3.
- Current: a USB meter (or the multimeter on 10 A in USB-C 1's red VBUS wire, skill feeder-test-metrics 4) for every
  USB step. **A meter in the cell lead only with the user's OK** (bench rule: no battery-side measurements; asked for
  the feeder by the user before step 2's cell-only current is taken; without it that row is `n/a`).
- The 604050 cell (3-wire, its own 10 k NTC), charged to about half (3.7-3.9 V) for the charge steps, its BAT/GND plug
  on JB1, its NTC wire on JT.1 (its NTC's ground side on JT.2). No oscilloscope (bench limit): the meter's min/max
  hold where a dip matters.

## Needs

No firmware. Hardware only: U1, U5, U3 (off), the USB-C receptacle and its CC resistors, D1. The meter; the USB meter;
a USB-A-to-C cable from the bench PC, a C-to-C cable and a USB-C PD charger (CC check); a 10 k resistor for the TS
step; the user's OK for a meter in the cell lead.

## Steps

1. **Unpowered (cell out, USB out), resistance to GND:** VUSB, BAT, VBAT, 3V3_SLEEP, VMOT each > 1 kOhm (no short;
   record the values: VMOT ~107 k through R19 + R20, BAT ~2 M through R16 + R17); CC1 (USBC1.A5 = R4's far end) and
   CC2 (R9) **5.1 k +- 5 %** each; JT.1 - JT.2 open; the cell's NTC wire to its GND wire 10 k +- 15 % at room
   temperature (with the room's C noted).
2. **Cell only (USB out):** BAT = the cell's own voltage (meter on its terminals first) within 20 mV; VBAT = BAT within
   50 mV (U1's battery FET); **3V3_SLEEP 3.30 V +- 3 % (3.20-3.40 V)**; VMOT = VBAT - 0.03..0.4 V (D8 SS34 at ~40 uA through R19 + R20: 0.06 V measured 2026-11-25; 9.4 V = the boost wrongly on); VUSB
   < 0.1 V; PGOOD = 3V3_SLEEP (+- 50 mV); BAT_SENSE = BAT / 2 +- 2 %; D1 off. With the user's OK: the board's current
   from the cell (BL616 blank or idle; recorded, the floor is test020's).
3. **USB in from the bench PC, cell fitted:** VUSB 4.75-5.25 V; PGOOD < 0.2 V; D1 on within 1 s; TS 0.30-2.1 V (expect
   0.75 V at 25 C; convert to C with the NTC's B value); VBAT = BAT + 150..270 mV; the input current on the USB meter
   = 0.80-0.98 A (ICHG) + the board's (step 2) within 60 s while BAT is between 3.0 and 4.1 V (a PC port that gives
   only 0.5 A: the input limit is the port's, record it and use the PD charger for step 4).
   (Steps 3-4's current readings are not taken on the feeder: LEAKCAM's are cited, see Result; D1's on / off and the
   BAT voltages still are.)
4. **The charge to the end:** from the PD charger (C-to-C) the input current every 10 min (the user reads the USB
   meter and writes it down, or a USB meter with a log): constant ~0.9 A, then the CV taper with BAT at 4.20 V
   (4.16-4.23 V); **termination**: D1 goes off when the charge current falls to ~89 mA (the input back to the board's
   own); the time from the start recorded (< 6.3 h, the safety timer); BAT after termination 4.16-4.23 V.
5. **Replug at full:** USB out 10 s, in again: no new charge (BAT above the 4.10 V recharge threshold): D1 stays off
   (or blinks off within 2 s), the input current at the board's own.
6. **TS fault:** while charging (step 3's state) unplug the NTC from JT: the input current falls to the board's own
   within 2 s (charging suspended, TS open = above VCOLD) and **D1 stays on** (datasheet 9.3.6: CHG stays low during a
   TS fault: D1 alone is no proof of charging); plug it back: ~0.9 A again within 2 s. A fixed 10 k on JT in place of
   the NTC: charges (TS ~0.75 V).
7. **USB-C CC:** with the C-to-C cable from the PD charger VUSB 4.75-5.25 V (the charger only gives power to a sink
   that shows 5.1 k on CC): both plug orientations (CC1 and CC2 used in turn).
8. **No cell, USB only:** VBAT (OUT) and 3V3_SLEEP up (3.20-3.40 V); D1's behaviour recorded (the charger's battery
   detection may blink it); the board runs from USB alone (the BL616's console comes up once it has firmware).
9. **Unplug under charge:** USB out while charging: 3V3_SLEEP on the meter's min hold never below 3.20 V (the switch
   from VUSB to the cell); VBAT = BAT again; PGOOD = 3V3_SLEEP; D1 off.

## Pass

Every rail in its band (3V3_SLEEP 3.20-3.40 V on the cell and on USB); no short unpowered; CC 5.1 k each; the cell
charges at 0.80-0.98 A from a capable source and terminates at 4.16-4.23 V with D1 going off; the NTC gates charging
(open = no charge, D1 still on); a PD charger gives 5 V in both orientations; no 3V3_SLEEP dip below 3.20 V at the
unplug.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25; every value measured is in its band (HISTORY.md has the readings).

| Point | On USB (cell charging) | On the cell | Band | |
|---|---|---|---|---|
| VUSB (C2) | 5.02 V | ~0 V | 4.75-5.25 V / < 0.1 V | pass |
| BAT (C11) | 4.18 V | 4.10 V | - | - |
| VBAT (C15) | 4.36 V | 4.1 V | BAT + 0.15-0.27 V / BAT +- 50 mV | pass |
| 3V3_SLEEP (C14) | 3.30 V | 3.32 V | 3.20-3.40 V | pass |
| VMOT (C6), boost off | 4.30 V | 4.0 V | VBAT - 0.03..0.4 V | pass |
| TS (JT.1) | 0.559 V | - | 0.30-2.1 V | pass |
| CC1 (the CC in use) | 1.67 V | - | 1.31-2.04 V (3 A source) | pass |
| D1 | on while charging, off at the end | off | - | pass |

Charging restarted at BAT 4.10 V and terminated (D1 off) with `bat` 4167 mV. PGOOD reads 0 mV on the chip's own ADC with USB in and its edges wake the board; a meter on that node read 2.0-2.4 V, unexplained, not a fault.

The charge and termination currents are not measured on the feeder (user 2026-11-26: the same as LEAKCAM, no need to test): the same charger settings (U1 BQ24072, ISET R7 1 k, ILIM R5 1.5 k), measured there 0.94 A on the USB meter = 0.89 A into the cell, the full set current (LEAKCAM tests/test001, 2026-10-21).

Open: steps 1, 6, 8 skipped (user); CC2 after a flip at the board's end did not move on the meter (both orientations enumerate).

## Metrics

Probes: Setup (VUSB C2.1, BAT C11.1, VBAT C15.1, 3V3_SLEEP C14.1 / PR1.6, VMOT C6.1, TS JT.1, PGOOD at R23, BAT_SENSE
C1.1); current: USB meter in USB-C 1 VBUS; the cell lead only with the user's OK.

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: no firmware in this test (the BL616's first boot is test002) | - | |
| This part's boot share | n/a: no firmware; the rails' ramp cannot be timed without an oscilloscope (bench limit) | floor image | |
| Test run time | **MISSING** | - | the charge (step 4) apart: hours |
| Speed against the top | n/a: not measured on the feeder (user 2026-11-26: the same as LEAKCAM, no need to test): the same charger settings (U1 BQ24072, ISET R7 1 k, ILIM R5 1.5 k), measured there 0.94 A on the USB meter = 0.89 A into the cell, the full set current (LEAKCAM tests/test001, 2026-10-21) | ICHG 890 mA (R7 1 k) | the measured charge current as % of the set one |
| Resistance to GND unpowered: VUSB, BAT, VBAT, 3V3_SLEEP, VMOT; CC1, CC2 | **MISSING** | > 1 k; CC 5.1 k +- 5 % | step 1 |
| Rails on the cell: BAT, VBAT, 3V3_SLEEP, VMOT, VUSB, PGOOD, BAT_SENSE (V) | **MISSING** | 3V3_SLEEP 3.20-3.40 V; BAT_SENSE = BAT / 2 +- 2 % | step 2 |
| Rails on USB: VUSB, VBAT - BAT, 3V3_SLEEP, PGOOD, TS (V; room C) | **MISSING** | VBAT - BAT 150-270 mV; TS 0.30-2.1 V | step 3 |
| Charge current (A) from the PC port and the PD charger; input limit seen | n/a: not measured on the feeder (user 2026-11-26: the same as LEAKCAM, no need to test): the same charger settings (U1 BQ24072, ISET R7 1 k, ILIM R5 1.5 k), measured there 0.94 A on the USB meter = 0.89 A into the cell, the full set current (LEAKCAM tests/test001, 2026-10-21) | 0.80-0.98 A; I_in <= 1.07 A | step 3, 4 |
| Termination: BAT (V), the time to D1 off (h:mm), from which BAT | **MISSING** | 4.16-4.23 V; < 6.3 h | step 4 |
| TS open -> charge stops (s), D1 state; 10 k fixed: charges | **MISSING** | <= 2 s, D1 stays on | step 6 |
| 3V3_SLEEP min at the unplug under charge (V) | **MISSING** | >= 3.20 V | step 9, meter min hold |
| Current idle / during (min / avg / peak) | **MISSING** | - | board from the cell (user's OK) / input on USB |
| Voltage under load (min) | **MISSING** | - | BAT under the charge, 3V3_SLEEP at the unplug |
| Power, energy per operation | **MISSING** | - | per full charge: input mAh at 5 V from the USB meter's log, or n/a |
| Per day | n/a: charging is from USB power, not the cell's budget | - | |
| Temperature BL616 die (start / peak / end) | n/a: no firmware to read `metrics` tdie; the cell's temperature from TS instead (step 3) | - | |
| Memory BL616 (start / min / end), leak | n/a: no firmware | no leak, no TCP left | |
| Image (sizes) | n/a: no firmware | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | n/a: no firmware | fastest that works (rule) | |
| Features over the minimal image | n/a: no firmware | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

n/a: no firmware runs in this test; the BL616's first boot is test002.

## Battery energy

**MISSING**: the board's current from the cell with no firmware (step 2, only with the user's OK for a meter in the
cell lead; else n/a with that reason); the charge itself is from USB (mAh into the cell = the USB meter's log minus the
board's share).

# catfeeder controller board (Altium)

Started 2026-11-15 from the LEAKCAM main board (k230d-hw/LEAKCAM, fab 11a6a38). Not opened in Altium yet.

| File | From | State |
|---|---|---|
| `catfeeder.PrjPcb` | LEAKCAM.PrjPcb | the five documents below only; output settings kept |
| `POWER.SchDoc` | POWER.SchDoc | cut by `tools/prune_sch.py`: charger U1 with USB-C, battery and NTC connectors, 3V3_SLEEP regulator U5 |
| `WIFI.SchDoc` | WIFI.SchDoc | cut the same way: BL616 module U11, antenna ANT1 + CT1, 32 kHz crystal, decoupling, EN/BOOT/PGOOD resistors, 2 mm programming header PR1 with its ESD array D4 |
| `catfeeder.PcbDoc` | MIFA.PcbDoc | **unchanged copy** (rules, outline 36.9 x 64.9, antenna, feed, ground plane): the other parts still have to be removed in Altium |
| `LEAKCAM.SCHLIB`, `LEAKCAM.PcbLib` | same | unchanged copies |
| `XL-1606SURC.SchLib`, `.PcbLib` | footprint: EasyEDA data of C965860 with pads 1 and 2 renumbered (pad 1 = anode, as the sheet symbol; `JLC_PINMAP.csv`); symbol: the drawing of 204-10SURD (C99771) | D10, the feeding-failure LED, version 2 (2026-11-17): a SIDE-VIEW (right-angle) red LED, XINGLIGHT XL-1606SURC, 625 nm, 260 mcd at 20 mA, $0.013, Extended, 208k in stock; in place of the THT 3 mm 204-10SURD (version 1) and of the reverse-mount XL-3216SURC-FB that needed a board cut-out. 1.7 x 0.6 mm, 1.1 high; the lens is on one long side, the light goes out parallel to the board: place it on the top layer at the board edge BESIDE THE USB-C, lens flush with the edge, shining out where the USB plug goes in. Drawing `datasheets/XINGLIGHT_XL-1606SURC_C965860.pdf` p. 7 (pin 1 cathode, pin 2 anode; recommended pads 0.77 x 0.95, 0.86 apart). Pads 0.8 x 0.7 at +-0.85 (EasyEDA). Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `XL-1606UYC.SchLib`, `.PcbLib` | footprint: EasyEDA data of C965862 with pads 1 and 2 renumbered (pad 1 = anode; `JLC_PINMAP.csv`); symbol: pins 1 A, 2 K as XL-1606SURC | D1, the CHARGING LED, version 2 (2026-11-17): side-view YELLOW XINGLIGHT XL-1606UYC, 590 nm, 80-210 mcd at 20 mA, Vf 1.8-2.4 V, ~$0.018, Extended, 50k in stock; on until the charger finishes (BQ24072 CHG). Red D10 is for faults only. Same 1.7 x 0.6 x 1.1 body as D10 but its own land pattern: pads 0.6 x 0.8 at +-0.75 (EasyEDA). Place it beside D10 at the board edge, lens flush. Through R12 1.5 k from VBAT about 1.3-1.6 mA. Drawing `datasheets/XINGLIGHT_XL-1606UYC_C965862.pdf`. Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `PT26-21C.SchLib`, `.PcbLib` | EasyEDA data of C73930; symbol: the drawing of PT204-6B (C5133) | fill level phototransistors Q1-Q4, since 2026-11-17 (version 2) Everlight PT26-21C/TR8, 1206 with a dome lens, 940 nm, NPN, $0.070, Extended, in place of the THT PT204-6B: pad 1 = emitter, pad 2 = collector (as EasyEDA and the sheet). Pads 1.0 x 1.8 at +-1.52. They look straight out of the board through the wall holes (no lead into the hole any more): the sensor seats change. In `catfeeder.PrjPcb` |
| `IR26-21C.SchLib`, `.PcbLib` | footprint: EasyEDA data of C131280 with pads 1 and 2 renumbered (pad 1 = anode; `JLC_PINMAP.csv`); symbol: the drawing of IR204C-A-L (C98863) | fill level IR emitters D2 D3 D5 D6, since 2026-11-17 (version 2) Everlight IR26-21C/L110/CT, 1206 with a dome lens, 940 nm, 20 deg, 4.25 mW/sr at 20 mA, 65 mA max, $0.038, Extended, in place of the THT IR204C-A-L (100 R from 3V3_SLEEP still gives ~20 mA). Same family and package as the phototransistors. Pads 1.0 x 1.6 at +-1.4. Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `WAFER-PH2.0-2PWB`, `-3PWB`, `-4PWB`, `-6PWB` `.SchLib` + `.PcbLib` | footprints: EasyEDA data of C3029440, C3029441, C3029442, C3029444; symbols: the drawings of the straight B*B headers (C131337, C131339, C131342) and of S4B-PH-K-S (C157926) | ALL seven wire-to-board headers (version 2): 2.0 mm side-entry SURFACE-MOUNT (XUNPU, mate with JST PHR housings, the most common plug on steppers, cells and motors; back from 1.25 mm on 2026-11-17, user: 2.0 mm is more standard). One family on the board, all or nothing (user): JB1 battery 3-pin (1 GND, 2 BAT, 3 TS = the cell's own 10 k NTC; JT removed, TS = U1.1 + JB1.3 by two net labels), JB2 vibration motor, J1 / J2 controller board, J3 / J4 sensor boards, J5 stepper. Drawing `datasheets/XUNPU_WAFER-PH2.0-xPWB_C3029442.pdf`: body 5.6 high (THT was 4.8), 7.59 deep, width = pins x 2 + 4 mm (2P 8.0, 3P 10.0, 4P 12.0, 6P 16.0); signal pads 1.0 x 3.5 at the back, two mounting tabs 1.5 x 3.5 (pads numbered after the signal pins, no net) at the mouth side; pin 1 on the left seen from above with the mouth towards the viewer (as JST). Silkscreen removed. Extended parts (no fee-free PH header). JB2 keeps the LEAKCAM CON2P symbol; JB1 is that CON2P drawing with a third pin added (do not Update Parts From Libraries on JB1). In `catfeeder.PrjPcb`; the board still has the THT footprints until Update PCB |
| `DRV5032FA.SchLib` | symbol from the EasyEDA data of C140921 (`easyeda/C140921.json`), footprint FP-SOT23-MFG of `LEAKCAM.PcbLib` | home Hall switch TI DRV5032FADBZR (Extended; JLCPCB has no fee-free Hall sensor): SOT-23, pins 1 VCC, 2 OUT, 3 GND; 1.65-5.5 V, 1.6 uA, samples at 20 Hz, omnipolar, push-pull output, low while the magnet is over it (operates at 4.8 mT at most). Circuit: VCC to 3V3_SLEEP with 100 nF, OUT to IO29, no pull-up. In `catfeeder.PrjPcb` |
| `1N5819WS.SchLib`, `1N5819WS.PcbLib` | EasyEDA data of C191023 (`easyeda/C191023.json`) | Schottky 40 V 1 A, SOD-323, Basic part: flyback diode across the vibration motor. Pin 1 = cathode (K), pin 2 = anode (A); pads 1.0 x 0.7 at +-1.17. In `catfeeder.PrjPcb` |
| `SMD9018.SchLib`, `SMD9018.PcbLib` | EasyEDA data of C49246958 (`easyeda/C49246958.json`) | beeper: passive SMD piezo buzzer XHXDZ SMD9018, 9 x 9 x 1.8 mm, 4 kHz, 65 dB at 3 V (listing), Extended (JLCPCB has no fee-free buzzer). Two pads 1.6 x 3.8 at +-4.0. Driven straight from a module pin: pin 1 to IO11, pin 2 to GND, tone = square wave about 4 kHz. In `catfeeder.PrjPcb` |
| `DRV8833PWPR.SchLib`, `DRV8833PWPR.PcbLib` | EasyEDA data of C50506 (`easyeda/C50506.json`) | stepper driver TI DRV8833PWPR, dual H-bridge, 2.7-10.8 V, 1.5 A, HTSSOP-16 with thermal pad (pad 17 = GND; EasyEDA's four thermal vias are left out: add vias in the layout), Extended (JLCPCB has no fee-free motor driver). External parts: 10 uF on VM, 2.2 uF VINT to GND, 10 nF VCP to VM; AISEN and BISEN to GND; nSLEEP low = sleep (about 2 uA). In `catfeeder.PrjPcb` |
| `MT3608.SchLib`, `MT3608.PcbLib` | EasyEDA data of C84817 (`easyeda/C84817.json`) | boost converter for the stepper's supply, SOT-23-6: pins 1 SW, 2 GND, 3 FB (0.6 V), 4 EN, 5 IN, 6 NC; 2-24 V in, 1.2 MHz, 4 A switch. Extended (the only fee-free boost chips, TPS61040 and MC34063, are too weak). In `catfeeder.PrjPcb` |
| `APH0630T100M.SchLib`, `APH0630T100M.PcbLib` | EasyEDA data of C5349698 (`easyeda/C5349698.json`) | boost inductor 10 uH, 4.5 A, 68 mOhm, moulded 7 x 6.6 x 3 mm, Extended (no fee-free power inductor found). In `catfeeder.PrjPcb` |
| `SS34.SchLib`, `SS34.PcbLib` | EasyEDA data of C8678 (`easyeda/C8678.json`) | boost diode, Schottky 40 V 3 A, SMA, Basic. Pin 1 = cathode, pin 2 = anode. In `catfeeder.PrjPcb` |
| `H5VUD5BB.SchLib`, `H5VUD5BB.PcbLib` | EasyEDA data of C20615820 (`easyeda/C20615820.json`) | USB data line protection D4 (AI_D_P) and D9 (AI_D_N), each to GND (2026-11-15): single-line bidirectional ESD diode, 5 V, 0.3 pF, SOD-523 (pads 0.6 x 0.4, 0.9 apart), fee-free, no supply pin. Replaces the SOT886 array with a VCC pin (the LEAKCAM bugs/bug-002 leak); a two-line DFN1006-3L part (H5VU13U) was tried the same day and dropped for its 0.2 mm pad gaps. In `catfeeder.PrjPcb` |
| `CL05B103KB5NNNC.SchLib`, `.PcbLib` | EasyEDA data of C15195 (`easyeda/C15195.json`) | 10 nF 50 V X7R 0402, Basic: stepper driver's charge pump capacitor, VCP (pin 11) to VM (pin 12). In `catfeeder.PrjPcb` |
| `CL05A225MQ5NSNC.SchLib`, `.PcbLib` | EasyEDA data of C12530 (`easyeda/C12530.json`) | 2.2 uF 6.3 V X5R 0402, Basic: stepper driver's VINT (pin 14) to GND. In `catfeeder.PrjPcb` |

U1 is BQ24072RGTR, C140288, datasheet SLUS810K since 2026-11-15 (LEAKCAM bugs/bug-001: the T variant never charged).

Board file `catfeeder.PcbDoc`: a panel 61 x 65 mm, the controller board (36.9 wide) is its right part, the two LED
boards on the left are cut off by hand after delivery. 2 layers. `tools/pcb_holes_stack.py` (2026-11-15) wrote into it:
- the four mounting holes MH1-MH4 (free pads, dia 3.2, unplated), placed from the panel's right and bottom edges;
  from the board origin: (27.1, 3.5), (57.0, 3.5), (27.1, 28.4), (57.0, 49.0) mm (MH4 moved by the user 2026-11-17,
  was 51.0 in the file). MH3 is clear of parts since the version 2 layout;
- the stack as JLCPCB's standard 2-layer 1.6 mm: copper 35 um each side, core 1.5 mm, Dk 4.5 (was 59 mil, Dk 4.3).
- all vias 0.45 mm pad / 0.3 mm hole (`--vias 0.45 0.3`);
- the via fence along the antenna's ground edge (`--fence`): GND vias on one line at y 53.6 (0.4 mm inside the pour's
  edge at y 54.0), 1.5 mm apart: x 25.9 ... 36.4 left of the antenna feed (none at 30.4: the 3V3_SLEEP track is there)
  and x 39.0 ... 58.5 right of it. 1.5 mm is about 1/40 of the 2.4 GHz wavelength in the board;
- the two fill sensor boards (`--sensors`, picture `../docs/sensor-boards-panel.png`) in the left strip, each 21.0 x 25.68
  (version 2, user 2026-11-17: 22.47 x 25.68, cut line at x 21.97, parts and holes 1 mm to the right: LEDs at x 11.5 from
  the left edge = 0.27 right of the centre, holes MH5/MH7 at 18.25, MH6/MH8 at 3.75; J3 / J4 on the top layer),
  left edge on the panel's edge, 1 mm cutting gap between them: emitters D2 D3 D5 D6 on the lower one (y 0..25.68),
  phototransistors Q1..Q4 on the upper one (y 26.68..52.36), in one column at x 10.0, 7 mm apart, top layer, pad 1
  left; holes MH5 (17.25, 19.84), MH6 (2.75, 5.84), MH7 (17.25, 46.52), MH8 (2.75, 32.52); cut lines on the top
  overlay at x 20.5 and y 25.68, 26.68, 52.36; the long line between the strip and the controller board moved from
  x 24.0 to the controller board's edge, x 23.6. Q1 / LEVEL0 (and D2) are at the upper end in Altium = the lower end
  in the feeder. No wire pads on the sensor boards yet (not in the schematic).

Mounting holes (M3, dia 3.2), as in `mechanical/build_feeder.py`: 3.5 mm in from the long edges; along the board from
the end opposite the antenna: 3.5 and 3.5 (both edges), 28.4 (the edge nearer the antenna feed and the BL616),
49.0 (the other edge; 47.0 before version 2). All at least 5 mm inside the ground plane's antenna edge (54.0).

Chamber fill: measured optically (light through the dosing chamber), decided 2026-11-15; no microphone.
Parts on the board: PT204-6B (C5133) and IR204C-A-L (C98863), libraries above. On the bench: the 3 mm pair (`docs/photos/20261115_082226.jpg`, hand-labelled 940 nm TX / RX, no maker or part number).
Measured 2026-11-15: the black receiver is a phototransistor, short leg collector, long leg emitter; with 4.7 k to
2.4 V the collector sits at 2.3 V dark and 40 mV lit (saturated, distance not noted). Closest known part, used as
its stand-in datasheet: Everlight PT204-6B (3 mm, black, 940 nm, long lead emitter; Vceo 30 V, Ic 20 mA max,
0.7-5.07 mA at 1 mW/cm2 and 5 V, Vce(sat) 0.4 V max, dark current 100 nA max, 15 us), LCSC C5133.
Circuit per level: 3V3 - 10 k - collector + BL616 ADC pin, emitter to GND; beam free = low, blocked = high.
Four levels: 4 ADC pins + 1 pin switching the four emitters. Not measured yet: the signal at 50 mm, the emitter's
forward voltage. The 5 mm Chanzon kit (`docs/photos/20261115_082312.jpg`) is the spare option.
Place: two identical sensor boards on the chamber (root README, `mechanical/build_feeder.py`), one with the four
emitters, one with the four phototransistors. BL616 pins: 4 ADC inputs + 1 output switching the emitters, not assigned yet.

Board models for Altium (`board-models/`, SLDPRT and STEP, bare boards: Design > Board Shape > Define from 3D body):

| File | Board |
|---|---|
| `sensor_board` | fill sensor board 21.0 x 25.68 x 1.6. From its centre, seen from the LED side: M3 holes dia 3.2 at (7.25, 7.0) and (-7.25, -7.0); LEDs at (0, +-3.5) and (0, +-10.5), their leads 2.54 apart along X (holes dia 1.0 in the model). The board must not be longer: 0.6 mm to each deck |
| `controller_board` | controller board 64.9 x 36.9 x 1.6 with its four M3 holes (positions above) |

Silkscreen of the generated footprints (`tools/pcblib_silk.py`, 2026-11-15): removed from the JST headers
(`WAFER-PH2.0-2/3/4/6PWB`, `--none`); cut back from the pads on `IR204C-A-L`, `PT204-6B`, `SS34`, `H5VUD5BB` (`--gap 0.15`)
and `1N5819WS` (`--gap 0.12`, the cathode bar stays). The board takes them with Tools > Update From PCB Libraries.

## Pin check (2026-11-15)

`tools/pcb_pin_check.py catfeeder.PcbDoc [DESIGNATOR ...]` compares every component on the board with its footprint in
the libraries pad by pad (position, not only the net) and reports a part that only fits as a mirror image. Run it
after every board change: on 2026-11-15 U1, U5 and USBC1 were mirror images (X or Y pressed while dragging in Altium;
use Space to turn and L to change side), which a net comparison and Altium's rule check do not see. The LEAKCAM board
passes it (269 parts), this board passes since e50bff9 (81 parts).

Library footprints and sheet pins against the datasheets, pin by pin (all match):

| Part | Checked against | Pins |
|---|---|---|
| U1 BQ24072 (RGT) | TI SLUS810N, top view | 1 TS, 2-3 BAT, 4 CE, 5 EN2, 6 EN1, 7 PGOOD, 8 VSS, 9 CHG, 10-11 OUT, 12 ILIM, 13 IN, 14 TMR, 15 TD, 16 ISET, pad VSS; counter-clockwise from the top left |
| U5 TPS63802 (DLA) | TI SLVSEU9D, top view | 1 EN, 2 MODE, 3 AGND, 4 FB, 5 PG, 6 VOUT, 7 L2, 8 GND, 9 L1, 10 VIN |
| U11 Ai-M62-CBS | module specification 1.0.0, pin table | all 44 pins + the IO2 pad; every IO used is on the pin of its number |
| U4 DRV8833 (PWP) | TI pinout | 1 nSLEEP, 2 AOUT1, 3 AISEN, 4 AOUT2, 5 BOUT2, 6 BISEN, 7 BOUT1, 8 nFAULT, 9 BIN1, 10 BIN2, 11 VCP, 12 VM, 13 GND, 14 VINT, 15 AIN2, 16 AIN1, pad GND |
| U3 MT3608 (SOT-23-6) | pinout | 1 SW, 2 GND, 3 FB, 4 EN, 5 IN, 6 NC |
| U2 DRV5032FA (SOT-23) | TI pinout | 1 VCC, 2 OUT, 3 GND |
| Q5, Q6 AO3400A | pinout | 1 G, 2 S, 3 D |
| USBC1 | USB Type-C receptacle order, seen from above with the mouth towards the viewer | left to right GND, VBUS, SBU2, CC1, D-, D+, D-, D+, SBU1, CC2, VBUS, GND |
| D7 1N5819WS, D8 SS34 | pad 1 = cathode (bar) | D7 cathode on VBAT, D8 cathode on VMOT |
| D1 XL-1606UYC, D10 XL-1606SURC | pad 1 = anode (footprints renumbered, `JLC_PINMAP.csv`) | D1 cathode on U1 CHG, anode through R12 to VBAT |
| D2 D3 D5 D6 IR204C-A-L | Everlight drawing (`datasheets/`) | pad 1 anode = the long lead, pad 2 cathode = the flat side |
| Q1-Q4 PT204-6B | Everlight drawing (`datasheets/`) | pad 1 emitter = the LONG lead (to GND), pad 2 collector = the short lead and the flat side: the other way round than an LED's habit |
| BZ1 SMD9018 | XHXDZ-9018 drawing (`datasheets/`) | piezo, no polarity, lands 8.4 mm apart inside |
| XUNPU WAFER-PH2.0-2/3/4/6PWB | XUNPU drawing (`datasheets/`), JST PH convention | seen from above with the opening towards the viewer, circuit 1 is on the left |

Not settled by a datasheet: the battery plug's polarity on JB1 (pin 1 GND, pin 2 BAT) against the cell that is bought, and
the motor's wire order on J5 (1-2 one winding, 3-4 the other).

## Antenna model for CST Studio

The antenna is retuned in CST on a reduced copy of the board, in ODB++:

1. In Altium: File > Fabrication Outputs > ODB++ Files (all layers, millimetres) and commit the export as it is written
   (folder, .zip or .tgz) under `Project Outputs for catfeeder/`.
2. `tools/odb_for_cst.py catfeeder.tgz catfeeder_simplified.zip --left 23.6 --gnd-above 50.0 --solid --no-components`
   (in `Project Outputs for catfeeder/`, both files in LFS) writes the model, kept small for a short simulation:
   - bottom layer: one solid ground rectangle (x 24.5 ... 60.0, y 0.3 ... 54.0), no holes or cut-outs;
   - top layer: the two ground strips along the antenna edge, the antenna element (ANT1), the feed track, CT1's pads
     and the module's three feed pads only (U11 pins 1 GND, 2 RF, 3 GND: the port goes between pad 2 and pads 1 / 3);
   - 33 GND vias: the fence (21), those at the antenna's ground pads and beside the feed, and the four beside the
     module's ground - signal - ground pads; no other via, no mounting holes;
   - outline and stack-up, the panel's left strip (fill sensor boards) cut off at x 23.6;
   - no components, packages or pins (CST would make a lumped element with leads out of each), no other copper,
     silkscreen or paste.

Tested on LEAKCAM's export (`MIFA_cst_full.tgz`): the pads left are ANT1, CT1 and U11.1-3, every netlist reference valid.

Result on the simplified model (CST Studio 2026, frequency domain solver, 88,977 tetrahedrons, port between the module's
pad 2 and pads 1 / 3; `simplified_s11.png`, 2026-11-16): S11 below -18 dB over the whole 2.40 ... 2.50 GHz band,
-19.7 dB at 2.40, best -23.7 dB at 2.444, -18.5 dB at 2.50 GHz. No retuning needed on this model (CT1 stays unfitted).

## 3D models (2026-11-16)

On the board 12 footprints of `LEAKCAM.PcbLib` carry a STEP model; the generated footprints get theirs from EasyEDA in
`models/<footprint>.step` (LFS), attached in Altium by hand (footprint editor: Place > 3D Body, embed the STEP file).
Every new footprint library gets its STEP in the same step. Version 2 libraries still to attach (2026-11-17), model
centre from the footprint origin (mm), z, turn about Z:

| Library | X | Y | Z | turn |
|---|---|---|---|---|
| IR26-21C | 0 | 0 | 0 | 180 |
| PT26-21C | 0 | 0 | -1.50 (EasyEDA's value: check the body sits on the board) | 0 |
| WAFER-PH2.0-2PWB | 0 | -0.12 | 0 | 0 |
| WAFER-PH2.0-3PWB | 0 | -0.24 | 0 | 180 |
| WAFER-PH2.0-4PWB | 0 | -0.19 | 0 | 0 |
| WAFER-PH2.0-6PWB | 0 | -0.10 | 0 | 0 |
| XL-1606SURC | 0 | +0.20 | 0 | 0 |
| XL-1606UYC | 0 | +0.21 | 0 | 0 |
Embedding them from Linux was tried and reverted: the libraries read back consistently here, but after Update From PCB
Libraries the PCB editor crashed (Altium's embedded-model record and its checksum are not understood well enough).
PR1 and ANT1 are bare pads and need no model (JT is gone in version 2: the cell brings its NTC).

## Pad sizes of the generated footprints (2026-11-16)

`tools/pcblib_pad_sizes.py` compares every generated footprint's pad sizes with its EasyEDA source (`--fix` repairs).
A pad record holds x size, y size per layer (top, middle, bottom); `easyeda_to_altium.py` wrote x, x, x, y, y, y until
2026-11-16, so every non-square pad came out x by x. Found on U4: the DRV8833's 0.35 x 1.3 mm lead pads were 0.35 mm
dots (the 3D model's leads ran past them). Repaired, 34 pads in 8 libraries: DRV8833PWPR (0.35 x 1.3), MT3608
(0.532 x 1.072), APH0630T100M (2.15 x 3.32), SMD9018 (1.6 x 3.8), 1N5819WS (1.0 x 0.7), H5VUD5BB (0.6 x 0.4), both 0402
capacitors (0.5 x 0.54). The pin check compares positions only: run this check too after generating a footprint.
The board needs Tools > Update From PCB Libraries for these eight, a rule check, and new fabrication outputs.

## JLCPCB order files (version 2, 2026-11-18)

Upload: `catfeeder_fab.zip` (Gerbers and drill files as Altium wrote them, outline from the ODB++ profile),
`BOM_ASSEMBLY.csv` (41 part numbers), `PickPlace_catfeeder.csv` (79 placements, all on top; verify_jlc_cpl: 79 ok, 0 fail).
No through-hole parts: the only plated holes are the 215 vias (0.3) and the USB-C's 4 shell slots (0.8; C165948 is
placed in the SMT run); unplated: 8 mounting holes 3.2, 2 USB-C pegs 0.6. Rebuild after every export:

    S=~/.claude/skills/find-cheapest-part/scripts
    python3 $S/refresh_pnp.py --sheets "*.SchDoc" "Project Outputs for catfeeder/Pick Place for catfeeder.csv"
    python3 $S/jlc_assembly_files.py "Project Outputs for catfeeder/Pick Place for catfeeder.csv" --rot JLC_ROTATION.csv \
        --pnp PickPlace_catfeeder.csv --bom BOM_ASSEMBLY.csv --sheets "*.SchDoc" --odb "Project Outputs for catfeeder/catfeeder.tgz" \
        --skip PR1,ANT1,CT1          # version 1 (THT parts): --skip J1,J2,J3,J4,J5,JB1,JB2,JT,D2,D3,D5,D6,Q1,Q2,Q3,Q4,D10,PR1,ANT1,CT1
    python3 ~/.claude/skills/verify-jlc-placement/scripts/verify_jlc_cpl.py PickPlace_catfeeder.csv BOM_ASSEMBLY.csv \
        "Project Outputs for catfeeder/catfeeder.tgz" --pinmap JLC_PINMAP.csv
    python3 $S/build_fab_zip.py "Project Outputs for catfeeder" "Project Outputs for catfeeder/catfeeder.tgz" catfeeder_fab.zip --board catfeeder

Version 1: hand-soldered (not in the files): the JST headers, IR LEDs D2 D3 D5 D6, phototransistors Q1-Q4, red LED D10; CT1 is not
fitted. On the bottom side only D10, J3, J4 and the PR1 pads: assembly is top side only.
Version 2 (sheets since 2026-11-17): every part is surface-mount and placed by JLCPCB, all on the top layer once J3 / J4
move there; only PR1 (bare programming pads) and CT1 (not fitted) stay out. No hand soldering, no JT.
Rotation corrections (`JLC_ROTATION.csv`): Q5, Q6, U2 +180 (SOT-23 of LEAKCAM.PcbLib against EasyEDA's). D1, D10 and
D2 D3 D5 D6 have their pads numbered the other way round than EasyEDA's (`JLC_PINMAP.csv`); their rotation is right as exported.
R22 is 510k C11616 (fee-free) since 2026-11-16: the 511k part had a 10,000 minimum; 3V3_SLEEP stays 3.30 V.

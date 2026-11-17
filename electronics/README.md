# catfeeder controller board (Altium)

Started 2026-11-15 from the LEAKCAM main board (k230d-hw/LEAKCAM, fab 11a6a38). Not opened in Altium yet.

| File | From | State |
|---|---|---|
| `catfeeder.PrjPcb` | LEAKCAM.PrjPcb | the five documents below only; output settings kept |
| `POWER.SchDoc` | POWER.SchDoc | cut by `tools/prune_sch.py`: charger U1 with USB-C, battery and NTC connectors, 3V3_SLEEP regulator U5 |
| `WIFI.SchDoc` | WIFI.SchDoc | cut the same way: BL616 module U11, antenna ANT1 + CT1, 32 kHz crystal, decoupling, EN/BOOT/PGOOD resistors, 2 mm programming header PR1 with its ESD array D4 |
| `catfeeder.PcbDoc` | MIFA.PcbDoc | **unchanged copy** (rules, outline 36.9 x 64.9, antenna, feed, ground plane): the other parts still have to be removed in Altium |
| `LEAKCAM.SCHLIB`, `LEAKCAM.PcbLib` | same | unchanged copies |
| `XL-3216SURC-FB.SchLib`, `.PcbLib` | footprint: EasyEDA data of C3646938 with pads 1 and 2 renumbered (pad 1 = anode, as the sheet symbol; `JLC_PINMAP.csv`); symbol: the drawing of 204-10SURD (C99771) | D10, the feeding-failure LED, since 2026-11-17 (version 2) a REVERSE-MOUNT red 1206 LED (XINGLIGHT, 620 nm, 120 mcd at 20 mA, $0.010, Extended) in place of the THT 3 mm 204-10SURD: soldered on the TOP layer (faces down), it shines through a hole in the board to the bottom-layer side under the tray notch. Needs a board cut-out of about 2.0 x 1.8 mm between the pads (body 1.86 x 1.6, drawing `datasheets/XINGLIGHT_XL-3216SURC-FB_C3646938.pdf` p. 7): add it in Altium. Pads 1.0 x 1.6 at +-1.6 (EasyEDA; the drawing recommends 0.8 x 1.5 at +-1.4). Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `PT26-21C.SchLib`, `.PcbLib` | EasyEDA data of C73930; symbol: the drawing of PT204-6B (C5133) | fill level phototransistors Q1-Q4, since 2026-11-17 (version 2) Everlight PT26-21C/TR8, 1206 with a dome lens, 940 nm, NPN, $0.070, Extended, in place of the THT PT204-6B: pad 1 = emitter, pad 2 = collector (as EasyEDA and the sheet). Pads 1.0 x 1.8 at +-1.52. They look straight out of the board through the wall holes (no lead into the hole any more): the sensor seats change. In `catfeeder.PrjPcb` |
| `IR26-21C.SchLib`, `.PcbLib` | footprint: EasyEDA data of C131280 with pads 1 and 2 renumbered (pad 1 = anode; `JLC_PINMAP.csv`); symbol: the drawing of IR204C-A-L (C98863) | fill level IR emitters D2 D3 D5 D6, since 2026-11-17 (version 2) Everlight IR26-21C/L110/CT, 1206 with a dome lens, 940 nm, 20 deg, 4.25 mW/sr at 20 mA, 65 mA max, $0.038, Extended, in place of the THT IR204C-A-L (100 R from 3V3_SLEEP still gives ~20 mA). Same family and package as the phototransistors. Pads 1.0 x 1.6 at +-1.4. Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `WAFER-PH2.0-3PWB` `.SchLib` + `.PcbLib` | footprint: EasyEDA data of C3029441; symbol: the drawing of the straight B3B header (C131339) | battery header JB1, 3 pins since 2026-11-17 (version 2): 1 GND, 2 BAT, 3 TS = the cell's own 10 k NTC (3-wire cell); the separate NTC header JT is removed from POWER.SchDoc (net TS = U1.1 and JB1.3, joined by two TS net labels). PH 2.0 mm side-entry SURFACE-MOUNT (XUNPU, mates with JST PHR-3): stays 2.0 mm because the cell current (1.1-1.4 A, up to 2.7 A with both windings) is above the 1.25 mm parts' 1 A. Drawing `datasheets/XUNPU_WAFER-PH2.0-xPWB_C3029442.pdf`: 5.6 high, 7.59 deep, 10.0 wide incl. tabs; pin 1 left seen into the mouth. On the sheet JB1 is the LEAKCAM CON2P drawing with a third pin added (the library symbol is drawn differently: do not Update Parts From Libraries on JB1). In `catfeeder.PrjPcb` |
| `WAFER-MX1.25-2PWB`, `-3PWB`, `-4PWB`, `-6PWB` `.SchLib` + `.PcbLib` | footprints: EasyEDA data of C3029359, C3029360, C3029361, C3029363; symbols: the drawings of the straight B*B headers (C131337, C131339, C131342) and of S4B-PH-K-S (C157926) | 1.25 mm side-entry SURFACE-MOUNT headers (XUNPU, Molex PicoBlade / "JST 1.25" compatible, 1 A per pin) on JB2 vibration motor, J1 / J2 controller board, J3 / J4 sensor boards, J5 stepper (2026-11-17; 2.0 mm SMD for a few hours before, THT JST before that). Drawing `datasheets/XUNPU_WAFER-MX1.25-xPWB_C3029361.pdf` (checked against the EasyEDA pads): 3.6 high, 5.25 deep, width = pins x 1.25 + 5.0 (2P 7.5, 3P 8.75, 4P 10.0, 6P 12.5); signal pads 0.7 x 1.7 at the back, tabs 1.8 x 2.5 at the mouth side (pads numbered after the signal pins, no net); pin 1 left seen into the mouth. Silkscreen removed. JB2 keeps the CON2P symbol. In `catfeeder.PrjPcb`; the board still has the THT footprints until Update PCB |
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
  from the board origin: (27.1, 3.5), (57.0, 3.5), (27.1, 28.4), (57.0, 47.0) mm. MH3 lies on the LEAKCAM place of the
  charger (U1, R7, JT, C11, R21 within 3 mm): that group has to move;
- the stack as JLCPCB's standard 2-layer 1.6 mm: copper 35 um each side, core 1.5 mm, Dk 4.5 (was 59 mil, Dk 4.3).
- all vias 0.45 mm pad / 0.3 mm hole (`--vias 0.45 0.3`);
- the via fence along the antenna's ground edge (`--fence`): GND vias on one line at y 53.6 (0.4 mm inside the pour's
  edge at y 54.0), 1.5 mm apart: x 25.9 ... 36.4 left of the antenna feed (none at 30.4: the 3V3_SLEEP track is there)
  and x 39.0 ... 58.5 right of it. 1.5 mm is about 1/40 of the 2.4 GHz wavelength in the board;
- the two fill sensor boards (`--sensors`, picture `../docs/sensor-boards-panel.png`) in the left strip, each 21.0 x 25.68,
  left edge on the panel's edge, 1 mm cutting gap between them: emitters D2 D3 D5 D6 on the lower one (y 0..25.68),
  phototransistors Q1..Q4 on the upper one (y 26.68..52.36), in one column at x 10.0, 7 mm apart, top layer, pad 1
  left; holes MH5 (17.25, 19.84), MH6 (2.75, 5.84), MH7 (17.25, 46.52), MH8 (2.75, 32.52); cut lines on the top
  overlay at x 20.5 and y 25.68, 26.68, 52.36; the long line between the strip and the controller board moved from
  x 24.0 to the controller board's edge, x 23.6. Q1 / LEVEL0 (and D2) are at the upper end in Altium = the lower end
  in the feeder. No wire pads on the sensor boards yet (not in the schematic).

Mounting holes (M3, dia 3.2), as in `mechanical/build_feeder.py`: 3.5 mm in from the long edges; along the board from
the end opposite the antenna: 3.5 and 3.5 (both edges), 28.4 (the edge nearer the antenna feed and the BL616),
47.0 (the other edge). All at least 5 mm inside the ground plane's antenna edge (54.0).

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
(`WAFER-PH2.0-3PWB`, `WAFER-MX1.25-2/3/4/6PWB`, `--none`); cut back from the pads on `IR204C-A-L`, `PT204-6B`, `SS34`, `H5VUD5BB` (`--gap 0.15`)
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
| D1 | pad 1 = cathode | on U1 CHG, anode through R12 to VBAT |
| D2 D3 D5 D6 IR204C-A-L | Everlight drawing (`datasheets/`) | pad 1 anode = the long lead, pad 2 cathode = the flat side |
| Q1-Q4 PT204-6B | Everlight drawing (`datasheets/`) | pad 1 emitter = the LONG lead (to GND), pad 2 collector = the short lead and the flat side: the other way round than an LED's habit |
| BZ1 SMD9018 | XHXDZ-9018 drawing (`datasheets/`) | piezo, no polarity, lands 8.4 mm apart inside |
| XUNPU WAFER-PH2.0-3PWB, WAFER-MX1.25-2/3/4/6PWB | XUNPU drawings (`datasheets/`), JST / Molex convention | seen from above with the opening towards the viewer, circuit 1 is on the left |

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

On the board 12 footprints of `LEAKCAM.PcbLib` carry a STEP model; the 16 generated footprints have none (D7, D8, D4/D9,
D10, D2-D6, Q1-Q4, U3, U4, L1, BZ1, C9, C10, the JST headers). Their EasyEDA STEP models are in `models/<footprint>.step`
(LFS), to attach in Altium by hand (footprint editor: Place > 3D Body, embed the STEP file).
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

## JLCPCB order files (2026-11-16)

Upload: `catfeeder_fab.zip` (Gerbers and drill files as Altium wrote them, outline from the ODB++ profile),
`BOM_ASSEMBLY.csv` (34 part numbers), `PickPlace_catfeeder.csv` (63 placements, all on top). Rebuild after every export:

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
Rotation corrections (`JLC_ROTATION.csv`): Q5, Q6, U2 +180 (SOT-23 of LEAKCAM.PcbLib against EasyEDA's). D1's pads are
numbered the other way round than EasyEDA's (`JLC_PINMAP.csv`), its rotation is right as exported.
R22 is 510k C11616 (fee-free) since 2026-11-16: the 511k part had a 10,000 minimum; 3V3_SLEEP stays 3.30 V.

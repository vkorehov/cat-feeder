# catfeeder controller board (Altium)

Started 2026-11-15 from the LEAKCAM main board (k230d-hw/LEAKCAM, fab 11a6a38). Version 2 (2026-11-17/18):
every part SMT on the top layer, assembled by JLCPCB.

| File | From | State |
|---|---|---|
| `catfeeder.PrjPcb` | LEAKCAM.PrjPcb | the seven sheets (POWER, WIFI, BUZZ, HALL, LEVEL, STEP, VIBRATOR), the board and the libraries below; output settings kept |
| `POWER.SchDoc` | POWER.SchDoc | cut by `tools/prune_sch.py`: charger U1 with USB-C, battery connector JB1 (pin 3 TS = the cell's own NTC), 3V3_SLEEP regulator U5 |
| `WIFI.SchDoc` | WIFI.SchDoc | cut the same way: BL616 module U11, antenna ANT1 + CT1 (not fitted), 32 kHz crystal, decoupling, EN/BOOT/PGOOD resistors, programming pads PR1 (bare pads, not placed) |
| `catfeeder.PcbDoc` | MIFA.PcbDoc | rules, outline 36.9 x 64.9, antenna, feed, ground plane kept; version 2 layout: 79 SMT placements, all on the top layer |
| `LEAKCAM.SCHLIB`, `LEAKCAM.PcbLib` | same | unchanged copies |
| `XL-1606SURC.SchLib`, `.PcbLib` | footprint: EasyEDA data of C965860 with pads 1 and 2 renumbered (pad 1 = anode, as the sheet symbol; `JLC_PINMAP.csv`); symbol: the drawing of 204-10SURD (C99771) | D10, the feeding-failure LED, version 2 (2026-11-17): a SIDE-VIEW (right-angle) red LED, XINGLIGHT XL-1606SURC, 625 nm, 260 mcd at 20 mA, $0.013, Extended, 208k in stock; replaces the version 1 THT 3 mm 204-10SURD. 1.7 x 0.6 mm, 1.1 high; the lens is on one long side, the light goes out parallel to the board: on the top layer at the board edge beside the USB-C (Altium x 25), lens flush with the edge, shining out where the USB plug goes in. Drawing `datasheets/XINGLIGHT_XL-1606SURC_C965860.pdf` p. 7 (pin 1 cathode, pin 2 anode; recommended pads 0.77 x 0.95, 0.86 apart). Pads 0.8 x 0.7 at +-0.85 (EasyEDA). Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `XL-1606UYC.SchLib`, `.PcbLib` | footprint: EasyEDA data of C965862 with pads 1 and 2 renumbered (pad 1 = anode; `JLC_PINMAP.csv`); symbol: pins 1 A, 2 K as XL-1606SURC | D1, the CHARGING LED, version 2 (2026-11-17): side-view YELLOW XINGLIGHT XL-1606UYC, 590 nm, 80-210 mcd at 20 mA, Vf 1.8-2.4 V, ~$0.018, Extended, 50k in stock; on until the charger finishes (BQ24072 CHG). Red D10 is for faults only. Same 1.7 x 0.6 x 1.1 body as D10 but its own land pattern: pads 0.6 x 0.8 at +-0.75 (EasyEDA). Beside D10 at the board edge (Altium x 25), lens flush. Through R12 1.5 k from VBAT about 1.3-1.6 mA. Drawing `datasheets/XINGLIGHT_XL-1606UYC_C965862.pdf`. Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `PT26-21C.SchLib`, `.PcbLib` | EasyEDA data of C73930; symbol: the drawing of PT204-6B (C5133) | fill level phototransistors Q1-Q4, since 2026-11-17 (version 2) Everlight PT26-21C/TR8, 1206 with a dome lens, 940 nm, NPN, $0.070, Extended, in place of the version 1 THT PT204-6B: pad 1 = emitter, pad 2 = collector (as EasyEDA and the sheet). Pads 1.0 x 1.8 at +-1.52. They look straight out of the board through the 2.2 mm apertures of the sensor seats. In `catfeeder.PrjPcb` |
| `IR26-21C.SchLib`, `.PcbLib` | footprint: EasyEDA data of C131280 with pads 1 and 2 renumbered (pad 1 = anode; `JLC_PINMAP.csv`); symbol: the drawing of IR204C-A-L (C98863) | fill level IR emitters D2 D3 D5 D6, since 2026-11-17 (version 2) Everlight IR26-21C/L110/CT, 1206 with a dome lens, 940 nm, 20 deg, 4.25 mW/sr at 20 mA, 65 mA max, $0.038, Extended, in place of the version 1 THT IR204C-A-L (100 R from 3V3_SLEEP still gives ~20 mA). Same family and package as the phototransistors. Pads 1.0 x 1.6 at +-1.4. Silkscreen cut back 0.15 mm. In `catfeeder.PrjPcb` |
| `WAFER-PH2.0-2PWB`, `-3PWB`, `-4PWB`, `-6PWB` `.SchLib` + `.PcbLib` | footprints: EasyEDA data of C3029440, C3029441, C3029442, C3029444; symbols: the drawings of the straight B*B headers (C131337, C131339, C131342) and of S4B-PH-K-S (C157926) | ALL seven wire-to-board headers (version 2): 2.0 mm side-entry SURFACE-MOUNT (XUNPU, mate with JST PHR housings, the most common plug on steppers, cells and motors; back from 1.25 mm on 2026-11-17, user: 2.0 mm is more standard). One family on the board, all or nothing (user): JB1 battery 3-pin (1 GND, 2 BAT, 3 TS = the cell's own 10 k NTC; JT removed, TS = U1.1 + JB1.3 by two net labels), JB2 vibration motor, J1 / J2 controller board, J3 / J4 sensor boards, J5 stepper. Drawing `datasheets/XUNPU_WAFER-PH2.0-xPWB_C3029442.pdf`: body 5.6 high (THT was 4.8), 7.59 deep, width = pins x 2 + 4 mm (2P 8.0, 3P 10.0, 4P 12.0, 6P 16.0); signal pads 1.0 x 3.5 at the back, two mounting tabs 1.5 x 3.5 (pads numbered after the signal pins, no net) at the mouth side; pin 1 on the left seen from above with the mouth towards the viewer (as JST). Silkscreen removed. Extended parts (no fee-free PH header). JB2 keeps the LEAKCAM CON2P symbol; JB1 is that CON2P drawing with a third pin added (do not Update Parts From Libraries on JB1). In `catfeeder.PrjPcb` and on the board |
| `DRV5032FA.SchLib` | symbol from the EasyEDA data of C140921 (`easyeda/C140921.json`), footprint FP-SOT23-MFG of `LEAKCAM.PcbLib` | home Hall switch TI DRV5032FADBZR (Extended; JLCPCB has no fee-free Hall sensor): SOT-23, pins 1 VCC, 2 OUT, 3 GND; 1.65-5.5 V, 1.6 uA, samples at 20 Hz, omnipolar, push-pull output, low while the magnet is over it (operates at 4.8 mT at most). Circuit: VCC to 3V3_SLEEP with 100 nF, OUT to IO11 (net HALL_IN, U11 pin 15), no pull-up. In `catfeeder.PrjPcb` |
| `1N5819WS.SchLib`, `1N5819WS.PcbLib` | EasyEDA data of C191023 (`easyeda/C191023.json`) | Schottky 40 V 1 A, SOD-323, Basic part: flyback diode across the vibration motor. Pin 1 = cathode (K), pin 2 = anode (A); pads 1.0 x 0.7 at +-1.17. In `catfeeder.PrjPcb` |
| `SMD9018.SchLib`, `SMD9018.PcbLib` | EasyEDA data of C49246958 (`easyeda/C49246958.json`) | beeper: passive SMD piezo buzzer XHXDZ SMD9018, 9 x 9 x 1.8 mm, 4 kHz, 65 dB at 3 V (listing), Extended (JLCPCB has no fee-free buzzer). Two pads 1.6 x 3.8 at +-4.0. Driven straight from a module pin: pin 1 to GPIO22 (net BUZZ, U11 pin 38), pin 2 to GND, tone = square wave about 4 kHz. In `catfeeder.PrjPcb` |
| `DRV8833PWPR.SchLib`, `DRV8833PWPR.PcbLib` | EasyEDA data of C50506 (`easyeda/C50506.json`) | stepper driver TI DRV8833PWPR, dual H-bridge, 2.7-10.8 V, 1.5 A, HTSSOP-16 with thermal pad (pad 17 = GND; EasyEDA's four thermal vias are left out: add vias in the layout), Extended (JLCPCB has no fee-free motor driver). External parts: 10 uF on VM, 2.2 uF VINT to GND, 10 nF VCP to VM; AISEN and BISEN to GND; nSLEEP low = sleep (about 2 uA). In `catfeeder.PrjPcb` |
| `MT3608.SchLib`, `MT3608.PcbLib` | EasyEDA data of C84817 (`easyeda/C84817.json`) | boost converter for the stepper's supply, SOT-23-6: pins 1 SW, 2 GND, 3 FB (0.6 V), 4 EN, 5 IN, 6 NC; 2-24 V in, 1.2 MHz, 4 A switch. Extended (the only fee-free boost chips, TPS61040 and MC34063, are too weak). In `catfeeder.PrjPcb` |
| `APH0630T100M.SchLib`, `APH0630T100M.PcbLib` | EasyEDA data of C5349698 (`easyeda/C5349698.json`) | boost inductor 10 uH, 4.5 A, 68 mOhm, moulded 7 x 6.6 x 3 mm, Extended (no fee-free power inductor found). In `catfeeder.PrjPcb` |
| `SS34.SchLib`, `SS34.PcbLib` | EasyEDA data of C8678 (`easyeda/C8678.json`) | boost diode, Schottky 40 V 3 A, SMA, Basic. Pin 1 = cathode, pin 2 = anode. In `catfeeder.PrjPcb` |
| `H5VUD5BB.SchLib`, `H5VUD5BB.PcbLib` | EasyEDA data of C20615820 (`easyeda/C20615820.json`) | USB data line protection D4 (AI_D_P) and D9 (AI_D_N), each to GND (2026-11-15): single-line bidirectional ESD diode, 5 V, 0.3 pF, SOD-523 (pads 0.6 x 0.4, 0.9 apart), fee-free, no supply pin. Replaces the SOT886 array with a VCC pin (the LEAKCAM bugs/bug-002 leak); a two-line DFN1006-3L part (H5VU13U) was tried the same day and dropped for its 0.2 mm pad gaps. In `catfeeder.PrjPcb` |
| `CL05B103KB5NNNC.SchLib`, `.PcbLib` | EasyEDA data of C15195 (`easyeda/C15195.json`) | 10 nF 50 V X7R 0402, Basic: stepper driver's charge pump capacitor, VCP (pin 11) to VM (pin 12). In `catfeeder.PrjPcb` |
| `CL05A225MQ5NSNC.SchLib`, `.PcbLib` | EasyEDA data of C12530 (`easyeda/C12530.json`) | 2.2 uF 6.3 V X5R 0402, Basic: stepper driver's VINT (pin 14) to GND. In `catfeeder.PrjPcb` |

U1 is BQ24072RGTR, C140288, datasheet SLUS810K since 2026-11-15 (LEAKCAM bugs/bug-001: the T variant never charged).

Board file `catfeeder.PcbDoc`: a panel 61 x 65 mm, the controller board (36.9 wide) is its right part, the two sensor
boards on the left are broken out after assembly (snapped at the lines of 1.0 holes). 2 layers.
The fab zip is one 61 x 65.11 unit, no rails and no V-cut (JLCPCB V-cuts only a "Panel by Customer" order, user
  2026-11-18), the cheapest
  order (2026-11-18: 100 single units $8.85 per set against $10.01 for the 3 x 3 panel at 90 sets); build_fab_zip.py
  --perf / --notch --cheese / --grow-bottom:
  - sensor strip / controller board: a break line ("cheese") of 40 non-plated 1.0 holes centred on x 23.4 (0.2
    into the sensor strip), webs >= 0.5; every hole >= 0.25 from copper (worst 0.251, check_npth_copper.py): three
    keep-outs where controller copper comes near the line (y 22.34 .. 23.47 GND pad, 32.40 .. 34.89 R16 / R17,
    39.88 .. 42.02 BAT_SENSE / 3V3_SLEEP), so the webs there are 0.50 .. 1.49 instead of ~0.55; the controller board
    keeps up to 0.2 + the webs' stubs at that edge, the sensor boards the other halves of the holes (scalloped);
  - between the two sensor boards (a 1.0 gap since the 2026-11-20 export: emitter y 0 .. 25.68, receiver 26.68 ..
    52.36) and on the receiver's top edge (waste above): a row of 16 non-plated 1.0 holes each, at y 26.18 and 52.86
    (user 2026-11-20: holes, not routed slots, the break line's drill, hole to hole kept), 0.5 of board at the strip's
    left edge, webs 0.53; each row ends in a hole shared with the break line (x 23.4). The holes fill the gap, so the
    boards keep their outline apart from the webs' stubs (<= 0.5); copper >= 0.32 from these holes;
  - a 0.11 strip of plain board under the bottom edge (the bottom GND pour, y 0.30, then 0.41 from the edge): the
    controller board and the emitter board come out 0.11 longer there.
  The sensor boards come out 24.1 wide minus the scallops. The PcbDoc holds only the 61 x 65 board area; the holes
  and strip are made by the script on every build. Picture: docs/single-unit.png.
Two sets of order files (2026-11-18): the single unit above (catfeeder_fab.zip, PickPlace_catfeeder.csv,
  BOM_ASSEMBLY.csv; the one to order) and a customer panel, dearer at 90-100 sets (re-quote at 1000), ordered as "Panel by Customer" (JLCPCB's own panelizer only
  V-cuts between the copies and drops the groove at x 23.6): catfeeder_panel_fab.zip, 183 x 205.33 mm, 3 x 3 copies of
  the unit at 61 x 65.11 pitch. Since 2026-11-20 no V-groove inside a copy (user: no V-grooves): each copy has the
  single unit's break line at x 23.4 (+ 61 per column) and its two rows of 1.0 holes, which leave 0.5 of board at the
  copy edge they start from (the V-cut between copies) and end in the shared hole on the break line. Still V-cut: x 60.5 / 121.5 and y 65 / 130.11
  (between the copies) and y -0.11 / 195.22 (the 5 mm rails, below and above, with three 2.0 tooling holes and
  three 1.0 fiducials); these V-cuts stay (user 2026-11-20: JLCPCB does not charge for them on a customer panel). Copper is
  >= 0.41 from every copy edge. Its placement files
  PickPlace_catfeeder_panel.csv and BOM_ASSEMBLY_panel.csv hold every part once per copy, designators D_1 .. D_9
  (copies left to right, bottom row first). Every layer and drill file is the unit's, shifted per copy (checked
  2026-11-18: all 8 layers and both drill files equal the unit's plus the offsets; extra only the fiducials and
  tooling holes).
`tools/pcb_holes_stack.py` (2026-11-15) wrote into it:
- the four mounting holes MH1-MH4 (free pads, dia 3.2, unplated), placed from the panel's right and bottom edges;
  from the board origin: (27.1, 3.5), (57.0, 3.5), (27.1, 28.4), (57.0, 49.0) mm (MH4 49.0 since 2026-11-17,
  was 47.0 / 51.0). MH3 is clear of parts since the version 2 layout;
- the stack as JLCPCB's standard 2-layer 1.6 mm: copper 35 um each side, core 1.5 mm, Dk 4.5 (was 59 mil, Dk 4.3).
- all vias 0.45 mm pad / 0.3 mm hole (`--vias 0.45 0.3`);
- the via fence along the antenna's ground edge (`--fence`): GND vias on one line at y 53.6 (0.4 mm inside the pour's
  edge at y 54.0), 1.5 mm apart: x 25.9 ... 36.4 left of the antenna feed (none at 30.4: the 3V3_SLEEP track is there)
  and x 39.0 ... 58.5 right of it. 1.5 mm is about 1/40 of the 2.4 GHz wavelength in the board;
- the two fill sensor boards in the left strip, each 24.1 x 25.68 (x -0.5 .. 23.6 = the line of holes; laid out by
  hand in version 2, `--sensors` made the version 1 ones), 1 mm gap between them (since 2026-11-20; 2 mm from
  11-18): emitters D2 D3 D5 D6 on the lower one (y 0..25.68), phototransistors Q1..Q4 on the upper one (y
  26.68..52.36), in one column at x 11.5, 7 mm apart, top layer; M3 holes (18.75, 19.84), (4.25, 5.84) on the emitter,
  (4.25, 32.52), (18.75, 46.52) on the receiver (all sensor parts and holes moved 0.5 to +x on 2026-11-20); headers
  J4 / J3 on the parts' side. The long line between the strip and the
  controller board is on the controller board's edge, x 23.6. In the feeder the emitter board
  stands with Altium y pointing down, the receiver board with Altium y pointing up (both headers in the lower half): D2
  (Altium top) gives the lowest beam, Q1 (J3 pin 1, LEVEL0, Altium top) sees the highest; the four emitters are
  switched together (common cathode net through Q5), so each phototransistor reads the beam at its own height.

Mounting holes (M3, dia 3.2), as in `mechanical/build_feeder.py`: 3.5 mm in from the long edges; along the board from
the end opposite the antenna: 3.5 and 3.5 (both edges), 28.4 (the edge nearer the antenna feed and the BL616),
49.0 (the other edge; 47.0 before version 2). All at least 5 mm inside the ground plane's antenna edge (54.0).

Chamber fill: measured optically (light through the dosing chamber), decided 2026-11-15; no microphone.
Parts: IR26-21C emitters and PT26-21C phototransistors (libraries above). Version 1: THT 3 mm pair on the bench
(`docs/photos/20261115_082226.jpg`), 2.3 V dark / 40 mV lit with 4.7 k to 2.4 V (2026-11-15).
Circuit per level: 3V3 - 10 k - collector + BL616 ADC pin, emitter to GND; beam free = low, blocked = high.
Four levels: 4 ADC pins + 1 pin switching the four emitters. Not measured yet: the signal across the chamber (light
budget test on a printed seat, `../TODO.txt`).
Place: two identical sensor boards on the chamber (root README, `mechanical/build_feeder.py`), one with the four
emitters, one with the four phototransistors. BL616 pins: 4 ADC inputs + 1 output switching the emitters, not assigned yet.

Board models for Altium (`board-models/`, SLDPRT and STEP, bare boards: Design > Board Shape > Define from 3D body):

| File | Board |
|---|---|
| `sensor_board` | fill sensor board 24.1 x 25.68 x 1.6 (Altium x -0.5 .. 23.6), outline and its two M3 holes only (version 2, 2026-11-18). From its centre, seen from the parts' side: holes dia 3.2 at (7.515, 7.0) and (-6.985, -7.0); optics column 0.265 right of the centre, beams at +-3.5 and +-10.5. The board must not be longer: 0.6 mm to each deck |
| `controller_board` | controller board 64.9 x 36.9 x 1.6 with its four M3 holes (positions above; version 2, 2026-11-18) |

Silkscreen of the generated footprints (`tools/pcblib_silk.py`, 2026-11-15): removed from the JST headers
(`WAFER-PH2.0-2/3/4/6PWB`, `--none`); cut back from the pads on `IR26-21C`, `XL-1606SURC`, `XL-1606UYC`, `SS34`, `H5VUD5BB` (`--gap 0.15`)
and `1N5819WS` (`--gap 0.12`, the cathode bar stays). The board takes them with Tools > Update From PCB Libraries.

## Pin check (2026-11-15)

`tools/pcb_pin_check.py catfeeder.PcbDoc [DESIGNATOR ...]` compares every component on the board with its footprint in
the libraries pad by pad (position, not only the net) and reports a part that only fits as a mirror image. Run it
after every board change: on 2026-11-15 U1, U5 and USBC1 were mirror images (X or Y pressed while dragging in Altium;
use Space to turn and L to change side), which a net comparison and Altium's rule check do not see. The LEAKCAM board
passes it (269 parts), this board passes (82 parts, version 2, 2026-11-18).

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
| D2 D3 D5 D6 IR26-21C | EasyEDA C131280, pads 1 and 2 renumbered (`JLC_PINMAP.csv`) | pad 1 anode, pad 2 cathode |
| Q1-Q4 PT26-21C | EasyEDA C73930 | pad 1 emitter (to GND), pad 2 collector |
| BZ1 SMD9018 | XHXDZ-9018 drawing (`datasheets/`) | piezo, no polarity, lands 8.4 mm apart inside |
| XUNPU WAFER-PH2.0-2/3/4/6PWB | XUNPU drawing (`datasheets/`), JST PH convention | seen from above with the opening towards the viewer, circuit 1 is on the left |

Not settled by a datasheet: the battery plug's wire order on JB1 (pin 1 GND, 2 BAT, 3 NTC) against the cell that is bought, and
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
Every new footprint library gets its STEP in the same step. The 8 version 2 libraries (IR26-21C, PT26-21C,
WAFER-PH2.0-2/3/4/6PWB, XL-1606SURC, XL-1606UYC) have theirs since 2026-11-18; buried bodies lifted onto the board
surface by `tools/pcblib_body_raise.py` (2026-11-18).
Embedding models from Linux was tried and reverted: the libraries read back consistently here, but after Update From PCB
Libraries the PCB editor crashed (Altium's embedded-model record and its checksum are not understood well enough).
PR1 and ANT1 are bare pads and need no model.

## Pad sizes of the generated footprints (2026-11-16)

`tools/pcblib_pad_sizes.py` compares every generated footprint's pad sizes with its EasyEDA source (`--fix` repairs).
A pad record holds x size, y size per layer (top, middle, bottom); `easyeda_to_altium.py` wrote x, x, x, y, y, y until
2026-11-16, so every non-square pad came out x by x. Found on U4: the DRV8833's 0.35 x 1.3 mm lead pads were 0.35 mm
dots (the 3D model's leads ran past them). Repaired, 34 pads in 8 libraries: DRV8833PWPR (0.35 x 1.3), MT3608
(0.532 x 1.072), APH0630T100M (2.15 x 3.32), SMD9018 (1.6 x 3.8), 1N5819WS (1.0 x 0.7), H5VUD5BB (0.6 x 0.4), both 0402
capacitors (0.5 x 0.54). The pin check compares positions only: run this check too after generating a footprint.
After a repair: Tools > Update From PCB Libraries, a rule check and new fabrication outputs.

## JLCPCB order files (version 2, 2026-11-18)

Upload: `catfeeder_fab.zip` (Gerbers and drill files as Altium wrote them, outline from the ODB++ profile),
`BOM_ASSEMBLY.csv` (41 part numbers), `PickPlace_catfeeder.csv` (79 placements, all on top; verify_jlc_cpl: 79 ok, 0 fail).
No through-hole parts: the only plated holes are the 221 vias (0.3) and the USB-C's 4 shell slots (0.8; C165948 is
placed in the SMT run); unplated: 8 mounting holes 3.2, 2 USB-C pegs 0.6. Rebuild after every export:

    S=~/.claude/skills/find-cheapest-part/scripts
    python3 $S/refresh_pnp.py --sheets "*.SchDoc" "Project Outputs for catfeeder/Pick Place for catfeeder.csv"
    python3 $S/jlc_assembly_files.py "Project Outputs for catfeeder/Pick Place for catfeeder.csv" --rot JLC_ROTATION.csv \
        --pnp PickPlace_catfeeder.csv --bom BOM_ASSEMBLY.csv --sheets "*.SchDoc" --odb "Project Outputs for catfeeder/catfeeder.tgz" \
        --skip PR1,ANT1,CT1
    python3 ~/.claude/skills/verify-jlc-placement/scripts/verify_jlc_cpl.py PickPlace_catfeeder.csv BOM_ASSEMBLY.csv \
        "Project Outputs for catfeeder/catfeeder.tgz" --pinmap JLC_PINMAP.csv
    python3 $S/build_fab_zip.py "Project Outputs for catfeeder" "Project Outputs for catfeeder/catfeeder.tgz" catfeeder_fab.zip --board catfeeder \
        --notch=-0.5,25.68,23.6,26.68 --notch=-0.5,52.36,23.6,53.36 --cheese 1.0,0.5 --grow-bottom 0.11 \\
        --perf x=23.4:-0.11:65,1.0,0.5,22.34:23.47,32.40:34.89,39.88:42.02
    python3 $S/build_fab_zip.py "Project Outputs for catfeeder" "Project Outputs for catfeeder/catfeeder.tgz" catfeeder_panel_fab.zip --board catfeeder \
        --notch=-0.5,25.68,23.6,26.68 --notch=-0.5,52.36,23.6,53.36 --cheese 1.0,0.5 --grow-bottom 0.11 \\
        --perf x=23.4:-0.11:65,1.0,0.5,22.34:23.47,32.40:34.89,39.88:42.02 --repeat 3,3 --rails 5,0,0,0 \
        --panel-place PickPlace_catfeeder.csv,BOM_ASSEMBLY.csv
    python3 $S/check_npth_copper.py "Project Outputs for catfeeder/catfeeder.tgz" catfeeder_fab.zip    # every 1.0 hole >= 0.2 from copper

A new export that moves copper near x 23.4 needs new keep-outs (y ranges where a hole centre would come within 0.25 of
copper); check_npth_copper.py fails when a hole is closer than 0.2.

Every part is surface-mount on the top layer and placed by JLCPCB; only PR1 (bare programming pads) and CT1 (not
fitted) stay out. No hand soldering. Version 1: THT headers, optics and D10 hand-soldered, D10 / J3 / J4 on the bottom.
Rotation corrections (`JLC_ROTATION.csv`): Q5, Q6, U2 +180 (SOT-23 of LEAKCAM.PcbLib against EasyEDA's). D1, D10 and
D2 D3 D5 D6 have their pads numbered the other way round than EasyEDA's (`JLC_PINMAP.csv`); their rotation is right as exported.
R22 is 510k C11616 (fee-free) since 2026-11-16: the 511k part had a 10,000 minimum; 3V3_SLEEP stays 3.30 V.

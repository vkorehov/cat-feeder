# catfeeder controller board (Altium)

Started 2026-11-15 from the LEAKCAM main board (k230d-hw/LEAKCAM, fab 11a6a38). Not opened in Altium yet.

| File | From | State |
|---|---|---|
| `catfeeder.PrjPcb` | LEAKCAM.PrjPcb | the five documents below only; output settings kept |
| `POWER.SchDoc` | POWER.SchDoc | cut by `tools/prune_sch.py`: charger U1 with USB-C, battery and NTC connectors, 3V3_SLEEP regulator U5 |
| `WIFI.SchDoc` | WIFI.SchDoc | cut the same way: BL616 module U11, antenna ANT1 + CT1, 32 kHz crystal, decoupling, EN/BOOT/PGOOD resistors, 2 mm programming header PR1 with its ESD array D4 |
| `catfeeder.PcbDoc` | MIFA.PcbDoc | **unchanged copy** (rules, outline 36.9 x 64.9, antenna, feed, ground plane): the other parts still have to be removed in Altium |
| `LEAKCAM.SCHLIB`, `LEAKCAM.PcbLib` | same | unchanged copies |
| `PT204-6B.SchLib`, `PT204-6B.PcbLib` | EasyEDA data of C5133 (`easyeda/C5133.json`) | fill level phototransistor, made by `tools/easyeda_to_altium.py`; not opened in Altium yet, not in `catfeeder.PrjPcb` yet |
| `IR204C-A-L.SchLib`, `IR204C-A-L.PcbLib` | EasyEDA data of C98863 (`easyeda/C98863.json`) | fill level IR emitter, same tool and state |

The sheets were only cut: nothing kept was moved or edited. Still to do by hand in the schematic: U1 is drawn as
BQ24072**T**RGTR (C129319); the part must be BQ24072RGTR, C140288, datasheet SLUS810K (LEAKCAM bugs/bug-001).

Board file, in Altium: Design > Update PCB Document removes the components and nets that are no longer in the
schematic; then delete the tracks, vias and pours left without a net, and set the layer stack.

Layer stack: `stack.stackup` = JLCPCB standard 2-layer 1.6 mm (copper 1 oz 35 um each side, FR-4 core 1.5 mm, Dk 4.5
as JLCPCB lists for 2-layer boards, mask Dk 3.8; finished 1.6 mm +-10 %). Load it in the Layer Stack Manager (File >
Load Stackup From File) once nothing is left on Mid-Layer 1-4; `catfeeder.PcbDoc` itself still has LEAKCAM's 6 layers.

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

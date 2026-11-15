# catfeeder controller board (Altium)

Started 2026-11-15 from the LEAKCAM main board (k230d-hw/LEAKCAM, fab 11a6a38). Not opened in Altium yet.

| File | From | State |
|---|---|---|
| `catfeeder.PrjPcb` | LEAKCAM.PrjPcb | the five documents below only; output settings kept |
| `POWER.SchDoc` | POWER.SchDoc | cut by `tools/prune_sch.py`: charger U1 with USB-C, battery and NTC connectors, 3V3_SLEEP regulator U5 |
| `WIFI.SchDoc` | WIFI.SchDoc | cut the same way: BL616 module U11, antenna ANT1 + CT1, 32 kHz crystal, decoupling, EN/BOOT/PGOOD resistors, 2 mm programming header PR1 with its ESD array D4 |
| `catfeeder.PcbDoc` | MIFA.PcbDoc | **unchanged copy** (rules, outline 36.9 x 64.9, antenna, feed, ground plane): the other parts still have to be removed in Altium |
| `LEAKCAM.SCHLIB`, `LEAKCAM.PcbLib` | same | unchanged copies |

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
Parts: the 5 mm pair of the Chanzon IR LED Diode Kit BA0008x20 (`docs/photos/20261115_082312.jpg`): emitter clear,
940 nm, 20 mA, 1.2-1.5 V, 45 deg; receiver black, 940 nm, 30 deg; body dia 5.0, flange dia 5.8. The kit does not say
whether the receiver is a photodiode or a phototransistor: measure one before drawing its circuit. The 3 mm pair
(`docs/photos/20261115_082226.jpg`, hand-labelled 940 nm TX / RX) has no maker or part number, so it is not used.
Their place on the chamber ring and the BL616 pins are not chosen yet.

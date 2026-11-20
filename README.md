# cat-feeder

Dry-food doser for a cat on a 50 mm plumbing pipe: the pipe is the hopper, rotating printed gear
discs cut one serving off the column and drop it. Driven by one NEMA 16 stepper through printed gears.

Status 2026-11-18: version 1 parts printed; version 2 (SMD boards, assembled by JLCPCB) in CAD. Models are built in SolidWorks from the scripts
in `mechanical/` (run through the solidworks-mcp `run_python` tool on the PC, files in
`C:\hw\cat-feeder\mechanical`).

## Motor

Two ACT Motor 16HS2405L20 (NEMA 16, 1.8 deg, 0.48 A), photos in `docs/photos/`.
Measured: body 39.2 x 39.2 x 20, shaft dia 5 x 17.5 long (round, no flat), pilot boss dia 22,
mounting holes 30.7 centre to centre. Not measured: pilot boss height (2.0 assumed), thread depth,
holding torque (the 16HS series is 0.05-0.24 N.m; the 20 mm body is the smallest, so ~0.06 N.m is
assumed until measured). Model: `mechanical/build_motor.py` -> `motor_16HS2405L20.SLDPRT`.

## Design (`mechanical/build_feeder.py`, `mechanical/assemble.py` -> `feeder.SLDASM`)

The pipe stays in one straight line. Two gear discs cross it, 35.5 mm apart; the bore between them
is the dosing chamber. Both discs sit on one square shaft with their openings 190 deg apart, so one
motor works both: swing -95 deg = upper open (chamber fills), middle = both closed (rest),
+95 deg = lower open (the serving drops). The two are never open together.

| | |
|---|---|
| Pipe | HT DN50: OD 50, wall 1.8, bore 46.4 (confirm on the real pipe) |
| Serving | 4 tablespoons = 60 ml -> 35.5 mm of bore between the discs |
| Gears | module 1.5, disc 90 teeth (dia 138 over the tips), pinion 12 teeth: 7.5 : 1; 0.2 mm between mating flanks as modelled. The stepper's four screw holes and its centring hole are slots: the motor slides +-1 mm towards the disc, so the mesh is set by hand at mounting |
| Force on a granule | ~0.06 N.m x 7.5 = 0.45 N.m at the disc -> ~12 N at the pipe axis (36 mm from the pivot) |
| Discs | 2 mm thick (too thin for a granule to ride in the opening), 50 mm opening with a 45 deg bevel that leaves a 0.6 mm cutting edge on the face where the granules are sheared, square hole for the shaft; they stick out of the frame |
| Axle | M5 x 65 bolt through the square shaft, a printed spacer (dia 12 x 4, `axle_spacer`) each end between the shaft and the bearing, turning in two 625 bearings (5 x 16 x 5) in the caps; lock nut on the end |
| Home sensor | magnet dia 5 x 5 in the stop arm, 16.51 mm from the axis, over the Hall sensor U2 (DRV5032, top layer, so under the board, 6.51 from its inner end on the centre line) at rest (both discs closed), about 3.2 mm from the sensor element through the board; the other positions by step count |
| End stops | the stop arm meets a rib of the frame at each end of the swing |
| Controller board | stepper driver + BLE microcontroller + Hall sensor on one PCB of the LEAKCAM main board's size, 64.9 x 36.9 x 1.6, on four 6.7 mm posts on the lower part beyond the pivot, its inner end under the stop arm. **Mounted with its Altium top layer down** (2026-11-15): version 2 has every part on the top layer, so all of them hang between the board and the deck (the PH headers 5.5-6.0 high, 0.7 over the deck) and the upper face is bare; the arm passes 1.1 mm over it. As on LEAKCAM: ground plane 54 mm long, the last 11 mm beyond it is the 2.4 GHz antenna, free beyond the deck and the cell. M3 holes 3.5 from the long edges: two at the inner end (3.5), one on the BL616's edge 28.4 from the inner end, one on the other edge 49.0 from the inner end (Altium 57.0 x 49.0); seen from above the pattern is the mirror image of the Altium top view. Posts 7 x 7 under the holes, trimmed beside the headers and the side LEDs (`docs/controller-board-posts-top.png`, board and tray hidden). Headers (XUNPU WAFER-PH2.0, from the inner end): JB1 (battery) and J2 (sensors) at 0.8-8.3, mouths towards the pivot; on the edge away from the USB-C JB2 (vibration motor) 8.6-16.5, J5 (stepper) 17.1-29.1, J1 (sensors) 29.4-45.4. USB-C at the BL616's long edge, 14.69 from the inner end: a plug (LEAKCAM's model, 13.1 x 6.7) goes in from the side over the deck and under the battery tray. Side-view LEDs D1 (yellow, charging) and D10 (red, fault) at the same edge, 20.8-24.9 from the inner end, light out of the board's edge. The outer board screw and the two outer tray screws are 1.2 mm or more inside the ground plane's antenna edge: steel screws that close to the antenna can detune it |
| Battery | Li-ion pouch 604050 (6 x 40 x 50, 3-wire with its own 10 k NTC on JB1) flat above the board's outer part, turned across it, on the printed `battery_tray` (three posts beside the board where no header's plug comes out: one after the side LEDs on the USB-C's edge, one each side at the outer end; countersunk M3 x 10), held by the `battery_clip` bar screwed over it (2 x M3 x 10): over the board, clear of the arm (stop arm 21 long) and 0.7 mm short of the antenna zone |
| Fill level | four IR beams across the chamber through the pipe axis, 7 mm apart: 20, 40, 60, 80 % of the serving. Version 2: SMD 1206 emitters IR26-21C on `sensor_emitter` (+Z side), phototransistors PT26-21C on `sensor_receiver` (-Z side), each four in a column on a board 24.1 x 25.68 x 1.6 (snapped off the strip at its lines of holes) standing between the two decks, parts' side towards the pipe, its face 30.4 mm from the pipe axis. The board rests on a raised pad round each screw; the rest of the seat is 2.2 mm back under its parts, except a strip along the optics' column that rises to 0.2 mm under the board, with a pocket for every part in it (0.2 round, its height + 0.3 deep): the optics' domes sit inside the chamber wall (user 2026-11-20), and a 2.2 mm aperture runs on from each pocket's floor into the chamber; its header (J4 / J3, 6.0 high) sits in a pocket of the wall, 1 mm of wall left to the bore, mouth open to the side (J4 towards -X, J3 towards +X). Each board: two M3 x 6, one into each middle part (2.6 pilots, 1 mm of wall left to the bore) (`docs/fill-sensors-iso.png`, `docs/fill-sensors-top.png`) |
| Cell thermistor | the cell's own NTC on JB1 pin 3 (3-wire cell); version 1 had a film NTC on JT, removed |
| Vibration motor | dia 29 x 6.3, in a ring on the lower part right beside the board, partly under the battery tray (press in, glue or tape); one 6 mm gap in the ring for the wires, towards the board |
| Printer | CR-10: 196 x 300 clear of the bed clips; largest part dia 138 |

Printed parts, each flat on the bed, no supports:

| Part | Qty | |
|---|---|---|
| `disc` | 1 | lower gate disc = gear, 2 mm, driven by the pinion (4 mm wide); used turned over |
| `disc_plain` | 1 | upper gate disc, 2 mm, no teeth (dia 128), turned by the shaft |
| `coupling` | 1 | square shaft 12 x 12 joining the discs + stop arm with the magnet bore (printed lying) |
| `pinion` | 1 | on the motor shaft, M3 set screw (file a small flat on the round shaft) |
| `mid_lower` | 1 | chamber ring (lower half), motor tab, stop ribs, back flange with two wall screw holes, tongue with the posts for the controller board and the battery tray, ring for the vibration motor, two fill sensor seats with their pads, header pockets and beam apertures |
| `mid_upper` | 1 | chamber ring (upper half), stop ribs, back flange with two wall screw holes, two fill sensor seats with their pads, J3's pocket and beam apertures; used turned over. No shelf under the disc's opening any more (2 mm discs) |
| `cap` | 2 | printed 50 mm pipe end (23 long, chamfered) that a plumbing fitting's socket slides over + bearing pocket |
| `battery_tray` | 1 | plate with two end blocks carrying the cell above the board |
| `battery_clip` | 1 | bar over the cell, screwed onto the tray's blocks |
| `axle_spacer` | 2 | on the axle bolt between the shaft's ends and the bearings |
| `spacer` | 4 | on the two M4 bolts behind the pipe, as thick as the disc slot (2.6) |

`pipe_ht50` is a typical HT DN50 pipe piece with a push-fit socket (typical sizes, not measured), shown
pushed over both caps' pipe ends as the hopper and the outlet.

![assembly](docs/assembly-iso.png)

Upper bracket with its two tie screws and the axle spacer (`docs/assembly-upper-bracket.png`). Inside, upper parts
hidden (`docs/assembly-inside.png`): chamber ring, shaft with the stop arm and its magnet over
the controller board, battery on its tray above the board, vibration motor, stepper.

![inside](docs/assembly-inside.png)

Fill sensor boards on the chamber, upper parts hidden:

![fill sensors](docs/fill-sensors-iso.png)

Bought: 2 bearings 625, M5 x 65 + lock nut, 2 x M3 x 25 countersunk tying the two middle parts together beside the
chamber (heads flush in the upper part's deck, thread cut into the lower part), 2 x M4 x 55 + nuts, 4 x M3 x 8 countersunk for the stepper,
4 x M3 x 8 for the controller board, 4 x M3 x 6 for the two fill sensor boards, 3 x M3 x 10 countersunk for the battery tray, 2 x M3 x 10 for the battery clip, M3 set screw for the pinion.
The second motor and two bearings stay spare.

## Printing

Version 1 (sliced 2026-11-14), history. Printed: gear disc, pinion, plain disc, one cap (2026-11-15); second cap, coupling, battery clip, 4 spacers, 2 axle
spacers as `cat_feeder_p5_cap_coupling_spacers_clip_abs.gcode` (4 h 31 min, 25.2 g, started 2026-11-16 07:46).
`mid_lower`, `mid_upper`, `battery_tray` as `cat_feeder_mid_lower_mid_upper_tray_abs.gcode` (finished OK
2026-11-17 20:15, OctoPrint history). All version 1 printed parts done. Their STLs were exported again on 2026-11-16 after the check
against the real boards (Altium STEP): `mid_lower` got walls round the motor (a U up to the parting face, the sides guide
the motor's mesh slide with 0.4 each side) and a low rib tying the motor tab to the deck; both middle parts' sensor seats
end at the flange channel (the boards' connector pins come through on the LED side), `mid_upper` has a notch for J3's top
pin; `battery_tray` has the notch for the red LED D10 (bent over and lying in it, lens beyond the tray's end). Version 2
(2026-11-18) changes `mid_lower`, `mid_upper`, `coupling`, `battery_tray` and `battery_clip`: new STLs and slices needed;
the plates below are version 1. Reprint 2026-11-20: `disc_plain` alone, flat face on the glass, bevel on top
(`cat_feeder_plain_disc_abs_flipped.gcode`, 20.3 g, estimated 2 h 43 min, printed in 3 h 08 min, finished OK 11:53).

### Print settings (all parts)

CR-10, ABS, the presets as saved (proven 2026-11-13, skill cr10-abs-printing), nothing overridden per part:

| Setting | Value |
|---|---|
| Presets | printer `CR-10 Marlin 2 ABL 0.4`, filament `ABS CR-10`, process `0.20mm ABS parts @CR-10` |
| Temperatures | nozzle 240 / 240 C; bed 100 C first layer, 95 C after; enclosure door closed; glue on the glass |
| Layers | 0.2 mm, 3 walls, 20 % infill, monotonic top, no ironing |
| Speeds | walls / top 20 mm/s, infill 30, first layer 20; max flow 7 mm3/s |
| Fan | off for 3 layers, then 40-50 % every layer, overhangs 60 % |
| Retraction | 0.8 mm, restart extra 0, z-hop 0.4 (Normal Lift), no wipe; scarf seam (outer walls), aligned |
| Adhesion | brim outer only 5 mm, no raft, no supports |
| Plate | centred on X150 Y150, clear of the bed clips |

STLs: `C:\hw\prints\cat-feeder\` on the PC; G-code in `C:\Users\vlad\.orcaslicer-mcp\gcode\`. The STLs come out of
SolidWorks Y-up (Orca shows a 2 mm disc standing on its edge): turn each part +90 deg about X in Orca, so the model's
Y 0 face (the bed face) lies on the glass.

### Print orientation

Every part is modelled as printed (build_feeder.py): its Y 0 face on the glass. Which face then shows in the feeder:

| Part | On the glass | Printed top | In use |
|---|---|---|---|
| `disc_plain` | flat face (cutting face) | the hole's 45 deg bevel | as printed: flat face on the chamber's rim, bevel up and visible. The visible face is the printer's top finish, not the glued side (user, 2026-11-20; the first print had the bevel on the glass) |
| `disc` (gear) | flat cutting face | the hole's bevel | turned over: the bed face runs on the chamber's rim, the bevel faces down |
| `mid_lower` | deck (a disc runs on it) | walls, posts, seats | as printed |
| `mid_upper` | deck | walls, seats | turned over |
| `coupling` | lying: one side of the square shaft and the stop arm (both 12 high) | the opposite side | shaft vertical through both discs, the M5 axle along it |
| `pinion` | gear face | hub with the set screw | turned over: hub down, on the end of the motor shaft |
| `cap` | plate | spigot (pipe end) with its lead-in chamfer, bearing block | the plate on the spacers, spigot into the fitting |
| `spacer`, `axle_spacer` | one end | the other end | either way |
| `battery_tray` | plate (countersinks on the top face) | cell blocks | as printed |
| `battery_clip` | one face | the other face | either way |

| Plate | Parts | Time | ABS |
|---|---|---|---|
| `cat_feeder_p1_lower_bracket_shaft_pinion_stand_abs.gcode` | `mid_lower`, `coupling`, `pinion` (and the dropped prototype stand) | 8 h 54 min | 49.3 g |
| `cat_feeder_p2_gear_disc_spacers_abs.gcode` | `disc`, 4 x `spacer`, 2 x `axle_spacer` | 3 h 36 min | 24.8 g |
| `cat_feeder_p3_plain_disc_upper_bracket_abs.gcode` | `disc_plain`, `mid_upper` | 7 h 11 min | 44.2 g |
| `cat_feeder_p4_caps_battery_tray_clip_abs.gcode` | 2 x `cap`, `battery_tray`, `battery_clip` | 7 h 22 min | 42.2 g |

Total 27 h 03 min, 160.5 g.

The two gears are also sliced alone, to print first and try the mesh: `cat_feeder_pinion_abs.gcode` (26 min, 1.8 g,
`docs/sliced-pinion.png`) and `cat_feeder_gear_disc_abs.gcode` (3 h 13 min, 23.0 g, `docs/sliced-gear-disc.png`). The gear disc's brim sits on its teeth: trim it clean. A changed part means a new STL
(SolidWorks, saved from the part with nothing selected) and a new slice of its plate.

Wall mounting: four screws through 4.5 mm holes in the back flanges (two per middle part, 78 mm apart in version 2 (75 in version 1): the screwdriver passes the fill sensor boards' screw heads),
between the discs; the screwdriver goes in from the front, past the chamber; the lower part's holes sit 3.3 mm
higher in their flange so the screwdriver passes over the vibration motor). The pipes clear the wall by 11 mm.

Not done yet: version 2 boards ordered and tested; firmware and schedule; a guard if the cat plays with the open discs.

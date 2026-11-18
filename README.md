# cat-feeder

Dry-food doser for a cat on a 50 mm plumbing pipe: the pipe is the hopper, rotating printed gear
discs cut one serving off the column and drop it. Driven by one NEMA 16 stepper through printed gears.

Status 2026-11-14: first CAD pass, nothing printed. Models are built in SolidWorks from the scripts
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
| Home sensor | magnet dia 5 x 5 in the stop arm, 20 mm from the axis, passes 3.8 mm over a Hall sensor on the controller board at rest (both discs closed); the other positions by step count |
| End stops | the stop arm meets a rib of the frame at each end of the swing |
| Controller board | stepper driver + BLE microcontroller + Hall sensor on one PCB of the LEAKCAM main board's size, 64.9 x 36.9 x 1.6, on four 5.7 mm posts on the lower part beyond the pivot, its inner end under the stop arm. **Mounted with its Altium top layer down** (2026-11-15): the top-layer parts (BL616 module, USB-C, charger) hang between the board and the deck, up to 5 mm high; the bottom layer faces up. Bottom layer: Hall sensor on the centre line 10 mm from the inner end; parts under the arm's sweep (first 16 mm) up to 1.5 mm high, elsewhere up to 5 mm (battery connector), under the battery tray. As on LEAKCAM (gerbers): ground plane 54 mm long, the last 11 mm beyond it is the 2.4 GHz antenna, free beyond the deck and the cell. M3 holes 3.5 from the long edges: two at the inner end (3.5), one on the BL616's edge 28.4 from the inner end, one on the other edge 51.0 from the inner end (as routed 2026-11-15, was 47.0); seen from above the pattern is the mirror image of the Altium top view. Posts 7 x 7 under the holes (keep the top layer clear there); two are shortened beside a header (to 6.6 from the inner end beside JB2, from 26.0 beside JB1). Five angled JST PH headers hang under the board, 4.8 high, 0.9 over the deck, mouths at the long edges: JB1 (battery) on the USB-C's edge at 19.5-25.5, and on the other edge JB2 (vibration motor) 6.9-12.9, J2 15.0-22.9, J5 (stepper) 23.0-33.0, J1 33.0-47.0 (`docs/controller-board-posts-top.png`). USB-C on the top layer at the BL616's long edge, 12.56 from the inner end: a plug (LEAKCAM's model, 13.1 x 6.7) goes in from the side over the deck, between the board post and the tray post, with the feeder assembled (`docs/controller-board-usb-top.png`, `docs/controller-board-usb-plug.png`); no interference in the assembly with the plug in. The outer board screw and the two outer tray screws are only 1.2 mm inside the ground plane's antenna edge since the outer hole moved to 51.0 (5 mm before): steel screws that close to the antenna can detune it. JB2's pins come through under the stop arm's sweep, where parts may be 1.5 mm high: cut them flush after soldering |
| Battery | Li-ion pouch 50 x 35 x 5.5 (1000 mAh) flat above the board's outer part, turned across it, on the printed `battery_tray` (three posts beside the board where no header's plug comes out: one after JB1 on the USB-C's edge, one each side at the outer end; countersunk M3 x 10), held by the `battery_clip` bar screwed over it (2 x M3 x 10): the ground over the board, clear of the arm and 0.7 mm short of the antenna zone |
| Fill level | four IR beams across the chamber through the pipe axis, 7 mm apart: 20, 40, 60, 80 % of the serving. 3 mm emitters (IR204C-A-L) on one side, 3 mm phototransistors (PT204-6B) on the other, each four on a small board 21 x 25.7 x 1.6 (the same board design both sides) standing between the two decks on a seat block of the middle parts; their bodies sit in 3.2 mm holes through the chamber wall, tips 0.3 mm short of the bore. Each board: two M3 x 6 on a diagonal, one into each middle part (2.6 pilots, 1 mm of wall left to the bore) (`docs/fill-sensors-iso.png`, `docs/fill-sensors-top.png`, `docs/fill-sensors-board.png`) |
| Cell thermistor | version 2: the cell's own NTC (3-wire cell on JB1, JT removed, electronics/README.md). Version 1: film NTC Shiheng MF55 103F3435 (10 k, B 3435, LCSC C394026), as on LEAKCAM: legs soldered into JT on the board's upper side, 13.89 from the inner end and 15.55 off the centre line (Altium: 57.6, 13.89 from the board origin, as routed 2026-11-15), 2.7 mm before the tray's inner edge; the film stands 4 mm, is bent towards the tray, bridges those 2.7 mm and lies in a 0.7 deep channel of the tray, under the cell, which presses on it. Assembly order: board with the NTC soldered in, tray over it (the film stands in front of the tray's edge), film folded into the channel, cell, clip. 0.56 mm clear of the stop arm's sweep; no interference in the assembly (`docs/ntc-top.png`, `docs/ntc-side.png` show the earlier place) |
| Vibration motor | dia 29 x 6.3, in a ring on the lower part right beside the board, partly under the battery tray (press in, glue or tape); one 6 mm gap in the ring for the wires, towards the board |
| Prototype | until the controller board exists: the KY-024 Hall board (35 x 15, M3 hole 8.5 from the pin header edge) on the printed `hall_stand`, one M3 x 12 through board and stand into the deck, sensor at the same spot under the magnet; the battery tray stays off, the board's trimmer is in its place (`feeder_prototype.SLDASM`, `docs/prototype-inside.png`) |
| Printer | CR-10: 196 x 300 clear of the bed clips; largest part dia 138 |

Printed parts, each flat on the bed, no supports:

| Part | Qty | |
|---|---|---|
| `disc` | 1 | lower gate disc = gear, 2 mm, driven by the pinion (4 mm wide); used turned over |
| `disc_plain` | 1 | upper gate disc, 2 mm, no teeth (dia 128), turned by the shaft |
| `coupling` | 1 | square shaft 12 x 12 joining the discs + stop arm with the magnet bore (printed lying) |
| `pinion` | 1 | on the motor shaft, M3 set screw (file a small flat on the round shaft) |
| `mid_lower` | 1 | chamber ring (lower half), motor tab, stop ribs, back flange with two wall screw holes, tongue with the posts for the controller board and the battery tray, ring for the vibration motor, two fill sensor seats with two beam holes |
| `mid_upper` | 1 | chamber ring (upper half), stop ribs, back flange with two wall screw holes, two fill sensor seats with two beam holes; used turned over. No shelf under the disc's opening any more (2 mm discs) |
| `cap` | 2 | printed 50 mm pipe end (23 long, chamfered) that a plumbing fitting's socket slides over + bearing pocket |
| `battery_tray` | 1 | plate with two end blocks carrying the cell above the board |
| `battery_clip` | 1 | bar over the cell, screwed onto the tray's blocks |
| `hall_stand` | 1 | prototype only: stand for the KY-024 Hall board |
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
4 x M3 x 8 for the controller board, 4 x M3 x 6 for the two fill sensor boards, 3 x M3 x 10 countersunk for the battery tray, 2 x M3 x 10 for the battery clip, M3 set screw for the pinion
(prototype: M3 x 12 for the Hall board). The second motor and two bearings stay spare.

## Printing (sliced 2026-11-14)

Printed: gear disc, pinion, plain disc, one cap (2026-11-15); second cap, coupling, battery clip, 4 spacers, 2 axle
spacers as `cat_feeder_p5_cap_coupling_spacers_clip_abs.gcode` (4 h 31 min, 25.2 g, started 2026-11-16 07:46).
`mid_lower`, `mid_upper`, `battery_tray` as `cat_feeder_mid_lower_mid_upper_tray_abs.gcode` (finished OK
2026-11-17 20:15, OctoPrint history). All version 1 printed parts done; `hall_stand` (prototype only) not printed. Their STLs were exported again on 2026-11-16 after the check
against the real boards (Altium STEP): `mid_lower` got walls round the motor (a U up to the parting face, the sides guide
the motor's mesh slide with 0.4 each side) and a low rib tying the motor tab to the deck; both middle parts' sensor seats
end at the flange channel (the boards' connector pins come through on the LED side), `mid_upper` has a notch for J3's top
pin; `battery_tray` has the notch for the red LED D10 (bent over and lying in it, lens beyond the tray's end). Plates 1,
3 and 4 below are out of date.

CR-10, ABS (`ABS CR-10` + `0.20mm ABS parts @CR-10` as saved, supports off, brim 5 mm), every part on its bed face
as modelled, plates centred and clear of the bed clips. STLs: `C:\hw\prints\cat-feeder\` on the PC; G-code in
`C:\Users\vlad\.orcaslicer-mcp\gcode\`.

| Plate | Parts | Time | ABS |
|---|---|---|---|
| `cat_feeder_p1_lower_bracket_shaft_pinion_stand_abs.gcode` | `mid_lower`, `coupling`, `pinion`, `hall_stand` | 8 h 54 min | 49.3 g |
| `cat_feeder_p2_gear_disc_spacers_abs.gcode` | `disc`, 4 x `spacer`, 2 x `axle_spacer` | 3 h 36 min | 24.8 g |
| `cat_feeder_p3_plain_disc_upper_bracket_abs.gcode` | `disc_plain`, `mid_upper` | 7 h 11 min | 44.2 g |
| `cat_feeder_p4_caps_battery_tray_clip_abs.gcode` | 2 x `cap`, `battery_tray`, `battery_clip` | 7 h 22 min | 42.2 g |

Total 27 h 03 min, 160.5 g.

The two gears are also sliced alone, to print first and try the mesh: `cat_feeder_pinion_abs.gcode` (26 min, 1.8 g,
`docs/sliced-pinion.png`) and `cat_feeder_gear_disc_abs.gcode` (3 h 13 min, 23.0 g, `docs/sliced-gear-disc.png`). The gear disc's brim sits on its teeth: trim it clean. A changed part means a new STL
(SolidWorks, saved from the part with nothing selected) and a new slice of its plate.

Wall mounting: four screws through 4.5 mm holes in the back flanges (two per middle part, 75 mm apart (moved out so the screwdriver passes the fill sensor boards),
between the discs; the screwdriver goes in from the front, past the chamber; the lower part's holes sit 3.3 mm
higher in their flange so the screwdriver passes over the vibration motor). The pipes clear the wall by 11 mm.

Not done yet: nothing printed or tested; the controller board itself (schematic, layout, firmware, schedule); a guard if the
cat plays with the open discs.

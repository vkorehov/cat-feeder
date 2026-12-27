# cat-feeder

Dry-food doser for a cat on a 50 mm plumbing pipe: the pipe is the hopper, rotating printed gear
discs cut one serving off the column and drop it. Driven by one NEMA 16 stepper through printed gears.

Status 2026-12-17: version 1 (THT boards, the second gear stage at 48.1 : 1, the full top part, two cells) feeds the
cat; bugs/bug-001 is closed (2026-12-24) and, with the gears greased, it runs well on its cells. Left on the drive: the true
5 mm axle for the middle gear (TODO.txt). Open: bugs/bug-002, rare crashes from a wrong instruction read (2026-12-27). Version 2 (SMD boards, assembled by JLCPCB): order files ready (bc1753a,
2026-12-16), not ordered. Models are built in SolidWorks from the scripts
in `mechanical/` (run through the solidworks-mcp `run_python` tool on the PC, files in
`C:\hw\cat-feeder\mechanical`).

## Motor

Two ACT Motor 16HS2405L20 (NEMA 16, 1.8 deg, 0.48 A), photos in `docs/photos/`.
Measured: body 39.2 x 39.2 x 20, shaft dia 5 x 17.5 long (round, no flat), pilot boss dia 22,
mounting holes 30.7 centre to centre; weight 103 g (user's scale, 2026-11-29; used in the drive's frequency study,
FREQ.txt). Not measured: pilot boss height (2.0 assumed), thread depth, holding torque (ACT's catalogue: 10 N.cm at
0.48 A; at the board's 9.4 V the windings carry about 0.37 A: 7.8 N.cm). ACT publishes no pull-out curve for it, so it is
calculated (2026-12-11) from the catalogue (25 ohm, 22 mH, 10 N.cm = 2 phases on at 0.48 A, so Kt = 0.147 N.m/A per
phase, Ke the same) at the DRV8833's 9.4 V without current regulation: the full-step square wave's fundamental
(4/pi x 9.4 V) into R + jwL against the back EMF, at the best load angle, electrical frequency = steps/4, 50 pole pairs.
Pull-out torque, full steps (resonance dips not modelled; f0 ~300 Hz unloaded, 250-290 heard):

| steps/s | 0 | 50 | 100 | 120 | 150 | 200 | 250 | 300 | 320 | 400 | 500 | 600 | 800 | 1000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N.cm | 7.05 | 6.90 | 6.72 | 6.64 | 6.51 | 6.29 | 6.06 | 5.82 | 5.72 | 5.34 | 4.88 | 4.46 | 3.75 | 3.20 |
| % | 100 | 98 | 95 | 94 | 92 | 89 | 86 | 82 | 81 | 76 | 69 | 63 | 53 | 45 |

The 8 microsteps (PWM cos/sin, clipped) simulated the same way (`tools/motor_model.py`, the mean pull-out torque at
120 steps/s): gain 141 % 5.97 N.cm (90 % of the full steps' 6.63), 200 % 6.32 (95 %), 400 % 6.55 (99 %); the lowest
torque inside a step is 5.2 N.cm for all, full steps included (one winding passes zero either way; the "only 71 %
between the full-step angles" written here until 2026-12-13 was that lowest value). The close that cuts granules runs
at 200 % gain (15 dB quieter than full steps by microphone, DESIGN.md 10), full steps only on its retries. Model: `mechanical/build_motor.py` -> `motor_16HS2405L20.SLDPRT`.

## Design (`mechanical/build_feeder.py`, `mechanical/assemble.py` -> `feeder.SLDASM`)

**Version 2 = version 1's mechanics + the version 2 boards** (2026-11-26): `build_feeder.py` and `assemble.py` are now the
scripts of the built and tested version 1 with the second gear stage (`mechanical/v1_gear2`) carrying the version 2
controller board and SMD fill sensor boards and what follows from them (board posts 6.7, header pockets, USB-C plug, the
magnet 16.51 from the axis over U2, sensor seats, wall screws at 39.0). The cell, its tray (plate, posts, height over the
deck) and the 26 mm stop arm are version 1's (user 2026-11-26); only the tray's NTC channel and red-LED notch are left
out (no JT, no through-hole LED on this board). All 207 asserted gap checks of the script pass (2026-12-16; PART = None; the assert that
enforces them had stood inside another loop in the earlier version 2 script and enforced only the last one: fixed). The parts (`*.SLDPRT`) and `feeder.SLDASM` in `mechanical/` are still the earlier
single-stage version 2. The version 2 build with the full top part (`mechanical/build_v2_full.py`, on the PC in
`C:\hw\feeder_try\v2_full`, not in git) was built 2026-12-02 and checked again 2026-12-16 with the version 2 boards
(placements, outline and unplated holes unchanged from the 2026-11-20 export to the 2026-12-16 one, git bc1753a):
nothing cuts into the boards except the USB-C plug's tip in the receptacle model's shallow opening (23.8 mm3, model
only) and a 0.004 mm3 touch of the board on a post. **Its gears: 48.1 : 1 since 2026-12-16** (ported from `mechanical/v1_gear2/build_feeder_v1.py`, 12 -> 77 teeth at
module 1; the deck is printed new, so the motor's seat is the 44.5 mesh, the middle of its slots); rebuilt and checked
the same day: the same two model-only cuts, nothing else (`C:\hw\feeder_try\v2_full\build.log`).

The pipe stays in one straight line. Two gear discs cross it, 35.5 mm apart; the bore between them
is the dosing chamber. Both discs sit on one square shaft with their openings 190 deg apart, so one
motor works both: swing -95 deg = upper open (chamber fills), middle = both closed (rest),
+95 deg = lower open (the serving drops). The two are never open together.

| | |
|---|---|
| Pipe | HT DN50: OD 50, wall 1.8, bore 46.4 (confirm on the real pipe) |
| Serving | 4 tablespoons = 60 ml -> 35.5 mm of bore between the discs |
| Gears | two stages. **As built and running since 2026-12-14: 48.1 : 1** (user: "50 to 1 gear installed"; `mechanical/v1_gear2`; more torque on pinched granules): the first stage at module 1, the motor's pinion 12 teeth -> the middle gear's 77 teeth (dia 78.5 over the tips, cut back 0.24 against the pinion's flank), centres 44.5, so the motor sits 0.5 towards the middle gear in its slots; the second stage at module 1.5, the middle gear's 12 teeth -> the disc's 90 teeth (dia 138 over the tips). The firmware's step counts are geared by 77 / 48, its speed is 170 steps/s for the moves, the opening and the close (2026-12-15, DESIGN.md 10; 100 on the retries) (`motor.h` `GEARED()`, DESIGN.md 10): the same angles and speeds at the disc, calculated 34 % more torque there (53 % on the cutting close); scaled, not measured again yet. **Until 2026-12-13: 30 : 1** at module 1.5 (version 1, the single 7.5 : 1 stage stalled on pinched granules): pinion 12 teeth (8 mm wide, turned over: hub to the deck) -> the middle gear's 48 teeth; only the pinion and the middle gear differ. The middle gear turns on an M5 bolt in two 625 bearings: one in a block on the lower deck, one in the `idler_holder` (a plate on four legs over the gears). 0.2 mm between the disc's and the middle gear's flanks as modelled, the pinion's teeth full (0.19 mm play). The stepper stands 45 mm nearer the back wall between two walls that run on to the bearing block; its four screw holes and centring hole are slots: it slides +-1 mm towards the middle gear, so that mesh is set by hand at mounting |
| Force on a granule | ~0.06 N.m x 48.1 = 2.9 N.m at the disc -> ~80 N at the pipe axis (36 mm from the pivot), before the gears' losses (30 : 1 until 2026-12-13: 1.8 N.m, ~50 N) |
| Discs | 2 mm thick (too thin for a granule to ride in the opening), 50 mm opening with a 45 deg bevel that leaves a 0.6 mm cutting edge on the face where the granules are sheared, square hole for the shaft; they stick out of the frame |
| Axle | M5 x 65 bolt through the square shaft, a printed spacer (dia 12 x 4, `axle_spacer`) each end between the shaft and the bearing, turning in two 625 bearings (5 x 16 x 5) in the caps; lock nut on the end |
| Home sensor | magnet dia 5 x 5 in the stop arm, 16.51 mm from the axis, over the Hall sensor U2 (DRV5032, top layer, so under the board, 6.51 from its inner end on the centre line) at rest (both discs closed), about 3.2 mm from the sensor element through the board; the other positions by step count |
| End stops | the stop arm meets a rib of the frame at each end of the swing |
| Controller board | stepper driver + BLE microcontroller + Hall sensor on one PCB of the LEAKCAM main board's size, 64.9 x 36.9 x 1.6, on four 6.7 mm posts on the lower part beyond the pivot, its inner end under the stop arm. **Mounted with its Altium top layer down** (2026-11-15): version 2 has every part on the top layer, so all of them hang between the board and the deck (the PH headers 5.5-6.0 high, 0.7 over the deck) and the upper face is bare; the arm passes 1.1 mm over it. As on LEAKCAM: ground plane 54 mm long, the last 11 mm beyond it is the 2.4 GHz antenna, free beyond the deck and the cell. M3 holes 3.5 from the long edges: two at the inner end (3.5), one on the BL616's edge 28.4 from the inner end, one on the other edge 49.0 from the inner end (Altium 57.0 x 49.0); seen from above the pattern is the mirror image of the Altium top view. Posts 7 x 7 under the holes, trimmed beside the headers and the side LEDs (`docs/controller-board-posts-top.png`, board and tray hidden). Headers (XUNPU WAFER-PH2.0, from the inner end): JB1 (battery) and J2 (sensors) at 0.8-8.3, mouths towards the pivot; on the edge away from the USB-C JB2 (vibration motor) 8.6-16.5, J5 (stepper) 17.1-29.1, J1 (sensors) 29.4-45.4. USB-C at the BL616's long edge, 14.69 from the inner end: a plug (LEAKCAM's model, 13.1 x 6.7) goes in from the side over the deck and under the battery tray. Side-view LEDs D1 (yellow, charging) and D10 (red, fault) at the same edge, 20.8-24.9 from the inner end, light out of the board's edge. The outer board screw and the two outer tray screws are 1.2 mm or more inside the ground plane's antenna edge: steel screws that close to the antenna can detune it |
| Battery | version 1's cell (user 2026-11-26; the 604050 decided 2026-11-17 is dropped): Li-ion pouch 1000 mAh, 50 x 35, about 5.5 thick, two wires, **no thermistor of its own** (see Cell thermistor) flat above the board's outer part, turned across it, on the printed `battery_tray` (three posts beside the board where no header's plug comes out: one after the side LEDs on the USB-C's edge, one each side at the outer end; countersunk M3 x 10), held by the `battery_clip` bar screwed over it (2 x M3 x 10): over the board, clear of the arm (stop arm 26 long, as version 1) and 0.7 mm short of the antenna zone. The feeder runs on two such cells in parallel since 2026-11-27 (DESIGN.md 10); the full top part holds both (`N_CELLS`) |
| Fill level | four IR beams across the chamber through the pipe axis, 7 mm apart: 20, 40, 60, 80 % of the serving. Version 2: SMD 1206 emitters IR26-21C on `sensor_emitter` (+Z side), phototransistors PT26-21C on `sensor_receiver` (-Z side), each four in a column on a board 24.1 x 25.68 x 1.6 (snapped off the strip at its lines of holes) standing between the two decks, parts' side towards the pipe, its face 30.4 mm from the pipe axis. The board rests on a raised pad round each screw; the rest of the seat is 2.2 mm back under its parts, except a strip along the optics' column that rises to 0.2 mm under the board, with a pocket for every part in it (0.2 round, its height + 0.3 deep): the optics' domes sit inside the chamber wall (user 2026-11-20), and a 2.2 mm aperture runs on from each pocket's floor into the chamber; its header (J4 / J3, 6.0 high) sits in a pocket of the wall, 1 mm of wall left to the bore, mouth open to the side (J4 towards -X, J3 towards +X). Each board: two M3 x 6, one into each middle part (2.6 pilots, 1 mm of wall left to the bore) (`docs/fill-sensors-iso.png`, `docs/fill-sensors-top.png`) |
| Cell thermistor | **OPEN since 2026-11-26**: the version 2 board expects the cell's own NTC on JB1 pin 3 (3-wire cell) and has no JT; version 1's cell has two wires and used a film NTC on JT. With version 1's cell on this board a 10 k NTC must be wired to JB1 pin 3 (taped to the cell), or the board keeps JT |
| Vibration motor | dia 29 x 6.3, in a ring on the lower part right beside the board, partly under the battery tray (press in, glue or tape); one 6 mm gap in the ring for the wires, towards the board |
| Printer | CR-10: 196 x 300 clear of the bed clips; largest part dia 138 |

Printed parts, each flat on the bed, no supports:

| Part | Qty | |
|---|---|---|
| `disc` | 1 | lower gate disc = gear, 2 mm, driven by the middle gear's 12 teeth; used turned over |
| `disc_plain` | 1 | upper gate disc, 2 mm, no teeth (dia 128), turned by the shaft; its opening is the hand-drawn shape v4 of version 1 (`hole_user_v4.json`: the closing edge closes last near the axle) |
| `coupling` | 1 | square shaft 12 x 12 joining the discs + stop arm with the magnet bore (printed lying) |
| `pinion` | 1 | on the motor shaft, teeth 8 mm wide (twice the middle gear's 4, so that gear meshes wherever it settles on its bolt), hub 5.2 with the M3 set screw (file a small flat on the round shaft) |
| `idler` | 1 | middle gear: 77 teeth at module 1 (4 wide; 48 at module 1.5 until 2026-12-13) and 12 teeth (8.7 long) in one piece, 5.2 bore on the M5 bolt (measured 4.77: the gear wobbles; hardened 5 x 35 pins ordered as its axle, TODO.txt) |
| `idler_spacer`, `idler_spacer_outer` | 1 + 1 | tubes on the M5 bolt between the middle gear and its two bearings' inner rings |
| `idler_holder` | 1 | plate on four legs screwed to the lower deck, carrying the bolt's outer bearing; a 6 mm hole over the motor shaft |
| `mid_lower` | 1 | chamber ring (lower half), the deck run out under the motor with its walls and the middle gear's bearing block, pilots for the holder's legs, stop ribs, back flange (no wall screw holes: both wall screws are in the upper part), tongue with the posts for the controller board and the battery tray, ring for the vibration motor, two fill sensor seats with their pads, header pockets and beam apertures |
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

Reprint 2026-11-26 (V1 with the second gear, `mechanical/v1_gear2`): `cat_feeder_pinion_wide_plain_disc_abs.gcode`
(3 h 21 min, 23.2 g): the motor pinion with teeth 8 mm wide instead of 4 (hub 5.2 instead of 8.2, 13.2 long as before;
turned over on the shaft its teeth are 5.5..13.5 mm above the deck, the middle gear's 48 teeth 9..13: the middle gear
meshes wherever it settles along its bolt), and the plain disc again (the first one warped). The pinion stands inside
the disc's opening. STLs `pinion_wide.STL`, `disc_plain_v1_gear2.STL`.

Wall mounting: two screws through 4.5 mm holes in the upper middle part's back flange (78 mm apart in version 2, 75 in version 1:
the screwdriver passes the fill sensor boards' screw heads), between the discs; the screwdriver goes in from the front,
past the chamber. The lower part has no wall screws (removed 2026-11-29, with the low stretches its screwdriver needed
in the ribs and the honeycomb; not built into the repo's part files yet). The pipes clear the wall by 11 mm.

Version 2 with the full top part (2026-12-02): `mechanical/build_feeder.py` now carries version 1's full top part
(UPPER_FULL: honeycomb top, locks, four M4 rods, two cells), the sensor keeper and no side screwdriver lanes, merged
three ways from `v1_gear2/build_feeder_v1.py`. Built and assembled from scratch by `mechanical/build_v2_full.py` in
`C:\hw\feeder_try\v2_full` (`feeder_v2_full.SLDASM`, 44 components; NOT the .SLDPRT files in git): cutting into each
other only the known USB plug in its receptacle (23.8 mm3) and base against board (0.004 mm3). On version 2 the
keeper's foot and post stand BESIDE the board (corner of root rib B and the motor's second wall): the board with its
6 mm header needs the window's depth on its way down. Nothing of this is printed.

The wall (same assembly): reference plane "Wall" at X -46 and a plate `wall_reference` on it; touching it face on face:
both wall brackets and both pipe saddles (`mechanical/build_pipe_saddle.py`). Pipe saddle: a T, 6 g: a 20 x 10 mm bar
from the wall to the pipe (axis 46 mm from the wall, as in the feeder), its end hollowed to the pipe, ONE slot sideways
through it for a band clamp, on a foot 10 x 44 with two wall screws (screwed on before the pipe goes in). Band 9 mm
wide and a clamp that closes to dia 55: ASSUMED, the user's clamps not measured. Pictures: `docs/v2-full-on-wall.png`,
`docs/pipe-saddle.png`.

Sensor keeper (2026-12-02, full top part, `build_feeder_v1.py` `KEEP_*`, part `sensor_keeper`; modelled and fit-checked,
NOT printed): the -Z sensor board is no longer screwed through its own holes along Z (the 3 mm screwdriver lanes through
the ribs and the motor's walls and the two pilots in its seats are gone: fastening it that way was "super difficult",
user). The board goes down through the window and forward onto its seat; the keeper then goes down behind it: a wall
against the board's back at its -X edge, a bar across its top (clear of the header and its plug, a relief over the LED
leads), on a foot that one M3 x 10 screws straight down onto a new post of the lower part (at the motor's second wall,
the honeycomb's height). Needs the lower part with the post: a base printed before this has none. The +Z board, at the
open edge, keeps its two screws. Pictures: `docs/sensor-keeper-inside.png` (top part hidden),
`docs/sensor-keeper-window.png` (seen through the window).

Wall brackets (2026-12-02, `mechanical/v1_gear2/build_wall_bracket.py`; first pair printing, not fitted yet): one L-shaped
part on each cap plate, held by the two M4 back bolts, 124 mm long: it reaches 29 mm past the pipe socket on both sides,
where its two 4.5 mm wall screws are driven straight from the front. The wall leg (4 mm) lies behind the unit's back
face, so the unit stands 4 mm off the wall: the pipe axis 46 mm from the wall, the plain pipe's surface 21 mm, the fittings' sockets (dia 62) 15 mm. The back bolts must be 8 mm longer. Print: wall face down,
no supports (`cat_feeder_wall_brackets_pair_abs.gcode`, 4 h 55 min, 31.0 g).

Not done yet: version 2 boards ordered and tested; the middle gear's 5 mm axle (TODO.txt); a guard if the cat plays
with the open discs. The firmware, the server's schedule and the app run (SOFTWARE.md).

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
| Gears | module 1.5, disc 90 teeth (dia 138 over the tips), pinion 12 teeth: 7.5 : 1 |
| Force on a granule | ~0.06 N.m x 7.5 = 0.45 N.m at the disc -> ~12 N at the pipe axis (36 mm from the pivot) |
| Disc | 6 thick, 50 mm opening, square hole for the shaft; sticks out of the frame |
| Axle | M5 x 70 bolt through the square shaft, an M5 nut each end as a spacer, turning in two 625 bearings (5 x 16 x 5) in the caps |
| Home sensor | magnet dia 5 x 5 in the stop arm, 20 mm from the axis; KY-024 Hall board (35 x 15, M3 hole 8.5 from the pin header edge) on the lower part with its sensor 1.75 mm under the magnet at rest (both discs closed); the other positions by step count |
| End stops | the stop arm meets a rib of the frame at each end of the swing |
| Vibration motor | dia 29 x 6.3, in a ring on the lower part, run into the chamber wall (press in, glue or tape); wire gap towards the controller board, 1 mm away |
| Controller board | stepper driver + BLE microcontroller on one PCB of the LEAKCAM main board's size, 36.9 x 64.9 x 1.6, 2.4 GHz antenna at the outer end (10 mm, hanging free beyond the deck and the battery); on four posts (M3 holes on 29.9 x 47.9, 3.5 from the inner end and the sides) on top of the lower part, against the back |
| Battery | Li-ion pouch 50 x 35 (1000 mAh, thickness 5.5 assumed) flat on the lower part's underside, behind the board's ground, 3 mm from the lower disc's teeth; two cable ties through slots in the deck |
| Printer | CR-10: 196 x 300 clear of the bed clips; largest part dia 138 |

Printed parts, each flat on the bed, no supports:

| Part | Qty | |
|---|---|---|
| `disc` | 1 | lower gate disc = gear, driven by the pinion; used turned over |
| `disc_plain` | 1 | upper gate disc, no teeth (dia 128), turned by the shaft |
| `coupling` | 1 | square shaft 12 x 12 joining the discs + stop arm with the magnet bore (printed lying) |
| `pinion` | 1 | on the motor shaft, M3 set screw (file a small flat on the round shaft) |
| `mid_lower` | 1 | chamber ring (lower half), motor tab, stop ribs, back flange with two wall screw holes, ring for the vibration motor, seats for the Hall board, posts for the controller board, slots for the battery's cable ties |
| `mid_upper` | 1 | chamber ring (upper half), shelf that carries the granules left in the upper disc's opening, stop ribs, back flange with two wall screw holes; used turned over |
| `cap` | 2 | printed 50 mm pipe end (23 long, chamfered) that a plumbing fitting's socket slides over + bearing pocket |
| `spacer` | 4 | on the two M4 bolts behind the pipe, as thick as the disc slot |

`pipe_ht50` is a typical HT DN50 pipe piece with a push-fit socket (typical sizes, not measured), shown
pushed over both caps' pipe ends as the hopper and the outlet.

![assembly](docs/assembly-iso.png)

Top view (`docs/assembly-top.png`): the back flange (left) goes against the wall; view from below with the
battery (`docs/assembly-bottom.png`).

Inside, upper parts hidden (`docs/assembly-inside.png`): chamber ring, shaft with the stop arm, Hall board under
the arm, vibration motor, stepper.

![inside](docs/assembly-inside.png)

Bought: 4 x M3 x 8 for the controller board, 2 cable ties, M3 x 8 screw for the Hall board, 2 bearings 625, M5 x 70 + 2 nuts + lock nut, 2 x M4 x 60 + nuts, 4 x M3 x 8 countersunk.
The second motor and two bearings stay spare.

Wall mounting: four screws through 4.5 mm holes in the back flanges (two per middle part, 70 mm apart,
between the discs; the screwdriver goes in from the front, past the chamber). The pipes clear the wall by 11 mm.

Not done yet: nothing printed or tested; the controller board itself (schematic, layout, firmware, schedule); a guard if the
cat plays with the open discs.

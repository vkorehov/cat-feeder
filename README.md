# cat-feeder

Dry-food doser for a cat on a 50 mm plumbing pipe: the pipe is the hopper, rotating printed gear
discs cut one serving off the column and drop it. Driven by NEMA 16 steppers through printed gears.

Status 2026-11-14: first CAD pass, nothing printed. Models are built in SolidWorks from the scripts
in `mechanical/` (run through the solidworks-mcp `run_python` tool on the PC, files in
`C:\hw\cat-feeder\mechanical`).

## Motor

Two ACT Motor 16HS2405L20 (NEMA 16, 1.8 deg, 0.48 A), photos in `docs/photos/`.
Measured: body 39.2 x 39.2 x 20, shaft dia 5 x 17.5 long (round, no flat), pilot boss dia 22,
mounting holes 30.7 centre to centre. Not measured: pilot boss height (2.0 assumed), thread depth,
holding torque (the 16HS series is 0.05-0.24 N.m; the 20 mm body is the smallest, so ~0.06 N.m is
assumed until measured). Model: `mechanical/build_motor.py` -> `motor_16HS2405L20.SLDPRT`.

## Design numbers (`mechanical/build_feeder.py`)

| | |
|---|---|
| Pipe | HT DN50: OD 50, wall 1.8, bore 46.4 (confirm on the real pipe) |
| Serving | 4 tablespoons = 60 ml -> 35.5 mm of bore between the discs |
| Gears | module 1.5, disc 90 teeth (dia 138 over the tips), pinion 12 teeth: 7.5 : 1 |
| Force on a granule | ~0.06 N.m x 7.5 = 0.45 N.m at the disc -> ~12 N at the pipe axis (36 mm from the pivot) |
| Disc | 6 thick, 50 mm opening, pivot on an M5 bolt, 95 deg swing limited by an M4 bolt in an arc slot (homing without a sensor) |
| Printer | CR-10: 196 x 300 clear of the bed clips; largest part 172 x 148 |

Parts (each printed flat, no supports): `disc`, `pinion` (M3 set screw on the round shaft),
`mid_half` (deck the disc runs on + chamber wall + motor mount), `ring` (spacer round the disc),
`cap` (cover plate + socket for the pipe). Four M4 bolts clamp the stack.

Open: one motor instead of two (see the repo history for the decision).

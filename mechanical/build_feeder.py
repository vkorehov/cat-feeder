"""Build the cat feeder's printed parts in SolidWorks. Run on the SolidWorks PC through the
solidworks-mcp run_python tool (it provides sw, get, nothing, byref_int):

    PART = "disc"; exec(open(r"C:\\hw\\cat-feeder\\mechanical\\build_feeder.py").read())

PART: disc, disc_plain, pinion, coupling, mid_lower, mid_upper, spacer, cap, vibrator, magnet, pcb, battery, hall_board, hall_stand, bearing, pipe. PART = None only computes and prints the numbers.

Every part is modelled as printed: bed face at Y 0, growing up, no overhangs. X, Z are the plan
(pipe axis at X 0, Z 0; disc pivot at X PIVOT_X, Z 0); assemble.py places them.
All sizes in mm. See README.md for the design.
"""
import math

M = 0.001
MAG_SKETCH_SIGN = -1                           # Right Plane sketch x = -Z (found by building)
OUT = r"C:\hw\cat-feeder\mechanical"

# --- pipe and serving
PIPE_OD, PIPE_WALL = 50.0, 1.8                 # HT (PP) DN50; confirm on the real pipe
PIPE_ID = PIPE_OD - 2 * PIPE_WALL              # 46.4
SERVING_ML = 60.0                              # 4 tablespoons (15 ml each)
BORE_AREA = math.pi * (PIPE_ID / 2) ** 2
CHAMBER_H = SERVING_ML * 1000 / BORE_AREA      # between the two discs' faces
SPIGOT_L, SPIGOT_CHAMFER = 23.0, 1.0           # printed pipe end on each cap: a fitting's socket slides over it
SHOULDER_OD = 55.0                             # the fitting's mouth stops on it, above the bearing
# typical HT pipe piece with a push-fit socket (sizes typical, not measured on a real fitting)
HT_SPIGOT_L, HT_SOCKET_L, HT_SOCKET_ID, HT_SOCKET_WALL = 100.0, 46.0, 50.8, 2.0
HT_SEAL_FROM, HT_SEAL_L, HT_SEAL_ID, HT_SEAL_OD = 28.0, 10.0, 58.0, 62.0       # seal ring groove bulge, from the socket's floor

# --- gears (module 1.5, 20 deg): disc 90 teeth, pinion 12 -> 7.5 : 1
MODULE, Z_DISC, Z_PINION, PA = 1.5, 90, 12, math.radians(20)
FLANK_THIN, CENTRE_EXTRA = 0.1, 0.2            # backlash: each flank thinner, centres apart
PLAIN_DISC_RIM = 3.0                           # upper disc (not driven, no teeth): rim beyond its opening
DISC_T, RUN_CLEAR = 6.0, 0.3                   # disc thickness, gap to the plates each side
PIVOT_X = 36.0                                 # disc pivot from the pipe axis
DISC_HOLE_D = 50.0                             # the disc's opening: the full 50 mm pipe circle
HOLE_ANGLE = 95.0                              # disc hole away from the pipe when closed (deg round the pivot)
PIVOT_D, BOLT_D = 5.4, 4.4                     # M5 axle bolt through the coupling, M4 through bolts
BRG_OD, BRG_ID, BRG_W = 16.0, 5.0, 5.0         # the bearings: 625, 5 x 16 x 5 (measured)
BRG_FIT = 0.2                                  # pocket diameter over the bearing (prints tight)
NUT_H, NUT_HOLE_D = 4.0, 10.0                  # an M5 nut between the coupling's end and each bearing, turning in the cap
BAR = 12.0                                     # square coupling shaft joining the two discs (one motor drives both)
BAR_FIT = 0.2                                  # each side, in the discs' square holes
ARM_L, ARM_T = 26.0, 8.0                       # stop arm on the coupling: tip radius, thickness along the shaft
ARM_Y0 = 0.0                                   # arm's lower face above the chamber's middle: it passes over the controller board
STOP_RIB_T = 5.0                               # stop ribs in the middle halves, +-HOLE_ANGLE from the rest position
MOTOR_ANGLE = 90.0                             # pinion round the pivot from the pipe direction (deg): beside the pipe

# --- motor (build_motor.py)
MOTOR_BODY, MOTOR_H, MOTOR_PILOT_D, MOTOR_SHAFT_L, MOTOR_PITCH = 39.2, 20.0, 22.0, 17.5, 30.7

# --- vibration motor (shakes the granules loose): disc dia 29 x 6.3 (measured), in a ring on the lower deck
VIB_D, VIB_H, VIB_FIT, VIB_WALL = 29.0, 6.3, 0.2, 1.6
VIB_X, VIB_Z = 74.0, -56.5                     # beside the controller board and the stepper, clear of the wall screw's screwdriver
VIB_WIRE_W = 6.0                               # gap in the ring for the wires, towards the controller board

# --- home sensor: magnet in the stop arm, passing over a Hall sensor on the controller board at the rest position
# (both discs closed); the other positions by step count
MAG_D, MAG_T, MAG_FIT = 5.0, 5.0, 0.2          # round neodymium magnet, dia 5 x 5 (measured)
MAG_R = 20.0                                   # magnet from the pivot axis, along the arm
PILOT_D = 2.6                                  # M3 screw cutting its own thread
# Prototype only (no controller board yet): a KY-024 Hall board (49E + LM393) on a printed stand, screwed into the
# deck where the cell lies later, with its sensor at the same spot under the magnet.
HALL_L, HALL_W, HALL_T = 35.0, 15.0, 1.6       # KY-024 board, 35 x 15 (measured)
HALL_HOLE_FROM_END, HALL_HOLE_D = 8.5, 3.0     # its M3 hole: on the centre line, 8.5 from the pin header edge (measured)
HALL_SENSOR_AHEAD = 4.0                        # sensor body's middle beyond the board's fork end (leads can be bent)
HALL_GAP = 1.75                                # arm's face to the sensor's top
STAND_BASE_T = 2.0                             # the stand's base plate

# --- controller board (stepper driver + BLE microcontroller + Hall sensor on one PCB) and battery, on the lower part
# beyond the pivot, under the stop arm. The battery lies flat on the deck (turned across the board), the board on
# four posts over it: the cell is the ground under the board. The board has the LEAKCAM main board's size (the ground
# length that suits its 2.4 GHz antenna); its antenna end hangs free beyond the deck, the cell and the upper disc.
PCB_L, PCB_W, PCB_T = 64.9, 36.9, 1.6          # X x Z: LEAKCAM main board as made
ANT_L = 10.0                                   # antenna end (+X): no holes, no battery or deck under it (rough, as on LEAKCAM)
PCB_SENSOR_X = 10.0                            # Hall sensor on the board's centre line, from its inner end
PCB_HOLE_INSET, PCB_HOLE_D = 3.5, 3.2          # four M3 holes: at the inner end's corners and just inside the antenna end
BAT_L, BAT_W, BAT_T = 50.0, 35.0, 5.5          # Li-ion pouch cell 1000 mAh: 50 x 35 (measured), thickness ASSUMED
PCB_POST, PCB_POST_H = 7.0, BAT_T + 0.5        # square posts under the holes: the cell fits between them
BAT_STOP = (11.0, 2.0)                         # low walls at the cell's two ends: length, thickness

# --- housing plates
DECK_T, CAP_T, WALL_T = 4.0, 3.0, 2.4
RING_T = DISC_T + 2 * RUN_CLEAR                # 6.6
MID_H = (CHAMBER_H - 2 * RUN_CLEAR) / 2        # one middle half; the two make the chamber
BACK_X, BACK_Z = -37.0, 22.0                   # two M4 bolts behind the pipe, just outside the discs
BLOCK = 10.0                                   # square blocks and spacers round them
WALL_HOLE_D, WALL_HOLE_Z = 4.5, 35.0           # wall screws: two per middle part, through the back flange (along X)
FLANGE_T, FLANGE_Z = 3.0, 42.0                 # back flange against the wall: thickness, half width
HUB_D, HUB_L, SHAFT_BORE, SETSCREW_D = 16.0, 8.2, 5.2, 2.6

RP_DISC, RP_PIN = MODULE * Z_DISC / 2, MODULE * Z_PINION / 2
CENTRE = RP_DISC + RP_PIN + CENTRE_EXTRA
a = math.radians(MOTOR_ANGLE)
PINION_X, PINION_Z = PIVOT_X - CENTRE * math.cos(a), CENTRE * math.sin(a)   # this part's motor at -Z
BAR_L = 2 * (MID_H + RING_T + CAP_T - NUT_H)                                # bearing to bearing less the two nuts
BAR_HOLE_D = BAR * math.sqrt(2) + 0.6                                       # round hole in the decks
h = math.radians(HOLE_ANGLE)
HOLE_X, HOLE_Z = -PIVOT_X * math.cos(h), PIVOT_X * math.sin(h)             # disc's own axes (pivot at 0, 0)


def gear(z, gap_at=None):
    """Outline of an involute spur gear, tooth centred at angle 0 (or a gap centred at gap_at deg)."""
    rp = MODULE * z / 2
    rb, ra, rf = rp * math.cos(PA), rp + MODULE, rp - 1.25 * MODULE
    inv = lambda x: math.tan(x) - x
    half = math.pi / (2 * z) - FLANK_THIN / rp
    r0 = max(rb, rf)
    rs = [r0 + (ra - r0) * i / 6 for i in range(7)]
    th = [half + inv(PA) - inv(math.acos(min(1.0, rb / r))) for r in rs]
    assert th[-1] * ra * 2 >= 0.6, "tooth tip thinner than 0.6"
    pitch = 2 * math.pi / z
    off = 0.0 if gap_at is None else math.radians(gap_at) + pitch / 2
    pts = []
    for k in range(z):
        c = k * pitch + off
        flank = ([(rf, th[0])] if rf < rb else []) + list(zip(rs, th))
        for r, t in flank:
            pts.append((r * math.cos(c - t), r * math.sin(c - t)))
        for r, t in reversed(flank):
            pts.append((r * math.cos(c + t), r * math.sin(c + t)))
        pts.append((rf * math.cos(c + pitch / 2), rf * math.sin(c + pitch / 2)))    # root middle
    return pts, rf, ra


def stop_rib(side):
    """Rib from the chamber wall that the stop arm meets, HOLE_ANGLE from the rest position (side +1 / -1 in Z)."""
    t = math.radians(HOLE_ANGLE - 90)
    u = (-math.sin(t), side * math.cos(t))              # the arm's direction at this stop
    n = (-math.cos(t), -side * math.sin(t))             # from the arm's face towards the pipe
    p = lambda s_, t_: (PIVOT_X + BAR / 2 * n[0] + s_ * u[0] + t_ * n[0], BAR / 2 * n[1] + s_ * u[1] + t_ * n[1])
    return [p(9.5, 0), p(ARM_L, 0), p(ARM_L, STOP_RIB_T), p(9.5, STOP_RIB_T + 1.5)]


def margin(poly, x, z):
    """Distance from (x, z) to the nearest edge of the polygon (negative: outside)."""
    d, inside, n = 1e9, False, len(poly)
    for i in range(n):
        (xa, za), (xb, zb) = poly[i], poly[(i + 1) % n]
        t = max(0.0, min(1.0, ((x - xa) * (xb - xa) + (z - za) * (zb - za)) / ((xb - xa) ** 2 + (zb - za) ** 2)))
        d = min(d, math.hypot(x - xa - t * (xb - xa), z - za - t * (zb - za)))
        if (za > z) != (zb > z) and x < xa + (z - za) * (xb - xa) / (zb - za):
            inside = not inside
    return d if inside else -d


# ---------------------------------------------------------------- outlines (plan X, Z)
mh = MOTOR_BODY / 2 + 2.5
CHAMBER_OD = PIPE_ID + 6.0
BACK = BACK_X - BLOCK / 2                       # back face of all parts: against the wall
back = [(32, 29), (BACK + 6, 30), (BACK + 6, FLANGE_Z), (BACK, FLANGE_Z), (BACK, -FLANGE_Z), (BACK + 6, -FLANGE_Z)]
HALL_X0 = PIVOT_X + MAG_R + HALL_SENSOR_AHEAD   # prototype board's fork end; it runs out along +X
HALL_HOLE_X = HALL_X0 + HALL_L - HALL_HOLE_FROM_END
HALL_SEAT_Y = MID_H + ARM_Y0 - HALL_GAP - 0.75 - HALL_T        # board's underside above the bed (sensor 1.5 thick, in the board's plane)
HALL_PADS = [(HALL_HOLE_X - 5, -HALL_W / 2, HALL_HOLE_X + 5, HALL_W / 2), (HALL_X0 + 1, -HALL_W / 2, HALL_X0 + 4, HALL_W / 2)]
PCB_X0 = PIVOT_X + MAG_R - PCB_SENSOR_X         # board's inner end: its sensor under the magnet at rest
PCB_HOLES_X = (PCB_HOLE_INSET, PCB_L - ANT_L - PCB_HOLE_INSET)             # from the inner end
PCB_HOLES = [(PCB_X0 + dx, dz) for dx in PCB_HOLES_X for dz in (-PCB_W / 2 + PCB_HOLE_INSET, PCB_W / 2 - PCB_HOLE_INSET)]
BAT_SLOT = (PCB_X0 + PCB_HOLES_X[0] + PCB_POST / 2, PCB_X0 + PCB_HOLES_X[1] - PCB_POST / 2)       # between the posts
BAT_X0 = (BAT_SLOT[0] + BAT_SLOT[1] - BAT_W) / 2                           # the cell: 35 along the board, 50 across
BAT_STOPS = [(BAT_X0 + BAT_W / 2 - BAT_STOP[0] / 2, sz * (BAT_L / 2 + 0.3) - (BAT_STOP[1] if sz < 0 else 0),
              BAT_X0 + BAT_W / 2 + BAT_STOP[0] / 2, sz * (BAT_L / 2 + 0.3) + (BAT_STOP[1] if sz > 0 else 0)) for sz in (-1, 1)]
TONGUE_X1, TONGUE_Z = PCB_X0 + PCB_L - ANT_L + 1.0, BAT_L / 2 + 0.3 + BAT_STOP[1] + 0.7
VIB_RING_OD = VIB_D + VIB_FIT + 2 * VIB_WALL
VIB_DECK = (VIB_X + VIB_RING_OD / 2 + 1.5, VIB_Z - VIB_RING_OD / 2 - 1.5)   # deck corner round the vibrator
WINDOW = (24.0, -50.0, 50.0, -30.0)             # deck left open between the chamber, the motor tab and the vibrator
# lower middle part's deck: chamber ring + back flange + pivot + motor tab (-Z) + vibrator + tongue under the cell and the board
DECK_LOWER = back + [(BACK + 6, -30), (-13, -28), (PINION_X - mh, -PINION_Z + mh), (PINION_X - mh, -PINION_Z - mh),
                     (PINION_X + mh, -PINION_Z - mh), (PINION_X + mh, VIB_DECK[1]), VIB_DECK, (VIB_DECK[0], -TONGUE_Z),
                     (TONGUE_X1, -TONGUE_Z), (TONGUE_X1, TONGUE_Z), (PCB_X0, TONGUE_Z)]
# upper middle part's deck (as printed: turned over in use): chamber ring + back flange + pivot + the shelf the
# upper disc's opening rides over, so the granules left in it do not spill
DECK_UPPER = back + [(13, -62), (56, -62), (67, -50), (67, -18), (50, 14)]
# cap's plate: socket + back bolts + pivot bolt
BRG_BLOCK = (PIPE_ID / 2 + 1.0, -BRG_OD / 2 - 3, PIVOT_X + BRG_OD / 2 + 3, BRG_OD / 2 + 3)     # runs into the shoulder
SHOULDER_H = BRG_W + 0.5                        # shoulder top above the cap plate
CAP = [(BACK, -BACK_Z - BLOCK / 2), (BACK, BACK_Z + BLOCK / 2), (10, 33), (BRG_BLOCK[2], BRG_BLOCK[3]), (BRG_BLOCK[2], BRG_BLOCK[1]), (10, -33)]

# ---------------------------------------------------------------- numbers and gap checks
_, RF_DISC, RA_DISC = gear(Z_DISC)
_, RF_PIN, RA_PIN = gear(Z_PINION)
sweep = [(PIVOT_X - PIVOT_X * math.cos(math.radians(d)), -PIVOT_X * math.sin(math.radians(d))) for d in range(0, int(HOLE_ANGLE) + 1, 5)]
checks = {
    "chamber height": CHAMBER_H,
    "middle half height": MID_H,
    "ratio": Z_DISC / Z_PINION,
    "shaft end beyond the pinion's disc": MOTOR_SHAFT_L - DECK_T - RING_T,
    "disc seal round the pipe bore when closed": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2,
    "disc hole to tooth root": RF_DISC - (PIVOT_X + DISC_HOLE_D / 2),
    "disc hole to coupling hole": PIVOT_X - DISC_HOLE_D / 2 - (BAR / 2 + BAR_FIT) / math.cos(math.radians(HOLE_ANGLE - 90)),
    "disc tips to the back bolt blocks": math.hypot(PIVOT_X - (BACK_X + BLOCK / 2), BACK_Z - BLOCK / 2) - RA_DISC,
    "pinion root to shaft bore": RF_PIN - SHAFT_BORE / 2,
    "lower deck round the chamber wall": min(margin(DECK_LOWER, CHAMBER_OD / 2 * math.cos(t / 10), CHAMBER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "upper deck round the chamber wall": min(margin(DECK_UPPER, CHAMBER_OD / 2 * math.cos(t / 10), CHAMBER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "upper deck under the disc opening's sweep": min(margin(DECK_UPPER, x, z) for x, z in sweep) - DISC_HOLE_D / 2,
    "decks round the coupling hole": min(margin(d, PIVOT_X, 0) for d in (DECK_LOWER, DECK_UPPER)) - BAR_HOLE_D / 2,
    "decks under the stop ribs": min(margin(d, x, z) for d in (DECK_LOWER, DECK_UPPER) for sd in (1, -1) for x, z in stop_rib(sd)) + 0.6,
    "lower deck round the motor": min(margin(DECK_LOWER, PINION_X + sx * MOTOR_BODY / 2, -PINION_Z + sz * MOTOR_BODY / 2) for sx in (-1, 1) for sz in (-1, 1)),
    "lower deck round the vibrator ring": margin(DECK_LOWER, VIB_X, VIB_Z) - VIB_RING_OD / 2,
    "vibrator ring to the stepper": math.hypot(max(0, (PINION_X - MOTOR_BODY / 2) - VIB_X, VIB_X - (PINION_X + MOTOR_BODY / 2)), max(0, VIB_Z - (-PINION_Z + MOTOR_BODY / 2))) - VIB_RING_OD / 2 + 0.4,
    "vibrator ring to the battery": (-BAT_L / 2) - (VIB_Z + VIB_RING_OD / 2),
    "vibrator ring below the wall screw's screwdriver line": (-WALL_HOLE_Z - 4.5) - (VIB_Z + VIB_RING_OD / 2),
    "magnet bore to the arm's faces": (BAR - MAG_D - MAG_FIT) / 2,
    "magnet bore to the arm's tip": ARM_L - MAG_R - (MAG_D + MAG_FIT) / 2,
    "magnet bore to the shaft": MAG_R - (MAG_D + MAG_FIT) / 2 - BAR / 2,
    "lower deck round the controller board's posts": min(margin(DECK_LOWER, x + sx * PCB_POST / 2, z + sz * PCB_POST / 2) for x, z in PCB_HOLES for sx in (-1, 1) for sz in (-1, 1)) + 0.6,
    "lower deck round the battery stops": min(margin(DECK_LOWER, x, z) for x0, z0, x1, z1 in BAT_STOPS for x in (x0, x1) for z in (z0, z1)),
    "controller board's inner end to the coupling": PCB_X0 - PIVOT_X - BAR / math.sqrt(2),
    "battery between the board's posts": (BAT_SLOT[1] - BAT_SLOT[0] - BAT_W) / 2,
    "battery clear of the antenna end": (PCB_X0 + PCB_L - ANT_L) - (BAT_X0 + BAT_W),
    "antenna end beyond the deck": (PCB_X0 + PCB_L) - TONGUE_X1,
    "antenna end beyond the upper disc": (PCB_X0 + PCB_L - ANT_L) - (PIVOT_X + PIVOT_X + DISC_HOLE_D / 2 + PLAIN_DISC_RIM) + 0.6,
    "arm over the board (parts up to 4 high under its sweep)": (MID_H + ARM_Y0) - (DECK_T + PCB_POST_H + PCB_T + 4.0),
    "magnet to the sensor (1 high), must be under 8": 8.0 - ((MID_H + ARM_Y0) - (DECK_T + PCB_POST_H + PCB_T + 1.0)),
    "arm to the upper deck": (MID_H - DECK_T) - (ARM_Y0 + ARM_T),
    "board (parts 6 high) to the upper disc": (2 * MID_H + RUN_CLEAR) - (DECK_T + PCB_POST_H + PCB_T + 6.0),
    "prototype Hall board's stand on the deck": margin(DECK_LOWER, HALL_PADS[0][2], HALL_W / 2),
    "prototype Hall board's stand between the board's posts": min(HALL_PADS[1][0] - (PCB_X0 + PCB_HOLES_X[0] + PCB_POST / 2), (PCB_X0 + PCB_HOLES_X[1] - PCB_POST / 2) - HALL_PADS[0][2]),
    "prototype Hall board's stand between the battery stops": BAT_L / 2 - HALL_W / 2,
    "prototype Hall board's trimmer (10 high) to the upper disc": (2 * MID_H + RUN_CLEAR) - (HALL_SEAT_Y + HALL_T + 10),
    "prototype Hall board's tall parts beyond the arm's sweep": (HALL_X0 + 8) - PIVOT_X - ARM_L,
    "deck window to the chamber wall": math.hypot(WINDOW[0], WINDOW[3]) - CHAMBER_OD / 2,
    "deck window to the stop rib": min(-z for x, z in stop_rib(-1)) and (-WINDOW[3]) - max(-z for x, z in stop_rib(-1)),
    "deck window to the vibrator ring": (VIB_X - VIB_RING_OD / 2) - WINDOW[2],
    "deck window to the motor tab": WINDOW[1] - (-PINION_Z + mh),
    "deck window to the deck's edge": margin(DECK_LOWER, WINDOW[0], WINDOW[1]),
    "deck window to the tongue": -TONGUE_Z - WINDOW[3] + 0.6 if WINDOW[2] > PCB_X0 else 9.9,
    "wall screw hole to the flange's edges": (MID_H - DECK_T - WALL_HOLE_D) / 2,
    "wall screw hole to the flange's end": FLANGE_Z - WALL_HOLE_Z - WALL_HOLE_D / 2,
    "wall screw head (dia 9) to the bolt block": WALL_HOLE_Z - 4.5 - (BACK_Z + BLOCK / 2),
    "screwdriver line past the chamber wall": WALL_HOLE_Z - 4.5 - CHAMBER_OD / 2,
    "cap round the shoulder": min(margin(CAP, SHOULDER_OD / 2 * math.cos(t / 10), SHOULDER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "bearing pocket to the bore": PIVOT_X - (BRG_OD + BRG_FIT) / 2 - PIPE_ID / 2,
    "axle nut (M5 lock nut, 9.2 over corners) to the fitting's socket": PIVOT_X - 4.6 - (HT_SOCKET_ID / 2 + HT_SOCKET_WALL),
    "fitting's seal bulge above the axle lock nut (5 high + 1 of bolt)": (SHOULDER_H + HT_SOCKET_L - HT_SEAL_FROM - HT_SEAL_L - HT_SOCKET_WALL) - (BRG_W + 6.0) + 0.6,
    "spigot wall": PIPE_WALL - 1.2 + 0.6,
    "fitting socket on the spigot (radial)": (HT_SOCKET_ID - PIPE_OD) / 2 + 0.6,
    "bearing ledge in the cap": (BRG_OD - NUT_HOLE_D) / 2,
    "coupling inside each disc": BAR_L / 2 - (MID_H + RUN_CLEAR) ,
    "motor to the chamber wall": math.hypot(PINION_X - math.copysign(min(abs(PINION_X), MOTOR_BODY / 2), PINION_X), PINION_Z - MOTOR_BODY / 2) - CHAMBER_OD / 2,
    "motor to the stop arm's sweep": math.hypot(max(0, abs(PINION_X - PIVOT_X) - MOTOR_BODY / 2), PINION_Z - MOTOR_BODY / 2) - ARM_L,
    "motor top to the other half's deck": (2 * MID_H - DECK_T) - (DECK_T + MOTOR_H),
    "coupling corner to chamber wall": PIVOT_X - CHAMBER_OD / 2 - BAR / math.sqrt(2),
    "coupling corner to stop rib": math.hypot(BAR / 2, 9.5) - BAR / math.sqrt(2),
    "stop rib root inside the chamber wall": math.hypot(*stop_rib(1)[3]) - PIPE_ID / 2,
    "chamber wall beyond the stop rib root": CHAMBER_OD / 2 - math.hypot(*stop_rib(1)[3]),
}
for k, v in checks.items():
    print(f"{k:66s} {v:7.2f}")
    assert k in ("chamber height", "middle half height", "ratio") or v >= 0.6, k
print(f"pinion at X {PINION_X:.2f} Z {-PINION_Z:.2f}; disc hole (disc axes) X {HOLE_X:.2f} Z {HOLE_Z:.2f}")

# ---------------------------------------------------------------- SolidWorks helpers
if PART:
    model = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
    sm, fm, ext = model.SketchManager, model.FeatureManager, model.Extension
    sm.AddToDB = True


def sketch(rects=(), circles=(), polys=()):     # Top Plane: sketch (x, y) = model (X, -Z)
    model.ClearSelection2(True)
    assert ext.SelectByID2("Top Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for x0, z0, x1, z1 in rects:
        sm.CreateCornerRectangle(x0 * M, -z0 * M, 0, x1 * M, -z1 * M, 0)
    for x, z, d in circles:
        sm.CreateCircleByRadius(x * M, -z * M, 0, d / 2 * M)
    for pts in polys:
        for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
            sm.CreateLine(xa * M, -za * M, 0, xb * M, -zb * M, 0)
    sm.InsertSketch(True)


def boss(name, y0, y1, **kw):
    sketch(**kw)
    f = fm.FeatureExtrusion3(True, False, False, 0, 0, (y1 - y0) * M, 0, False, False, False, False, 0, 0,
                             False, False, False, False, True, True, True, 3 if y0 else 0, y0 * M, False)
    assert f is not None, name
    f.Name = name


def cut(name, y0, y1, **kw):                    # removes Y y0..y1
    sketch(**kw)
    f = fm.FeatureCut4(True, False, True, 0, 0, (y1 - y0) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False,
                       3 if y0 else 0, y0 * M, False, False)
    assert f is not None, name
    f.Name = name


def sq(x, z, s):
    return (x - s / 2, z - s / 2, x + s / 2, z + s / 2)


def finish(name, expect):
    sm.AddToDB = False
    print(name, "box", [round(v * 1000, 2) for v in model.GetPartBox(True)], "expect", expect)
    e, w = byref_int(), byref_int()
    print("saved:", ext.SaveAs(OUT + "\\" + name + ".SLDPRT", 0, 1, nothing(), e, w), e.value)


BACK_HOLES = [(BACK_X, z, BOLT_D) for z in (-BACK_Z, BACK_Z)]

# ---------------------------------------------------------------- parts
if PART == "disc":            # gate disc = 90-tooth gear; axes: pivot at 0, 0; the pipe is towards -X
    pts, rf, ra = gear(Z_DISC)
    boss("Gear disc", 0, DISC_T, polys=[pts])
    cut("Serving hole", 0, DISC_T, circles=[(HOLE_X, HOLE_Z, DISC_HOLE_D)])
    cut("Coupling hole", 0, DISC_T, rects=[sq(0, 0, BAR + 2 * BAR_FIT)])
    finish("disc", f"X,Z +-{ra} Y 0..{DISC_T}")

elif PART == "disc_plain":    # upper gate disc: not driven, so no teeth; same opening and shaft hole as the gear disc
    d = 2 * (PIVOT_X + DISC_HOLE_D / 2 + PLAIN_DISC_RIM)
    boss("Disc", 0, DISC_T, circles=[(0, 0, d)])
    cut("Serving hole", 0, DISC_T, circles=[(HOLE_X, HOLE_Z, DISC_HOLE_D)])
    cut("Coupling hole", 0, DISC_T, rects=[sq(0, 0, BAR + 2 * BAR_FIT)])
    finish("disc_plain", f"X,Z +-{d / 2} Y 0..{DISC_T}")

elif PART == "pinion":        # 12 teeth + hub with an M3 set screw on the round 5 mm shaft
    pts, rf, ra = gear(Z_PINION)       # a tooth towards the pivot: the disc has a gap there (motor at 90 deg)
    boss("Gear", 0, DISC_T, polys=[pts])
    boss("Hub", DISC_T, DISC_T + HUB_L, circles=[(0, 0, HUB_D)])
    cut("Shaft bore", 0, DISC_T + HUB_L, circles=[(0, 0, SHAFT_BORE)])
    model.ClearSelection2(True)                 # set screw: radial hole from the Front Plane (X, Y)
    assert ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(0, (DISC_T + HUB_L - 2.9) * M, 0, SETSCREW_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(True, False, False, 0, 0, (HUB_D / 2 + 1) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None
    f.Name = "Set screw pilot M3"
    finish("pinion", f"X,Z +-{ra} Y 0..{DISC_T + HUB_L}")

elif PART == "coupling":      # square shaft through both discs + stop arm; printed lying, shaft along X, pivot axis at Y BAR/2, Z 0
    boss("Shaft", 0, BAR, rects=[(-BAR_L / 2, -BAR / 2, BAR_L / 2, BAR / 2)])
    boss("Stop arm", 0, BAR, rects=[(ARM_Y0, BAR / 2 - 0.5, ARM_Y0 + ARM_T, ARM_L)])       # shaft's X = up in use
    model.ClearSelection2(True)                 # M5 pivot bolt bore along the shaft, from the Right Plane (Y, Z)
    assert ext.SelectByID2("Right Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(0, BAR / 2 * M, 0, PIVOT_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(False, False, False, 1, 1, 0, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None
    f.Name = "Pivot bolt bore M5"
    model.ClearSelection2(True)                 # magnet bore through the arm, along the shaft
    assert ext.SelectByID2("Right Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(MAG_SKETCH_SIGN * MAG_R * M, BAR / 2 * M, 0, (MAG_D + MAG_FIT) / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(False, False, False, 1, 1, 0, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None, "magnet bore"
    f.Name = "Magnet bore"
    finish("coupling", f"X +-{BAR_L / 2:.2f} Y 0..{BAR} Z {-BAR / 2}..{ARM_L}")

elif PART in ("mid_lower", "mid_upper"):    # deck on the bed (a disc runs on it), walls up; the two make the chamber
    lower = PART == "mid_lower"                 # lower: motor tab; upper (turned over in use): shelf under the disc's opening
    boss("Deck", 0, DECK_T, polys=[DECK_LOWER if lower else DECK_UPPER])
    boss("Chamber wall", DECK_T, MID_H, circles=[(0, 0, CHAMBER_OD), (0, 0, PIPE_ID)])
    boss("Back bolt blocks", DECK_T, MID_H, rects=[sq(BACK_X, z, BLOCK) for z in (-BACK_Z, BACK_Z)])
    boss("Back flange", DECK_T, MID_H, rects=[(BACK, -FLANGE_Z, BACK + FLANGE_T, FLANGE_Z)])
    boss("Back web to the chamber", DECK_T, MID_H, rects=[(BACK, -3, -PIPE_ID / 2 - 1.5, 3)])
    boss("Stop rib +Z", DECK_T, MID_H, polys=[stop_rib(1)])
    boss("Stop rib -Z", DECK_T, MID_H, polys=[stop_rib(-1)])
    cut("Chamber bore", 0, DECK_T, circles=[(0, 0, PIPE_ID)])
    cut("Coupling hole", 0, DECK_T, circles=[(PIVOT_X, 0, BAR_HOLE_D)])
    cut("Back bolt holes", 0, MID_H, circles=BACK_HOLES)
    if lower:
        p = MOTOR_PITCH / 2
        screws = [(PINION_X + dx, -PINION_Z + dz) for dx in (-p, p) for dz in (-p, p)]
        cut("Motor pilot", 0, DECK_T, circles=[(PINION_X, -PINION_Z, MOTOR_PILOT_D + 0.4)])
        cut("Motor screw holes M3", 0, DECK_T, circles=[(x, z, 3.4) for x, z in screws])
        cut("Motor screw heads (countersunk M3)", 0, 1.8, circles=[(x, z, 6.4) for x, z in screws])
        boss("Vibrator ring", DECK_T, DECK_T + VIB_H, circles=[(VIB_X, VIB_Z, VIB_RING_OD), (VIB_X, VIB_Z, VIB_D + VIB_FIT)])
        cut("Vibrator wire gap", DECK_T, DECK_T + VIB_H,       # towards the controller board
            rects=[(VIB_X - VIB_WIRE_W / 2, VIB_Z + VIB_D / 2 - 1.5, VIB_X + VIB_WIRE_W / 2, VIB_Z + VIB_RING_OD / 2 + 0.5)])
        boss("Controller board posts", DECK_T, DECK_T + PCB_POST_H, rects=[sq(x, z, PCB_POST) for x, z in PCB_HOLES])
        cut("Controller board screw pilots M3", 0, DECK_T + PCB_POST_H, circles=[(x, z, PILOT_D) for x, z in PCB_HOLES])
        cut("Prototype Hall stand screw pilot M3", 0, DECK_T, circles=[(HALL_HOLE_X, 0, PILOT_D)])
        boss("Battery end stops", DECK_T, DECK_T + BAT_T - 0.5, rects=BAT_STOPS)
        cut("Deck window", 0, DECK_T, rects=[WINDOW])
    model.ClearSelection2(True)                 # wall screw holes along X, from the Right Plane (sketch x = Z, y = Y)
    assert ext.SelectByID2("Right Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for z in (-WALL_HOLE_Z, WALL_HOLE_Z):
        sm.CreateCircleByRadius(z * M, (DECK_T + MID_H) / 2 * M, 0, WALL_HOLE_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(False, False, False, 1, 1, 0, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None
    f.Name = "Wall screw holes"
    finish(PART, f"X {BACK}..{TONGUE_X1 if lower else 67} Z {-PINION_Z - mh if lower else -62}..{FLANGE_Z} Y 0..{MID_H:.2f}")

elif PART == "spacer":        # between a middle half and a cap at each back bolt, as thick as the disc's slot
    boss("Spacer", 0, RING_T, rects=[sq(0, 0, BLOCK)])
    cut("Bolt hole", 0, RING_T, circles=[(0, 0, BOLT_D)])
    finish("spacer", f"X,Z +-{BLOCK / 2} Y 0..{RING_T}")

elif PART == "cap":           # printed 50 mm pipe end (spigot) on a small plate + bearing pocket
    boss("Plate", 0, CAP_T, polys=[CAP])
    top = CAP_T + SHOULDER_H + SPIGOT_L
    boss("Shoulder", CAP_T, CAP_T + SHOULDER_H, circles=[(0, 0, SHOULDER_OD), (0, 0, PIPE_ID)])
    boss("Spigot", CAP_T + SHOULDER_H, top, circles=[(0, 0, PIPE_OD), (0, 0, PIPE_ID)])
    model.ClearSelection2(True)                 # lead-in for the fitting's seal ring
    assert ext.SelectByID2("", "EDGE", PIPE_OD / 2 * M, top * M, 0, False, 0, nothing(), 0)
    f = fm.InsertFeatureChamfer(4, 1, SPIGOT_CHAMFER * M, math.radians(60), 0, 0, 0, 0)
    assert f is not None, "chamfer"
    f.Name = "Spigot lead-in"
    cut("Bore", 0, CAP_T, circles=[(0, 0, PIPE_ID)])
    boss("Bearing block", CAP_T, CAP_T + BRG_W, rects=[BRG_BLOCK])
    cut("Bearing pocket", CAP_T, CAP_T + BRG_W, circles=[(PIVOT_X, 0, BRG_OD + BRG_FIT)])
    cut("Axle nut hole", 0, CAP_T, circles=[(PIVOT_X, 0, NUT_HOLE_D)])
    cut("Back bolt holes", 0, CAP_T, circles=BACK_HOLES)
    finish("cap", f"X {BACK}..{BRG_BLOCK[2]} Z +-33 Y 0..{top}")

elif PART == "bearing":       # 625: 5 x 16 x 5
    boss("Bearing 625", 0, BRG_W, circles=[(0, 0, BRG_OD), (0, 0, BRG_ID)])
    finish("bearing_625", f"X,Z +-{BRG_OD / 2} Y 0..{BRG_W}")

elif PART == "pipe":          # HT DN50 pipe piece: plain end at Y 0, push-fit socket with its seal groove at the other end
    y1, y2 = HT_SPIGOT_L, HT_SPIGOT_L + HT_SOCKET_L
    od = HT_SOCKET_ID + 2 * HT_SOCKET_WALL
    boss("Pipe", 0, y1, circles=[(0, 0, PIPE_OD), (0, 0, PIPE_ID)])
    boss("Socket floor", y1 - HT_SOCKET_WALL, y1, circles=[(0, 0, od), (0, 0, PIPE_ID)])
    boss("Socket", y1, y2, circles=[(0, 0, od), (0, 0, HT_SOCKET_ID)])
    boss("Seal groove bulge", y1 + HT_SEAL_FROM - HT_SOCKET_WALL, y1 + HT_SEAL_FROM + HT_SEAL_L + HT_SOCKET_WALL,
         circles=[(0, 0, HT_SEAL_OD), (0, 0, HT_SOCKET_ID)])
    cut("Seal groove", y1 + HT_SEAL_FROM, y1 + HT_SEAL_FROM + HT_SEAL_L, circles=[(0, 0, HT_SEAL_ID)])
    finish("pipe_ht50", f"X,Z +-{HT_SEAL_OD / 2} Y 0..{y2}")

elif PART == "vibrator":      # vibration motor, a plain disc
    boss("Vibration motor", 0, VIB_H, circles=[(0, 0, VIB_D)])
    finish("vibrator", f"X,Z +-{VIB_D / 2} Y 0..{VIB_H}")

elif PART == "magnet":
    boss("Magnet", 0, MAG_T, circles=[(0, 0, MAG_D)])
    finish("magnet", f"X,Z +-{MAG_D / 2} Y 0..{MAG_T}")

elif PART == "pcb":           # controller board, rough: inner end at X 0, centre line Z 0, antenna end at X PCB_L
    boss("Board", 0, PCB_T, rects=[(0, -PCB_W / 2, PCB_L, PCB_W / 2)])
    boss("Antenna area (2.4 GHz, as LEAKCAM)", PCB_T, PCB_T + 0.2, rects=[(PCB_L - ANT_L + 1.0, -PCB_W / 2 + 0.5, PCB_L - 0.5, PCB_W / 2 - 0.5)])
    boss("Hall sensor", PCB_T, PCB_T + 1.0, rects=[sq(PCB_SENSOR_X, 0, 3.0)])
    cut("Holes M3", 0, PCB_T, circles=[(x - PCB_X0, z, PCB_HOLE_D) for x, z in PCB_HOLES])
    finish("pcb", f"X 0..{PCB_L} Z +-{PCB_W / 2} Y 0..{PCB_T + 1.0}")

elif PART == "battery":       # Li-ion pouch cell, corner at X 0, Z 0
    boss("Cell", 0, BAT_T, rects=[(0, 0, BAT_W, BAT_L)])
    finish("battery", f"X 0..{BAT_W} Z 0..{BAT_L} Y 0..{BAT_T}")

elif PART == "hall_board":    # KY-024 (prototype): board at Y 0..HALL_T, fork end at X 0, sensor ahead of it, trimmer on top
    boss("Board", 0, HALL_T, rects=[(0, -HALL_W / 2, HALL_L, HALL_W / 2)])
    boss("Sensor 49E on its leads", 0.05, 1.55, rects=[(-HALL_SENSOR_AHEAD - 1.5, -2, 0.5, 2)])
    boss("Trimmer", HALL_T, HALL_T + 10, rects=[(10, -5, 20, 5)])
    cut("Mounting hole", 0, HALL_T, circles=[(HALL_L - HALL_HOLE_FROM_END, 0, HALL_HOLE_D)])
    finish("hall_board", f"X {-HALL_SENSOR_AHEAD - 1.5}..{HALL_L} Z +-{HALL_W / 2} Y 0..{HALL_T + 10}")

elif PART == "hall_stand":    # prototype: carries the KY-024 at the magnet's height; one M3 x 16 through board and stand into the deck
    x0 = HALL_PADS[1][0]      # plan X of the stand's front; part axes: X from there, Z as the plan
    h = HALL_SEAT_Y - DECK_T
    boss("Base", 0, STAND_BASE_T, rects=[(0, -HALL_W / 2, HALL_PADS[0][2] - x0, HALL_W / 2)])
    boss("Pads under the board", STAND_BASE_T, h, rects=[(a - x0, b, c - x0, d) for a, b, c, d in HALL_PADS])
    cut("Screw hole M3", 0, h, circles=[(HALL_HOLE_X - x0, 0, 3.4)])
    finish("hall_stand", f"X 0..{HALL_PADS[0][2] - x0} Z +-{HALL_W / 2} Y 0..{h:.2f}")

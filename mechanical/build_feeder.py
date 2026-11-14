"""Build the cat feeder's printed parts in SolidWorks. Run on the SolidWorks PC through the
solidworks-mcp run_python tool (it provides sw, get, nothing, byref_int):

    PART = "disc"; exec(open(r"C:\\hw\\cat-feeder\\mechanical\\build_feeder.py").read())

PART: disc, pinion, mid_half, ring, cap. PART = None only computes and prints the numbers.

Every part is modelled as printed: bed face at Y 0, growing up, no overhangs. X, Z are the plan
(pipe axis at X 0, Z 0; disc pivot at X PIVOT_X, Z 0); assemble.py places them.
All sizes in mm. See README.md for the design.
"""
import math

M = 0.001
OUT = r"C:\hw\cat-feeder\mechanical"

# --- pipe and serving
PIPE_OD, PIPE_WALL = 50.0, 1.8                 # HT (PP) DN50; confirm on the real pipe
PIPE_ID = PIPE_OD - 2 * PIPE_WALL              # 46.4
SERVING_ML = 60.0                              # 4 tablespoons (15 ml each)
BORE_AREA = math.pi * (PIPE_ID / 2) ** 2
CHAMBER_H = SERVING_ML * 1000 / BORE_AREA      # between the two discs' faces
SOCKET_DEPTH, SOCKET_WALL, SOCKET_CLEAR = 25.0, 2.4, 0.4

# --- gears (module 1.5, 20 deg): disc 90 teeth, pinion 12 -> 7.5 : 1
MODULE, Z_DISC, Z_PINION, PA = 1.5, 90, 12, math.radians(20)
FLANK_THIN, CENTRE_EXTRA = 0.1, 0.2            # backlash: each flank thinner, centres apart
DISC_T, RUN_CLEAR = 6.0, 0.3                   # disc thickness, gap to the plates each side
PIVOT_X = 36.0                                 # disc pivot from the pipe axis
DISC_HOLE_D = 50.0                             # the disc's opening: the full 50 mm pipe circle
HOLE_ANGLE = 95.0                              # disc hole away from the pipe when closed (deg round the pivot)
PIVOT_D, BOLT_D = 5.4, 4.4                     # M5 pivot bolt, M4 through bolts
STOP_R, STOP_SLOT_W = 40.0, 4.6                # M4 stop bolt in the disc's arc slot
MOTOR_ANGLE = 16.0                             # motors each side of the X axis, behind the pivot (deg)

# --- motor (build_motor.py)
MOTOR_BODY, MOTOR_H, MOTOR_PILOT_D, MOTOR_SHAFT_L, MOTOR_PITCH = 39.2, 20.0, 22.0, 17.5, 30.7

# --- housing plates
DECK_T, CAP_T, WALL_T = 4.0, 3.0, 2.4
RING_T = DISC_T + 2 * RUN_CLEAR                # 6.6
MID_H = (CHAMBER_H - 2 * RUN_CLEAR) / 2        # one middle half; the two make the chamber
X0, X1, ZH = -38.0, 134.0, 74.0                # plate outline X0..X1, Z -ZH..ZH
CORNERS = [(x, z) for x in (X0 + 7, X1 - 7) for z in (-ZH + 7, ZH - 7)]
BLOCK = 12.0                                   # square blocks round the M4 corner bolts
HUB_D, HUB_L, SHAFT_BORE, SETSCREW_D = 16.0, 8.2, 5.2, 2.6

RP_DISC, RP_PIN = MODULE * Z_DISC / 2, MODULE * Z_PINION / 2
CENTRE = RP_DISC + RP_PIN + CENTRE_EXTRA
a = math.radians(MOTOR_ANGLE)
PINION_X, PINION_Z = PIVOT_X + CENTRE * math.cos(a), CENTRE * math.sin(a)   # this part's motor at -Z
STOP_X = PIVOT_X + STOP_R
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


def arc_slot(r, a0, a1, w):
    """Slot along radius r round (0, 0), pivot angles a0..a1 (0 = towards the pipe, as HOLE_ANGLE)."""
    rad = lambda ang: (-math.cos(math.radians(ang)), math.sin(math.radians(ang)))      # outwards
    tan = lambda ang: (math.sin(math.radians(ang)), math.cos(math.radians(ang)))       # towards larger angles
    n = int((a1 - a0) / 2.5) + 1
    outer = [(rad(t)[0] * (r + w / 2), rad(t)[1] * (r + w / 2)) for t in (a0 + (a1 - a0) * i / n for i in range(n + 1))]
    inner = [(rad(t)[0] * (r - w / 2), rad(t)[1] * (r - w / 2)) for t in (a1 - (a1 - a0) * i / n for i in range(n + 1))]

    def end(ang, sign):         # half circle from the outer edge (sign 1, at a1) or the inner edge (-1, at a0)
        (ux, uz), (tx, tz) = rad(ang), tan(ang)
        return [(r * ux + w / 2 * sign * (math.cos(t) * ux + math.sin(t) * tx),
                 r * uz + w / 2 * sign * (math.cos(t) * uz + math.sin(t) * tz))
                for t in (math.pi * i / 8 for i in range(1, 8))]
    return outer + end(a1, 1) + inner + end(a0, -1)


# ---------------------------------------------------------------- numbers and gap checks
_, RF_DISC, RA_DISC = gear(Z_DISC)
_, RF_PIN, RA_PIN = gear(Z_PINION)
checks = {
    "chamber height": CHAMBER_H,
    "middle half height": MID_H,
    "ratio": Z_DISC / Z_PINION,
    "disc seal round the pipe bore when closed": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2,   # hole edge to bore edge
    "disc hole to tooth root": RF_DISC - (PIVOT_X + DISC_HOLE_D / 2),
    "disc hole to pivot hole": PIVOT_X - DISC_HOLE_D / 2 - PIVOT_D / 2,
    "disc tip to ring wall (Z)": ZH - RA_DISC - 1.0,
    "disc tip to ring wall (X0)": (PIVOT_X - RA_DISC - 1.0) - X0,
    "pinion root to shaft bore": RF_PIN - SHAFT_BORE / 2,
    "motors apart": 2 * PINION_Z - MOTOR_BODY,
    "motor to end wall": (X1 - WALL_T) - (PINION_X + MOTOR_BODY / 2),
    "motor to stop bolt block": (PINION_X - MOTOR_BODY / 2) - (STOP_X + 5),
    "other motor's top to this deck": (2 * MID_H - DECK_T) - (DECK_T + MOTOR_H),
    "shaft end above the cap": MOTOR_SHAFT_L - DECK_T - RING_T - CAP_T,
    "socket to pivot bolt washer": PIVOT_X - 5 - (PIPE_OD / 2 + SOCKET_CLEAR / 2 + SOCKET_WALL),
}
for k, v in checks.items():
    print(f"{k:45s} {v:7.2f}")
    assert k in ("chamber height", "middle half height", "ratio", "shaft end above the cap") or v >= 0.6, k
print(f"pinion at X {PINION_X:.2f} Z -/+{PINION_Z:.2f}; disc hole (disc axes) X {HOLE_X:.2f} Z {HOLE_Z:.2f}")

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


OUTLINE = [(X0, -ZH, X1, ZH)]
CORNER_HOLES = [(x, z, BOLT_D) for x, z in CORNERS]

# ---------------------------------------------------------------- parts
if PART == "disc":            # gate disc = 90-tooth gear; axes: pivot at 0, 0; the pipe is towards -X
    pts, rf, ra = gear(Z_DISC)
    boss("Gear disc", 0, DISC_T, polys=[pts])
    cut("Serving hole", 0, DISC_T, circles=[(HOLE_X, HOLE_Z, DISC_HOLE_D)])
    cut("Pivot hole", 0, DISC_T, circles=[(0, 0, PIVOT_D)])
    cut("Stop slot", 0, DISC_T, polys=[arc_slot(STOP_R, 180, 180 + HOLE_ANGLE, STOP_SLOT_W)])
    finish("disc", f"X,Z +-{ra} Y 0..{DISC_T}")

elif PART == "pinion":        # 12 teeth + hub with an M3 set screw on the round 5 mm shaft
    pts, rf, ra = gear(Z_PINION, gap_at=MOTOR_ANGLE)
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

elif PART == "mid_half":      # deck on the bed (the disc runs on it), walls up; two of them make the chamber
    boss("Deck", 0, DECK_T, rects=OUTLINE)
    boss("Outer wall", DECK_T, MID_H, rects=OUTLINE + [(X0 + WALL_T, -ZH + WALL_T, X1 - WALL_T, ZH - WALL_T)])
    boss("Chamber wall", DECK_T, MID_H, circles=[(0, 0, PIPE_ID + 6.0), (0, 0, PIPE_ID)])
    boss("Corner bolt blocks", DECK_T, MID_H,
         rects=[(X0 if x < 48 else X1 - BLOCK, -ZH if z < 0 else ZH - BLOCK,
                 X0 + BLOCK if x < 48 else X1, -ZH + BLOCK if z < 0 else ZH) for x, z in CORNERS])
    boss("Spine: pivot and stop bolt", DECK_T, MID_H, rects=[(PIPE_ID / 2 + 2.0, -6, STOP_X + 5, 6)])
    cut("Chamber bore", 0, DECK_T, circles=[(0, 0, PIPE_ID)])
    cut("Pivot hole", 0, MID_H, circles=[(PIVOT_X, 0, PIVOT_D)])
    cut("Stop bolt hole", 0, MID_H, circles=[(STOP_X, 0, BOLT_D)])
    cut("Corner bolt holes", 0, MID_H, circles=CORNER_HOLES)
    p = MOTOR_PITCH / 2
    screws = [(PINION_X + dx, -PINION_Z + dz) for dx in (-p, p) for dz in (-p, p)]
    cut("Motor pilot", 0, DECK_T, circles=[(PINION_X, -PINION_Z, MOTOR_PILOT_D + 0.4)])
    cut("Motor screw holes M3", 0, DECK_T, circles=[(x, z, 3.4) for x, z in screws])
    cut("Motor screw heads (countersunk M3)", 0, 1.8, circles=[(x, z, 6.4) for x, z in screws])
    cut("Wire window", MID_H - 6, MID_H, rects=[(X1 - WALL_T - 0.5, -8, X1 + 0.5, 8)])
    finish("mid_half", f"X {X0}..{X1} Z +-{ZH} Y 0..{MID_H:.2f}")

elif PART == "ring":          # spacer round the disc and the pinion
    boss("Ring", 0, RING_T, rects=OUTLINE)
    cut("Disc room", 0, RING_T, circles=[(PIVOT_X, 0, 2 * (RA_DISC + 1.0))])
    cut("Pinion room", 0, RING_T, circles=[(PINION_X, -PINION_Z, 2 * (RA_PIN + 1.2))])
    cut("Corner bolt holes", 0, RING_T, circles=CORNER_HOLES)
    finish("ring", f"X {X0}..{X1} Z +-{ZH} Y 0..{RING_T}")

elif PART == "cap":           # plate over the disc + socket for the 50 mm pipe
    sock_id = PIPE_OD + SOCKET_CLEAR
    boss("Plate", 0, CAP_T, rects=OUTLINE)
    boss("Pipe socket", CAP_T, CAP_T + SOCKET_DEPTH, circles=[(0, 0, sock_id + 2 * SOCKET_WALL), (0, 0, sock_id)])
    cut("Bore", 0, CAP_T, circles=[(0, 0, PIPE_ID)])
    cut("Pivot hole", 0, CAP_T, circles=[(PIVOT_X, 0, PIVOT_D)])
    cut("Stop bolt hole", 0, CAP_T, circles=[(STOP_X, 0, BOLT_D)])
    cut("Corner bolt holes", 0, CAP_T, circles=CORNER_HOLES)
    cut("Pinion hub hole", 0, CAP_T, circles=[(PINION_X, PINION_Z, HUB_D + 1.2)])
    finish("cap", f"X {X0}..{X1} Z +-{ZH} Y 0..{CAP_T + SOCKET_DEPTH}")

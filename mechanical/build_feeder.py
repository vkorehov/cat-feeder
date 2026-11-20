"""Build the cat feeder's printed parts in SolidWorks. Run on the SolidWorks PC through the
solidworks-mcp run_python tool (it provides sw, get, nothing, byref_int):

    PART = "disc"; exec(open(r"C:\\hw\\cat-feeder\\mechanical\\build_feeder.py").read())

PART: disc, disc_plain, pinion, coupling, mid_lower, mid_upper, spacer, axle_spacer, cap, vibrator, magnet, controller_board, sensor_board, battery_tray, battery_clip, battery, bearing, pipe. PART = None only computes and prints the numbers.

The controller board and the two fill sensor boards come from Altium's STEP export (pcb_real, sensor_emitter,
sensor_receiver .SLDPRT, see assemble.py). Every part is modelled as printed: bed face at Y 0, growing up, no overhangs. X, Z are the plan
(pipe axis at X 0, Z 0; disc pivot at X PIVOT_X, Z 0); assemble.py places them.
All sizes in mm. See README.md for the design.
"""
import math

M = 0.001
MAG_SKETCH_SIGN = -1                           # Right Plane sketch x = -Z (found by building)
OUT = r"C:\hw\cat-feeder\mechanical"
OUT_BOARDS = r"C:\hw\cat-feeder\electronics\board-models"      # bare boards for Altium (board shape from a 3D body)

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
FLANK_THIN, CENTRE_EXTRA = 0.1, 0.0            # clearance between the two gears: 0.2 between mating flanks (each flank 0.1 thinner), centres nominal
MOTOR_ADJ = 1.0                                # the motor's holes are slots: +- this towards / away from the disc, set at mounting
PLAIN_DISC_RIM = 3.0                           # upper disc (not driven, no teeth): rim beyond its opening
DISC_T, RUN_CLEAR = 2.0, 0.3                   # disc thickness (thin: its opening cannot carry granules), gap to the plates each side
EDGE_LAND = 0.6                                # cutting edge left at the opening's rim; the rest of the thickness is bevelled (45 deg)
PINION_FACE = DISC_T + 2.0                     # pinion wider than the gear disc: mesh whatever the disc's play
PIVOT_X = 36.0                                 # disc pivot from the pipe axis
DISC_HOLE_D = 50.0                             # the disc's opening: the full 50 mm pipe circle
HOLE_ANGLE = 95.0                              # disc hole away from the pipe when closed (deg round the pivot)
PIVOT_D, BOLT_D = 5.4, 4.4                     # M5 axle bolt through the coupling, M4 through bolts
BRG_OD, BRG_ID, BRG_W = 16.0, 5.0, 5.0         # the bearings: 625, 5 x 16 x 5 (measured)
BRG_FIT = 0.2                                  # pocket diameter over the bearing (prints tight)
AXLE_SPACER_L = 4.0                            # printed spacer between the coupling's end and each bearing, on the M5 axle bolt
AXLE_SPACER_D = BRG_OD - 4.0                   # its outer diameter: clear of the bearing's outer ring
AXLE_HOLE_D = AXLE_SPACER_D + 1.0              # hole in the cap it turns in
# two more screws tie the two middle parts together beside the chamber, on the pivot side (marked by the user in
# the assembly, 2026-11-14): countersunk M3 x 25 from the upper part's deck into the lower part
TIE_X, TIE_Z, TIE_BLOCK, TIE_DEPTH = 18.5, 23.0, (14.5, 19.0, 23.5, 27.0), 10.0
BAR = 12.0                                     # square coupling shaft joining the two discs (one motor drives both)
BAR_FIT = 0.2                                  # each side, in the discs' square holes
ARM_L, ARM_T = 21.0, 8.0                       # stop arm on the coupling: tip radius (clear of the 604050 cell's tray), thickness along the shaft
ARM_Y0 = -ARM_T / 2                            # arm's lower face from the chamber's middle: it passes over the controller board
STOP_RIB_T = 5.0                               # stop ribs in the middle halves, +-HOLE_ANGLE from the rest position
MOTOR_ANGLE = 90.0                             # pinion round the pivot from the pipe direction (deg): beside the pipe

# --- motor (build_motor.py)
MOTOR_BODY, MOTOR_H, MOTOR_PILOT_D, MOTOR_SHAFT_L, MOTOR_PITCH = 39.2, 20.0, 22.0, 17.5, 30.7

# --- vibration motor (shakes the granules loose): disc dia 29 x 6.3 (measured), in a ring on the lower deck
VIB_D, VIB_H, VIB_FIT, VIB_WALL = 29.0, 6.3, 0.2, 1.6
VIB_X, VIB_Z = 66.0, -42.8                     # right beside the controller board, partly under the battery tray, clear of the stepper
VIB_WIRE_W, VIB_WIRE_ANGLE = 6.0, 135.0        # one gap in the ring for the wires: width, direction (deg from +X towards +Z): to the board

# --- home sensor: magnet in the stop arm, passing over a Hall sensor on the controller board at the rest position
# (both discs closed); the other positions by step count
MAG_D, MAG_T, MAG_FIT = 5.0, 5.0, 0.2          # round neodymium magnet, dia 5 x 5 (measured)
MAG_R = 16.51                                  # magnet from the pivot axis, along the arm: over U2 (version 2 board, 6.51 from its inner end)
PILOT_D = 2.6                                  # M3 screw cutting its own thread

# --- controller board (stepper driver + BLE microcontroller + Hall sensor on one PCB) and battery, on the lower part
# beyond the pivot. The board is on four low posts, its inner end under the stop arm. The battery lies flat above
# the board's outer part (turned across it) on a printed tray on posts beside the board, clear of the arm's sweep and of
# the antenna. The board is mounted with its Altium TOP layer facing DOWN (user, 2026-11-15): seen from above it is the
# mirror image of the Altium top view. Version 2 (2026-11-18) has every part on the top layer, so all of them hang between
# the board and the deck and its upper face is bare. The board has the LEAKCAM main board's size (the ground length that
# suits its 2.4 GHz antenna); its antenna end hangs free beyond the deck, the cell and the upper disc.
# Local board coordinates below: along = Altium y (from the inner end), across = 42.05 - Altium x (from the centre line;
# +Z = the USB-C's edge). Read from the version 2 board (Altium STEP and ODB++ 2026-11-18).
PCB_L, PCB_W, PCB_T = 64.9, 36.9, 1.6          # X x Z: LEAKCAM main board as made
ANT_L = 11.0                                   # antenna end (+X) beyond the ground plane: ground 54.0 of the 65.0 board
BL616_X, BL616_Z = 45.28, 8.27                 # BL616 module (U11) centre, along / across
PCB_SENSOR_X = 6.51                            # Hall sensor U2 (DRV5032, top layer: under the board) on the centre line, from the inner end
PCB_HOLE_INSET, PCB_HOLE_D = 3.5, 3.2          # M3 holes, from the inner end
GND_INSET = 1.2                                # screws (their holes' edges) at least this far inside the ground plane's antenna edge
# the four holes (Altium 57.0 / 27.1 x 3.5, 27.1 x 28.4, 57.0 x 49.0), along / across, as mounted
PCB_HOLES_LOCAL = [(PCB_HOLE_INSET, -14.95), (PCB_HOLE_INSET, 14.95), (28.4, 14.95), (49.0, -14.95)]
# the PH 2.0 SMD headers (XUNPU WAFER-PH2.0-xPWB) under the board: name, along from .. to, across from .. to, the side their
# mouth faces (-X: the board's inner end, towards the pivot; -Z: the long edge away from the USB-C). Bodies from the STEP.
CONN_H = 6.01                                  # tallest of them below the board (J1, on its 0.4 standoff); the others 5.5 .. 5.8
CONNECTORS = [("JB1", 0.75, 8.34, 1.55, 11.55, "-X"), ("J2", 0.75, 8.34, -11.45, -1.45, "-X"),
              ("JB2", 8.56, 16.46, -18.12, -9.62, "-Z"), ("J5", 17.06, 29.06, -18.27, -9.77, "-Z"), ("J1", 29.43, 45.43, -18.55, -10.05, "-Z")]
PLUG_OUT = 3.0                                 # a mated PH plug's housing beyond the header's mouth (ASSUMED; the wires bend away after it)
# board posts trimmed beside the headers: hole index -> (along from, to), (across from, to); None keeps the square's edge
PCB_POST_CUT = {0: ((None, None), (None, -11.95)),      # J2 beside it (across -11.45)
                1: ((None, None), (12.05, None)),       # JB1 beside it (across 11.55)
                2: ((26.0, None), (None, None)),        # the side LEDs D1 / D10 (along 20.8 .. 24.9, light out of the +Z edge)
                3: ((46.1, None), (None, None))}        # J1's plug (along to 45.43, out of the -Z edge)
USB_X, USB_W, USB_H, USB_DEPTH = 14.69, 8.94, 3.2, 7.3   # USB-C receptacle (top layer, so under the board): centre along, width,
                                               # shell height, depth; on the long edge at +Z as mounted
USB_MID = 1.6                                  # the receptacle's middle below the board's top-layer face (shell 0 .. 3.25; its pegs go 0.85 into the board).
                                               # Its STEP model's opening is only ~4.3 deep: the plug's last 2.3 mm show as a 24 mm3 interference (model only)
USB_PLUG = (13.1, 6.7, 41.5)                   # the USB-C plug of LEAKCAM (mechanical/usb/USB_Type-C_Plug.SLDPRT, copied as usb_plug.SLDPRT):
                                               # overmold width, thickness, length with the cable's start; its tip is 6.6 long
SIDE_LEDS = (20.78, 24.85)                     # D1 (yellow, charging) and D10 (red, fault): side-view at the +Z edge, along from .. to
PCB_POST, PCB_POST_H = 7.0, 6.7                # square posts under the holes: the headers (6.01) hang under the board, 0.69 over the deck
PCB_PARTS_H = 1.2                              # the tray's underside above the board's (bare) upper face (the USB-C plug passes under the tray)
BAT_L, BAT_W, BAT_T = 50.0, 40.0, 6.0          # Li-ion pouch cell 604050 (decided 2026-11-17): 50 across the board, 40 along it, 6.0 thick
TRAY_T, TRAY_EDGE = 3.0, 1.0                   # battery tray: plate (countersunk M3 heads under the cell), rim beyond the cell
TRAY_BLOCK = (11.0, 5.5)                       # blocks at the cell's two ends, as high as the cell: length, thickness; the clip screws onto them
CLIP_T = 2.5                                   # battery clip: a bar over the cell, two M3 x 10 into the blocks
TRAY_POST_GAP = 0.5                            # tray posts beside the board's edges

# --- fill level sensors: four IR beams across the chamber (along Z, through the pipe axis). Version 2 (2026-11-18): SMD
# 1206 optics on two boards 24.1 x 25.68 (broken off the strip at its line of holes, Altium x -0.5 .. 23.6) standing on the chamber's two sides, their parts' side towards the pipe: emitters
# IR26-21C (D2 D3 D5 D6) on sensor_emitter (+Z), phototransistors PT26-21C (Q1-Q4) on sensor_receiver (-Z), each a column
# 0.265 off the reference x (Altium 11.235), domes 1.9 high. The light passes through small apertures in the chamber wall. Each board is
# screwed to both middle parts (one M3 x 6 each); its header (J4 / J3, 6.0 high, on the parts' side) sits in a pocket.
# Coordinates in the assembly: X across the boards (as the plan), Y up from the chamber's middle, Z towards a board.
SENS_Y = (3.5, 10.5)                           # beams above and below the chamber's middle: 20, 40, 60, 80 % of the serving
SENS_LED_X = 0.265                             # the optics' column (both boards)
SENS_LED = (1.6, 1.9)                          # optics body across, height off the board
SENS_HOLE_D = 2.2                              # aperture in front of each dome
SENS_RELIEF = SENS_LED[1] + 0.3                # seat face recessed this far where the board carries parts
SENS_PCB_W, SENS_PCB_T = 24.1, 1.6             # sensor board: width (along X), thickness; its height follows the decks
SENS_PCB_X = (-11.735, 12.365)                 # its edges from the reference (Altium x 11.235 since 2026-11-20: the boards' parts and holes moved
                                               # 0.5 to +x, the outline stayed: Altium -0.5 and 23.6, the break line)
SENS_PCB_GAP = 0.6                             # board's ends to the two decks (the emitter's upper end 0.49: its 0.11 panel strip below the groove)
# board screws (from the board's centre, Altium orientation, the same on both boards): (7.515, 7.0), (-6.985, -7.0). In each
# middle part (both alike): the +Z side's screw at X 7.515, the -Z side's at X -6.985, 7.0 from the parting face
SENS_SCREW_X, SENS_SCREW_Y = (7.515, -6.985), 7.0
SENS_PAD = 3.0                                 # the seat's raised pad round each screw, half width: the board rests on it
SENS_SCREW_HEAD = 2.5                          # pan head M3 on the board's back
# the headers in the assembly frame: X from .. to, Y from .. to, side (+1 emitter, -1 receiver); J4 opens to -X, J3 to +X
SENS_HEADERS = [("J4", -10.735, -3.145, -12.01, -2.01, 1), ("J3", 2.865, 11.365, -12.16, 3.84, -1)]
SENS_HEADER_H, SENS_HEADER_FIT = 6.01, 0.3

# --- housing plates
DECK_T, WALL_T = 4.0, 2.4
CAP_T = AXLE_SPACER_L - RUN_CLEAR               # cap plate: the axle spacer spans it and the gap, the shaft ends flush with the disc
RING_T = DISC_T + 2 * RUN_CLEAR                # 6.6
MID_H = (CHAMBER_H - 2 * RUN_CLEAR) / 2        # one middle half; the two make the chamber
BACK_X, BACK_Z = -37.0, 22.0                   # two M4 bolts behind the pipe, just outside the discs
BLOCK = 10.0                                   # square blocks and spacers round them
WALL_HOLE_D, WALL_HOLE_Z = 4.5, 39.0           # wall screws: two per middle part, through the back flange (along X); their screwdriver passes the fill sensor boards' screw heads
WALL_HOLE_Y_LOWER = 14.0                       # lower part's holes above its bed: high, so the screwdriver passes over the vibrator
FLANGE_T, FLANGE_Z = 3.0, 42.0                 # back flange against the wall: thickness, half width
HUB_D, HUB_L, SHAFT_BORE, SETSCREW_D = 16.0, 8.2, 5.2, 2.6

RP_DISC, RP_PIN = MODULE * Z_DISC / 2, MODULE * Z_PINION / 2
CENTRE = RP_DISC + RP_PIN + CENTRE_EXTRA
a = math.radians(MOTOR_ANGLE)
PINION_X, PINION_Z = PIVOT_X - CENTRE * math.cos(a), CENTRE * math.sin(a)   # this part's motor at -Z
BAR_L = 2 * (MID_H + RING_T + CAP_T - AXLE_SPACER_L)                        # bearing to bearing less the two spacers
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


def sq(x, z, s):
    return (x - s / 2, z - s / 2, x + s / 2, z + s / 2)


def slot_z(x, z, d, travel):
    """Outline of a slot along Z: a hole of diameter d that can move +-travel."""
    n = 12
    top = [(x + d / 2 * math.cos(math.pi * i / n), z + travel + d / 2 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    bottom = [(x - d / 2 * math.cos(math.pi * i / n), z - travel - d / 2 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return top + bottom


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
# motor tab stiffening (user, 2026-11-16: the motor needs mechanical stability): a U of walls round the motor up to the parting
# face (the two sides guide it while it slides +-MOTOR_ADJ for the mesh, 0.4 free each side; the far end wall), and a rib of the
# same height along the tab's inner edge that ties it to the deck round the chamber (user: "fence of same height"); the rib ends
# before the -Z wall screw's screwdriver line (dia 7 along X at Z -WALL_HOLE_Z), which must stay free
MOTOR_GAP = 0.4
MOTOR_RIB_T = mh - MOTOR_BODY / 2 - MOTOR_GAP                                   # 2.1
MOTOR_TAB_END = -PINION_Z - MOTOR_BODY / 2 - MOTOR_ADJ - MOTOR_GAP - MOTOR_RIB_T  # the tab 1 mm longer than before, for the end wall
CHAMBER_OD = PIPE_ID + 6.0
def _bore_z(x): return math.sqrt((PIPE_ID / 2) ** 2 - x ** 2)
SENS_POCKETS = [(n, x0 - SENS_HEADER_FIT, x1 + SENS_HEADER_FIT, y0 - SENS_HEADER_FIT, y1 + SENS_HEADER_FIT, side) for n, x0, x1, y0, y1, side in SENS_HEADERS]
# boards' front face (their parts' side) from the pipe axis: the header pockets keep 1.0 of wall to the bore
SENS_SEAT_Z = max(_bore_z(min(abs(x0), abs(x1))) for n, x0, x1, y0, y1, side in SENS_POCKETS) + 1.05 + SENS_HEADER_H + SENS_HEADER_FIT
SENS_FACE_Z = SENS_SEAT_Z - SENS_RELIEF          # the seat blocks' face, under the parts; only the pads round the screws reach the board
SENS_BLOCK_Z0 = PIPE_ID / 2 + 0.3                # seat blocks start inside the chamber wall, clear of the bore
SENS_PILOT_Z0 = [_bore_z(abs(x) - PILOT_D / 2) + 1.0 for x in SENS_SCREW_X]     # pilots' ends: 1 mm of wall left to the bore
SENS_PCB_H = 2 * (MID_H - DECK_T - SENS_PCB_GAP)                                # between the two decks
# seat block each side, in the part (both middle parts alike): from the optics' column past the screw's pad
SENS_BLOCKS = [(-2.0, SENS_BLOCK_Z0, SENS_SCREW_X[0] + SENS_PAD, SENS_FACE_Z), (SENS_SCREW_X[1] - SENS_PAD, -SENS_FACE_Z, 2.0, -SENS_BLOCK_Z0)]
SENS_PADS = [(SENS_SCREW_X[0] - SENS_PAD, SENS_FACE_Z, SENS_SCREW_X[0] + SENS_PAD, SENS_SEAT_Z),
             (SENS_SCREW_X[1] - SENS_PAD, -SENS_SEAT_Z, SENS_SCREW_X[1] + SENS_PAD, -SENS_FACE_Z)]
# dome strips (user 2026-11-20: "led dome should go inside the wall of chamber"): along each board's optics column the
# seat face rises to 0.2 under the board, and every part there sits in its own pocket (0.2 round it, its height + 0.3
# deep), so the optics' domes are inside the wall and the aperture runs on from the pocket's floor. Pockets closer than
# 0.6 merge (D2 with R1 and R3: 0.97 apart). Parts in the column, from the boards' models (Altium x0, x1, y0, y1, height
# off the board; 2026-11-20 export): optics IR26-21C / PT26-21C 1.6 x 3.2, 0402 resistors
SENS_COLUMN_PARTS = {
    1: [(10.69, 12.30, 0.73, 3.95, 1.90), (10.50, 11.50, 5.76, 6.26, 0.37), (10.69, 12.30, 7.73, 10.95, 1.90),
        (10.50, 11.50, 12.76, 13.26, 0.37), (10.69, 12.30, 14.73, 17.95, 1.90), (11.50, 12.50, 19.26, 19.76, 0.37),
        (11.50, 12.50, 20.26, 20.76, 0.37), (10.69, 12.30, 21.73, 24.95, 1.90)],             # emitter (assembly +Z)
    -1: [(10.70, 12.30, 27.42, 30.62, 1.85), (10.61, 11.61, 32.26, 32.76, 0.37), (10.70, 12.30, 34.42, 37.62, 1.85),
         (10.88, 11.88, 39.25, 39.75, 0.37), (10.70, 12.30, 41.42, 44.62, 1.85), (10.70, 12.30, 48.42, 51.62, 1.85)]}  # receiver (-Z)
SENS_REF = {1: (11.235, 12.84, -1), -1: (11.235, 39.52, 1)}     # Altium reference x, y and the sign of assembly Y along Altium y
SENS_STRIP_X = {1: (-1.735, 2.265), -1: (-1.735, 1.965)}       # strip across X; the receiver's ends 0.6 before J3's pocket
SENS_STRIP_GAP = 0.2                            # strip face under the board
def _dome_pockets(side):
    """pockets in assembly coordinates: (X0, X1, Y0, Y1, depth from the board face), merged where closer than 0.6"""
    rx, ry, sy = SENS_REF[side]; out = []
    for x0, x1, y0, y1, h in SENS_COLUMN_PARTS[side]:
        ya, yb = sorted((sy * (y0 - ry), sy * (y1 - ry)))
        out.append([x0 - rx - 0.2, x1 - rx + 0.2, ya - 0.2, yb + 0.2, min(h + 0.3, SENS_RELIEF)])
    out.sort(key=lambda p: p[2]); merged = []
    for p in out:
        if merged and p[2] - merged[-1][3] < 0.6:
            m = merged[-1]; merged[-1] = [min(m[0], p[0]), max(m[1], p[1]), m[2], max(m[3], p[3]), max(m[4], p[4])]
        else: merged.append(p)
    return merged
SENS_DOME_POCKETS = {s: _dome_pockets(s) for s in (1, -1)}
def _in_part(lower, Y0, Y1):
    """assembly Y range -> this middle part's Y range (None if not in it)"""
    lim = MID_H - DECK_T
    if lower: ya, yb = MID_H + max(Y0, -lim), MID_H + min(Y1, 0.0)
    else: ya, yb = MID_H - min(Y1, lim), MID_H - max(Y0, 0.0)
    return (ya, yb) if yb - ya > 0.01 else None
# header pockets in each part's frame (part Y = MID_H + assembly Y in the lower part, MID_H - assembly Y in the upper one, which is
# also turned half round X: its +Z is the assembly's -Z), open at the parting face: (name, y0, y1, plan rect)
def _pockets(lower):
    out = []
    for n, x0, x1, y0, y1, side in SENS_POCKETS:
        zs = side if lower else -side
        ya, yb = (MID_H + y0, MID_H + min(y1, 0.0)) if lower else (MID_H - y1, MID_H - max(y0, 0.0))
        if yb - ya > 0.01:
            out.append((n, ya, MID_H, (x0, min(zs * (SENS_SEAT_Z - SENS_HEADER_H - SENS_HEADER_FIT), zs * (SENS_SEAT_Z + 1.0)), x1,
                                       max(zs * (SENS_SEAT_Z - SENS_HEADER_H - SENS_HEADER_FIT), zs * (SENS_SEAT_Z + 1.0)))))
    return out
SENS_POCKETS_LOWER, SENS_POCKETS_UPPER = _pockets(True), _pockets(False)
# the screw pads stop below anything on the board near the parting face: R15 on the emitter (assembly Y -0.4) and J3's pocket
# where it reaches into the upper part's +Z side
SENS_PAD_TOP = {True: (MID_H - 1.0, MID_H - 1.0), False: (min([y0 for n, y0, y1, r in SENS_POCKETS_UPPER if r[1] > 0] + [MID_H - 1.0]) - 0.3, MID_H - 1.0)}
BACK = BACK_X - BLOCK / 2                       # back face of all parts: against the wall
back = [(32, 31.5), (BACK + 6, 31.5), (BACK + 6, FLANGE_Z), (BACK, FLANGE_Z), (BACK, -FLANGE_Z), (BACK + 6, -FLANGE_Z)]
PCB_X0 = PIVOT_X + MAG_R - PCB_SENSOR_X         # board's inner end: its sensor under the magnet at rest
PCB_HOLES = [(PCB_X0 + dx, dz) for dx, dz in PCB_HOLES_LOCAL]
BAT_X0 = PCB_X0 + PCB_L - ANT_L - 0.7 - BAT_W                              # the cell: 40 along the board, 50 across, 0.7 before the antenna edge
TRAY = (BAT_X0 - TRAY_EDGE, -BAT_L / 2 - 0.3 - TRAY_BLOCK[1], BAT_X0 + BAT_W + TRAY_EDGE, BAT_L / 2 + 0.3 + TRAY_BLOCK[1])
TRAY_POST_Z = PCB_W / 2 + TRAY_POST_GAP + PCB_POST / 2
# tray posts beside the board's long edges, where no header's plug comes out: three. On the USB-C's side (+Z) one after the
# side LEDs, joined to the middle board post; at the outer end one each side, just beyond J1's plug (-Z).
TRAY_POST_X0 = PCB_X0 + PCB_POST_CUT[2][0][0] + PCB_POST / 2
TRAY_POST_X1 = PCB_X0 + PCB_POST_CUT[3][0][0] + PCB_POST / 2
TRAY_POSTS = [(TRAY_POST_X0, TRAY_POST_Z), (TRAY_POST_X1, TRAY_POST_Z), (TRAY_POST_X1, -TRAY_POST_Z)]
TRAY_PLATE = (TRAY[0], TRAY[1], max(TRAY[2], TRAY_POST_X1 + 3.2 + 1.2), TRAY[3])      # plate run out round the outer screw heads
# board posts: square under each hole; the middle and the outer one run out to the tray posts' line beside the board (no slit
# between a board post and a tray post)
def _post_to_tray(hole):
    side = math.copysign(1, hole[1])
    za, zb = hole[1] - side * PCB_POST / 2, side * (TRAY_POST_Z - PCB_POST / 2)
    return (hole[0] - PCB_POST / 2, min(za, zb), hole[0] + PCB_POST / 2, max(za, zb))


def _cut(i, r):
    (a, b), (c, d) = PCB_POST_CUT.get(i, ((None, None), (None, None)))
    return (r[0] if a is None else PCB_X0 + a, r[1] if c is None else c, r[2] if b is None else PCB_X0 + b, r[3] if d is None else d)


PCB_POSTS = [_cut(i, r) for i, r in enumerate([sq(*PCB_HOLES[0], PCB_POST), sq(*PCB_HOLES[1], PCB_POST), _post_to_tray(PCB_HOLES[2]), _post_to_tray(PCB_HOLES[3])])]
USB_Y = DECK_T + PCB_POST_H - USB_MID            # the receptacle's middle above the bed
PCB_TOP_Y = DECK_T + PCB_POST_H + PCB_T          # the board's upper face (its Altium bottom layer) above the bed
TRAY_Y = DECK_T + PCB_POST_H + PCB_T + PCB_PARTS_H                         # tray's underside above the bed
TRAY_BLOCKS = [(BAT_X0 + BAT_W / 2 - TRAY_BLOCK[0] / 2, sz * (BAT_L / 2 + 0.3) - (TRAY_BLOCK[1] if sz < 0 else 0),
                BAT_X0 + BAT_W / 2 + TRAY_BLOCK[0] / 2, sz * (BAT_L / 2 + 0.3) + (TRAY_BLOCK[1] if sz > 0 else 0)) for sz in (-1, 1)]
_ex, _ez = -13 - (PINION_X - mh), -28 - (-PINION_Z + mh); _el = math.hypot(_ex, _ez)
_nx, _nz = -_ez / _el, _ex / _el                                                 # the inner edge's normal into the deck (towards the chamber)
if _nx * (-(PINION_X - mh)) + _nz * (PINION_Z - mh) < 0: _nx, _nz = -_nx, -_nz
_zend = -WALL_HOLE_Z - 3.5 - 0.6 - MOTOR_RIB_T * _nz                         # root rib's end on the edge: its inner corner 0.6 from the screwdriver
_t = (_zend - (-PINION_Z + mh)) / _ez
_a, _b = (PINION_X - mh - 2.0 * _ex / _el, -PINION_Z + mh - 2.0 * _ez / _el), (PINION_X - mh + _t * _ex, _zend)   # starts 2 mm into the U (an edge-only touch does not merge)
_x0, _x1, _e = PINION_X - mh, PINION_X + mh, MOTOR_TAB_END                     # one U outline: -X side, far end, +X side into the vibrator ring's wall
MOTOR_RIBS = [(_x0, -PINION_Z + mh), (_x0, _e), (_x1, _e), (_x1, -55.3), (_x1 - MOTOR_RIB_T, -55.3),
              (_x1 - MOTOR_RIB_T, _e + MOTOR_RIB_T), (_x0 + MOTOR_RIB_T, _e + MOTOR_RIB_T), (_x0 + MOTOR_RIB_T, -PINION_Z + mh)]
MOTOR_ROOT_RIB = [_a, _b, (_b[0] + MOTOR_RIB_T * _nx, _b[1] + MOTOR_RIB_T * _nz), (_a[0] + MOTOR_RIB_T * _nx, _a[1] + MOTOR_RIB_T * _nz)]
CLIP_HOLES = [(BAT_X0 + BAT_W / 2, sz * (BAT_L / 2 + 0.3 + TRAY_BLOCK[1] / 2)) for sz in (-1, 1)]
TONGUE_X1, TONGUE_Z, TONGUE_Z_IN = PCB_X0 + PCB_L - ANT_L + 1.0, TRAY_POST_Z + PCB_POST / 2 + 1.0, PCB_W / 2 + 1.5
VIB_RING_OD = VIB_D + VIB_FIT + 2 * VIB_WALL
VIB_DECK = (VIB_X + VIB_RING_OD / 2 + 1.5, VIB_Z - VIB_RING_OD / 2 - 1.5)   # deck corner round the vibrator
# lower middle part's deck: chamber ring + back flange + pivot + motor tab (-Z) + vibrator + tongue under the cell and the board
DECK_LOWER = back + [(BACK + 6, -30), (-13, -28), (PINION_X - mh, -PINION_Z + mh), (PINION_X - mh, MOTOR_TAB_END),
                     (PINION_X + mh, MOTOR_TAB_END), VIB_DECK, (VIB_DECK[0], -TONGUE_Z),     # motor tab's corner joined straight to the vibrator's (user's sketch, 2026-11-14)
                     (TONGUE_X1, -TONGUE_Z), (TONGUE_X1, TONGUE_Z), (TRAY[0] - 0.5, TONGUE_Z), (TRAY[0] - 0.5, TONGUE_Z_IN),
                     (PCB_X0, TONGUE_Z_IN)]
# upper middle part's deck (as printed: turned over in use): chamber ring + back flange + pivot. The shelf under the
# disc's opening is cut off along the user's sketch (2026-11-14): a 2 mm disc carries no granules in its opening
DECK_UPPER = back + [(30.09, -42), (50, -20.67), (50, 14)]
# cap's plate: socket + back bolts + pivot bolt
BRG_BLOCK = (PIPE_ID / 2 + 1.0, -BRG_OD / 2 - 3, PIVOT_X + BRG_OD / 2 + 3, BRG_OD / 2 + 3)     # runs into the shoulder
SHOULDER_H = BRG_W + 2.5                        # shoulder top above the cap plate: the fitting's seal bulge clears the axle's lock nut
CAP = [(BACK, -BACK_Z - BLOCK / 2), (BACK, BACK_Z + BLOCK / 2), (10, 33), (BRG_BLOCK[2], BRG_BLOCK[3]), (BRG_BLOCK[2], BRG_BLOCK[1]), (10, -33)]

# ---------------------------------------------------------------- numbers and gap checks
_, RF_DISC, RA_DISC = gear(Z_DISC)
_, RF_PIN, RA_PIN = gear(Z_PINION)
sweep = [(PIVOT_X - PIVOT_X * math.cos(math.radians(d)), -PIVOT_X * math.sin(math.radians(d))) for d in range(0, int(HOLE_ANGLE) + 1, 5)]
checks = {
    "chamber height": CHAMBER_H,
    "middle half height": MID_H,
    "ratio": Z_DISC / Z_PINION,
    "motor shaft through the pinion's hub (set screw 2.9 from its end)": MOTOR_SHAFT_L - DECK_T - RUN_CLEAR - (PINION_FACE + HUB_L - 2.9) - 1.3 + 0.6,
    "disc seal round the pipe bore when closed": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2,
    "disc hole (with its bevel) to tooth root": RF_DISC - (PIVOT_X + DISC_HOLE_D / 2) - (DISC_T - EDGE_LAND),
    "disc seal on the bevelled face": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2 - (DISC_T - EDGE_LAND),
    "disc hole (with its bevel) to coupling hole": PIVOT_X - DISC_HOLE_D / 2 - (DISC_T - EDGE_LAND) - (BAR / 2 + BAR_FIT) / math.cos(math.radians(HOLE_ANGLE - 90)),
    "disc tips to the back bolt blocks": math.hypot(PIVOT_X - (BACK_X + BLOCK / 2), BACK_Z - BLOCK / 2) - RA_DISC,
    "pinion root to shaft bore": RF_PIN - SHAFT_BORE / 2,
    "lower deck round the chamber wall": min(margin(DECK_LOWER, CHAMBER_OD / 2 * math.cos(t / 10), CHAMBER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "upper deck round the chamber wall": min(margin(DECK_UPPER, CHAMBER_OD / 2 * math.cos(t / 10), CHAMBER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "tie screw block inside the chamber wall, clear of the bore": math.hypot(TIE_BLOCK[0], TIE_BLOCK[1]) - PIPE_ID / 2,
    "tie screw block run into the stop rib": TIE_BLOCK[2] - min(x for x, z in stop_rib(1)),
    "tie screw hole in its block": min(TIE_X - TIE_BLOCK[0], TIE_BLOCK[2] - TIE_X, TIE_Z - TIE_BLOCK[1], TIE_BLOCK[3] - TIE_Z) - 3.2 + 0.6,
    "decks under the tie screw blocks": min(margin(d, x, sz * z) for d in (DECK_LOWER, DECK_UPPER) for sz in (1, -1) for x in TIE_BLOCK[0::2] for z in TIE_BLOCK[1::2]) + 0.6,
    "tie screw blocks below the wall screws' screwdriver line": (WALL_HOLE_Z - 3.5) - TIE_BLOCK[3],
    "axle spacer in the cap's hole": (AXLE_HOLE_D - AXLE_SPACER_D) / 2 + 0.1,
    "decks round the coupling hole": min(margin(d, PIVOT_X, 0) for d in (DECK_LOWER, DECK_UPPER)) - BAR_HOLE_D / 2,
    "decks under the stop ribs": min(margin(d, x, z) for d in (DECK_LOWER, DECK_UPPER) for sd in (1, -1) for x, z in stop_rib(sd)) + 0.6,
    "lower deck round the motor (at the slots' ends)": min(margin(DECK_LOWER, PINION_X + sx * MOTOR_BODY / 2, -PINION_Z + sz * (MOTOR_BODY / 2 + MOTOR_ADJ)) for sx in (-1, 1) for sz in (-1, 1)),
    "motor screw head slots to the pilot slot": MOTOR_PITCH / 2 * math.sqrt(2) - 3.2 - (MOTOR_PILOT_D + 0.4) / 2,
    "motor ribs to the motor body (each side, a free fit: 0.4 needed)": MOTOR_GAP - 0.4 + 0.6,
    "motor (slid away from the chamber) to the end wall": (-PINION_Z - MOTOR_BODY / 2 - MOTOR_ADJ) - (MOTOR_TAB_END + MOTOR_RIB_T) + 0.4,
    "+X motor rib clear of the vibrator's pocket": math.hypot(PINION_X + mh - VIB_X, -55.3 - VIB_Z) - (VIB_D + VIB_FIT) / 2 + 0.6,
    "+X motor rib run into the vibrator ring's wall": -55.3 - (VIB_Z - math.sqrt((VIB_RING_OD / 2) ** 2 - (PINION_X + mh - MOTOR_RIB_T - VIB_X) ** 2)) + 0.6,
    "motor root rib clear of the -Z wall screw's screwdriver (dia 7)": (-WALL_HOLE_Z - 3.5) - max(p[1] for p in MOTOR_ROOT_RIB),
    "motor root rib clear of the stop arm's sweep": min(math.hypot(x - PIVOT_X, z) for x, z in MOTOR_ROOT_RIB) - ARM_L,
    "motor (slid away) to the vibrator ring": math.hypot(max(0, (PINION_X - MOTOR_BODY / 2) - VIB_X, VIB_X - (PINION_X + MOTOR_BODY / 2)), max(0, VIB_Z - (-PINION_Z + MOTOR_BODY / 2 + MOTOR_ADJ))) - VIB_RING_OD / 2 + 0.4,
    "lower deck round the vibrator ring": margin(DECK_LOWER, VIB_X, VIB_Z) - VIB_RING_OD / 2,
    "vibrator ring to the stepper": math.hypot(max(0, (PINION_X - MOTOR_BODY / 2) - VIB_X, VIB_X - (PINION_X + MOTOR_BODY / 2)), max(0, VIB_Z - (-PINION_Z + MOTOR_BODY / 2))) - VIB_RING_OD / 2 + 0.4,
    "vibrator ring to the tray's posts": (-TRAY_POST_Z - PCB_POST / 2) - (VIB_Z + VIB_RING_OD / 2),
    "lower wall screw's screwdriver (dia 6) over the vibrator": (WALL_HOLE_Y_LOWER - 3.0) - (DECK_T + VIB_H),
    "lower wall screw's screwdriver (dia 7) past the battery tray": (WALL_HOLE_Z - 3.5) - TRAY[3],
    "lower wall screw hole to the flange's top edge": MID_H - WALL_HOLE_Y_LOWER - WALL_HOLE_D / 2 - 1.0 + 0.6,
    "upper wall screw's screwdriver (dia 7) past the battery tray": (WALL_HOLE_Z - 3.5) - TRAY[3],
    "clip screw pilot in its block": (TRAY_BLOCK[1] - PILOT_D) / 2 - 1.0 + 0.6,
    "clip's screw heads (2.5) to the upper deck": (2 * MID_H - DECK_T) - (TRAY_Y + TRAY_T + BAT_T + 0.2 + CLIP_T + 2.5),
    "magnet bore to the arm's faces": (BAR - MAG_D - MAG_FIT) / 2,
    "magnet bore to the arm's tip": ARM_L - MAG_R - (MAG_D + MAG_FIT) / 2,
    "magnet bore to the shaft": MAG_R - (MAG_D + MAG_FIT) / 2 - BAR / 2,
    "lower deck round the controller board's posts": min(margin(DECK_LOWER, x, z) for x0, z0, x1, z1 in PCB_POSTS for x in (x0, x1) for z in (z0, z1)) + 0.6,
    "board's screw holes inside the ground plane's antenna edge": (PCB_L - ANT_L) - max(dx for dx, dz in PCB_HOLES_LOCAL) - PCB_HOLE_D / 2 - GND_INSET + 0.6,
    "tray's screws inside the ground plane's antenna edge": (PCB_X0 + PCB_L - ANT_L) - max(x for x, z in TRAY_POSTS) - 1.7 - GND_INSET + 0.6,
    "board's middle hole clear of the BL616 module (12 x 12)": (BL616_X - 6.0) - (PCB_HOLES_LOCAL[2][0] + PCB_HOLE_D / 2 + 1.5),
    "lower deck round the tray's posts": min(margin(DECK_LOWER, x + sx * PCB_POST / 2, z + sz * PCB_POST / 2) for x, z in TRAY_POSTS for sx in (-1, 1) for sz in (-1, 1)) + 0.6,
    "controller board's inner end to the coupling": PCB_X0 - PIVOT_X - BAR / math.sqrt(2),
    "tray and battery clear of the arm's sweep": TRAY[0] - PIVOT_X - ARM_L,
    "tray's posts clear of the arm's sweep": min(math.hypot(x - PCB_POST / 2 - PIVOT_X, abs(z) - PCB_POST / 2) for x, z in TRAY_POSTS) - ARM_L,
    "battery clear of the antenna end": (PCB_X0 + PCB_L - ANT_L) - (BAT_X0 + BAT_W),
    "antenna end beyond the deck": (PCB_X0 + PCB_L) - TONGUE_X1,
    "USB-C plug's overmold over the deck": (USB_Y - USB_PLUG[1] / 2) - DECK_T,
    "USB-C plug's overmold under the stop arm (or beyond its sweep)": max((MID_H + ARM_Y0) - (USB_Y + USB_PLUG[1] / 2), math.hypot(max(0.0, PCB_X0 + USB_X - USB_PLUG[0] / 2 - PIVOT_X), PCB_W / 2) - ARM_L),
    "USB-C plug to the tray post beside it": (TRAY_POST_X0 - PCB_POST / 2) - (PCB_X0 + USB_X + USB_PLUG[0] / 2),
    "USB-C plug to the battery tray above it": TRAY_Y - (USB_Y + USB_PLUG[1] / 2) if PCB_X0 + USB_X + USB_PLUG[0] / 2 > TRAY[0] else 9.9,
    "headers (6.01 high) over the deck": PCB_POST_H - CONN_H,
    "tray plate round its outer screw heads": TRAY_PLATE[2] - PCB_HOLES[3][0] - 3.2 - 1.0 + 0.6,
    "USB-C receptacle to the board post at the inner end": (USB_X - USB_W / 2) - (PCB_HOLE_INSET + PCB_POST / 2),
    "magnet to the sensor (under the board since 2026-11-15, its element 0.5 below it), must be under 8": 8.0 - ((MID_H + ARM_Y0) - (DECK_T + PCB_POST_H - 0.5)),
    "arm to the upper deck": (MID_H - DECK_T) - (ARM_Y0 + ARM_T),
    "battery to the upper deck": (2 * MID_H - DECK_T) - (TRAY_Y + TRAY_T + BAT_T),
    "tray's countersunk heads (1.8) in the plate": TRAY_T - 1.8,
    "wall screw hole to the flange's edges": (MID_H - DECK_T - WALL_HOLE_D) / 2,
    "wall screw hole to the flange's end": FLANGE_Z - WALL_HOLE_Z - WALL_HOLE_D / 2,
    "wall screw head (dia 9) to the bolt block": WALL_HOLE_Z - 4.5 - (BACK_Z + BLOCK / 2),
    "screwdriver line past the chamber wall": WALL_HOLE_Z - 4.5 - CHAMBER_OD / 2,
    "cap round the shoulder": min(margin(CAP, SHOULDER_OD / 2 * math.cos(t / 10), SHOULDER_OD / 2 * math.sin(t / 10)) for t in range(63)) + 0.6,
    "bearing pocket to the bore": PIVOT_X - (BRG_OD + BRG_FIT) / 2 - PIPE_ID / 2,
    "axle nut (M5 lock nut, 9.2 over corners) to the fitting's socket": PIVOT_X - 4.6 - (HT_SOCKET_ID / 2 + HT_SOCKET_WALL),
    "fitting's seal bulge above the axle lock nut (5 high + 3 of bolt)": (SHOULDER_H + HT_SOCKET_L - HT_SEAL_FROM - HT_SEAL_L - HT_SOCKET_WALL) - (BRG_W + 8.0) + 0.6,
    "spigot wall": PIPE_WALL - 1.2 + 0.6,
    "fitting socket on the spigot (radial)": (HT_SOCKET_ID - PIPE_OD) / 2 + 0.6,
    "bearing ledge in the cap": (BRG_OD - AXLE_HOLE_D) / 2,
    "coupling inside each disc (of its thickness)": BAR_L / 2 - (MID_H + RUN_CLEAR) - DISC_T + 0.6,
    "coupling's end to the cap": (MID_H + RING_T) - BAR_L / 2 + 0.3,
    "motor to the chamber wall": math.hypot(PINION_X - math.copysign(min(abs(PINION_X), MOTOR_BODY / 2), PINION_X), PINION_Z - MOTOR_BODY / 2) - CHAMBER_OD / 2,
    "motor to the stop arm's sweep": math.hypot(max(0, abs(PINION_X - PIVOT_X) - MOTOR_BODY / 2), PINION_Z - MOTOR_BODY / 2) - ARM_L,
    "motor top to the other half's deck": (2 * MID_H - DECK_T) - (DECK_T + MOTOR_H),
    "coupling corner to chamber wall": PIVOT_X - CHAMBER_OD / 2 - BAR / math.sqrt(2),
    "coupling corner to stop rib": math.hypot(BAR / 2, 9.5) - BAR / math.sqrt(2),
    "stop rib root inside the chamber wall": math.hypot(*stop_rib(1)[3]) - PIPE_ID / 2,
    "chamber wall beyond the stop rib root": CHAMBER_OD / 2 - math.hypot(*stop_rib(1)[3]),
    "arm over the board's bare upper face": (MID_H + ARM_Y0) - (DECK_T + PCB_POST_H + PCB_T),
    "headers clear of the board's posts (under the board)": min(max(PCB_X0 + a - r[2], r[0] - PCB_X0 - b, min(za, zb) - r[3], r[1] - max(za, zb)) for n, a, b, za, zb, m in CONNECTORS for r in PCB_POSTS) + 0.6 - 0.3,
    "-Z headers' plugs clear of the posts beside the board (along the edge)": min(max(a - (r[2] - PCB_X0), (r[0] - PCB_X0) - b) for n, a, b, za, zb, m in CONNECTORS if m == "-Z" for r in PCB_POSTS + [sq(x, z, PCB_POST) for x, z in TRAY_POSTS] if r[1] < -PCB_W / 2) + 0.6 - 0.3,
    "shortened board posts round their pilots": min(min(PCB_POSTS[i][2] - PCB_HOLES[i][0], PCB_HOLES[i][0] - PCB_POSTS[i][0], PCB_POSTS[i][3] - PCB_HOLES[i][1], PCB_HOLES[i][1] - PCB_POSTS[i][1]) for i in range(4)) - PILOT_D / 2 - 1.0 + 0.6,
    "side LEDs' light (out of the +Z edge) clear of the posts": min(max(r[0] - PCB_X0 - SIDE_LEDS[1], PCB_X0 + SIDE_LEDS[0] - r[2]) for r in PCB_POSTS + [sq(x, z, PCB_POST) for x, z in TRAY_POSTS] if r[3] > PCB_W / 2) + 0.6 - 0.5,
    "sensor apertures through the wall (length, for the light only)": SENS_FACE_Z - PIPE_ID / 2,
    "seat block clear of the bore": min(math.hypot(x, SENS_BLOCK_Z0) for b in SENS_BLOCKS for x in (b[0], b[2]) if b[0] * b[2] < 0 or True) - PIPE_ID / 2 + 0.6,
    "header pockets' wall to the bore": min(SENS_SEAT_Z - SENS_HEADER_H - SENS_HEADER_FIT - _bore_z(min(abs(x0), abs(x1))) for n, x0, x1, y0, y1, side in SENS_POCKETS) - 1.0 + 0.6,
    "header pockets beside the lower part's seat blocks (the upper part's J3 notch cuts into its block on purpose)": min(max(b[0] - r[2], r[0] - b[2]) for n, y0, y1, r in SENS_POCKETS_LOWER for b in SENS_BLOCKS if b[1] * r[1] > 0) + 0.6 - 0.3,
    "seat block round its screw pilot": min(min(b[2] - x, x - b[0]) for b, x in zip(SENS_BLOCKS, SENS_SCREW_X)) - PILOT_D / 2 - 1.0 + 0.6,
    "screw pilot depth for an M3 x 6 through the board": min(SENS_SEAT_Z - z0 for z0 in SENS_PILOT_Z0) - (6.0 - SENS_PCB_T) + 0.6,
    "decks under the seat blocks and pads": min(margin(d, x, z) for d in (DECK_LOWER, DECK_UPPER) for x0, z0, x1, z1 in SENS_BLOCKS + SENS_PADS for x in (x0, x1) for z in (z0, z1)) + 0.6,
    "seat blocks to the tie screw blocks": TIE_BLOCK[0] - max(b[2] for b in SENS_BLOCKS),
    "sensor boards to the tie screw blocks": TIE_BLOCK[0] - max(abs(v) for v in SENS_PCB_X),
    "sensor board's screw holes to its edges": min(min(x - SENS_PCB_X[0], SENS_PCB_X[1] - x) for x in SENS_SCREW_X) - 1.6 - 1.0 + 0.6,
    "screw pads under the board's parts (pad top below the parting face)": min(min(v) for v in SENS_PAD_TOP.values()) - (DECK_T + 2 * PILOT_D),
    "wall screws' screwdriver (dia 7) past the sensor boards' screw heads": (WALL_HOLE_Z - 3.5) - (SENS_SEAT_Z + SENS_PCB_T + SENS_SCREW_HEAD),
    "sensor hole to the deck (lowest beam)": (MID_H - SENS_Y[1] - SENS_HOLE_D / 2) - DECK_T + 0.6,
    "sensor hole to the parting face (inner beam)": SENS_Y[0] - SENS_HOLE_D / 2,
    "sensor holes apart": SENS_Y[1] - SENS_Y[0] - SENS_HOLE_D,
    "dome pockets to the strip's edges (min, both boards)": min(min(p[0] - SENS_STRIP_X[sd][0], SENS_STRIP_X[sd][1] - p[1]) for sd in (1, -1) for p in SENS_DOME_POCKETS[sd]),
    "dome pockets apart (min, both boards)": min(b[2] - a[3] for sd in (1, -1) for a, b in zip(SENS_DOME_POCKETS[sd], SENS_DOME_POCKETS[sd][1:])),
    "receiver's dome strip to J3's pocket": SENS_POCKETS[1][1] - SENS_STRIP_X[-1][1],
}
for k, v in checks.items():
    print(f"{k:66s} {v:7.2f}")
# not asserted, reported (decided 2026-11-18: JB1 / J2 stay at the inner end, plugged before the board goes in): a mated plug's
# housing (PLUG_OUT beyond the mouth, ASSUMED) against the coupling's swept circle round the pivot
for n, a, b, za, zb, m in CONNECTORS:
    if m == "-X":
        zn = min(abs(za), abs(zb)) if za * zb > 0 else 0.0
        x_sweep = PIVOT_X + math.sqrt(max(0.0, (BAR / math.sqrt(2)) ** 2 - zn ** 2))
        print(f"NOTE {n} plug end at X {PCB_X0 + a - PLUG_OUT:.2f}, coupling sweep reaches X {x_sweep:.2f} at |z| {zn:.2f}: gap {PCB_X0 + a - PLUG_OUT - x_sweep:.2f}")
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


def blind_z(name, side, z0, z1, circles):    # horizontal blind holes: removes Z z0..z1 (side 1) or -z1..-z0 (side -1); circles (x, y, d)
    model.ClearSelection2(True)                 # Front Plane sketch (x, y) = model (X, Y); start offset along Z (tried 2026-11-15)
    assert ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for x, y, d in circles:
        sm.CreateCircleByRadius(x * M, y * M, 0, d / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(True, False, side > 0, 0, 0, (z1 - z0) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 3, z0 * M, side < 0, False)
    assert f is not None, name
    f.Name = name
    zs = [v for face in get(f, "GetFaces") for v in (get(face, "GetBox")[2], get(face, "GetBox")[5])]
    assert abs(min(zs) * 1000 - min(side * z0, side * z1)) < 0.01 and abs(max(zs) * 1000 - max(side * z0, side * z1)) < 0.01, (name, zs)


def bevel(name, y):                             # 45 deg bevel of the serving hole's rim on the face at Y y, leaving EDGE_LAND
    edge = None                                 # picked from the hole's own face (a point pick misses edges not in view)
    for face in get(model.FeatureByName("Serving hole"), "GetFaces"):
        for e in get(face, "GetEdges"):
            if abs(e.GetClosestPointOn((HOLE_X + DISC_HOLE_D / 2) * M, y * M, HOLE_Z * M)[1] - y * M) < 1e-7:
                edge = e
    assert edge is not None, name
    model.ClearSelection2(True)
    assert edge.Select4(False, nothing()), name
    f = fm.InsertFeatureChamfer(4, 1, (DISC_T - EDGE_LAND) * M, math.radians(45), 0, 0, 0, 0)
    assert f is not None, name
    f.Name = name


def finish(name, expect, out=OUT, step=False):
    sm.AddToDB = False
    print(name, "box", [round(v * 1000, 2) for v in model.GetPartBox(True)], "expect", expect)
    for suffix in (".SLDPRT", ".step") if step else (".SLDPRT",):
        e, w = byref_int(), byref_int()
        print("saved", suffix, ext.SaveAs(out + "\\" + name + suffix, 0, 1, nothing(), e, w), e.value)


BACK_HOLES = [(BACK_X, z, BOLT_D) for z in (-BACK_Z, BACK_Z)]

# ---------------------------------------------------------------- parts
if PART == "disc":            # gate disc = 90-tooth gear; axes: pivot at 0, 0; the pipe is towards -X
    pts, rf, ra = gear(Z_DISC)
    boss("Gear disc", 0, DISC_T, polys=[pts])
    cut("Serving hole", 0, DISC_T, circles=[(HOLE_X, HOLE_Z, DISC_HOLE_D)])
    cut("Coupling hole", 0, DISC_T, rects=[sq(0, 0, BAR + 2 * BAR_FIT)])
    # used turned over: its bed face runs against the chamber's rim and cuts; the bevel is on the other face
    bevel("Cutting bevel", DISC_T)
    finish("disc", f"X,Z +-{ra} Y 0..{DISC_T}")

elif PART == "disc_plain":    # upper gate disc: not driven, so no teeth; same opening and shaft hole as the gear disc
    d = 2 * (PIVOT_X + DISC_HOLE_D / 2 + PLAIN_DISC_RIM)
    boss("Disc", 0, DISC_T, circles=[(0, 0, d)])
    cut("Serving hole", 0, DISC_T, circles=[(HOLE_X, HOLE_Z, DISC_HOLE_D)])
    cut("Coupling hole", 0, DISC_T, rects=[sq(0, 0, BAR + 2 * BAR_FIT)])
    # flat face on the bed (it runs on the chamber's rim and cuts), the bevel on the top face: in use the bevel faces up
    # towards the cap, so the visible side is the printer's top finish, not the glued bed face (user, 2026-11-20)
    bevel("Cutting bevel", DISC_T)
    finish("disc_plain", f"X,Z +-{d / 2} Y 0..{DISC_T}")

elif PART == "pinion":        # 12 teeth + hub with an M3 set screw on the round 5 mm shaft
    pts, rf, ra = gear(Z_PINION)       # a tooth towards the pivot: the disc has a gap there (motor at 90 deg)
    boss("Gear", 0, PINION_FACE, polys=[pts])
    boss("Hub", PINION_FACE, PINION_FACE + HUB_L, circles=[(0, 0, HUB_D)])
    cut("Shaft bore", 0, PINION_FACE + HUB_L, circles=[(0, 0, SHAFT_BORE)])
    model.ClearSelection2(True)                 # set screw: radial hole from the Front Plane (X, Y)
    assert ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(0, (PINION_FACE + HUB_L - 2.9) * M, 0, SETSCREW_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(True, False, False, 0, 0, (HUB_D / 2 + 1) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None
    f.Name = "Set screw pilot M3"
    finish("pinion", f"X,Z +-{ra} Y 0..{PINION_FACE + HUB_L}")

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
    boss("Tie screw blocks", DECK_T, MID_H, rects=[(TIE_BLOCK[0], min(sz * TIE_BLOCK[1], sz * TIE_BLOCK[3]), TIE_BLOCK[2], max(sz * TIE_BLOCK[1], sz * TIE_BLOCK[3])) for sz in (-1, 1)])
    cut("Chamber bore", 0, DECK_T, circles=[(0, 0, PIPE_ID)])
    cut("Coupling hole", 0, DECK_T, circles=[(PIVOT_X, 0, BAR_HOLE_D)])
    if lower:                                   # the screws come from the upper part and cut their thread here
        cut("Tie screw pilots M3", MID_H - TIE_DEPTH, MID_H, circles=[(TIE_X, sz * TIE_Z, PILOT_D) for sz in (-1, 1)])
    else:
        cut("Tie screw holes M3", 0, MID_H, circles=[(TIE_X, sz * TIE_Z, 3.4) for sz in (-1, 1)])
        cut("Tie screw heads (countersunk M3)", 0, 1.8, circles=[(TIE_X, sz * TIE_Z, 6.4) for sz in (-1, 1)])
    cut("Back bolt holes", 0, MID_H, circles=BACK_HOLES)
    # fill sensors: the same on both parts (the upper one is used turned half round X, so its +Z side is the -Z side in use)
    boss("Sensor board seats", DECK_T, MID_H, rects=SENS_BLOCKS)
    for (x0, z0, x1, z1), top in zip(SENS_PADS, SENS_PAD_TOP[lower]):          # the board rests on these; the rest of the seat face is
        boss(f"Sensor board screw pad {'+' if z0 > 0 else '-'}Z", DECK_T, top, rects=[(x0, z0, x1, z1)])   # under its parts
    for zs in (1, -1):                          # dome strips and pockets: part +Z is the emitter in the lower part, the receiver in the upper
        side = zs if lower else -zs
        x0, x1 = SENS_STRIP_X[side]
        z0, z1 = sorted((zs * SENS_FACE_Z, zs * (SENS_SEAT_Z - SENS_STRIP_GAP)))
        boss(f"Dome strip {'+' if zs > 0 else '-'}Z", DECK_T, MID_H, rects=[(x0, z0, x1, z1)])
        for i, (px0, px1, Y0, Y1, dep) in enumerate(SENS_DOME_POCKETS[side]):
            yy = _in_part(lower, Y0, Y1)
            if yy:
                c0, c1 = sorted((zs * (SENS_SEAT_Z - dep), zs * (SENS_SEAT_Z + 0.1)))
                cut(f"Dome pocket {'+' if zs > 0 else '-'}Z {i + 1}", yy[0], yy[1], rects=[(px0, c0, px1, c1)])
    model.ClearSelection2(True)                 # apertures along Z through both walls, from the Front Plane (sketch x = X, y = Y)
    assert ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for y in SENS_Y:
        sm.CreateCircleByRadius(SENS_LED_X * M, (MID_H - y) * M, 0, SENS_HOLE_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(False, False, False, 1, 1, 0, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None, "sensor apertures"
    f.Name = f"Sensor apertures {SENS_HOLE_D}"
    for side, sx, z0 in ((1, SENS_SCREW_X[0], SENS_PILOT_Z0[0]), (-1, SENS_SCREW_X[1], SENS_PILOT_Z0[1])):   # blind, from the pad inwards
        blind_z(f"Sensor board screw pilot M3 {'+' if side > 0 else '-'}Z", side, z0, SENS_SEAT_Z, [(sx, MID_H - SENS_SCREW_Y, PILOT_D)])
    for n, y0, y1, r in (SENS_POCKETS_LOWER if lower else SENS_POCKETS_UPPER):     # the boards' headers (J4 emitter, J3 receiver)
        cut(f"{n} pocket", y0, y1, rects=[r])
    if lower:
        p = MOTOR_PITCH / 2
        screws = [(PINION_X + dx, -PINION_Z + dz) for dx in (-p, p) for dz in (-p, p)]
        # slots: the motor slides +-MOTOR_ADJ towards the disc's pivot to set the gears' mesh
        cut("Motor pilot slot", 0, DECK_T, polys=[slot_z(PINION_X, -PINION_Z, MOTOR_PILOT_D + 0.4, MOTOR_ADJ)])
        cut("Motor screw slots M3", 0, DECK_T, polys=[slot_z(x, z, 3.4, MOTOR_ADJ) for x, z in screws])
        cut("Motor screw head slots (countersunk M3)", 0, 1.8, polys=[slot_z(x, z, 6.4, MOTOR_ADJ) for x, z in screws])
        boss("Motor stiffening walls", DECK_T, MID_H, polys=[MOTOR_RIBS])
        boss("Motor tab root rib", DECK_T, MID_H, polys=[MOTOR_ROOT_RIB])
        boss("Vibrator ring", DECK_T, DECK_T + VIB_H, circles=[(VIB_X, VIB_Z, VIB_RING_OD), (VIB_X, VIB_Z, VIB_D + VIB_FIT)])
        ca, sa = math.cos(math.radians(VIB_WIRE_ANGLE)), math.sin(math.radians(VIB_WIRE_ANGLE))
        gap = [(VIB_X + r * ca - t * sa, VIB_Z + r * sa + t * ca)
               for r, t in ((VIB_D / 2 - 1.5, -VIB_WIRE_W / 2), (VIB_RING_OD / 2 + 0.5, -VIB_WIRE_W / 2),
                            (VIB_RING_OD / 2 + 0.5, VIB_WIRE_W / 2), (VIB_D / 2 - 1.5, VIB_WIRE_W / 2))]
        cut("Vibrator wire gap", DECK_T, DECK_T + VIB_H, polys=[gap])
        boss("Controller board posts", DECK_T, DECK_T + PCB_POST_H, rects=PCB_POSTS)
        cut("Controller board screw pilots M3", 0, DECK_T + PCB_POST_H, circles=[(x, z, PILOT_D) for x, z in PCB_HOLES])
        boss("Battery tray posts", DECK_T, TRAY_Y, rects=[sq(x, z, PCB_POST) for x, z in TRAY_POSTS])
        cut("Battery tray screw pilots M3", DECK_T, TRAY_Y, circles=[(x, z, PILOT_D) for x, z in TRAY_POSTS])
    model.ClearSelection2(True)                 # wall screw holes along X, from the Right Plane (sketch x = Z, y = Y)
    assert ext.SelectByID2("Right Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for z in (-WALL_HOLE_Z, WALL_HOLE_Z):
        sm.CreateCircleByRadius(z * M, (WALL_HOLE_Y_LOWER if lower else (DECK_T + MID_H) / 2) * M, 0, WALL_HOLE_D / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(False, False, False, 1, 1, 0, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None
    f.Name = "Wall screw holes"
    finish(PART, f"X {BACK}..{TONGUE_X1 if lower else 50} Z {MOTOR_TAB_END if lower else -FLANGE_Z}..{FLANGE_Z} Y 0..{MID_H:.2f}")

elif PART == "spacer":        # between a middle half and a cap at each back bolt, as thick as the disc's slot
    boss("Spacer", 0, RING_T, rects=[sq(0, 0, BLOCK)])
    cut("Bolt hole", 0, RING_T, circles=[(0, 0, BOLT_D)])
    finish("spacer", f"X,Z +-{BLOCK / 2} Y 0..{RING_T}")

elif PART == "axle_spacer":   # on the M5 axle bolt between the coupling's end and a bearing's inner ring
    boss("Spacer", 0, AXLE_SPACER_L, circles=[(0, 0, AXLE_SPACER_D), (0, 0, PIVOT_D)])
    finish("axle_spacer", f"X,Z +-{AXLE_SPACER_D / 2} Y 0..{AXLE_SPACER_L}")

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
    cut("Axle spacer hole", 0, CAP_T, circles=[(PIVOT_X, 0, AXLE_HOLE_D)])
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

elif PART == "controller_board":   # bare controller board for Altium, its TOP layer up (the mirror image of the board as mounted): outline and M3 holes
    boss("Board", 0, PCB_T, rects=[(0, -PCB_W / 2, PCB_L, PCB_W / 2)])
    cut("Holes M3", 0, PCB_T, circles=[(x - PCB_X0, -z, PCB_HOLE_D) for x, z in PCB_HOLES])
    finish("controller_board", f"X 0..{PCB_L} Z +-{PCB_W / 2} Y 0..{PCB_T}", OUT_BOARDS, True)

elif PART == "sensor_board":  # bare fill sensor board (both are alike), Altium orientation, parts' side up: outline, M3 holes
    hh = SENS_PCB_H / 2                              # origin: the reference x (Altium 11.235) and the board's middle
    boss("Board", 0, SENS_PCB_T, rects=[(SENS_PCB_X[0], -hh, SENS_PCB_X[1], hh)])
    cut("Holes M3", 0, SENS_PCB_T, circles=[(SENS_SCREW_X[0], -SENS_SCREW_Y, 3.2), (SENS_SCREW_X[1], SENS_SCREW_Y, 3.2)])
    finish("sensor_board", f"X {SENS_PCB_X[0]}..{SENS_PCB_X[1]} Z +-{hh:.2f} Y 0..{SENS_PCB_T}", OUT_BOARDS, True)

elif PART == "battery_tray":  # plate over the board carrying the cell; plan X, Z; countersunk M3 x 10 into the four tray posts
    boss("Plate", 0, TRAY_T, rects=[TRAY_PLATE])
    boss("Blocks at the cell's ends", TRAY_T, TRAY_T + BAT_T + 0.2, rects=TRAY_BLOCKS)
    cut("Screw holes M3", 0, TRAY_T, circles=[(x, z, 3.4) for x, z in TRAY_POSTS])
    cut("Screw heads (countersunk M3)", TRAY_T - 1.8, TRAY_T, circles=[(x, z, 6.4) for x, z in TRAY_POSTS])
    cut("Clip screw pilots M3", 0, TRAY_T + BAT_T + 0.2, circles=[(x, z, PILOT_D) for x, z in CLIP_HOLES])
    finish("battery_tray", f"X {TRAY[0]:.2f}..{TRAY_PLATE[2]:.2f} Z +-{TRAY[3]} Y 0..{TRAY_T + BAT_T + 0.2}")

elif PART == "battery_clip":  # bar over the cell, screwed onto the tray's two blocks; plan X, Z
    boss("Clip", 0, CLIP_T, rects=[(TRAY_BLOCKS[0][0], TRAY[1], TRAY_BLOCKS[0][2], TRAY[3])])
    cut("Screw holes M3", 0, CLIP_T, circles=[(x, z, 3.4) for x, z in CLIP_HOLES])
    finish("battery_clip", f"X {TRAY_BLOCKS[0][0]}..{TRAY_BLOCKS[0][2]} Z +-{TRAY[3]} Y 0..{CLIP_T}")

elif PART == "battery":       # Li-ion pouch cell, corner at X 0, Z 0
    boss("Cell", 0, BAT_T, rects=[(0, 0, BAT_W, BAT_L)])
    finish("battery", f"X 0..{BAT_W} Z 0..{BAT_L} Y 0..{BAT_T}")

"""VERSION 2 (2026-11-26, user: "update V2 mechanical design to be based on V1; only board is different and sensor
boards"): the mechanics of version 1 as built and tested (mechanical/v1_gear2: the second axle with the two-stage gear
on two 625 bearings, 48.1 : 1 since 2026-12-13 (30 : 1 before), the motor 44.5 mm towards the back wall with its walls run on to the idler's block, the idler
holder, the motor pinion with 8 mm teeth turned over, the plain disc's hole shape v4) with the version 2 controller
board and SMD fill sensor boards and what follows from them (board posts and headers, USB-C plug, the cells'
tray, the shorter stop arm with the magnet over U2, sensor seats with dome strips and header pockets, wall screws at
39.0). Made as a three-way merge of v1_gear2/build_feeder_v1.py and the earlier version 2 script over their common
start (build_feeder.py of befbd6b); from the earlier version 2 only its own motor ribs (the motor stood beside the
disc, 7.5 : 1) and its round plain-disc hole are gone.

Build the cat feeder's printed parts in SolidWorks. Run on the SolidWorks PC through the
solidworks-mcp run_python tool (it provides sw, get, nothing, byref_int):

    PART = "disc"; exec(open(r"C:\\hw\\cat-feeder\\mechanical\\build_feeder.py").read())

PART: idler, idler_spacer, idler_spacer_outer, idler_holder, sensor_keeper, rod_m4, disc, disc_plain, pinion, coupling, mid_lower, mid_upper, spacer, axle_spacer, cap, vibrator, magnet, controller_board, sensor_board, battery_tray, battery_clip, battery, bearing, pipe. PART = None only computes and prints the numbers.

The controller board and the two fill sensor boards come from Altium's STEP export (pcb_real, sensor_emitter,
sensor_receiver .SLDPRT, see assemble.py). Every part is modelled as printed: bed face at Y 0, growing up, no overhangs. X, Z are the plan
(pipe axis at X 0, Z 0; disc pivot at X PIVOT_X, Z 0); assemble.py places them.
All sizes in mm. See README.md for the design.
"""
import math

M = 0.001
MAG_SKETCH_SIGN = -1                           # Right Plane sketch x = -Z (found by building)
OUT = globals().get("OUT_DIR", r"C:\hw\cat-feeder\mechanical")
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
PINION_THIN = 0.0                              # motor pinion unthinned (user 2026-11-22): 0.19 play at the pitch circle against the
                                               # 77 teeth instead of 0.38 (the idler-disc pair's), for the play in the build (pinion's set screw on a 5.2 bore)
MOTOR_ADJ = 1.0                                # the motor's holes are slots: +- this towards / away from the disc, set at mounting
PLAIN_DISC_RIM = 3.0                           # upper disc (not driven, no teeth): rim beyond its opening
DISC_T, RUN_CLEAR = 2.0, 0.3                   # disc thickness (thin: its opening cannot carry granules), gap to the plates each side
EDGE_LAND = 0.6                                # cutting edge left at the opening's rim; the rest of the thickness is bevelled (45 deg)
PINION_FACE = 8.0                              # twice the 77 teeth's 4 mm (user 2026-11-26): the idler meshes wherever it settles along its bolt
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
ARM_L, ARM_T = 26.0, 8.0                       # stop arm on the coupling: tip radius (as version 1, with its cell and tray), thickness along the shaft
ARM_Y0 = -ARM_T / 2                            # arm's lower face from the chamber's middle: it passes over the controller board
STOP_RIB_T = 5.0                               # stop ribs in the middle halves, +-HOLE_ANGLE from the rest position
MOTOR_ANGLE = 90.0                             # pinion round the pivot from the pipe direction (deg): beside the pipe
# --- second axle (idler) where the first version's pinion was (from the V1 retrofit, v1_gear2). Layers along the axis, s = distance outwards from the lower
# deck's disc face (negative: into the deck and its block): disc 0.3..2.3; idler's 12 teeth 0.3..9.0 (mesh the disc;
# they run straight into the 77, no ring between, user 2026-11-20), its 77 teeth 9.0..13.0; the V1 pinion on the motor
# turned over: hub 0.3..5.5, teeth 5.5..13.5 (mesh the 77; 8 wide since 2026-11-26). The idler has a plain 5 mm bore on an M5 bolt that turns in
# two 625 bearings in the supports (user 2026-11-20): one in a pocket of the block on the deck (s -12..-7), one in the
# holder (a trapezoid plate on four legs screwed to the deck). Stack on the bolt: head + washer on the inner
# bearing's inner ring, spacer tube (s -7..0.3) through the deck, idler, outer spacer (s 13..15, dia 9.6, through the
# holder's 11 mm hole: the main wheel's axle spacer construction, user 2026-11-22), outer bearing in a pocket on the
# holder's OUTER face (s 15..20, user 2026-11-22: the idler vibrated with the bearing on the inner face and the lock
# nut on a 1 mm floor), lock nut outside on its inner ring.
# Fixed centres (no slots): the motor's slots set the pinion's mesh. A 6 mm hole in the holder over the motor's shaft (user).
# first stage (motor pinion -> the idler's big gear), 2026-12-13 (ported from v1_gear2/build_feeder_v1.py 2026-12-16):
# module 1, 12 -> 77 teeth, 6.42 x 7.5 = 48.1 : 1 (was 12 -> 48 at module 1.5, 30 : 1; user: more torque on pinched
# granules), centres 44.5. Version 2 prints the deck new, so the motor's seat (its slots' middle) is the mesh itself
# (the retrofit keeps the printed seat at 45 and slides the motor 0.5). The 77 teeth's tips are cut back to where they
# would run into the 12 teeth's flank under its base circle (RA_BIG_MAX below); contact ratio 1.4.
MODULE1, Z_PIN1, Z_BIG = 1.0, 12, 77
IDLER_S0, IDLER_BIG_S0, IDLER_S1 = 0.3, 9.0, 13.0
IDLER_SMALL_S1 = IDLER_BIG_S0                  # the 12 teeth run up to the 77
IDLER_BORE = 5.2                               # prints ~5.0; the M5 bolt is 4.77 (loose): hardened 5 x 35 pins ordered 2026-12-15, not here yet; set this from one (v1_gear2/build_feeder_v1.py)
IDLER_SPACER_D = 8.0                           # tube: inner bearing's inner ring to the idler (not the outer ring, ID ~12.7)
IDLER_BLOCK, IDLER_BLOCK_Y = 22.0, 12.0        # block on the deck (chamber side) with the inner bearing's pocket, its top above the bed
BRG_HOLE = 11.0                                # hole under each bearing pocket: the tube / the lock nut (9.2 over corners) pass
HOLDER_LEG, HOLDER_LEG_R, HOLDER_T, WASHER_T = 8.0, 44.0, 6.0, 1.0   # holder: square legs, +X legs' distance from the axis, plate

# --- motor (build_motor.py)
MOTOR_BODY, MOTOR_H, MOTOR_PILOT_D, MOTOR_SHAFT_L, MOTOR_PITCH = 39.2, 20.0, 22.0, 17.5, 30.7
MOTOR_G = 103.0                                # the stepper's weight, g (user's scale, 2026-11-29); the frequency study's value

# --- vibration motor (shakes the granules loose): disc dia 29 x 6.3 (measured), in a ring on the lower deck
VIB_D, VIB_H, VIB_FIT, VIB_WALL = 29.0, 6.3, 0.2, 1.6
VIB_X, VIB_Z = 66.0, -42.8                     # right beside the controller board, partly under the battery tray, clear of the stepper
# the ring is closed all round (user 2026-11-28: "close vibration motor gap"; it had one gap 6 mm wide at 135 deg for the
# wires, cut on through the honeycomb): the wires leave over the ring's top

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
PCB_PARTS_H = 4.0                              # the tray's underside above the board's upper face: the tray as high over the deck as version 1's
                                               # (user 2026-11-26: version 1's cell and tray; its board stood on 5.7 posts with 5.0 over it, this one on 6.7)
BAT_L, BAT_W, BAT_T = 50.0, 35.0, 5.5          # version 1's cell (user 2026-11-26; the 604050 of 2026-11-17 dropped): Li-ion pouch 1000 mAh, 50 x 35 (measured), thickness ASSUMED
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
SENS_DRIVER_D = 3.0                            # lane for the screwdriver's shaft to a sensor board's screw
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
WALL_HOLE_D, WALL_HOLE_Z = 4.5, 39.0           # wall screws: two, through the upper middle part's back flange (along X; none in the lower part: user 2026-11-29); their screwdriver passes the fill sensor boards' screw heads
FLANGE_T, FLANGE_Z = 3.0, 42.0                 # back flange against the wall: thickness, half width
HUB_D, HUB_L, SHAFT_BORE, SETSCREW_D = 16.0, 5.2, 5.2, 2.6        # hub 5.2 (was 8.2): the wider teeth take its place

RP_DISC, RP_PIN = MODULE * Z_DISC / 2, MODULE * Z_PINION / 2
CENTRE = RP_DISC + RP_PIN + CENTRE_EXTRA
a = math.radians(MOTOR_ANGLE)
PINION_X, PINION_Z = PIVOT_X - CENTRE * math.cos(a), CENTRE * math.sin(a)   # this part's motor at -Z
IDLER_X, IDLER_Z = PINION_X, PINION_Z          # the idler takes the V1 pinion's place (meshes the disc)
CENTRE2 = MODULE1 * (Z_BIG + Z_PIN1) / 2       # idler to motor pinion in mesh: 44.5
RA_BIG_MAX = math.hypot(MODULE1 * Z_BIG / 2 * math.cos(PA), CENTRE2 * math.sin(PA))   # the 77 teeth's tip radius without interference: 39.25
PINION_X = IDLER_X - CENTRE2                   # the motor (its seat = the slots' middle) towards the back wall (-X), same Z
HOLDER_S0 = IDLER_S1 + WASHER_T                # holder plate's face towards the deck (a washer between the idler and the bearing's inner ring)
IDLER_SPACER_L = (IDLER_BLOCK_Y - BRG_W) + IDLER_S0     # from the inner bearing (s -7) to the idler (s 0.3)
IDLER_OSPACER_D = BRG_HOLE - 1.4                # outer spacer (dia 9.6, 0.7 free all round): idler to the outer bearing's inner ring, through the holder's hole
IDLER_OSPACER_L = HOLDER_S0 + HOLDER_T - BRG_W - IDLER_S1      # s 13..15
PIN_S0 = RUN_CLEAR + HUB_L                     # pinion turned over: its teeth from here outwards
BAR_L = 2 * (MID_H + RING_T + CAP_T - AXLE_SPACER_L)                        # bearing to bearing less the two spacers
BAR_HOLE_D = BAR * math.sqrt(2) + 0.6                                       # round hole in the decks
h = math.radians(HOLE_ANGLE)
HOLE_X, HOLE_Z = -PIVOT_X * math.cos(h), PIVOT_X * math.sin(h)             # disc's own axes (pivot at 0, 0)


def gear(z, gap_at=None, thin=FLANK_THIN, m=MODULE, ra_max=None):
    """Outline of an involute spur gear, tooth centred at angle 0 (or a gap centred at gap_at deg); thin = flank thinning;
    m = module; ra_max = tip circle cut back to this radius."""
    rp = m * z / 2
    rb, ra, rf = rp * math.cos(PA), rp + m, rp - 1.25 * m
    if ra_max: ra = min(ra, ra_max)
    inv = lambda x: math.tan(x) - x
    half = math.pi / (2 * z) - thin / rp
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


def slot_x(x, z, d, travel):
    """Outline of a slot along X: a hole of diameter d that can move +-travel."""
    n = 12
    right = [(x + travel + d / 2 * math.sin(math.pi * i / n), z + d / 2 * math.cos(math.pi * i / n)) for i in range(n + 1)]
    left = [(x - travel - d / 2 * math.sin(math.pi * i / n), z - d / 2 * math.cos(math.pi * i / n)) for i in range(n + 1)]
    return right + left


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
# before Z -WALL_HOLE_Z (the lower part had a wall screw there until 2026-11-29, its screwdriver passed along X)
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
BAT_X0 = PCB_X0 + PCB_L - ANT_L - 0.7 - BAT_W                              # the cell: 35 along the board, 50 across, 0.7 before the antenna edge
TRAY = (BAT_X0 - TRAY_EDGE, -BAT_L / 2 - 0.3 - TRAY_BLOCK[1], BAT_X0 + BAT_W + TRAY_EDGE, BAT_L / 2 + 0.3 + TRAY_BLOCK[1])
TRAY_POST_Z = PCB_W / 2 + TRAY_POST_GAP + PCB_POST / 2
# tray posts beside the board's long edges, where no header's plug comes out: three. On the USB-C's side (+Z) one after the
# side LEDs, joined to the middle board post; at the outer end one each side, just beyond J1's plug (-Z).
TRAY_POST_X0 = PCB_X0 + PCB_POST_CUT[2][0][0] + PCB_POST / 2
TRAY_POST_X1 = PCB_X0 + 51.0                                               # the outer two posts where version 1's tray has them (its board's outer hole)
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
# motor walls (V1 retrofit): the motor slides +-MOTOR_ADJ along X (towards the idler) to set the mesh; walls on its two Z sides
# (0.4 free each side) and an end wall at -X; the -Z wall runs on to the idler's block
MOTOR_END_X = PINION_X - MOTOR_BODY / 2 - MOTOR_ADJ - MOTOR_GAP - MOTOR_RIB_T
_zi, _zo = -PINION_Z + MOTOR_BODY / 2 + MOTOR_GAP, -PINION_Z - MOTOR_BODY / 2 - MOTOR_GAP     # inner faces of the +Z / -Z walls
_xr = PINION_X + MOTOR_BODY / 2
# both side walls run on to the idler's block, which spans from one to the other: one closed frame (user, 2026-11-20:
# the rib must not stop at the motor)
MOTOR_RIBS = [(IDLER_X, _zi + MOTOR_RIB_T), (MOTOR_END_X, _zi + MOTOR_RIB_T), (MOTOR_END_X, _zo - MOTOR_RIB_T), (IDLER_X, _zo - MOTOR_RIB_T),
              (IDLER_X, _zo), (MOTOR_END_X + MOTOR_RIB_T, _zo), (MOTOR_END_X + MOTOR_RIB_T, _zi), (IDLER_X, _zi)]
MOTOR_TAB_END = _zo - MOTOR_RIB_T
IDLER_BLOCK_RECT = (IDLER_X - IDLER_BLOCK / 2, MOTOR_TAB_END, IDLER_X + IDLER_BLOCK / 2, _zi + MOTOR_RIB_T)   # wall to wall
# four legs (user 2026-11-20: two more beside the motor, the plate a trapezoid): two at the motor's back corners (its end
# wall's line, beyond the disc's teeth on the +Z side, beyond the motor's -Z wall), two beyond the 77 teeth on the +X side;
# the plate is the trapezoid over them (parallel sides along Z)
HOLDER_C_X = MOTOR_END_X + HOLDER_LEG / 2 + 1.1          # leg inside the deck's -X edge
HOLDER_A_X, HOLDER_A_DZ = IDLER_X + HOLDER_LEG_R, 13.5
HOLDER_LEGS = [(HOLDER_C_X, -50.0), (HOLDER_C_X, -104.0), (HOLDER_A_X, -IDLER_Z - HOLDER_A_DZ), (HOLDER_A_X, -IDLER_Z + HOLDER_A_DZ)]


def _hull(pts):
    pts = sorted(set(pts))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p_ in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p_) <= 0: lo.pop()
        lo.append(p_)
    for p_ in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p_) <= 0: up.pop()
        up.append(p_)
    return lo[:-1] + up[:-1]


_hl = HOLDER_LEG / 2
HOLDER_PLATE = _hull([(x + sx * _hl, z + sz * _hl) for x, z in HOLDER_LEGS for sx in (-1, 1) for sz in (-1, 1)] +
                     [(IDLER_X + sx * 8, -IDLER_Z + sz * 8) for sx in (-1, 1) for sz in (-1, 1)])
# walls between each pair of legs, the legs' width, from the plate to 0.6 short of the deck (the motor's countersunk
# screw heads lie under the -X wall, in slots: the wall does not sit on them). User 2026-11-29, after the study
# (FREQ.txt, THE MIDDLE GEAR'S HOLDER: first mode 612 -> 710 Hz, 20 % less movement, +7.6 g)
HOLDER_WALL_GAP = 0.6
HOLDER_WALLS = [(HOLDER_LEGS[0][0] - HOLDER_LEG / 2, HOLDER_LEGS[1][1], HOLDER_LEGS[0][0] + HOLDER_LEG / 2, HOLDER_LEGS[0][1]),
                (HOLDER_LEGS[2][0] - HOLDER_LEG / 2, HOLDER_LEGS[2][1], HOLDER_LEGS[2][0] + HOLDER_LEG / 2, HOLDER_LEGS[3][1])]
CLIP_HOLES = [(BAT_X0 + BAT_W / 2, sz * (BAT_L / 2 + 0.3 + TRAY_BLOCK[1] / 2)) for sz in (-1, 1)]
TONGUE_X1, TONGUE_Z, TONGUE_Z_IN = PCB_X0 + PCB_L - ANT_L + 1.0, TRAY_POST_Z + PCB_POST / 2 + 1.0, PCB_W / 2 + 1.5
VIB_RING_OD = VIB_D + VIB_FIT + 2 * VIB_WALL
VIB_RING_H = IDLER_BLOCK_Y - DECK_T               # the ring and its webs as high as the honeycomb (user 2026-11-29); the motor itself is VIB_H
VIB_DECK = (VIB_X + VIB_RING_OD / 2 + 1.5, VIB_Z - VIB_RING_OD / 2 - 1.5)   # deck corner round the vibrator
# lower middle part's deck: chamber ring + back flange + pivot + motor tab (-Z) + vibrator + tongue under the cell and the board
# edge rib (user 2026-11-28: the middle gear's noise, the deck a sounding board: "continue rib (from motor) to be runnign
# all over the edge to the board, it will make base plate way more stable"; no hole in the deck moves): the motor's -Z
# wall goes on along the deck's -Z edge past the idler's block to the +X corner, turns and runs along the +X edge to the
# tongue under the board; full height (to the parting face) up to the battery tray's edge, under the tray 0.4 below the
# tray's underside (user 2026-11-28: "no need to cut rib"; the parting face is 1.1 above the tray's underside).
EDGE_X = HOLDER_A_X + 6
# for the frequency study's comparisons only (mechanical/study): NEW_RIBS = False builds the deck without the ribs of
# 2026-11-28 (edge rib, inner rib, the ring's webs, the honeycomb field), HONEYCOMB = False without the field alone
NEW_RIBS = globals().get("NEW_RIBS", True)
HONEYCOMB = globals().get("HONEYCOMB", True) and NEW_RIBS
ROOT_RIBS = globals().get("ROOT_RIBS", True)
# root ribs (2026-11-28, from the frequency study, FREQ.txt: held at the chamber, the deck's
# lowest mode is the whole deck beyond the chamber swinging on it like a diving board, 146 Hz, and ribs far out only
# add mass there: 136 Hz, with the honeycomb 121 Hz; the stiffness is wanted at the root). Three ribs from the chamber
# out to what the deck carries, clear of the two sensor boards (they stand against the chamber's -Z and +Z sides,
# |X| < 13): A from the -Z tie screw block's outer corner to the idler's block and the inner rib; B from the chamber
# wall's -X -Z side to the motor's second wall; C from the +Z tie screw block to the controller board's inner +Z post.
# A and B full height all along (the lower part's wall screws and the ribs' low stretches under their screwdriver
# are gone: user 2026-11-29, "remove bottom base assembly holes, and remove all extra cuts you did for them");
# C under the stop arm's sweep all the way: to the board's underside
def _strip(a, b, w=None):
    w = MOTOR_RIB_T if w is None else w
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dz)
    ox, oz = -dz / n * w / 2, dx / n * w / 2
    return [(a[0] + ox, a[1] + oz), (b[0] + ox, b[1] + oz), (b[0] - ox, b[1] - oz), (a[0] - ox, a[1] - oz)]


assert EDGE_X >= VIB_DECK[0]
EDGE_RIB_FULL_Z = TRAY[1] - 0.6
EDGE_RIB = [(IDLER_X, MOTOR_TAB_END), (EDGE_X, MOTOR_TAB_END), (EDGE_X, EDGE_RIB_FULL_Z), (EDGE_X - MOTOR_RIB_T, EDGE_RIB_FULL_Z),
            (EDGE_X - MOTOR_RIB_T, MOTOR_TAB_END + MOTOR_RIB_T), (IDLER_X, MOTOR_TAB_END + MOTOR_RIB_T)]
# ... and on along the tongue's -Z edge into the tray's post beside the controller board (user 2026-11-28: "continue to
# controller board and join screw column"): the rib ends in a screwed column, not free
EDGE_POST = sq(*TRAY_POSTS[2], PCB_POST)
EDGE_RIB_LOW = [(EDGE_X - MOTOR_RIB_T, EDGE_RIB_FULL_Z), (EDGE_X, EDGE_RIB_FULL_Z), (EDGE_X, -TONGUE_Z), (EDGE_X - MOTOR_RIB_T, -TONGUE_Z)]
# the stretch along the tongue passes 3.4 mm beyond the end of J1's plug (out of the board's -Z edge, X 75.4 .. 91.4;
# the rib from X 83.9): that plug's wires turn away inside those 3.4 mm (not lowered there: "no need to cut rib")
EDGE_RIB_UNDER_TRAY_H = TRAY_Y - DECK_T - 0.4
# inner rib (user 2026-11-28: "maybe add more ribs from motor to control board, to reduce even more resonances"): from the
# idler's block (the motor walls' frame) straight to the controller board's post at its inner -Z corner, between the
# chamber and the vibrator. Full height from the block to the stop arm's sweep; inside the sweep, to the board's end,
# only as high as the board's underside
INNER_RIB_X = PCB_POSTS[0][0]
ROOT_A = ((TIE_BLOCK[2] - 1.0, -TIE_BLOCK[3] + 1.0), (IDLER_BLOCK_RECT[2] - 1.0, IDLER_BLOCK_RECT[3] - 1.0))
_ba = math.radians(-128.0)                                                 # B leaves the chamber's wall here, beyond the -Z sensor board
ROOT_B = (((CHAMBER_OD / 2 - 1.0) * math.cos(_ba), (CHAMBER_OD / 2 - 1.0) * math.sin(_ba)), (-25.0, IDLER_BLOCK_RECT[3] - 1.0))
ROOT_C = ((TIE_BLOCK[2] - 1.0, TIE_BLOCK[3] - 1.0), (PCB_POSTS[1][0] + 1.0, PCB_POSTS[1][3] - 1.5))
ROOT_C_H = PCB_POST_H                                                      # to the board's underside: the rib ends under the board's inner +Z corner, in its post
# (it stood to the board's upper face and its end went through the board's corner: found by the interference check
# of the V1 assembly, 2026-11-29, 3.6 mm3; the script's checks had only the stop arm above it)
INNER_RIB_LOW_H = min(VIB_H, PCB_POST_H)                                   # the inner rib's low part ends under the board's inner -Z corner too (V1: the board 0.6 lower than the ring's top, 1.3 mm3)
# the idler's block run on towards the motor (user 2026-11-28: "extend that bearing base towards the motor please"):
# from the block to the motor's body slid fully towards it, wall to wall, the block's height
IDLER_BLOCK_EXT = (PINION_X + MOTOR_BODY / 2 + MOTOR_ADJ + MOTOR_GAP, IDLER_BLOCK_RECT[1], IDLER_BLOCK_RECT[0] + 0.5, IDLER_BLOCK_RECT[3])
# a second wall along the motor's chamber side (user: "and put one more rib around motor of same hight"): the -Z wall
# stands on the deck's edge and the end wall has the back rib behind it, so the free side gets it: full height, from
# the back rib to the inner rib, beyond the holder leg's screw head (its Z kept from when the lower part's wall screw passed beside it),
# tied to the first wall by two cross ribs (closed cells)
# the idler's block as walls (user 2026-11-28: "maybe remove that solid plastic, where middle gear bearing is, it is waste
# of material? can we also just honeycomb?"): of the solid block from wall to wall (22 x 44 mm, 8 high) and its run-on
# to the motor only the bearing's square seat stays solid; round it the honeycomb, and walls of the block's height:
# one across the motor's +X end (where the block's run-on began), one through the seat from the edge rib to the
# +Z wall, one from the motor's end wall to the seat. The motor's +Z wall runs on, full height, to the inner rib.
# NOT taken (the default stays the solid block; SOLID_BLOCK = False builds this form): 5.5 g less (111.1 against 116.6 g)
# and modes 1, 2 unchanged, but the third mode falls from 415 to 383 Hz, 15 Hz above twice the step rate (184 steps/s
# -> 368 Hz), and the shaken deck moves 2..4 times more there (seat 6.6 -> 27 um/N, corner 18 -> 37, tongue 18 -> 35);
# the static push 6.1 -> 6.4 um/N (FREQ.txt)
SOLID_BLOCK = globals().get("SOLID_BLOCK", True) or not HONEYCOMB
BRG_SEAT = (IDLER_X - IDLER_BLOCK / 2, -IDLER_Z - IDLER_BLOCK / 2, IDLER_X + IDLER_BLOCK / 2, -IDLER_Z + IDLER_BLOCK / 2)
SEAT_WALLS = [(IDLER_BLOCK_EXT[0], _zo - 0.5, IDLER_BLOCK_EXT[0] + MOTOR_RIB_T, _zi + 0.5),                          # across the motor's +X end
              (IDLER_X - MOTOR_RIB_T / 2, MOTOR_TAB_END + 0.5, IDLER_X + MOTOR_RIB_T / 2, _zi + 0.5),                # through the seat, wall to wall
              (IDLER_BLOCK_EXT[0] + 0.5, -IDLER_Z - MOTOR_RIB_T / 2, BRG_SEAT[0] + 0.5, -IDLER_Z + MOTOR_RIB_T / 2)]  # the motor's end wall to the seat
MOTOR_WALL_ON = (IDLER_X - 0.5, _zi, INNER_RIB_X + MOTOR_RIB_T, _zi + MOTOR_RIB_T)                                   # the +Z wall on to the inner rib
MOTOR_WALL2_Z = (-WALL_HOLE_Z - 3.5 - 1.5 - MOTOR_RIB_T, -WALL_HOLE_Z - 3.5 - 1.5)
MOTOR_WALL2 = (MOTOR_END_X - 0.5, MOTOR_WALL2_Z[0], INNER_RIB_X + MOTOR_RIB_T, MOTOR_WALL2_Z[1])
MOTOR_TIES = [(x - MOTOR_RIB_T / 2, IDLER_BLOCK_RECT[3] - 0.5, x + MOTOR_RIB_T / 2, MOTOR_WALL2_Z[0] + 0.5) for x in (-10.0, 15.0)]
# B ends in the motor's second wall: its stretch on from that wall to the idler's block (10 mm, full height, slanting
# through the cell between the two walls) removed, user 2026-11-29 (marked with a sketch in the assembly: "it looks ugly")
_bz = MOTOR_WALL2_Z[1] - 1.0
ROOT_B = (ROOT_B[0], (ROOT_B[0][0] + (_bz - ROOT_B[0][1]) / (ROOT_B[1][1] - ROOT_B[0][1]) * (ROOT_B[1][0] - ROOT_B[0][0]), _bz))
ROOT_FULL = [_strip(*ROOT_A), _strip(*ROOT_B)]
# the vibrator's ring tied into both ribs beside it (user 2026-11-28: "bee hive type of structure" - on this face the
# deck has no free field for a honeycomb: the motor, the block, the vibrator, the board and the tray cover it, and the
# other face is the disc's sliding face; so the ribs, the block, the ring and the posts are joined into closed cells
# instead): two short webs, ring height, on the ring's -X and +X sides
VIB_WEB_W = 6.0
INNER_RIB_LOW_Z = -(math.sqrt(ARM_L ** 2 - (INNER_RIB_X - PIVOT_X) ** 2) + 1.0)    # the full part ends 1 mm outside the stop arm's sweep
INNER_RIB = [(INNER_RIB_X, IDLER_BLOCK_RECT[3] - 1.0), (INNER_RIB_X + MOTOR_RIB_T, IDLER_BLOCK_RECT[3] - 1.0),
             (INNER_RIB_X + MOTOR_RIB_T, INNER_RIB_LOW_Z), (INNER_RIB_X, INNER_RIB_LOW_Z)]
VIB_WEBS = [(INNER_RIB_X + MOTOR_RIB_T - 0.5, VIB_Z - VIB_WEB_W / 2, VIB_X - VIB_D / 2 - VIB_FIT / 2 - 0.5, VIB_Z + VIB_WEB_W / 2),
            (VIB_X + VIB_D / 2 + VIB_FIT / 2 + 0.5, VIB_Z - VIB_WEB_W / 2, EDGE_X - MOTOR_RIB_T + 0.5, VIB_Z + VIB_WEB_W / 2)]
# honeycomb (user 2026-11-28: "you need to add ribs in ortogonal directions and maybe have hexagonal beehive like
# structure"; then, of the first form - a solid field with small pockets beside the vibrator: "i meant to put honeycomb
# across whole board", "you are wasting too much plastic, honeycomb should be just thick lines", "honeycomb to be same
# level as bearing holder for middle gear"): thin walls in a hexagonal grid over the whole lower deck, their top
# level with the idler's block (IDLER_BLOCK_Y). Built right after the deck: one grid over the deck's whole rectangle,
# then cut away outside the deck's outline and where something sits on the deck or must be reached (HEX_KEEP_*);
# every later block, wall and rib grows through it. None under the controller board (its lower face is 1.3 below the grid's top, its parts
# and plugs face the deck) and in the strip for the plugs' wires along its -Z edge: the tongue stays bare
HEX_F, HEX_WALL = 14.0, 1.2                    # cell across the flats, wall between cells
HEX_WIRE_STRIP = 8.0                           # free beyond the -Z plugs' ends, for their wires
HEX_SCREW_D = 7.6                              # access to a countersunk M3 head (dia 6.4) and its driver
HEX_BOX = (BACK - 4.0, HOLDER_LEGS[1][1] - 6 - 4.0, TONGUE_X1 + 4.0, FLANGE_Z + 4.0)
_hr, _hp = HEX_F / math.sqrt(3), HEX_F + HEX_WALL
HEX_CELLS = []
for _i in range(40):
    for _j in range(40):
        _cx = HEX_BOX[0] + HEX_WALL + _hr + _hp * math.sqrt(3) / 2 * _i
        _cz = HEX_BOX[1] + HEX_WALL + HEX_F / 2 + _hp * (_j + 0.5 * (_i % 2))
        if _cx + _hr + HEX_WALL <= HEX_BOX[2] and _cz + HEX_F / 2 + HEX_WALL <= HEX_BOX[3]:
            HEX_CELLS.append([(_cx + _hr * math.cos(math.radians(60 * k)), _cz + _hr * math.sin(math.radians(60 * k))) for k in range(6)])
HEX_BOARD_Z = -PCB_W / 2 - PLUG_OUT - HEX_WIRE_STRIP
HEX_KEEP_RECTS = {                             # no grid here
    "the motor's seat": (MOTOR_END_X + MOTOR_RIB_T, _zo, IDLER_BLOCK_EXT[0] if (ROOT_RIBS or not SOLID_BLOCK) else IDLER_BLOCK_RECT[0], _zi),
    "the ear of the holder's leg": (MOTOR_END_X - 1.0, HEX_BOX[1] - 1.0, HOLDER_LEGS[1][0] + 7.0, MOTOR_TAB_END),
    "the controller board, its plugs' wires and the tongue": (PCB_X0, HEX_BOARD_Z, HEX_BOX[2] + 1.0, TONGUE_Z + 1.0),
    "the board's -X plugs and the coupling": (PIVOT_X, -13.0, PCB_X0 + 0.5, 13.0),
    "the -Z sensor board": (-14.5, -39.0, 14.5, -22.0),
    "the +Z sensor board": (-14.5, 22.0, 14.5, HEX_BOX[3] + 1.0),
}
HEX_KEEP_CIRCLES = {
    "the chamber": (0, 0, CHAMBER_OD - 1.0),
    "the coupling's hole": (PIVOT_X, 0, BAR_HOLE_D + 1.0),
    "the vibrator": (VIB_X, VIB_Z, VIB_RING_OD - 1.0),
}
# every cell closed: a wall of the same thickness along the deck's outline and round each kept-free place, so the grid's
# walls end in a wall and not as free stubs (found on the first build: short loose pieces round the sensor boards and
# the coupling's hole). Built solid, HEX_WALL larger all round, before the cuts that open them
def _inset(poly, d):
    n = len(poly)
    s = 1 if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) > 0 else -1
    out = []
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        e0, e1 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        l0, l1 = math.hypot(*e0), math.hypot(*e1)
        n0, n1 = (-e0[1] / l0 * s * d, e0[0] / l0 * s * d), (-e1[1] / l1 * s * d, e1[0] / l1 * s * d)
        cr = e0[0] * e1[1] - e0[1] * e1[0]
        if abs(cr) < 1e-9:
            out.append((b[0] + n0[0], b[1] + n0[1]))
        else:                                  # the two moved edges' crossing
            t = ((b[0] + n1[0] - a[0] - n0[0]) * e1[1] - (b[1] + n1[1] - a[1] - n0[1]) * e1[0]) / cr
            out.append((a[0] + n0[0] + t * e0[0], a[1] + n0[1] + t * e0[1]))
    return out


HEX_FRAMED = ("the controller board, its plugs' wires and the tongue", "the board's -X plugs and the coupling", "the -Z sensor board", "the +Z sensor board")
HEX_FRAME_RECTS = [(r[0] - HEX_WALL, r[1] - HEX_WALL, r[2] + HEX_WALL, r[3] + HEX_WALL) for k, r in HEX_KEEP_RECTS.items() if k in HEX_FRAMED]
HEX_FRAME_CIRCLES = [(PIVOT_X, 0, BAR_HOLE_D + 1.0 + 2 * HEX_WALL)] + [(x, z, HEX_SCREW_D + 2 * HEX_WALL) for x, z in HOLDER_LEGS]
INNER_RIB_LOW = [(INNER_RIB_X, INNER_RIB_LOW_Z), (INNER_RIB_X + MOTOR_RIB_T, INNER_RIB_LOW_Z),
                 (INNER_RIB_X + MOTOR_RIB_T, PCB_POSTS[0][1] + 1.0), (INNER_RIB_X, PCB_POSTS[0][1] + 1.0)]
EDGE_RIB_TONGUE = [(EDGE_X - MOTOR_RIB_T, -TONGUE_Z), (EDGE_POST[0] + 1.0, -TONGUE_Z), (EDGE_POST[0] + 1.0, -TONGUE_Z + MOTOR_RIB_T),
                   (EDGE_X - MOTOR_RIB_T, -TONGUE_Z + MOTOR_RIB_T)]
# the two stretches as one outline (two touching outlines fail as one feature)
EDGE_RIB_UNDER_TRAY = [(EDGE_X - MOTOR_RIB_T, EDGE_RIB_FULL_Z), (EDGE_X, EDGE_RIB_FULL_Z), (EDGE_X, -TONGUE_Z), (EDGE_POST[0] + 1.0, -TONGUE_Z),
                       (EDGE_POST[0] + 1.0, -TONGUE_Z + MOTOR_RIB_T), (EDGE_X - MOTOR_RIB_T, -TONGUE_Z + MOTOR_RIB_T)]
_D = HOLDER_LEGS[1]
BACK_RIB_T = 3.0
BACK_RIB = [(BACK, -FLANGE_Z), (MOTOR_END_X, -FLANGE_Z), (MOTOR_END_X, _D[1] - 6), (MOTOR_END_X - BACK_RIB_T, _D[1] - 6),
            (MOTOR_END_X - BACK_RIB_T, -FLANGE_Z - BACK_RIB_T), (BACK, -FLANGE_Z - BACK_RIB_T)]
DECK_LOWER = back + [(MOTOR_END_X, -FLANGE_Z), (MOTOR_END_X, _D[1] - 6),           # V1 retrofit: deck run out under the moved motor,
                     (_D[0] + 6, _D[1] - 6), (_D[0] + 6, MOTOR_TAB_END),            # an ear for the holder's -Z motor-side leg
                     (HOLDER_A_X + 6, MOTOR_TAB_END), (HOLDER_A_X + 6, HOLDER_LEGS[3][1] + 6),      # out to the +X legs
                     *([(EDGE_X, -TONGUE_Z)] if NEW_RIBS else [(VIB_DECK[0], HOLDER_LEGS[3][1] + 6), (VIB_DECK[0], -TONGUE_Z)]),   # the +X edge straight from the holder's legs to the tongue (2026-11-28: it carries the edge rib; it stepped in 2.3 mm round the vibrator before)
                     (TONGUE_X1, -TONGUE_Z), (TONGUE_X1, TONGUE_Z), (TRAY[0] - 0.5, TONGUE_Z), (TRAY[0] - 0.5, TONGUE_Z_IN),
                     (PCB_X0, TONGUE_Z_IN)]
HEX_RIM = _inset(DECK_LOWER, HEX_WALL)                # the honeycomb's closing wall along the outline
# upper middle part's deck (as printed: turned over in use): chamber ring + back flange + pivot. The shelf under the
# disc's opening is cut off along the user's sketch (2026-11-14): a 2 mm disc carries no granules in its opening
DECK_UPPER = back + [(30.09, -42), (50, -20.67), (50, 14)]
# THE UPPER PART RUN OUT OVER THE WHOLE LOWER PART (user 2026-11-29, after the whole unit's frequency study, FREQ.txt:
# "extend upper part to follow same rib, with some lock in, and tighting screws across whole unit", "top base can run
# same pereimeter as lower base", "use similar honeycomb idea", "extend it to hold battery side as well", "make sure top
# base will have edge lock in bottom base, so there is offset edge towards center where obviously it is possible",
# "overlap of 3mm should be enough to lock in, + screews runnign trhu all", "we can use same 4mm rod with threads",
# "try not to change bottom part, maybe enlarge only holes a bit", "we have now double batteries", stacked, two of the
# same cell). The two halves then make one closed box round the motor's arm and the tongue. All of it below is given
# in the LOWER part's plan (assembly X, Z); the upper part as printed is its mirror in Z (_mz). UPPER_FULL = False
# builds the short upper part as printed 2026-11-15.
#   deck      the lower part's outline; over the tongue wider, out round the tray
#   battery   a fence round the tray (user, seeing the deck over the cells stand out as a bare shelf: "it is ugly to
#             keep one side of battery console ontop cover", "also nave edge runnign along battery perimeter", "just
#             add fence rib on perimeter of battery"): a full-height wall, deck to parting face, on the tray's -Z, +X
#             and +Z sides and down its -X side on +Z (UP_TRAY_GAP beside the tray), one with the edge wall and with
#             the two columns. Not along the tray's -X side between the cells and the pivot: the stop arm sweeps
#             there (the grid's frame, 8 high, is the fence there). The corner between the +X edge and the battery
#             end is NOT filled (built once, 140.9 g; user: "remove that corner you have added around battery, simple
#             rib perimeter to match base would be enough", "leave it as it was")
#   honeycomb the lower part's grid, as high (8), hanging from the deck; lower over the stepper (it stands 6.6 above
#             the parting face), none over the cells and their tray
#   walls     on every full-height wall of the lower part (edge rib, back rib, the motor's walls, inner rib, root ribs
#             A and B), down to the parting face: wall stands on wall
#   lock      a lip UP_LIP_W thick inside the lower part's edge rib (UP_GAP free), UP_LOCK below the parting face, along
#             the -Z edge from beside the stepper to the +X corner and up the +X edge to the tray (elsewhere the
#             stepper, its sliding gap or the tray stand against the edge: no room)
#             Rib locks (user: "also make sure bigger ribs are also locked in between top and bottom", "dont put locks
#             on ribs from both sides, it is enough to have only inner"). As the user drew them in the assembly on
#             2026-11-29 ("cut ribs where i have marked with sketches, and use full perimeter locks"): the single
#             cheeks on the inner rib, root rib B and the motor's second wall are gone; the two pockets between the
#             motor's +Z wall and its second wall (rod pillar to tie, tie to tie) carry a closed ring each, UP_LIP_W
#             thick, UP_LOCK below the parting face, UP_GAP from the lower walls: the +Z wall's cheek over the
#             pocket's whole width (UP_SADDLES) and a U along the two ties and the second wall (UP_RINGS). The third
#             stretch of the +Z wall (tie to the idler) keeps its cheek. The edge lip locks the -Z and +X edges
#   rods      four M4 threaded rods with nuts, at the holder's four legs: through the upper deck, a pillar, the lower
#             deck (its M3 holes drilled out to 4.4), the holder's leg and plate. They clamp upper part, lower part
#             and holder into one stack; all four lie outside both discs. Each pillar ends in a spigot that enters
#             the lower honeycomb's round opening at the leg (dia HEX_SCREW_D) by UP_LOCK: four more locks
#   wires     (user: "dont foreget about wires, they need some way to go from stepper to board") between the two grids a
#             layer 10.9 high is free all over (lower grid's top to upper grid's edge); only where wall stands on wall
#             is it shut. Gates UP_GATE_H high from the parting face in the upper walls (the lower part unchanged):
#             in the inner wall (stepper's open +X end, over the idler's block, through it to the board's plugs on
#             its -Z edge), in the motor's second wall and in root wall A (the -Z sensor board's wires, the vibrator's).
#             2026-11-29: the user closed the gates in the inner wall and in root wall A and the gap beside the
#             motor wall's end (UP_CLOSE); only the second wall's gate is left. The user looked at the wires' way in
#             the assembly after that: "wires can escape now, all good" (2026-11-30)
#   drivers   the sensor boards' screws in this part: the same 3 mm lanes as in the lower part (user: "cut same 3mm hole
#             for screwdriver of sensor board"). NO wall screw holes in the full upper part and no lane for their
#             screwdriver (user 2026-11-29, seeing the lane through the walls: "remove mounting cuts and remove monting
#             hole"; "mounting can be done using top and bottom fittings which fit pipe now"): neither middle part is
#             screwed to a wall, the feeder is held by its two pipe fittings
#   window    ONE, over the place behind the -Z sensor board (the +Z one, opened on "open windows", is sealed again: user
#             2026-11-30); it lies between the ribs round it
#             (root rib B, the motor's second wall, the tie screw block): that board stands inside the closed box now (user: "there is a problem how i
#             will fit sensor board now", "need to open window from top?", "to fit and slide in sensors into holes",
#             "joust open around ribs one window", "i will fit with screws and fasten with screwdriver"). Through deck
#             and grid: the board goes down through it behind its seat and is slid towards the chamber, its optics
#             into their pockets; its screws are reached through it
#   cells     two, stacked on the tray, which stays as printed (user: "from battery top part grow columns to join
#             with existing small column to hold battery in place"): two columns from the upper deck down onto the
#             tray's two blocks, the blocks' outline, a countersunk M3 x 16 from the deck through each into the block's
#             pilot (the clip's): the columns stand at the upper cell's two ends, the deck is the clip. 1 mm relief in
#             the deck's underside over the cells
UPPER_FULL = globals().get("UPPER_FULL", True)
N_CELLS = 2 if UPPER_FULL else 1
def _mz(poly): return [(x, -z) for x, z in poly]
def _mzr(r): return (r[0], -r[3], r[2], -r[1])
UP_GAP, UP_LOCK, UP_LIP_W = 0.2, 3.0, 1.6
UP_TRAY_GAP = UP_GAP + 0.1
UP_TZ = TRAY[3] + UP_TRAY_GAP + MOTOR_RIB_T      # the wall round the tray: beside it, the edge wall's thickness
UP_X1 = TRAY_PLATE[2] + UP_TRAY_GAP + MOTOR_RIB_T
UP_XIN = TRAY[0] - UP_TRAY_GAP - MOTOR_RIB_T      # the battery end's -X edge on +Z: the wall beside the tray's -X side
UP_BAT_WALL = [(EDGE_X - MOTOR_RIB_T, -UP_TZ), (UP_X1, -UP_TZ), (UP_X1, UP_TZ), (UP_XIN, UP_TZ), (UP_XIN, TONGUE_Z_IN), (UP_XIN + MOTOR_RIB_T, TONGUE_Z_IN),
               (UP_XIN + MOTOR_RIB_T, UP_TZ - MOTOR_RIB_T), (UP_X1 - MOTOR_RIB_T, UP_TZ - MOTOR_RIB_T), (UP_X1 - MOTOR_RIB_T, -UP_TZ + MOTOR_RIB_T), (EDGE_X - MOTOR_RIB_T, -UP_TZ + MOTOR_RIB_T)]
UP_COLUMNS = [(r[0], r[1] if r[1] > 0 else -UP_TZ + 0.5, r[2], r[3] if r[3] < 0 else UP_TZ - 0.5) for r in TRAY_BLOCKS]   # the blocks' outline, run out into the wall
UP_DECK = [(BACK, FLANGE_Z), (BACK, -FLANGE_Z), (MOTOR_END_X, -FLANGE_Z), (MOTOR_END_X, _D[1] - 6), (_D[0] + 6, _D[1] - 6), (_D[0] + 6, MOTOR_TAB_END),
           (EDGE_X, MOTOR_TAB_END), (EDGE_X, -UP_TZ), (UP_X1, -UP_TZ), (UP_X1, UP_TZ), (UP_XIN, UP_TZ), (UP_XIN, TONGUE_Z_IN),
           (DECK_UPPER[-2][0], -DECK_UPPER[-2][1]), (DECK_UPPER[-3][0], -DECK_UPPER[-3][1])]     # ... and the short part's shelf edge on +Z
UP_HEX_Y = IDLER_BLOCK_Y                        # the grid's free edge above the bed: 8 high, as the lower part's
UP_MOTOR_Y = 2 * MID_H - DECK_T - MOTOR_H - 0.7  # over the stepper's back: 0.7 free
UP_KEEP_RECTS = {
    "the cells and their tray": (TRAY[0] - 0.5, -UP_TZ - 1.0, UP_X1 + 1.0, UP_TZ + 1.0),
    "the -Z sensor board": HEX_KEEP_RECTS["the -Z sensor board"],
    "the +Z sensor board": HEX_KEEP_RECTS["the +Z sensor board"],
}
UP_KEEP_CIRCLES = {"the chamber": HEX_KEEP_CIRCLES["the chamber"], "the coupling's hole": HEX_KEEP_CIRCLES["the coupling's hole"]}
UP_FRAME_RECTS = [(r[0] - HEX_WALL, r[1] - HEX_WALL, r[2] + HEX_WALL, r[3] + HEX_WALL) for r in UP_KEEP_RECTS.values()]
UP_WALLS = {"Edge wall": EDGE_RIB, "Motor walls": MOTOR_RIBS, "Inner wall": INNER_RIB, "Root wall A": ROOT_FULL[0], "Root wall B": ROOT_FULL[1],
            "Motor's second wall": [(MOTOR_WALL2[0], MOTOR_WALL2[1]), (MOTOR_WALL2[2], MOTOR_WALL2[1]), (MOTOR_WALL2[2], MOTOR_WALL2[3]), (MOTOR_WALL2[0], MOTOR_WALL2[3])]}
_lz, _lx, _le = MOTOR_TAB_END + MOTOR_RIB_T + UP_GAP, EDGE_X - MOTOR_RIB_T - UP_GAP, EDGE_RIB_FULL_Z - 0.6
UP_LIP_X0 = IDLER_BLOCK_EXT[0] + 0.5            # from beside the stepper slid fully towards the idler
UP_LIP = [(UP_LIP_X0, _lz), (_lx, _lz), (_lx, _le), (_lx - UP_LIP_W, _le), (_lx - UP_LIP_W, _lz + UP_LIP_W), (UP_LIP_X0, _lz + UP_LIP_W)]
UP_LIP_ROOT = [(UP_LIP_X0, _lz - 1.0), (_lx + 1.0, _lz - 1.0), (_lx + 1.0, _le), (_lx - UP_LIP_W, _le), (_lx - UP_LIP_W, _lz + UP_LIP_W), (UP_LIP_X0, _lz + UP_LIP_W)]   # above the parting face it is one with the edge wall
def _along(seg, t0, t1): return tuple((seg[0][0] + (seg[1][0] - seg[0][0]) * t, seg[0][1] + (seg[1][1] - seg[0][1]) * t) for t in (t0, t1))
def _side_strip(a, b, o0, o1):                  # strip beside the line a -> b, between the offsets o0 and o1 to its left
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dz)
    nx, nz = -dz / n, dx / n
    return [(a[0] + nx * o0, a[1] + nz * o0), (b[0] + nx * o0, b[1] + nz * o0), (b[0] + nx * o1, b[1] + nz * o1), (a[0] + nx * o1, a[1] + nz * o1)]
_w2z = (MOTOR_WALL2[1] + MOTOR_WALL2[3]) / 2
UP_GATE_H = 5.0
UP_GATES = {"motor's second wall": (MOTOR_TIES[1][2] + 1.0, MOTOR_WALL2[1] - 0.5, MOTOR_TIES[1][2] + 11.0, MOTOR_WALL2[3] + 0.5)}       # the gates in the inner wall and in root wall A are closed (user 2026-11-29, sketches on them: "new sketches where to close gaps"; asked about the wires: "Close all three fully", "i will mark where to open in case it is needed")
UP_CLOSE = [(MOTOR_RIBS[0][0], _zi), (ROOT_FULL[0][2][0], ROOT_FULL[0][2][1]), (ROOT_FULL[0][2][0] + (_zi + MOTOR_RIB_T - ROOT_FULL[0][2][1]) * (ROOT_FULL[0][3][0] - ROOT_FULL[0][2][0]) / (ROOT_FULL[0][3][1] - ROOT_FULL[0][2][1]), _zi + MOTOR_RIB_T), (MOTOR_RIBS[0][0], _zi + MOTOR_RIB_T)]   # the gap between the motor's +Z wall's end and root wall A, closed in this part (the same user sketch; the lower part keeps it)
UP_PILLAR = 10.0
_mwz = _zi + MOTOR_RIB_T / 2                      # the motor's +Z wall's middle
UP_SADDLES = {                                  # the lower rib's centre line where it gets a cheek
    "motor's +Z wall 1": ((HOLDER_LEGS[0][0] + UP_PILLAR / 2, _mwz), (MOTOR_TIES[0][0] - UP_GAP, _mwz)),      # pillar to tie: the ring's fourth side
    "motor's +Z wall 2": ((MOTOR_TIES[0][2] + UP_GAP, _mwz), (MOTOR_TIES[1][0] - UP_GAP, _mwz)),                 # tie to tie: the ring's fourth side
    "motor's +Z wall 3": ((MOTOR_TIES[1][2] + 1.5, _mwz), (IDLER_X - 3.0, _mwz)),
}
_c0, _c1 = MOTOR_RIB_T / 2 + UP_GAP, MOTOR_RIB_T / 2 + UP_GAP + UP_LIP_W
def _inner(a, b):                               # +1 if the pipe axis lies to the left of a -> b, else -1
    return 1 if (b[0] - a[0]) * (0 - a[1]) - (b[1] - a[1]) * (0 - a[0]) > 0 else -1
UP_CHEEKS = {n: (_side_strip(a, b, _inner(a, b) * _c0, _inner(a, b) * _c1), _side_strip(a, b, _inner(a, b) * (MOTOR_RIB_T / 2 - 0.5), _inner(a, b) * _c1)) for n, (a, b) in UP_SADDLES.items()}
def _ring_u(x0, x1, g0, out):                   # the U of a pocket's lock ring: along its two X sides and the second wall; out: its outer side moved into the walls (the root)
    a, b, zs, zt = x0 + g0 - (out if g0 else (0.5 if out else 0.0)), x1 - UP_GAP + out, _zi + MOTOR_RIB_T + UP_GAP + UP_LIP_W, MOTOR_WALL2[1] - UP_GAP + out
    ai, bi = x0 + g0 + UP_LIP_W, x1 - UP_GAP - UP_LIP_W
    return [(a, zs), (a, zt), (b, zt), (b, zs), (bi, zs), (bi, MOTOR_WALL2[1] - UP_GAP - UP_LIP_W), (ai, MOTOR_WALL2[1] - UP_GAP - UP_LIP_W), (ai, zs)]
_rings = {"pillar to tie": (HOLDER_LEGS[0][0] + UP_PILLAR / 2, MOTOR_TIES[0][0], 0.0), "tie to tie": (MOTOR_TIES[0][2], MOTOR_TIES[1][0], UP_GAP)}   # the pillar is this part's own: no gap to it
UP_RINGS = {n: (_ring_u(x0, x1, g0, 0.0), _ring_u(x0, x1, g0, MOTOR_RIB_T / 2 - 0.5 + UP_GAP)) for n, (x0, x1, g0) in _rings.items()}
# two more locks, drawn by the user in the assembly on 2026-11-29 ("new skeches where to add locks"): in the pocket behind root wall A
# (along the second wall's -Z face from its wire gate and down root wall A's face to the motor's wall line) and in the three-sided
# pocket between root wall A, the second wall and the inner rib (along all three; its end at the inner rib stays 1.5 short of the rib's
# low end: the stop arm sweeps past there)
def _zx(a, b, o, z):                            # X at height z on the line a -> b moved o to its left
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dz)
    return a[0] - dz / n * o + (z - (a[1] + dx / n * o)) * dx / dz
def _lock_a(out):                               # behind root wall A: its face ROOT_FULL[0][3] -> [2], the pocket to its right
    a, b = ROOT_FULL[0][3], ROOT_FULL[0][2]
    o0, o1, z0, z1, ze = -(UP_GAP - out), -(UP_GAP + UP_LIP_W), MOTOR_WALL2[1] - UP_GAP + out, MOTOR_WALL2[1] - UP_GAP - UP_LIP_W, _zi + MOTOR_RIB_T + UP_GAP
    x0 = UP_GATES["motor's second wall"][2]
    return [(x0, z0), (_zx(a, b, o0, z0), z0), (_zx(a, b, o0, ze), ze), (_zx(a, b, o1, ze), ze), (_zx(a, b, o1, z1), z1), (x0, z1)]
def _lock_tri(out):                             # between root wall A (face [0] -> [1], the pocket to its left), the second wall and the inner rib
    a, b = ROOT_FULL[0][0], ROOT_FULL[0][1]
    o0, o1, z0, z1 = UP_GAP - out, UP_GAP + UP_LIP_W, MOTOR_WALL2[3] + UP_GAP - out, MOTOR_WALL2[3] + UP_GAP + UP_LIP_W
    xr0, xr1, zs, ze = INNER_RIB_X - UP_GAP + out, INNER_RIB_X - UP_GAP - UP_LIP_W, a[1] - 0.3, INNER_RIB_LOW_Z - 1.5
    return [(_zx(a, b, o0, zs), zs), (_zx(a, b, o0, z0), z0), (xr0, z0), (xr0, ze), (xr1, ze), (xr1, z1), (_zx(a, b, o1, z1), z1), (_zx(a, b, o1, zs), zs)]
UP_RINGS["behind root wall A"] = (_lock_a(0.0), _lock_a(MOTOR_RIB_T / 2 - 0.5 + UP_GAP))
UP_RINGS["root wall A, second wall, inner rib"] = (_lock_tri(0.0), _lock_tri(MOTOR_RIB_T / 2 - 0.5 + UP_GAP))
UP_SPIGOT_D, UP_SPIGOT_L = HEX_SCREW_D - 2 * UP_GAP, (MID_H - IDLER_BLOCK_Y) + UP_LOCK
UP_CELL_RELIEF = 1.0
# sensor windows (user 2026-11-29, a sketch in the assembly: "widen window to not produce thin features and align with ribs"): from the
# board's seat face (the board drops straight in) out to the ribs: the grid's frame walls beside the board's place (X +-14.5), on -Z the
# motor's second wall and root rib B's face
UP_WIN_X = HEX_KEEP_RECTS["the -Z sensor board"][2]
def _rbx(z): return ROOT_FULL[1][0][0] + (z - ROOT_FULL[1][0][1]) / (ROOT_FULL[1][1][1] - ROOT_FULL[1][0][1]) * (ROOT_FULL[1][1][0] - ROOT_FULL[1][0][0])   # root rib B's face towards the board
UP_WINDOWS = {"-Z": [(UP_WIN_X, -SENS_SEAT_Z), (UP_WIN_X, MOTOR_WALL2[3]), (_rbx(MOTOR_WALL2[3]), MOTOR_WALL2[3]), (_rbx(-SENS_SEAT_Z), -SENS_SEAT_Z)]}
# ONE window, behind the -Z board. The +Z one is sealed again (user 2026-11-30, a sketch on it: "you opened second window i have not
# asked for, seal it back"): that board stands at the part's open +Z edge
# sensor keeper (user 2026-12-02: "it was super difficult to fasten sensor pcb thru holes, please change design, to fasten thru
# window", "from top direction", "and remove holes for side fastening"; first built on version 1, v1_gear2/build_feeder_v1.py):
# the -Z board (receiver) is no longer screwed through its own holes along Z: no screwdriver lanes through the ribs and the
# motor's walls, no pilots in its two pads. The board goes down through the window and forward onto its pads, J3 into its
# pocket; then the keeper goes down behind it: a plate against the board's bare back over its whole width, on a foot BESIDE
# the board (the board with its 6 mm header needs the window's whole depth on its way down, so nothing can stand behind
# it) in the corner of root rib B and the motor's second wall; one M3 x 10 screws the foot DOWN onto a post of the lower
# part in that corner. The +Z board stands at the open edge and keeps its two screws.
KEEP_BOARD_X = (-SENS_PCB_X[1], -SENS_PCB_X[0])            # the -Z board's edges (mirrored)
KEEP_ZF = -(SENS_SEAT_Z + SENS_PCB_T + 0.2)                 # face towards the board's back (0.2: a tight fit as printed)
KEEP_WALL_T, KEEP_FOOT_T = 5.0, 4.0
KEEP_ZB = MOTOR_WALL2[3] + 0.2                              # foot's back, at the motor's second wall
KEEP_WALL_X = (-17.0, KEEP_BOARD_X[1])                      # plate: from 0.4 before root rib B's face to the board's +X edge
KEEP_FOOT_X = (-18.8, KEEP_BOARD_X[0] - 0.9)                # foot beside the board's -X edge
KEEP_FOOT_Z1 = MOTOR_WALL2[3] + 5.5                                        # the foot's full width ends here (rib B's face slants in); a neck in the plate's width joins it to the plate
KEEP_SCREW = ((KEEP_FOOT_X[0] + KEEP_FOOT_X[1]) / 2, MOTOR_WALL2[3] + 3.0) # M3 x 10 from above: KEEP_FOOT_T of foot, 6 of thread
KEEP_POST = (-19.5, MOTOR_WALL2[3] - 0.5, KEEP_BOARD_X[0] - 0.7, KEEP_FOOT_Z1)   # lower part: run into rib B and the second wall, the honeycomb's height
KEEP_PILOT = 8.0
KEEP_Y0 = -MID_H + IDLER_BLOCK_Y                            # assembly Y of the keeper's underside (on the post)
KEEP_H = (MID_H - 0.3) - KEEP_Y0                            # its top 0.3 under the upper deck's face (the upper disc runs there)
ROD_NUT_D, ROD_NUT_H = 7.0, 3.2                 # M4 nut: across flats, height (the model's nuts are round)
UP_RELIEF = (BAT_X0 - 0.5, -BAT_L / 2 - 0.2, BAT_X0 + BAT_W + 0.5, BAT_L / 2 + 0.2)
TRAY_BLOCK_H = BAT_T + 0.2                      # the tray's blocks: as high as one cell
UP_COL_H = (2 * MID_H - DECK_T) - (TRAY_Y + TRAY_T + TRAY_BLOCK_H)     # upper deck's underside down to the blocks' tops
HOLDER_HOLE_D = BOLT_D if UPPER_FULL else 3.4
ROD_L = 2 * MID_H + HOLDER_S0 + HOLDER_T        # upper deck's face to the holder's outer face: the rod's length between the nuts
# cap's plate: socket + back bolts + pivot bolt
BRG_BLOCK = (PIPE_ID / 2 + 1.0, -BRG_OD / 2 - 3, PIVOT_X + BRG_OD / 2 + 3, BRG_OD / 2 + 3)     # runs into the shoulder
SHOULDER_H = BRG_W + 2.5                        # shoulder top above the cap plate: the fitting's seal bulge clears the axle's lock nut
CAP = [(BACK, -BACK_Z - BLOCK / 2), (BACK, BACK_Z + BLOCK / 2), (10, 33), (BRG_BLOCK[2], BRG_BLOCK[3]), (BRG_BLOCK[2], BRG_BLOCK[1]), (10, -33)]

# ---------------------------------------------------------------- numbers and gap checks
_, RF_DISC, RA_DISC = gear(Z_DISC)
_, RF_PIN, RA_PIN = gear(Z_PINION)
_, RF_BIG, RA_BIG = gear(Z_BIG, m=MODULE1, ra_max=RA_BIG_MAX)
_, RF_PIN1, RA_PIN1 = gear(Z_PIN1, thin=PINION_THIN, m=MODULE1)          # the motor's pinion
sweep = [(PIVOT_X - PIVOT_X * math.cos(math.radians(d)), -PIVOT_X * math.sin(math.radians(d))) for d in range(0, int(HOLE_ANGLE) + 1, 5)]
checks = {
    "chamber height": CHAMBER_H,
    "middle half height": MID_H,
    "ratio": Z_DISC / Z_PINION * Z_BIG / Z_PIN1,
    "first stage contact ratio (over 1.2)": (math.sqrt(RA_PIN1 ** 2 - (MODULE1 * Z_PIN1 / 2 * math.cos(PA)) ** 2) + math.sqrt(RA_BIG ** 2 - (MODULE1 * Z_BIG / 2 * math.cos(PA)) ** 2)
                                             - CENTRE2 * math.sin(PA)) / (math.pi * MODULE1 * math.cos(PA)) - 1.2 + 0.6,
    "motor pinion's tips to the 77 teeth's root": CENTRE2 - RA_PIN1 - RF_BIG + 0.6 - 0.2,
    "77 teeth's tips to the motor pinion's root": CENTRE2 - RA_BIG - RF_PIN1 + 0.6 - 0.2,
    "motor shaft through the turned-over pinion (beyond its teeth)": (MOTOR_SHAFT_L - DECK_T) - (PIN_S0 + PINION_FACE) + 0.6,
    "pinion's hub to the idler's 77 teeth (along the axis, 0.5 needed)": IDLER_BIG_S0 - PIN_S0 - 0.5 + 0.6,
    "pinion teeth overlap the 77 teeth (of 4)": min(PIN_S0 + PINION_FACE, IDLER_S1) - max(PIN_S0, IDLER_BIG_S0),
    "pinion teeth beyond the 77 teeth, deck side": IDLER_BIG_S0 - PIN_S0,
    "pinion teeth beyond the 77 teeth, holder side (0.5)": PIN_S0 + PINION_FACE - IDLER_S1 + 0.1,
    "pinion teeth to the holder plate (0.5 needed)": HOLDER_S0 - (PIN_S0 + PINION_FACE) + 0.1,
    "set screw pilot within the hub": HUB_L - 2.9 - SETSCREW_D / 2 + 0.6,
    "idler's 12 teeth cover the disc": IDLER_SMALL_S1 - (RUN_CLEAR + DISC_T),
    "idler's 12 teeth root to the bore": RF_PIN - IDLER_BORE / 2,
    "block round the inner bearing's pocket": (IDLER_BLOCK - BRG_OD - BRG_FIT) / 2,
    "block and deck under the inner bearing": IDLER_BLOCK_Y - BRG_W,
    "holder floor under the outer bearing (the outer spacer passes it)": HOLDER_T - BRG_W + 0.6 - 1.0 + 0.6,
    "ledge under each bearing's outer ring (ID ~12.7)": (12.7 - BRG_HOLE) / 2 + 0.6 - 0.85 + 0.6,
    "outer spacer in the holder's hole (radial)": (BRG_HOLE - IDLER_OSPACER_D) / 2,
    "outer spacer on the bearing's inner ring only (outer ring ID ~12.7)": (12.7 - IDLER_OSPACER_D) / 2,
    "holder's motor-shaft hole clear of the bearing pocket": math.hypot(IDLER_X - PINION_X, IDLER_Z - PINION_Z) - 3.0 - (BRG_OD + BRG_FIT) / 2,
    "spacer tube in the deck's hole (radial)": (BRG_HOLE - IDLER_SPACER_D) / 2,
    "holder plate round the bearing pocket": min(margin(HOLDER_PLATE, IDLER_X + (BRG_OD + BRG_FIT) / 2 * math.cos(t / 10), -IDLER_Z + (BRG_OD + BRG_FIT) / 2 * math.sin(t / 10)) for t in range(63)),
    "spacer tube on the inner ring only (outer ring ID ~12.7)": (12.7 - IDLER_SPACER_D) / 2,
    "idler's 12 teeth to the pinion's hub (same layer)": CENTRE2 - RA_PIN - HUB_D / 2,
    "idler's 12 teeth to the pinion's teeth (s 8.5..9.0)": CENTRE2 - RA_PIN - RA_PIN1,
    "holder walls clear of the 77 teeth": min(math.hypot(max(w[0] - IDLER_X, 0, IDLER_X - w[2]), max(w[1] + IDLER_Z, 0, -IDLER_Z - w[3])) for w in HOLDER_WALLS) - RA_BIG,
    "holder walls clear of the motor pinion": min(math.hypot(max(w[0] - PINION_X, 0, PINION_X - w[2]), max(w[1] + PINION_Z, 0, -PINION_Z - w[3])) for w in HOLDER_WALLS) - RA_PIN1,
    "holder walls clear of the disc's teeth": min(math.hypot(max(w[0] - PIVOT_X, 0, PIVOT_X - w[2]), max(w[1], 0, -w[3])) for w in HOLDER_WALLS) - RA_DISC,
    "holder walls inside the plate": min(margin(HOLDER_PLATE, x, z) for w in HOLDER_WALLS for x in w[0::2] for z in w[1::2]) + 0.6,
    "holder legs clear of the 77 teeth (1.0 needed)": min(math.hypot(max(abs(x - IDLER_X) - HOLDER_LEG / 2, 0), max(abs(z + IDLER_Z) - HOLDER_LEG / 2, 0)) for x, z in HOLDER_LEGS) - RA_BIG - 1.0 + 0.6,
    "holder legs clear of the disc's teeth": min(math.hypot(x - PIVOT_X, z) - HOLDER_LEG / math.sqrt(2) for x, z in HOLDER_LEGS) - RA_DISC,
    "holder legs clear of the motor pinion": min(math.hypot(x - PINION_X, z + PINION_Z) - HOLDER_LEG / math.sqrt(2) for x, z in HOLDER_LEGS) - RA_PIN1,
    "holder legs clear of the motor's screw heads (dia 6.4, slots +-1)": min(max(abs(x - (PINION_X + dx)) - MOTOR_ADJ, abs(z - (-PINION_Z + dz))) - _hl - 3.2
                                                                       for x, z in HOLDER_LEGS for dx in (-MOTOR_PITCH / 2, MOTOR_PITCH / 2) for dz in (-MOTOR_PITCH / 2, MOTOR_PITCH / 2)),
    "holder leg screw heads (dia 6.4) clear of the motor walls": min(min(abs(z - _zi - MOTOR_RIB_T / 2), abs(z - _zo + MOTOR_RIB_T / 2)) - MOTOR_RIB_T / 2 - 3.2
                                                                     for x, z in HOLDER_LEGS if x < IDLER_X) + 0.6,
    "holder leg screw heads (dia 6.4) clear of the vibrator ring": min(math.hypot(x - VIB_X, z - VIB_Z) for x, z in HOLDER_LEGS) - 3.2 - VIB_RING_OD / 2,
    "holder legs clear of the cap's plate (plan)": -max(margin(CAP, x + sx * _hl, z + sz * _hl) for x, z in HOLDER_LEGS for sx in (-1, 1) for sz in (-1, 1)),
    "holder plate clear of the outlet fitting's seal bulge": min(math.hypot(x, z) for x, z in HOLDER_PLATE) - HT_SEAL_OD / 2,
    "lower deck round the holder legs": min(margin(DECK_LOWER, x + sx * _hl, z + sz * _hl) for x, z in HOLDER_LEGS for sx in (-1, 1) for sz in (-1, 1)),
    "holder leg round its screw pilot": (HOLDER_LEG - PILOT_D) / 2 - 1.0 + 0.6,
    "pinion's hub clear of the disc's teeth": math.hypot(PINION_X - PIVOT_X, PINION_Z) - HUB_D / 2 - RA_DISC,
    "77 teeth clear of the cap's plate (plan)": -max(margin(CAP, IDLER_X + RA_BIG * math.cos(t / 20), -IDLER_Z + RA_BIG * math.sin(t / 20)) for t in range(126)) ,
    "77 teeth clear of the outlet fitting's seal bulge": math.hypot(IDLER_X, IDLER_Z) - RA_BIG - HT_SEAL_OD / 2,
    "77 teeth clear of the axle's lock nut (dia 9.2)": math.hypot(IDLER_X - PIVOT_X, IDLER_Z) - RA_BIG - 4.6,
    "lower deck round the motor (at the slots' ends)": min(margin(DECK_LOWER, PINION_X + sx * (MOTOR_BODY / 2 + MOTOR_ADJ), -PINION_Z + sz * MOTOR_BODY / 2) for sx in (-1, 1) for sz in (-1, 1)),
    "motor (slid to the back) to the end wall (0.4 needed)": round((PINION_X - MOTOR_BODY / 2 - MOTOR_ADJ) - (MOTOR_END_X + MOTOR_RIB_T) - 0.4 + 0.6, 6),
    "motor walls clear of the stop arm's sweep": math.hypot(max(0, PIVOT_X - _xr), PINION_Z - MOTOR_BODY / 2 - MOTOR_GAP - MOTOR_RIB_T) - ARM_L,
    "lower deck round the idler's block": min(margin(DECK_LOWER, x, z) for x in IDLER_BLOCK_RECT[0::2] for z in IDLER_BLOCK_RECT[1::2]) + 0.6,
    "idler's block to the vibrator ring": math.hypot(max(0, VIB_X - IDLER_BLOCK_RECT[2]), max(0, IDLER_BLOCK_RECT[3] - VIB_Z)) - VIB_RING_OD / 2 - 0.0,
    "disc seal round the pipe bore when closed": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2,
    "disc hole (with its bevel) to tooth root": RF_DISC - (PIVOT_X + DISC_HOLE_D / 2) - (DISC_T - EDGE_LAND),
    "disc seal on the bevelled face": 2 * PIVOT_X * math.sin(h / 2) - (PIPE_ID + DISC_HOLE_D) / 2 - (DISC_T - EDGE_LAND),
    "disc hole (with its bevel) to coupling hole": PIVOT_X - DISC_HOLE_D / 2 - (DISC_T - EDGE_LAND) - (BAR / 2 + BAR_FIT) / math.cos(math.radians(HOLE_ANGLE - 90)),
    "disc tips to the back bolt blocks": math.hypot(PIVOT_X - (BACK_X + BLOCK / 2), BACK_Z - BLOCK / 2) - RA_DISC,
    "pinion root to shaft bore": RF_PIN1 - SHAFT_BORE / 2,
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
    "motor screw head slots to the pilot slot": MOTOR_PITCH / 2 * math.sqrt(2) - 3.2 - (MOTOR_PILOT_D + 0.4) / 2,
    "motor ribs to the motor body (each side, a free fit: 0.4 needed)": MOTOR_GAP - 0.4 + 0.6,
    "motor (slid away) to the vibrator ring": math.hypot(max(0, (PINION_X - MOTOR_BODY / 2) - VIB_X, VIB_X - (PINION_X + MOTOR_BODY / 2)), max(0, VIB_Z - (-PINION_Z + MOTOR_BODY / 2 + MOTOR_ADJ))) - VIB_RING_OD / 2 + 0.4,
    "lower deck round the vibrator ring": margin(DECK_LOWER, VIB_X, VIB_Z) - VIB_RING_OD / 2,
    "edge rib to the vibrator ring (0.4 needed)": (EDGE_X - MOTOR_RIB_T) - (VIB_X + VIB_RING_OD / 2) - 0.4,
    "edge rib clear of the holder legs' screw heads (dia 6.4)": min(min((EDGE_X - MOTOR_RIB_T) - x, z - (MOTOR_TAB_END + MOTOR_RIB_T)) for x, z in HOLDER_LEGS[2:]) - 3.2,
    "edge rib under the battery tray (0.4 below it)": TRAY_Y - (DECK_T + EDGE_RIB_UNDER_TRAY_H) + 0.2,
    "edge rib runs into the tray's post (overlap in Z)": (-TONGUE_Z + MOTOR_RIB_T) - EDGE_POST[1],
    "bearing seat's wall round the pocket": (IDLER_BLOCK - BRG_OD - BRG_FIT) / 2,
    "bearing seat inside the old block (Z, each side)": min(BRG_SEAT[1] - IDLER_BLOCK_RECT[1], IDLER_BLOCK_RECT[3] - BRG_SEAT[3]),
    "inner rib starts in the idler's block (overlap in X)": IDLER_BLOCK_RECT[2] - INNER_RIB_X + 0.0,
    "inner rib to the vibrator ring (0.4 needed)": min(math.hypot(VIB_X - (INNER_RIB_X + MOTOR_RIB_T), max(0, zz - VIB_Z, VIB_Z - zz)) for zz in (VIB_Z,)) - VIB_RING_OD / 2 - 0.4 + 0.6,
    "vibrator's webs outside its pocket (0.5 of ring wall left)": min(VIB_X - VIB_WEBS[0][2], VIB_WEBS[1][0] - VIB_X) - (VIB_D + VIB_FIT) / 2 + 0.2,
    "honeycomb cells in the grid (at least 60)": len(HEX_CELLS) - 60 + 0.6,
    "honeycomb wall": HEX_WALL,
    "honeycomb rim inside the deck's outline, HEX_WALL thick": min(margin(DECK_LOWER, x, z) for x, z in HEX_RIM) - HEX_WALL + 0.6 + 1e-6,
    "coupling's swept circle inside its ring": (BAR_HOLE_D + 1.0) / 2 - BAR / math.sqrt(2),
    "screwdriver lane's hole below the motor walls' top": MID_H - (MID_H - SENS_SCREW_Y + SENS_DRIVER_D / 2) - 1.0 + 0.6,
    "screwdriver lane above the deck": (MID_H - SENS_SCREW_Y - SENS_DRIVER_D / 2) - DECK_T - 1.0 + 0.6,
    "honeycomb top under the stop arm": (MID_H + ARM_Y0) - IDLER_BLOCK_Y,
    "honeycomb top under the battery tray": TRAY_Y - IDLER_BLOCK_Y,
    "honeycomb's edge to the -Z plugs' ends (the wires' strip)": (-PCB_W / 2 - PLUG_OUT) - HEX_BOARD_Z - 5.0,
    "root ribs A, B clear of the -Z sensor board (X 12 either side of the pipe axis)": min(ROOT_A[0][0] - MOTOR_RIB_T / 2 - 12.5, -ROOT_B[0][0] - MOTOR_RIB_T / 2 - 12.5) + 0.6,
    "root ribs' full part outside the stop arm's sweep": min(math.hypot(x - PIVOT_X, z) for r in (ROOT_A, ROOT_B) for x, z in r) - ARM_L - MOTOR_RIB_T / 2,
    "root rib C and the inner rib's low part not above the board's underside": PCB_POST_H - max(ROOT_C_H, INNER_RIB_LOW_H) + 0.6,
    "root rib C under the stop arm": (MID_H + ARM_Y0) - (DECK_T + ROOT_C_H) + 0.6 - 0.6,
    "root rib C clear of the coupling (radius 9.5: ASSUMED from the arm's root)": min(math.hypot(ROOT_C[0][0] + t * (ROOT_C[1][0] - ROOT_C[0][0]) - PIVOT_X, ROOT_C[0][1] + t * (ROOT_C[1][1] - ROOT_C[0][1])) for t in (0, 0.25, 0.5, 0.75, 1)) - 9.5 - MOTOR_RIB_T / 2,
    "root rib C clear of the +Z sensor board (X 12)": ROOT_C[0][0] - MOTOR_RIB_T / 2 - 12.5 + 0.6,
    "motor's second wall clear of the holder leg's screw head (dia 6.4)": abs(HOLDER_LEGS[0][1] - MOTOR_WALL2_Z[0]) - 3.2 + 0.0,
    "motor's second wall clear of the -Z sensor board's parts (to Z -37: ASSUMED)": -37.0 - MOTOR_WALL2_Z[1] + 0.0,
    "ties clear of the holder leg's screw head": min(abs(HOLDER_LEGS[0][0] - (t[0] + t[2]) / 2) for t in MOTOR_TIES) - 3.2 - MOTOR_RIB_T / 2,
    "idler block's extension to the motor slid towards it (0.4 needed)": IDLER_BLOCK_EXT[0] - (PINION_X + MOTOR_BODY / 2 + MOTOR_ADJ) + 0.2,
    "inner rib to the chamber wall": math.hypot(INNER_RIB_X, 0) - CHAMBER_OD / 2,
    "inner rib's low part under the stop arm (its lower face over the board)": (MID_H + ARM_Y0) - (DECK_T + INNER_RIB_LOW_H),
    "vibrator ring's top under the battery tray": TRAY_Y - (DECK_T + VIB_RING_H),
    "vibrator ring's top under the stop arm": (MID_H + ARM_Y0) - (DECK_T + VIB_RING_H),
    "inner rib's full part outside the stop arm's sweep": math.hypot(INNER_RIB_X - PIVOT_X, INNER_RIB_LOW_Z) - ARM_L,
    "vibrator ring to the stepper": math.hypot(max(0, (PINION_X - MOTOR_BODY / 2) - VIB_X, VIB_X - (PINION_X + MOTOR_BODY / 2)), max(0, VIB_Z - (-PINION_Z + MOTOR_BODY / 2))) - VIB_RING_OD / 2 + 0.4,
    "vibrator ring to the tray's posts": (-TRAY_POST_Z - PCB_POST / 2) - (VIB_Z + VIB_RING_OD / 2),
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
    "cells to the upper deck (its relief over them)": (2 * MID_H - DECK_T) - (TRAY_Y + TRAY_T + N_CELLS * BAT_T) + (UP_CELL_RELIEF if UPPER_FULL else 0),
    "upper deck left over the cells": DECK_T - UP_CELL_RELIEF,
    "upper honeycomb over the stop arm": (MID_H - UP_HEX_Y) - (ARM_Y0 + ARM_T),
    "upper honeycomb over the stepper's back": (2 * MID_H - DECK_T - MOTOR_H) - UP_MOTOR_Y,
    "upper honeycomb left over the stepper": UP_MOTOR_Y - DECK_T,
    "rod nuts (washer dia 9) outside the geared disc": min(math.hypot(x - PIVOT_X, z) for x, z in HOLDER_LEGS) - RA_DISC - 4.5,
    "rod pillar's wall round the M4 hole": (UP_PILLAR - BOLT_D) / 2,
    "rod spigot's wall round the M4 hole": (UP_SPIGOT_D - BOLT_D) / 2,
    "holder leg's wall round the M4 hole": (HOLDER_LEG - BOLT_D) / 2,
    "lock lip's thickness": UP_LIP_W - 0.4,
    "sensor windows wider than the board (each side)": UP_WIN_X - SENS_PCB_W / 2 - 1.0 + 0.6,
    "sensor windows' depth from the seat (9.6 wanted: board, optics, header)": -MOTOR_WALL2[3] - SENS_SEAT_Z - 9.6 + 0.6,
    "-Z sensor window's wedge beside root rib B at the seat (not a sliver)": -UP_WIN_X - _rbx(-SENS_SEAT_Z) - 0.6,
    "keeper inside the window (plate and foot against rib B, plate's +X end)": min(KEEP_WALL_X[0] - _rbx(KEEP_ZF - KEEP_WALL_T), KEEP_FOOT_X[0] - _rbx(KEEP_FOOT_Z1), UP_WIN_X - KEEP_WALL_X[1]) - 0.2 + 0.6,
    "keeper post beside the board on its way down": KEEP_BOARD_X[0] - KEEP_POST[2],
    "board with its header on its way down, in front of the second wall": -(SENS_SEAT_Z + SENS_HEADER_H + SENS_HEADER_FIT + SENS_PCB_T) - MOTOR_WALL2[3] + 0.6,
    "keeper screw's head (dia 5.5) clear of the plate": (KEEP_ZF - KEEP_WALL_T) - (KEEP_SCREW[1] + 2.75) + 0.6,
    "keeper foot round its screw hole (1 wanted)": min(KEEP_SCREW[1] - 1.7 - KEEP_ZB, KEEP_SCREW[0] - 1.7 - KEEP_FOOT_X[0], KEEP_FOOT_X[1] - KEEP_SCREW[0] - 1.7) - 1.0 + 0.6,
    "keeper post round its pilot (1 wanted)": min(KEEP_POST[3] - KEEP_SCREW[1], KEEP_POST[2] - KEEP_SCREW[0]) - PILOT_D / 2 - 1.0 + 0.6,
    "keeper post's pilot floor above the deck's underside": IDLER_BLOCK_Y - KEEP_PILOT - 2.0 + 0.6,
    "sensor windows clear of the tie screw blocks": TIE_BLOCK[0] - UP_WIN_X + 0.6,
    "lock behind root wall A: its length along the second wall": UP_RINGS["behind root wall A"][0][1][0] - UP_RINGS["behind root wall A"][0][0][0] - 3.0,
    "lock rings' free inside (across the pocket)": min(x1 - x0 for x0, x1, g0 in _rings.values()) - 2 * UP_LIP_W - 2 * UP_GAP - 3.0,
    "lock rings outside the stop arm's sweep": min(math.hypot(x - PIVOT_X, z) for c, r in UP_RINGS.values() for x, z in c) - ARM_L,
    "rib cheeks outside the stop arm's sweep": min(math.hypot(x - PIVOT_X, z) for c, r in UP_CHEEKS.values() for x, z in c) - ARM_L,
    "every rib cheek on its rib's side towards the pipe axis": min(math.hypot(sum(x for x, z in UP_SADDLES[n]) / 2, sum(z for x, z in UP_SADDLES[n]) / 2) - math.hypot(sum(x for x, z in c) / 4, sum(z for x, z in c) / 4) for n, (c, r) in UP_CHEEKS.items()) + 0.6,
    "motor's +Z wall's cheeks clear of the second wall": MOTOR_WALL2[1] - max(z for n, (c, r) in UP_CHEEKS.items() if "+Z wall" in n for x, z in c),
    "wire gates' height under the upper grid's edge": (MID_H - UP_HEX_Y) - UP_GATE_H + 0.6,
    "lock lip below the lower honeycomb's top?  (lip's end above it)": (MID_H - UP_LOCK) - IDLER_BLOCK_Y,
    "upper deck round the tray block screws' heads": UP_TZ - abs(CLIP_HOLES[0][1]) - 3.2,
    "tray block round its screw pilot": TRAY_BLOCK[1] / 2 - PILOT_D / 2,
    "upper column's wall round its M3 hole (1.0 wanted)": (TRAY_BLOCK[1] - 3.4) / 2 - 1.0 + 0.6,
    "upper columns beside the cells' relief": TRAY_BLOCKS[1][1] - UP_RELIEF[3] + 0.6,
    "battery wall beside the tray (0.3 wanted)": min(UP_TZ - MOTOR_RIB_T - TRAY[3], UP_X1 - MOTOR_RIB_T - TRAY_PLATE[2]) + 0.31,
    "battery wall's -Z leg starts in the edge wall (overlap along Z)": EDGE_RIB_FULL_Z + UP_TZ,
    "battery wall on the tray's -X side (+Z) outside the stop arm's sweep": math.hypot(UP_XIN - PIVOT_X, TONGUE_Z_IN) - ARM_L,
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
    assert k in ("chamber height", "middle half height", "ratio") or v >= 0.6, k
# not asserted, reported (decided 2026-11-18: JB1 / J2 stay at the inner end, plugged before the board goes in): a mated plug's
# housing (PLUG_OUT beyond the mouth, ASSUMED) against the coupling's swept circle round the pivot
for n, a, b, za, zb, m in CONNECTORS:
    if m == "-X":
        zn = min(abs(za), abs(zb)) if za * zb > 0 else 0.0
        x_sweep = PIVOT_X + math.sqrt(max(0.0, (BAR / math.sqrt(2)) ** 2 - zn ** 2))
        print(f"NOTE {n} plug end at X {PCB_X0 + a - PLUG_OUT:.2f}, coupling sweep reaches X {x_sweep:.2f} at |z| {zn:.2f}: gap {PCB_X0 + a - PLUG_OUT - x_sweep:.2f}")
print(f"NOTE upper part: rods M4 x {ROD_L:.1f} between the nuts (cut {ROD_L + 12:.0f}); spigot dia {UP_SPIGOT_D} x {UP_SPIGOT_L:.2f}; spigot to the lower edge rib {(EDGE_X - MOTOR_RIB_T) - (HOLDER_LEGS[2][0] + UP_SPIGOT_D / 2):.2f}; columns onto the tray's blocks {UP_COL_H:.2f} long")
print(f"motor/pinion at X {PINION_X:.2f} Z {-PINION_Z:.2f}, idler at X {IDLER_X:.2f} Z {-IDLER_Z:.2f}; disc hole (disc axes) X {HOLE_X:.2f} Z {HOLE_Z:.2f}")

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


def cut(name, y0, y1, need=True, **kw):        # removes Y y0..y1; need=False: may meet no material (a cut in the honeycomb's cell)
    sketch(**kw)
    f = fm.FeatureCut4(True, False, True, 0, 0, (y1 - y0) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False,
                       3 if y0 else 0, y0 * M, False, False)
    assert f is not None or not need, name
    if f is None:                               # its sketch stays in the tree, unused
        return
    f.Name = name


def blind_z(name, side, z0, z1, circles, check=True, need=True):    # horizontal blind holes: removes Z z0..z1 (side 1) or -z1..-z0 (side -1); circles (x, y, d); check=False when z0 lies in air (the bore)
    model.ClearSelection2(True)                 # Front Plane sketch (x, y) = model (X, Y); start offset along Z (tried 2026-11-15)
    assert ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for x, y, d in circles:
        sm.CreateCircleByRadius(x * M, y * M, 0, d / 2 * M)
    sm.InsertSketch(True)
    f = fm.FeatureCut4(True, False, side > 0, 0, 0, (z1 - z0) * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 3, z0 * M, side < 0, False)
    if f is None and not need:                  # nothing stands in the hole's line
        model.ClearSelection2(True)
        return
    assert f is not None, name
    f.Name = name
    if not check:
        return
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

elif PART == "disc_plain":    # upper gate disc: not driven, so no teeth
    # V1 retrofit (2026-11-20): the serving hole is the user's own shape v4 (drawn in hole_drawing.SLDPRT, smoothed, turned 3
    # deg from the closed bore): its curved closing edge closes last ~14.5 mm from the axle
    # (~121 N there with the 30 : 1 gear), the last 10 % of the area over ~25 deg of swing; 1.1 mm clear of the bore when
    # closed (kibble, user OK), 83 / 87 % open at 90 / 95 deg. Closed spline through hole_user_v4.json (older picks:
    # hole_user_v2.json, hole_user_v2_turned.json).
    import json as _json
    d = 2 * (PIVOT_X + DISC_HOLE_D / 2 + PLAIN_DISC_RIM)
    boss("Disc", 0, DISC_T, circles=[(0, 0, d)])
    pts = _json.load(open(OUT + "\\hole_user_v4.json"))["points_xz"]
    model.ClearSelection2(True)
    assert ext.SelectByID2("Top Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    flat = []
    for x, z in pts + pts[:1]:
        flat += [x * M, -z * M, 0.0]
    import win32com.client as _w, pythoncom as _pc
    assert sm.CreateSpline2(_w.VARIANT(_pc.VT_ARRAY | _pc.VT_R8, flat), False) is not None
    sm.InsertSketch(True)
    f = fm.FeatureCut4(True, False, True, 0, 0, DISC_T * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
    assert f is not None, "serving hole"
    f.Name = "Serving hole"
    cut("Coupling hole", 0, DISC_T, rects=[sq(0, 0, BAR + 2 * BAR_FIT)])
    # flat face on the bed, the bevel on the top face (visible in use; README, 2026-11-20): every edge of the hole there
    model.ClearSelection2(True)
    n = 0
    for face in get(model.FeatureByName("Serving hole"), "GetFaces"):
        for e in get(face, "GetEdges"):
            cp = e.GetCurveParams2
            if abs(cp[1] - DISC_T * M) < 1e-6 and abs(cp[4] - DISC_T * M) < 1e-6:
                n += e.Select4(True, nothing())
    assert n > 0, "no hole edges on the top face"
    f = fm.InsertFeatureChamfer(4, 1, (DISC_T - EDGE_LAND) * M, math.radians(45), 0, 0, 0, 0)
    assert f is not None, "bevel"
    f.Name = "Cutting bevel"
    finish("disc_plain", f"X,Z +-{d / 2} Y 0..{DISC_T}")

elif PART == "pinion":        # 12 teeth + hub with an M3 set screw on the round 5 mm shaft
    pts, rf, ra = gear(Z_PIN1, thin=PINION_THIN, m=MODULE1)       # module 1 since 2026-12-13; a tooth towards the pivot: the disc has a gap there (motor at 90 deg)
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
    full = UPPER_FULL and not lower
    boss("Deck", 0, DECK_T, polys=[DECK_LOWER if lower else _mz(UP_DECK) if full else DECK_UPPER])
    if full:                                    # the grid first, as in the lower part
        boss("Honeycomb walls", DECK_T, UP_HEX_Y, rects=[_mzr(HEX_BOX)], polys=[_mz(c) for c in HEX_CELLS])
        boss("Honeycomb rim along the deck's outline", DECK_T, UP_HEX_Y, polys=[_mz(UP_DECK), _inset(_mz(UP_DECK), HEX_WALL)])
        for i, r in enumerate(UP_FRAME_RECTS):
            boss(f"Honeycomb frame {i + 1}", DECK_T, UP_HEX_Y, rects=[_mzr(r)])
        boss("Honeycomb ring round the coupling's hole", DECK_T, UP_HEX_Y, circles=[(PIVOT_X, 0, BAR_HOLE_D + 1.0 + 2 * HEX_WALL)])
        cut("Honeycomb outside the deck", DECK_T, UP_HEX_Y, rects=[_mzr((HEX_BOX[0] - 10, HEX_BOX[1] - 10, HEX_BOX[2] + 10, HEX_BOX[3] + 10))], polys=[_mz(UP_DECK)])
        for n, r in UP_KEEP_RECTS.items():
            cut(f"No honeycomb: {n}", DECK_T, UP_HEX_Y, need=False, rects=[_mzr(r)])
        for n, (x, z, d) in UP_KEEP_CIRCLES.items():
            cut(f"No honeycomb: {n}", DECK_T, UP_HEX_Y, need=False, circles=[(x, -z, d)])
        cut("Honeycomb lower over the stepper", UP_MOTOR_Y, UP_HEX_Y, need=False, rects=[_mzr(HEX_KEEP_RECTS["the motor's seat"])])
    if lower and HONEYCOMB:                     # the grid first: everything after it grows through it
        boss("Honeycomb walls", DECK_T, IDLER_BLOCK_Y, rects=[HEX_BOX], polys=HEX_CELLS)
        boss("Honeycomb rim along the deck's outline", DECK_T, IDLER_BLOCK_Y, polys=[DECK_LOWER, HEX_RIM])
        for i, r in enumerate(HEX_FRAME_RECTS):
            boss(f"Honeycomb frame {i + 1}", DECK_T, IDLER_BLOCK_Y, rects=[r])
        for i, c in enumerate(HEX_FRAME_CIRCLES):
            boss(f"Honeycomb ring {i + 1}", DECK_T, IDLER_BLOCK_Y, circles=[c])
        cut("Honeycomb outside the deck", DECK_T, IDLER_BLOCK_Y, rects=[(HEX_BOX[0] - 10, HEX_BOX[1] - 10, HEX_BOX[2] + 10, HEX_BOX[3] + 10)], polys=[DECK_LOWER])   # well beyond the frames (2 was not: a 0.2 mm strip of a frame stayed outside as a second body and the solver refused, RunAnalysis 19)
        for n, r in HEX_KEEP_RECTS.items():
            cut(f"No honeycomb: {n}", DECK_T, IDLER_BLOCK_Y, need=False, rects=[r])
        for n, c in HEX_KEEP_CIRCLES.items():
            cut(f"No honeycomb: {n}", DECK_T, IDLER_BLOCK_Y, need=False, circles=[c])
        for i, (x, z) in enumerate(HOLDER_LEGS):
            cut(f"No honeycomb: holder leg screw head {i + 1}", DECK_T, IDLER_BLOCK_Y, need=False, circles=[(x, z, HEX_SCREW_D)])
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
    # apertures along Z: from the bore through the chamber wall and the dome strip to the board's face, each side. Not
    # through all: that drilled the same holes through every rib and wall crossing their line further out (found on
    # version 1's base, user 2026-11-29: "round holes in ribs ... in wrong place remove them")
    for side in (1, -1):
        blind_z(f"Sensor apertures {SENS_HOLE_D} {'+' if side > 0 else '-'}Z", side, PIPE_ID / 2 - 1.0, SENS_SEAT_Z,
                [(SENS_LED_X, MID_H - y, SENS_HOLE_D) for y in SENS_Y], check=False)
    for side, sx, z0 in ((1, SENS_SCREW_X[0], SENS_PILOT_Z0[0]), (-1, SENS_SCREW_X[1], SENS_PILOT_Z0[1])):   # blind, from the pad inwards
        if UPPER_FULL and side == (-1 if lower else 1):             # the -Z board in use: held by the keeper, no screws
            continue
        blind_z(f"Sensor board screw pilot M3 {'+' if side > 0 else '-'}Z", side, z0, SENS_SEAT_Z, [(sx, MID_H - SENS_SCREW_Y, PILOT_D)])
    for n, y0, y1, r in (SENS_POCKETS_LOWER if lower else SENS_POCKETS_UPPER):     # the boards' headers (J4 emitter, J3 receiver)
        cut(f"{n} pocket", y0, y1, rects=[r])
    if lower:
        p = MOTOR_PITCH / 2
        screws = [(PINION_X + dx, -PINION_Z + dz) for dx in (-p, p) for dz in (-p, p)]
        # slots: the motor slides +-MOTOR_ADJ towards the idler (X) to set the pinion's mesh with the 77 teeth
        cut("Motor pilot slot", 0, DECK_T, polys=[slot_x(PINION_X, -PINION_Z, MOTOR_PILOT_D + 0.4, MOTOR_ADJ)])
        cut("Motor screw slots M3", 0, DECK_T, polys=[slot_x(x, z, 3.4, MOTOR_ADJ) for x, z in screws])
        cut("Motor screw head slots (countersunk M3)", 0, 1.8, polys=[slot_x(x, z, 6.4, MOTOR_ADJ) for x, z in screws])
        boss("Motor stiffening walls", DECK_T, MID_H, polys=[MOTOR_RIBS])
        # back stiffening rib (user, by hand in SolidWorks 2026-11-20, taken over here): an L-shaped wall from the deck's
        # underside to the parting face, from the back flange along the outside of the motor's end wall to the deck's -Z end
        boss("Back stiffening rib", 0, MID_H, polys=[BACK_RIB])
        if NEW_RIBS: boss("Edge stiffening rib", DECK_T, MID_H, polys=[EDGE_RIB])
        if NEW_RIBS: boss("Edge stiffening rib under the tray, into the tray's post", DECK_T, DECK_T + EDGE_RIB_UNDER_TRAY_H, polys=[EDGE_RIB_UNDER_TRAY])
        if NEW_RIBS: boss("Inner stiffening rib", DECK_T, MID_H, polys=[INNER_RIB])
        if ROOT_RIBS:
            for i, q in enumerate(ROOT_FULL):
                boss(f"Root rib {'AB'[i]}", DECK_T, MID_H, polys=[q])
            boss("Root rib C", DECK_T, DECK_T + ROOT_C_H, polys=[_strip(*ROOT_C)])
            if SOLID_BLOCK: boss("Idler block towards the motor", DECK_T, IDLER_BLOCK_Y, rects=[IDLER_BLOCK_EXT])
            boss("Motor's second wall (chamber side)", DECK_T, MID_H, rects=[MOTOR_WALL2])
            boss("Ties between the motor's two walls", DECK_T, MID_H, rects=MOTOR_TIES)
        if NEW_RIBS: boss("Vibrator ring's webs to the ribs", DECK_T, DECK_T + VIB_RING_H, rects=VIB_WEBS)
        if NEW_RIBS: boss("Inner stiffening rib, low part to the board's post", DECK_T, DECK_T + INNER_RIB_LOW_H, polys=[INNER_RIB_LOW])
        # idler's M5 bolt: block under its head, slot +-MOTOR_ADJ towards the disc's pivot (Z) to set the 12 teeth's mesh
        if SOLID_BLOCK:
            boss("Idler bolt block", DECK_T, IDLER_BLOCK_Y, rects=[IDLER_BLOCK_RECT])
        else:
            boss("Idler bearing seat", DECK_T, IDLER_BLOCK_Y, rects=[BRG_SEAT])
            for i, r in enumerate(SEAT_WALLS):
                boss(f"Wall of the idler's block {i + 1}", DECK_T, IDLER_BLOCK_Y, rects=[r])
            boss("Motor's +Z wall on to the inner rib", DECK_T, MID_H, rects=[MOTOR_WALL_ON])
        cut("Inner bearing pocket (625)", IDLER_BLOCK_Y - BRG_W, IDLER_BLOCK_Y, circles=[(IDLER_X, -IDLER_Z, BRG_OD + BRG_FIT)])
        cut("Hole under the bearing", 0, IDLER_BLOCK_Y - BRG_W, circles=[(IDLER_X, -IDLER_Z, BRG_HOLE)])
        # the holder's two legs: countersunk M3 from the chamber side through the deck into the legs
        cut("Holder screw holes (M3; 4.4 for the M4 rods of the full upper part: drilled out in a printed base)", 0, DECK_T, circles=[(x, z, HOLDER_HOLE_D) for x, z in HOLDER_LEGS])
        cut("Holder screw heads (countersunk M3)", DECK_T - 1.8, DECK_T, circles=[(x, z, 6.4) for x, z in HOLDER_LEGS])
        boss("Vibrator ring", DECK_T, DECK_T + VIB_RING_H, circles=[(VIB_X, VIB_Z, VIB_RING_OD), (VIB_X, VIB_Z, VIB_D + VIB_FIT)])
        boss("Controller board posts", DECK_T, DECK_T + PCB_POST_H, rects=PCB_POSTS)
        cut("Controller board screw pilots M3", 0, DECK_T + PCB_POST_H, circles=[(x, z, PILOT_D) for x, z in PCB_HOLES])
        boss("Battery tray posts", DECK_T, TRAY_Y, rects=[sq(x, z, PCB_POST) for x, z in TRAY_POSTS])
        cut("Battery tray screw pilots M3", DECK_T, TRAY_Y, circles=[(x, z, PILOT_D) for x, z in TRAY_POSTS])
    if lower and HONEYCOMB:
        # screwdriver lanes for the sensor boards' screws in this part (user 2026-11-29: "put thin screwdriver cut instead,
        # 3mm"): along Z on each screw's axis, dia SENS_DRIVER_D, from the board's back outwards through whatever stands
        # in the line - on +Z to the deck's edge (nothing there now: the board's honeycomb-free place runs out to the edge,
        # found on the first build), on -Z through the honeycomb, the motor's second
        # wall, both its side walls and whatever stands beyond it, out of the deck's -Z end (user: "you did not cut rib after
        # motor"; the motor's body stands in the line: the lane is clear with the motor out). Round holes only (user: "holes only"): the
        # honeycomb's top is 0.06 above the hole's top. The part's last feature (user: "make it last cut during modelling")
        sxs = (SENS_SCREW_X[0], SENS_SCREW_X[1])
        if UPPER_FULL:
            boss("Sensor keeper post", DECK_T, IDLER_BLOCK_Y, rects=[KEEP_POST])
            cut("Sensor keeper screw pilot M3", IDLER_BLOCK_Y - KEEP_PILOT, IDLER_BLOCK_Y, circles=[(KEEP_SCREW[0], KEEP_SCREW[1], PILOT_D)])
        for side, x, z1 in ((1, sxs[0], HEX_BOX[3] + 1.0), (-1, sxs[1], -HEX_BOX[1] + 1.0))[:1 if UPPER_FULL else 2]:   # no lane to the -Z board (keeper)
            blind_z(f"Sensor board screwdriver lane {'+' if side > 0 else '-'}Z", side, SENS_SEAT_Z + SENS_PCB_T, z1,
                    [(x, MID_H - SENS_SCREW_Y, SENS_DRIVER_D)], check=False, need=side < 0)
    if full:
        for n, q in UP_WALLS.items():
            boss(n, DECK_T, MID_H, polys=[_mz(q)])
        boss("Ties between the motor's two walls", DECK_T, MID_H, rects=[_mzr(r) for r in MOTOR_TIES])
        boss("Back wall", 0, MID_H, polys=[_mz(BACK_RIB)])
        boss("Edge wall's inner side, the lip's root", DECK_T, MID_H, polys=[_mz(UP_LIP_ROOT)])
        boss("Lock lip into the lower part", MID_H, MID_H + UP_LOCK, polys=[_mz(UP_LIP)])
        boss("Rod pillars", DECK_T, MID_H, rects=[sq(x, -z, UP_PILLAR) for x, z in HOLDER_LEGS])
        boss("Rod spigots into the lower honeycomb", MID_H, MID_H + UP_SPIGOT_L, circles=[(x, -z, UP_SPIGOT_D) for x, z in HOLDER_LEGS])
        cut("Rod holes M4", 0, MID_H + UP_SPIGOT_L, circles=[(x, -z, BOLT_D) for x, z in HOLDER_LEGS])
        cut("Relief over the cells", DECK_T - UP_CELL_RELIEF, DECK_T, rects=[_mzr(UP_RELIEF)])
        boss("Fence round the cells' tray", DECK_T, MID_H, polys=[_mz(UP_BAT_WALL)])
        boss("Columns onto the tray's blocks", DECK_T, DECK_T + UP_COL_H, rects=[_mzr(r) for r in UP_COLUMNS])
        cut("Tray block screw holes M3", 0, DECK_T + UP_COL_H, circles=[(x, -z, 3.4) for x, z in CLIP_HOLES])
        cut("Tray block screw heads (countersunk M3)", 0, 1.8, circles=[(x, -z, 6.4) for x, z in CLIP_HOLES])
        for n, (cheek, root) in UP_CHEEKS.items():
            boss(f"Rib lock's root: {n}", DECK_T, MID_H, polys=[_mz(root)])
            boss(f"Rib lock's cheek: {n}", MID_H, MID_H + UP_LOCK, polys=[_mz(cheek)])
        boss("Wall closing the gap between the motor's wall and root wall A", DECK_T, MID_H, polys=[_mz(UP_CLOSE)])
        for n, (ring, root) in UP_RINGS.items():
            boss(f"Lock ring's root: {n}", DECK_T, MID_H, polys=[_mz(root)])
            boss(f"Lock ring: {n}", MID_H, MID_H + UP_LOCK, polys=[_mz(ring)])
        for n, q in UP_WINDOWS.items():
            cut(f"Window behind the {n} sensor board", 0, UP_HEX_Y, polys=[_mz(q)])
        for n, r in UP_GATES.items():
            cut(f"Wire gate in the {n}", MID_H - UP_GATE_H, MID_H, rects=[_mzr(r)])
        for side, x, z1 in ((1, SENS_SCREW_X[0], -HEX_BOX[1] + 1.0), (-1, SENS_SCREW_X[1], HEX_BOX[3] + 1.0))[1:]:   # last, as in the lower part; no lane to the -Z board in use (this part's +Z side): keeper
            blind_z(f"Sensor board screwdriver lane {'+' if side > 0 else '-'}Z", side, SENS_SEAT_Z + SENS_PCB_T, z1,
                    [(x, MID_H - SENS_SCREW_Y, SENS_DRIVER_D)], check=False, need=side > 0)
    if not lower and not full:                  # wall screws: the short upper part only (none in the full one)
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
    if full:
        finish(PART, f"X {BACK}..{UP_X1:.1f} Z {-FLANGE_Z}..{-(HOLDER_LEGS[1][1] - 6)} Y 0..{MID_H + UP_SPIGOT_L:.2f}")
    else:
        finish(PART, f"X {BACK}..{TONGUE_X1 if lower else 50} Z {HOLDER_LEGS[1][1] - 6 if lower else -FLANGE_Z}..{FLANGE_Z} Y 0..{MID_H:.2f}")

elif PART == "idler":         # V1 retrofit: 77 + 12 teeth, plain bore (IDLER_BORE) on its axle. As printed: the 77 teeth on
                              # the bed (outer face), the 12 teeth on top (towards the deck in use)
    L = IDLER_S1 - IDLER_S0
    big = IDLER_S1 - IDLER_BIG_S0
    pts, rf, ra = gear(Z_BIG, m=MODULE1, ra_max=RA_BIG_MAX)
    boss("77 teeth", 0, big, polys=[pts])
    pts12, _, _ = gear(Z_PINION)
    boss("12 teeth", big, L, polys=[pts12])
    cut("Bore 5", 0, L, circles=[(0, 0, IDLER_BORE)])
    finish("idler", f"X,Z +-{ra} Y 0..{L:.2f}")

elif PART == "idler_spacer":  # V1 retrofit: tube on the M5 bolt, inner bearing's inner ring to the idler (turns with them)
    boss("Tube", 0, IDLER_SPACER_L, circles=[(0, 0, IDLER_SPACER_D), (0, 0, PIVOT_D)])
    finish("idler_spacer", f"X,Z +-{IDLER_SPACER_D / 2} Y 0..{IDLER_SPACER_L}")

elif PART == "idler_spacer_outer":   # V1 retrofit: idler to the outer bearing's inner ring through the holder (user 2026-11-22)
    boss("Spacer", 0, IDLER_OSPACER_L, circles=[(0, 0, IDLER_OSPACER_D), (0, 0, PIVOT_D)])
    finish("idler_spacer_outer", f"X,Z +-{IDLER_OSPACER_D / 2} Y 0..{IDLER_OSPACER_L}")

elif PART == "idler_holder":  # V1 retrofit: bridge over the idler holding its bolt's outer end; plan coordinates as mid_lower.
                              # As printed: the plate's outer face on the bed (bearing pocket open there), the legs up (towards the deck in use)
    top = HOLDER_T + HOLDER_S0
    boss("Plate", 0, HOLDER_T, polys=[HOLDER_PLATE])
    boss("Legs", HOLDER_T, top, rects=[sq(x, z, HOLDER_LEG) for x, z in HOLDER_LEGS])
    boss("Walls between the legs", HOLDER_T, top - HOLDER_WALL_GAP, rects=HOLDER_WALLS)
    cut("Outer bearing pocket (625)", 0, BRG_W, circles=[(IDLER_X, -IDLER_Z, BRG_OD + BRG_FIT)])   # outer face (user 2026-11-22)
    cut("Hole for the washer", BRG_W, HOLDER_T, circles=[(IDLER_X, -IDLER_Z, BRG_HOLE)])
    cut("Hole over the motor shaft", 0, HOLDER_T, circles=[(PINION_X, -PINION_Z, 6.0)])     # user 2026-11-22
    if UPPER_FULL: cut("Leg rod holes M4", 0, top, circles=[(x, z, BOLT_D) for x, z in HOLDER_LEGS])    # the rods of the full upper part pass through, nuts on the plate's outer face
    else: cut("Leg screw pilots M3", top - 10.0, top, circles=[(x, z, PILOT_D) for x, z in HOLDER_LEGS])
    finish("idler_holder", f"Y 0..{top:.2f}")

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

elif PART == "sensor_keeper":  # behind the -Z sensor board, screwed down through the window; plan X, Z as in the assembly, Y 0 = its underside
    boss("Foot", 0, KEEP_FOOT_T, rects=[(KEEP_FOOT_X[0], KEEP_ZB, KEEP_FOOT_X[1], KEEP_FOOT_Z1)])
    boss("Foot's neck to the plate", 0, KEEP_FOOT_T, rects=[(KEEP_WALL_X[0], KEEP_FOOT_Z1 - 0.5, KEEP_FOOT_X[1], KEEP_ZF - KEEP_WALL_T + 0.5)])
    boss("Plate", 0, KEEP_H, rects=[(KEEP_WALL_X[0], KEEP_ZF - KEEP_WALL_T, KEEP_WALL_X[1], KEEP_ZF)])
    cut("Screw hole M3", 0, KEEP_FOOT_T, circles=[(KEEP_SCREW[0], KEEP_SCREW[1], 3.4)])
    finish(PART, f"X {KEEP_FOOT_X[0]}..{KEEP_WALL_X[1]} Z {KEEP_ZB:.1f}..{KEEP_ZF:.1f} Y 0..{KEEP_H:.2f}")
elif PART == "rod_m4":        # one of the four M4 threaded rods of the full upper part with its two nuts, for the assembly and the study:
                              # axis at X 0, Z 0; Y 0 = the lower nut's outer face, the nuts' inner faces ROD_L apart (round nuts)
    boss("Rod", 0, ROD_L + 2 * ROD_NUT_H, circles=[(0, 0, 4.0)])
    boss("Lower nut", 0, ROD_NUT_H, circles=[(0, 0, ROD_NUT_D)])
    boss("Upper nut", ROD_L + ROD_NUT_H, ROD_L + 2 * ROD_NUT_H, circles=[(0, 0, ROD_NUT_D)])
    finish("rod_m4", f"X,Z +-{ROD_NUT_D / 2} Y 0..{ROD_L + 2 * ROD_NUT_H:.2f}")

elif PART == "battery_tray":  # plate over the board carrying the cell; plan X, Z; countersunk M3 x 10 into the four tray posts
    boss("Plate", 0, TRAY_T, rects=[TRAY_PLATE])
    boss("Blocks at the cells' ends", TRAY_T, TRAY_T + TRAY_BLOCK_H, rects=TRAY_BLOCKS)
    cut("Screw holes M3", 0, TRAY_T, circles=[(x, z, 3.4) for x, z in TRAY_POSTS])
    cut("Screw heads (countersunk M3)", TRAY_T - 1.8, TRAY_T, circles=[(x, z, 6.4) for x, z in TRAY_POSTS])
    cut("Clip screw pilots M3 (full upper part: the two screws through its columns)", 0, TRAY_T + TRAY_BLOCK_H, circles=[(x, z, PILOT_D) for x, z in CLIP_HOLES])
    finish("battery_tray", f"X {TRAY[0]:.2f}..{TRAY_PLATE[2]:.2f} Z +-{TRAY[3]} Y 0..{TRAY_T + TRAY_BLOCK_H:.2f}")

elif PART == "battery_clip":  # bar over the cell, screwed onto the tray's two blocks; plan X, Z
    boss("Clip", 0, CLIP_T, rects=[(TRAY_BLOCKS[0][0], TRAY[1], TRAY_BLOCKS[0][2], TRAY[3])])
    cut("Screw holes M3", 0, CLIP_T, circles=[(x, z, 3.4) for x, z in CLIP_HOLES])
    finish("battery_clip", f"X {TRAY_BLOCKS[0][0]}..{TRAY_BLOCKS[0][2]} Z +-{TRAY[3]} Y 0..{CLIP_T}")

elif PART == "battery":       # Li-ion pouch cell, corner at X 0, Z 0
    boss("Cell", 0, BAT_T, rects=[(0, 0, BAT_W, BAT_L)])
    finish("battery", f"X 0..{BAT_W} Z 0..{BAT_L} Y 0..{BAT_T}")

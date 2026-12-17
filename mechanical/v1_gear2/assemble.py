"""V1 RETROFIT (2026-11-20, second axle; 48.1 : 1 since 2026-12-13, 30 : 1 before): feeder_v1_gear2.SLDASM from the version 1 parts in this folder
(mechanical/v1_gear2, as printed 2026-11-15/17) + the new mid_lower, idler, idler_spacer, idler_spacer_outer, idler_holder. Copy of assemble.py of befbd6b.

Place the parts of feeder_v1_gear2.SLDASM (default ASM: finished product) or, with ASM = "feeder_prototype" set before
exec, feeder_prototype.SLDASM (rest position: both discs closed). Run on the SolidWorks PC
through solidworks-mcp: first the new_assembly tool with PARTS below (in this order; the prototype has PROTO
in place of FINAL) saved under that name, then run_python with this file.

World axes: pipe axis = Y (up), middle of the dosing chamber at Y 0; disc pivot at X PIVOT_X.
Parts are modelled as printed (bed face at Y 0), so the upper ones are used as built or turned
over (FLIP: half a turn round X).
"""
PART = None
exec(open(r"C:\hw\cat-feeder\mechanical\v1_gear2\build_feeder_v1.py").read().split("# ---------------------------------------------------------------- SolidWorks helpers")[0]
     .replace('print(f"{k:66s} {v:7.2f}")', 'pass'))

ASM = globals().get("ASM", "feeder_v1_gear2")
PARTS = ["mid_lower", "mid_upper", "disc_plain", "disc", "coupling", "cap", "cap", "spacer", "spacer", "spacer", "spacer",
         "motor_16HS2405L20", "pinion", "bearing_625", "bearing_625", "pipe_ht50", "pipe_ht50", "vibrator", "magnet",
         "axle_spacer", "axle_spacer", "idler", "idler_spacer", "bearing_625", "bearing_625", "idler_holder",
         "idler_spacer_outer"]
FINAL = ["pcb_real", "battery_tray", "battery", "battery_clip", "sensor_emitter", "sensor_receiver", "usb_plug", "ntc"]   # finished product: Hall sensor on the controller board, fill sensor boards
PROTO = ["hall_board", "hall_stand"]            # prototype: KY-024 Hall board on its stand, no controller board there
SAME, FLIP = [1, 0, 0, 0, 1, 0, 0, 0, 1], [1, 0, 0, 0, -1, 0, 0, 0, -1]
LYING = [0, 1, 0, 0, 0, 1, 1, 0, 0]            # coupling: its X (shaft) -> Y, its Y -> Z, its Z (arm) -> X
PLUG_IN = [-1, 0, 0, 0, 1, 0, 0, 0, -1]        # USB-C plug (its tip along its +Z) turned to point at -Z
ALTIUM = [0, 0, -1, 1, 0, 0, 0, -1, 0]      # the board as exported from Altium (pcb_real): its x -> -Z, its y -> X, its z -> -Y (top layer down)
SENS_P, SENS_N = [1, 0, 0, 0, 0, -1, 0, 1, 0], [-1, 0, 0, 0, 0, 1, 0, 1, 0]   # sensor boards standing: LEDs (their Y) towards the pipe, their Z up
# The real sensor boards (sensor_emitter / sensor_receiver.SLDPRT) are cut from Altium's STEP export and keep its coordinates:
# board centre (cx, cy), top layer (the LEDs) at Altium z 0. Into the sensor board frame above (X across, Y = LED direction,
# Z = up in use): X = +-(x - cx), Y = z + 1.6 (front face at 1.6), Z = -+(y - cy); the sign is picked so that the board's
# connector (J4 / J3, on the back) is in the lower half. Then the seat's placement on top of it.
A_EMIT, A_RECV = [1, 0, 0, 0, 0, -1, 0, 1, 0], [-1, 0, 0, 0, 0, 1, 0, 1, 0]     # rows: images of Altium x, y, z
def compose(rs, ts, a, c):
    app = lambda r, v: [sum(v[i] * r[3 * i + j] for i in range(3)) for j in range(3)]
    r9 = sum((app(rs, a[3 * i:3 * i + 3]) for i in range(3)), [])
    t = [p - q for p, q in zip([0, SENS_PCB_T, 0], app(a, c))]
    return r9, tuple(p + q for p, q in zip(app(rs, t), ts))
import math as _m
_ht = 0.0 if Z_BIG % 2 else _m.radians(180.0 / Z_PIN1)   # the idler has a tooth at +X: with an odd tooth count a gap faces the pinion, which then points a tooth at it
HALF_TOOTH = [_m.cos(_ht), 0, -_m.sin(_ht), 0, 1, 0, _m.sin(_ht), 0, _m.cos(_ht)]
DISC_Y = MID_H + RUN_CLEAR                      # the disc's face towards the chamber
CAP_Y = MID_H + RING_T                          # the cap's face towards the disc
FIT_Y = CAP_Y + CAP_T + SHOULDER_H + HT_SPIGOT_L + HT_SOCKET_L       # the fitting's plain end, its mouth on the shoulder
PLACE = {
    "mid_lower-1": (SAME, (0, -MID_H, 0)),                     # carries the motor, deck down
    "mid_upper-1": (FLIP, (0, MID_H, 0)),                      # deck up, its shelf under the upper disc's opening
    "disc_plain-1": (SAME, (PIVOT_X, DISC_Y, 0)),              # upper, no teeth: opening at +Z
    "disc-1": (FLIP, (PIVOT_X, -DISC_Y, 0)),                   # lower, the gear: opening at -Z
    "coupling-1": (LYING, (PIVOT_X, 0, -BAR / 2)),
    "cap-1": (SAME, (0, CAP_Y, 0)),
    "cap-2": (FLIP, (0, -CAP_Y, 0)),
    "spacer-1": (SAME, (BACK_X, MID_H, BACK_Z)),
    "spacer-2": (SAME, (BACK_X, MID_H, -BACK_Z)),
    "spacer-3": (SAME, (BACK_X, -CAP_Y, BACK_Z)),
    "spacer-4": (SAME, (BACK_X, -CAP_Y, -BACK_Z)),
    "motor_16HS2405L20-1": (FLIP, (MESH_X, -MID_H + DECK_T, -PINION_Z)),     # on the lower deck, shaft down
    "pinion-1": (HALF_TOOTH, (MESH_X, -MID_H - PIN_S0 - PINION_FACE, -PINION_Z)),   # turned over: hub towards the deck, teeth out,
                                                # turned so its teeth fall in the 77 teeth's gaps (_ht: 0 for the odd 77, 15 deg was for the 48)
    "idler-1": (SAME, (IDLER_X, -MID_H - IDLER_S1, -IDLER_Z)),          # 77 teeth outside, 12 teeth in the disc's plane
    "idler_spacer-1": (SAME, (IDLER_X, -MID_H - IDLER_S0, -IDLER_Z)),   # up through the deck to the inner bearing
    "bearing_625-3": (SAME, (IDLER_X, -MID_H + IDLER_BLOCK_Y - BRG_W, -IDLER_Z)),   # in the block's pocket
    "bearing_625-4": (SAME, (IDLER_X, -MID_H - HOLDER_S0 - HOLDER_T, -IDLER_Z)),    # in the pocket on the holder's outer face
    "idler_spacer_outer-1": (SAME, (IDLER_X, -MID_H - HOLDER_S0 - HOLDER_T + BRG_W, -IDLER_Z)),   # idler to that bearing
    "idler_holder-1": (SAME, (0, -MID_H - HOLDER_S0 - HOLDER_T, 0)),   # outer face down, legs up against the deck
    "axle_spacer-1": (SAME, (PIVOT_X, BAR_L / 2, 0)),            # between the shaft's end and the bearing
    "axle_spacer-2": (FLIP, (PIVOT_X, -BAR_L / 2, 0)),
    "bearing_625-1": (SAME, (PIVOT_X, CAP_Y + CAP_T, 0)),
    "bearing_625-2": (FLIP, (PIVOT_X, -CAP_Y - CAP_T, 0)),
    "pipe_ht50-1": (FLIP, (0, FIT_Y, 0)),                       # hopper fitting: its socket over the upper cap's spigot
    "pipe_ht50-2": (SAME, (0, -FIT_Y, 0)),                      # outlet
    "vibrator-1": (SAME, (VIB_X, -MID_H + DECK_T, VIB_Z)),      # in its ring on the lower deck
    "magnet-1": (SAME, (PIVOT_X + MAG_R, ARM_Y0, 0)),            # flush with the arm's lower face, over the board's sensor
}
PLACE.update({
    # controller board on its posts, top layer down, under the arm: Altium's STEP export (electronics/catfeeder.step) without the
    # panel strip left of x 23.6; its top layer's surface is Altium z 0, its inner end Altium y 0, its centre line Altium x 23.6 + PCB_W / 2
    "pcb_real-1": (ALTIUM, (PCB_X0, -MID_H + DECK_T + PCB_POST_H, 23.6 + PCB_W / 2)),
    "battery_tray-1": (SAME, (0, -MID_H + TRAY_Y, 0)),           # on its four posts, over the board's outer part
    "battery-1": (SAME, (BAT_X0, -MID_H + TRAY_Y + TRAY_T, -BAT_L / 2)),   # flat on the tray, above the board
    "battery_clip-1": (SAME, (0, -MID_H + TRAY_Y + TRAY_T + BAT_T + 0.2, 0)),          # screwed over the cell
    # fill sensors: the emitter board (IR LEDs D2 D3 D5 D6, J4) on the +Z seat, the receiver board (Q1-Q4, J3) on the -Z seat
    "sensor_emitter-1": compose(SENS_P, (0, 0, SENS_SEAT_Z + SENS_PCB_T), A_EMIT, (10.0, 12.84, 0)),
    "sensor_receiver-1": compose(SENS_N, (0, 0, -SENS_SEAT_Z - SENS_PCB_T), A_RECV, (10.0, 39.52, 0)),
    "usb_plug-1": (PLUG_IN, (PCB_X0 + USB_X, -MID_H + USB_Y, PCB_W / 2 + 0.3)),   # LEAKCAM's USB-C plug in the board's receptacle, pushed in from +Z
    "ntc-1": (SAME, (NTC_X, -MID_H + PCB_TOP_Y - PCB_T - 0.4, NTC_Z)),   # film NTC: legs in JT, film over the tray's edge, under the cell
} if ASM == "feeder_v1_gear2" else {
    "hall_board-1": (SAME, (HALL_X0, -MID_H + HALL_SEAT_Y, 0)),  # sensor under the magnet at rest
    "hall_stand-1": (SAME, (HALL_PADS[1][0], -MID_H + DECK_T, 0)),
})
model = sw.ActivateDoc3(ASM + ".SLDASM", False, 0, byref_int())      # another document may be the active one
comps = {c.Name2: c for c in model.GetComponents(True)}
assert set(comps) == set(PLACE), sorted(set(comps) ^ set(PLACE))
for name, (r9, t3) in PLACE.items():
    comps[name].Transform2 = transform(r9, [v * M for v in t3])
get(model, "EditRebuild3")
get(model, "ViewZoomtofit2")
e, w = byref_int(), byref_int()
print("saved:", model.Save3(1, e, w), e.value)

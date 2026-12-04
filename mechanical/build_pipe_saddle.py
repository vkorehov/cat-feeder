"""Pipe saddle and the wall (user 2026-12-02): a printed block that holds the 50 mm pipe on the wall with a worm-drive
band clamp (the user's clamps are larger than the pipe: the band also goes round the block), one above and one below the
feeder; and a plate standing for the wall, the reference every wall part must lie against.

Assembly coordinates (pipe axis = Y at X 0, Z 0). The wall is the plane X = WALL: the feeder's back face (X -42) less the
wall brackets' 4 mm leg (v1_gear2/build_wall_bracket.py), so a pipe in the saddles runs in the feeder's own line.
Saddle, small (user: the block and the thin-walled one were "waste of plastic", "make them much smaller it is enough",
"with 2cm by 1cm", "better allow passing homut from side"): a bar 20 x 10 mm from the wall to the pipe, its end hollowed
to the pipe; the band goes round the pipe and sideways through one slot in the bar, next to the wall; the bar stands on
a foot 10 mm wide with a wall screw above and one below it (screwed on before the pipe goes in). About 5.5 cm3 (6 g).
Band 9 mm wide: ASSUMED. Band path about 175 mm: the clamp must close to dia 55 (NOT CONFIRMED for the user's clamps).
Print: foot (wall face) down, no supports (the slot's top is an 11 mm bridge).
Run through solidworks-mcp run_python; builds pipe_saddle.SLDPRT and wall_reference.SLDPRT in D."""
import os
D = globals().get("OUT_DIR", r"C:\hw\feeder_try\v2_full")
M = 0.001
WALL = -46.0
PIPE_D, PIPE_FIT = 50.0, 0.4
BAR_Y, BAR_Z = 20.0, 10.0                                    # the bar's section: along the pipe, across
FOOT_T, FOOT_Y = 4.0, 44.0                                   # foot on the wall: thickness, height along the pipe (the bar's width across)
BAND_W, BAND_T = 11.0, 3.0                                   # slot for a 9 mm band: along the pipe, across (towards the pipe)
SLOT_X = 1.0                                                 # slot's distance from the foot
SCREW_Y, SCREW_D = 5.0, 4.5                                  # wall screws: from the foot's ends
WALL_PLATE = (5.0, -125.0, 75.0, 420.0)                      # the wall: thickness, Z from..to, height


def new():
    sw.CloseAllDocuments(True)
    model = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
    model.SketchManager.AddToDB = True
    return model


def sketch(model, rects=(), circles=()):                     # Top Plane: sketch (x, y) = model (X, -Z)
    model.ClearSelection2(True)
    assert model.Extension.SelectByID2("Top Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm = model.SketchManager; sm.InsertSketch(True)
    for x0, z0, x1, z1 in rects:
        sm.CreateCornerRectangle(x0 * M, -z0 * M, 0, x1 * M, -z1 * M, 0)
    for x, z, d in circles:
        sm.CreateCircleByRadius(x * M, -z * M, 0, d / 2 * M)
    sm.InsertSketch(True)


def boss(model, name, y0, y1, **kw):
    sketch(model, **kw)
    f = model.FeatureManager.FeatureExtrusion3(True, False, False, 0, 0, (y1 - y0) * M, 0, False, False, False, False, 0, 0,
                                               False, False, False, False, True, True, True, 3 if y0 else 0, y0 * M, False)
    assert f is not None, name; f.Name = name


def cut(model, name, y0, y1, **kw):
    sketch(model, **kw)
    f = model.FeatureManager.FeatureCut4(True, False, True, 0, 0, (y1 - y0) * M, 0, False, False, False, False, 0, 0,
                                         False, False, False, False, False, True, True, False, False, False, 3 if y0 else 0, y0 * M, False, False)
    assert f is not None, name; f.Name = name


def save(model, name):
    model.ForceRebuild3(False)
    print(name, "box", [round(v / M, 2) for v in typed(model, "IPartDoc").GetPartBox(True)])
    assert model.Extension.SaveAs(os.path.join(D, name + ".SLDPRT"), 0, 1, nothing(), byref_int(), byref_int())


m = new()
b0, b1 = (FOOT_Y - BAR_Y) / 2, (FOOT_Y + BAR_Y) / 2
y0, y1 = (FOOT_Y - BAND_W) / 2, (FOOT_Y + BAND_W) / 2
boss(m, "Foot on the wall", 0, FOOT_Y, rects=[(WALL, -BAR_Z / 2, WALL + FOOT_T, BAR_Z / 2)])
boss(m, "Bar", b0, b1, rects=[(WALL, -BAR_Z / 2, -PIPE_D / 2 + 5.0, BAR_Z / 2)])
cut(m, "Pipe cradle", b0, b1, circles=[(0, 0, PIPE_D + PIPE_FIT)])
cut(m, "Band slot through the bar", y0, y1, rects=[(WALL + FOOT_T + SLOT_X, -BAR_Z / 2 - 1, WALL + FOOT_T + SLOT_X + BAND_T, BAR_Z / 2 + 1)])
m.ClearSelection2(True)                                      # wall screw holes along X, from the Right Plane (sketch x = -Z, y = Y)
assert m.Extension.SelectByID2("Right Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
m.SketchManager.InsertSketch(True)
for y in (SCREW_Y, FOOT_Y - SCREW_Y):
    m.SketchManager.CreateCircleByRadius(0, y * M, 0, SCREW_D / 2 * M)
m.SketchManager.InsertSketch(True)
f = m.FeatureManager.FeatureCut4(False, False, False, 1, 1, 0.01, 0.01, False, False, False, False, 0, 0,
                                 False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
assert f is not None; f.Name = "Wall screw holes"
save(m, "pipe_saddle")
m = new()
boss(m, "Wall", 0, WALL_PLATE[3], rects=[(WALL - WALL_PLATE[0], WALL_PLATE[1], WALL, WALL_PLATE[2])])
save(m, "wall_reference")
sw.CloseAllDocuments(True)

"""Build mechanical/motor_16HS2405L20.SLDPRT: the feeder's stepper, ACT Motor 16HS2405L20
(NEMA 16, 1.8 deg, 0.48 A; label photo docs/photos/20261114_194649.jpg). Run on the SolidWorks PC
through the solidworks-mcp run_python tool (it provides sw, get, nothing, byref_int).

Measured by the user (2026-11-14): body 39.2 x 39.2 square, 20 high; shaft dia 5, 17.5 long, round
(no flat); pilot boss dia 22 round the shaft; mounting holes 30.7 centre to centre.
Assumed (NEMA 16 standard, not measured): pilot boss 2.0 high, shaft length counted from the mount
face, the mounting holes M3 threads, 4.5 deep.

Axes: shaft along +Y, origin on the shaft axis in the mount face (Y 0); body Y -20..0.
"""
M = 0.001
PATH = r"C:\hw\cat-feeder\mechanical\motor_16HS2405L20.SLDPRT"
BODY, BODY_H = 39.2, 20.0
PILOT_D, PILOT_H = 22.0, 2.0
SHAFT_D, SHAFT_L = 5.0, 17.5
HOLE_PITCH, HOLE_D, HOLE_DEPTH = 30.7, 2.5, 4.5        # M3 tap drill

model = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
sm, fm, ext = model.SketchManager, model.FeatureManager, model.Extension
sm.AddToDB = True


def sketch(rects=(), circles=()):       # Top Plane: sketch (x, y) = model (X, -Z)
    model.ClearSelection2(True)
    assert ext.SelectByID2("Top Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm.InsertSketch(True)
    for x0, z0, x1, z1 in rects:
        sm.CreateCornerRectangle(x0 * M, -z0 * M, 0, x1 * M, -z1 * M, 0)
    for x, z, d in circles:
        sm.CreateCircleByRadius(x * M, -z * M, 0, d / 2 * M)
    sm.InsertSketch(True)


def boss(name, h, down=False, **kw):    # from Y 0: up by h, or down
    sketch(**kw)
    f = fm.FeatureExtrusion3(True, False, down, 0, 0, h * M, 0, False, False, False, False, 0, 0,
                             False, False, False, False, True, True, True, 0, 0, False)
    f.Name = name


def cut(name, depth, **kw):             # from Y 0 down
    sketch(**kw)
    f = fm.FeatureCut4(True, False, False, 0, 0, depth * M, 0, False, False, False, False, 0, 0,
                       False, False, False, False, False, True, True, False, False, False,
                       0, 0, False, False)
    f.Name = name


h, p = BODY / 2, HOLE_PITCH / 2
boss("Body", BODY_H, down=True, rects=[(-h, -h, h, h)])
boss("Pilot boss", PILOT_H, circles=[(0, 0, PILOT_D)])
boss("Shaft", SHAFT_L, circles=[(0, 0, SHAFT_D)])
cut("M3 mount threads", HOLE_DEPTH, circles=[(x, z, HOLE_D) for x in (-p, p) for z in (-p, p)])
sm.AddToDB = False
print("box", [round(v * 1000, 2) for v in model.GetPartBox(True)],
      f"expect X +-{h} Y {-BODY_H}..{SHAFT_L} Z +-{h}")
e, w = byref_int(), byref_int()
print("saved:", ext.SaveAs(PATH, 0, 1, nothing(), e, w), e.value)

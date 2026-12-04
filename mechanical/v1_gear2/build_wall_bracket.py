"""Wall brackets for the feeder (user 2026-12-02): one L-shaped part on each cap plate, held by the two M4 back bolts
(X -37, Z +-22), reaching 29 mm past the pipe socket on both sides so the two wall screws of each are driven from the
front. The wall leg is one unbroken plate BEHIND the unit's back face: the unit stands OFF mm off the wall (user: "dont
cut rib, instead offset whole thing off the wall a bit"). Run through the solidworks-mcp run_python tool; builds
wall_bracket_top.SLDPRT and wall_bracket_bottom.SLDPRT in D, in the assembly's coordinates (add at the origin).
Checked in feeder_v1_gear2.SLDASM of C:\\hw\\feeder_try\\v1_full: no interference; nothing in the screwdrivers' lines.
Print: wall face down, no supports. The back bolts need 2 x T = 8 mm more length than without the brackets."""
import os
D = r"C:\hw\feeder_try\v1_full"
M = 0.001
T, OFF, XB, XF, ZE, BZ, BX = 4.0, 4.0, -42.0, -31.5, 62.0, 22.0, -37.0   # leg thickness; stand-off; unit's back face; lying leg's front edge (holder legs start at -31, pipe socket at -31); half length; back bolts
XWALL = XB - OFF
CAPY = 17.44170738985159 + 2.6 + 3.7             # cap plate's outer face: MID_H + disc slot + CAP_T
HW, SCREW_Z, SCREW_H = 31.0, 47.0, 23.0          # wall leg beyond the cap plate; wall screws (4.5 holes): 16 mm outside the socket, 23 from the plate (the lower one's screwdriver passes under the M4 rod's end at Y -40.6)


def build(name, s):                              # s = 1 top, -1 bottom (mirror in Y)
    sw.CloseAllDocuments(True)
    model = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
    ext, sm, fm = model.Extension, model.SketchManager, model.FeatureManager
    sm.AddToDB = True

    def sel(p):
        model.ClearSelection2(True); assert ext.SelectByID2(p, "PLANE", 0, 0, 0, False, 0, nothing(), 0)

    def top_boss(nm, ya, yb, rects):
        sel("Top Plane"); sm.InsertSketch(True)
        for x0, z0, x1, z1 in rects:
            sm.CreateCornerRectangle(x0 * M, -z0 * M, 0, x1 * M, -z1 * M, 0)
        sm.InsertSketch(True)
        f = fm.FeatureExtrusion3(True, False, False, 0, 0, (yb - ya) * M, 0, False, False, False, False, 0, 0,
                                 False, False, False, False, True, True, True, 3, abs(ya) * M, ya < 0)
        assert f is not None, nm; f.Name = nm

    def through(nm, plane, circles):             # Top Plane: (x, z, d) along Y; Right Plane: (z, y, d) along X
        sel(plane); sm.InsertSketch(True)
        for p, q, d in circles:
            sm.CreateCircleByRadius(*((p * M, -q * M) if plane == "Top Plane" else (-p * M, q * M)), 0, d / 2 * M)
        sm.InsertSketch(True)
        f = fm.FeatureCut4(False, False, False, 1, 1, 0.01, 0.01, False, False, False, False, 0, 0,
                           False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)
        assert f is not None, nm; f.Name = nm

    def gusset(nm, za, zb, pts):
        sel("Front Plane"); sm.InsertSketch(True)
        for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
            sm.CreateLine(xa * M, ya * M, 0, xb * M, yb * M, 0)
        sm.InsertSketch(True)
        f = fm.FeatureExtrusion3(True, False, False, 0, 0, (zb - za) * M, 0, False, False, False, False, 0, 0,
                                 False, False, False, False, True, True, True, 3, abs(za) * M, za < 0)
        assert f is not None, nm; f.Name = nm

    y0, y1, y2, yb = s * CAPY, s * (CAPY + T), s * (CAPY + HW), s * (CAPY - 6.0)
    top_boss("Lying leg", min(y0, y1), max(y0, y1), [(XB, -ZE, XF, ZE)])
    top_boss("Wall leg", min(yb, y2), max(yb, y2), [(XWALL, -ZE, XB, ZE)])
    for i, z in enumerate((-ZE, -36.0, 32.0, ZE - 4.0)):
        gusset("Gusset %d" % i, z, z + 4.0, [(XB, y1), (XF, y1), (XB, y1 + s * 10.0)])
    through("Back bolt holes", "Top Plane", [(BX, -BZ, 4.4), (BX, BZ, 4.4)])
    through("Wall screw holes", "Right Plane", [(-SCREW_Z, s * (CAPY + SCREW_H), 4.5), (SCREW_Z, s * (CAPY + SCREW_H), 4.5)])
    model.ForceRebuild3(False)
    assert model.Extension.SaveAs(os.path.join(D, name + ".SLDPRT"), 0, 1, nothing(), byref_int(), byref_int())


build("wall_bracket_top", 1)
build("wall_bracket_bottom", -1)
sw.CloseAllDocuments(True)

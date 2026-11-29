"""studies of the middle gear's holder (idler_holder: the trapezoid plate on four legs), exec in solidworks-mcp
run_python after cwlib.py and cwrun.py. Held on the walls of the four legs' screw pilots (the screws from the deck).
holder_freq(path, tag, say) -> Hz; holder_push(path, tag, say) -> micrometres per newton at the bearing's pocket for
1 N along X, along Z (the gears' forces lie in this plane) and along Y (the bolt's axis)."""
HOLDER_AXIS = (36.0, -76.5)                         # the idler's axis in the part (IDLER_X, -IDLER_Z), V1 and V2 alike


def holder_build(tag, say, script=r"C:\hw\feeder_try\v1\build_feeder_v1.py", **flags):
    import shutil, time
    t0 = time.time()
    sw.CloseAllDocuments(True)
    g = dict(globals()); g.update({"PART": "idler_holder", "OUT_DIR": r"C:\hw\feeder_try\holder"}); g.update(flags); g["print"] = lambda *a, **k: None
    exec(open(script).read(), g)
    sw.CloseAllDocuments(True)
    dst = r"C:\hw\feeder_try\holder\%s.SLDPRT" % tag
    shutil.copyfile(r"C:\hw\feeder_try\holder\idler_holder.SLDPRT", dst)
    e, w = byref_int(), byref_int(); m = sw.OpenDoc6(dst, 1, 1, "", e, w)
    say(tag, "built in %.0f s" % (time.time() - t0), flags, "bodies g:", [round(b.GetMassProperties(1040.0)[5] * 1000, 2) for b in m.GetBodies2(0, True)],
        "box mm", [round(v * 1000, 2) for v in m.GetPartBox(True)])
    m.ShowNamedView2("*Trimetric", 8); m.ViewZoomtofit2(); m.SaveBMP(r"C:\hw\feeder_try\holder\%s_3d.bmp" % tag, 1400, 900)
    return dst


def _holder_faces(m):
    """(the four screw pilots' walls), (the bearing pocket's cylinder), the part's top"""
    allf = [f for b in m.GetBodies2(0, True) for f in list(get(b, "GetFaces"))]
    boxes = [(f, [v * 1000 for v in get(f, "GetBox")]) for f in allf]
    ytop = max(bx[4] for f, bx in boxes)
    legs, pocket = [], []                       # held on the four screw pilots' walls (cylinders along Y under 2 mm radius):
    # the same on every variant. NOT the legs' end faces: a wall between two legs makes one long face of them, and
    # holding that holds the wall's foot too, which no screw does (first try 2026-11-29)
    for f, bx in boxes:
        s = get(f, "GetSurface")
        if not get(s, "IsCylinder"): continue
        c = list(get(s, "CylinderParams"))
        if abs(c[4]) > 0.99 and math.hypot(c[0] * 1000 - HOLDER_AXIS[0], c[2] * 1000 - HOLDER_AXIS[1]) < 0.01 and 7.9 < c[6] * 1000 < 8.3:
            pocket.append(f)
        elif abs(c[4]) > 0.99 and c[6] * 1000 < 2.0:
            legs.append(f)
    return legs, pocket, ytop


def _holder_hold(m, st, say, tag):
    som = get(st, "SolidManager"); comp = som.GetComponentAt(0, byref_int()); body = comp.GetSolidBodyAt(0, byref_int())
    body.SetLibraryMaterial(MAT, "ABS")
    legs, pocket, ytop = _holder_faces(m)
    lrm = get(st, "LoadsAndRestraintsManager")
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, legs)
    e = byref_int(); lrm.AddRestraint(0, arr, win32com.client.VARIANT(pythoncom.VT_DISPATCH, None), e)
    say(tag, "held on", len(legs), "screw pilot walls, err", e.value, "; pocket faces", len(pocket))
    assert len(legs) == 4 and len(pocket) >= 1
    return lrm, pocket


def holder_freq(path, tag, say):
    m = _open(path); doc, sm = study_manager()
    st = _new_study(sm, "legs", 1)
    _holder_hold(m, st, say, tag)
    fo = get(st, "FrequencyStudyOptions"); fo.NoOfFrequencies = 6
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, 2.5, 0.125), "nodes", get(mesh, "NodeCount"))
    say(tag, "run rc", get(st, "RunAnalysis"))
    res = get(st, "Results"); e = byref_int(); f = list(res.GetResonantFrequencies(e))
    hz = [round(f[i * 4 + 2], 1) for i in range(len(f) // 4)]
    say(tag, "Hz", hz)
    # what moves in each mode: the bearing pocket's mean movement along X, Y, Z against the largest movement anywhere
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    near = [i for i in range(nn) if math.hypot(nd[i * 4 + 1] * 1000 - HOLDER_AXIS[0], nd[i * 4 + 3] * 1000 - HOLDER_AXIS[1]) <= 9.0]
    for mode in range(1, min(4, len(hz)) + 1):
        e = byref_int(); d = list(res.GetTranslationalDisplacement(mode, nothing(), 2, e))
        big = max(range(nn), key=lambda i: abs(d[i * 5 + 4]))
        mx = abs(d[big * 5 + 4]) or 1
        say(tag, "mode %d %.1f Hz: pocket moves X %.2f Y %.2f Z %.2f of the largest (at X Y Z %s)" % (
            mode, hz[mode - 1], *(sum(d[i * 5 + k] for i in near) / len(near) / mx for k in (1, 2, 3)),
            [round(nd[big * 4 + k] * 1000) for k in (1, 2, 3)]))
    m.Save3(1, byref_int(), byref_int())
    return hz


def holder_push(path, tag, say, newton=1.0):
    out = {}
    for axis, comp in (("X", (True, False, False)), ("Z", (False, True, False)), ("Y", (False, False, True))):
        m = _open(path); doc, sm = study_manager()
        st = _new_study(sm, "push" + axis, 0)
        lrm, pocket = _holder_hold(m, st, say, tag)
        arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, pocket)
        e = byref_int(); fo = lrm.AddForce(0, arr, m.FeatureByName("Top Plane"), e)
        get(fo, "ForceBeginEdit"); fo.Unit = 0
        fo.SetForceComponentValues(comp[0], comp[1], comp[2], float(newton) * comp[0], float(newton) * comp[1], float(newton) * comp[2])
        get(fo, "ForceEndEdit")
        mesh = get(st, "Mesh")
        st.CreateMesh(0, 2.5, 0.125)
        rc = get(st, "RunAnalysis")
        res = get(st, "Results"); e = byref_int(); d = list(res.GetTranslationalDisplacement(1, nothing(), 2, e))
        nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
        near = [i for i in range(nn) if math.hypot(nd[i * 4 + 1] * 1000 - HOLDER_AXIS[0], nd[i * 4 + 3] * 1000 - HOLDER_AXIS[1]) <= 9.0]
        u = [sum(d[i * 5 + k] for i in near) / len(near) * 1e6 / newton for k in (1, 2, 3)]
        out[axis] = math.sqrt(sum(v * v for v in u))
        say(tag, "PUSH along %s (run rc %s): pocket moves um/N X %.2f Y %.2f Z %.2f, total %.2f" % (axis, rc, u[0], u[1], u[2], out[axis]))
        m.Save3(1, byref_int(), byref_int())
    return out

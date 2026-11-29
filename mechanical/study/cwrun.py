"""frequency study of one part held inside the chamber's bore (exec in solidworks-mcp run_python after cwlib.py):
fixed_study(path, tag, log) -> list of Hz. Fixed: every planar face at Y = top (the parting face, normal +Y) whose
box lies within R mm of the pipe axis (the chamber wall's top, the tie blocks, the flange beside it)."""
import math, os, time, pythoncom, win32com.client
MAT = r"C:\SOLIDW~4\SOLIDW~1\lang\english\sldmaterials\solidworks materials.sldmat"
FR = r"C:\hw\feeder_try\study\frames"

def top_faces(m, R, cyl=False):
    part = m
    bodies = part.GetBodies2(0, True)
    faces, ytop = [], None
    allf = []
    for b in bodies:
        allf.extend(list(get(b, "GetFaces")))      # a zero-argument member: read as a property (late binding)
    boxes = [(f, get(f, "GetBox")) for f in allf]
    ytop = max(bx[4] for f, bx in boxes)
    # held at the chamber only: every face that lies inside the chamber wall's outline and stands at least 5 mm tall
    # (the bore the pipe sits in, the blocks inside it). NOT the parting face: SolidWorks makes one face of the
    # chamber's top, the flange, the motor walls' tops and a new rib's top, and holding that holds the ribs themselves
    # (2026-11-28: 175 -> 357 Hz that way, not a result)
    # 2026-11-28, later: that rule also took the ends of ribs and honeycomb walls that reach the chamber (18 faces on
    # the first decks, 20 with the root ribs, 30 with the honeycomb's frames: the solver then refused, RunAnalysis 19).
    # cyl=True: only the cylinders round the pipe axis (the bore and the wall's outside), the same on every variant
    for f, bx in boxes:
        if cyl:
            s = get(f, "GetSurface")
            if not get(s, "IsCylinder"): continue
            c = list(get(s, "CylinderParams"))
            if abs(c[4]) > 0.99 and math.hypot(c[0], c[2]) < 1e-4 and c[6] * 1000 <= R:
                faces.append((f, round(c[6] * 1000, 1), round(bx[1] * 1000, 1), round((bx[4] - bx[1]) * 1000, 1)))
        elif max(abs(bx[0]), abs(bx[3]), abs(bx[2]), abs(bx[5])) * 1000 <= R and (bx[4] - bx[1]) * 1000 >= 5.0:
            faces.append((f, round((bx[0] + bx[3]) * 500, 1), round((bx[2] + bx[5]) * 500, 1), round((bx[4] - bx[1]) * 1000, 1)))
    return faces, ytop * 1000

def fixed_study(path, tag, say, R=26.5, frames=True, name="bore", cyl=False):
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int()
    m = sw.OpenDoc6(path, 1, 1, "", e, w)
    if sw.GetAddInObject("SldWorks.Simulation") is None: sw.LoadAddIn(CW_DLL)
    doc, sm = study_manager()
    e = byref_int(); st = sm.CreateNewStudy3(name, 1, 0, e)
    if st is None:
        st = [sm.GetStudy(i) for i in range(get(sm, "StudyCount")) if get(sm.GetStudy(i), "Name") == name][0]
    som = get(st, "SolidManager"); comp = som.GetComponentAt(0, byref_int()); body = comp.GetSolidBodyAt(0, byref_int())
    body.SetLibraryMaterial(MAT, "ABS")
    faces, ytop = top_faces(m, R, cyl)
    say(tag, "fixed:", sorted(set((a, c) for f, a, b, c in faces)))
    say(tag, "%d faces fixed inside the chamber (R %.1f)" % (len(faces), R))
    lrm = get(st, "LoadsAndRestraintsManager")
    # the faces as an array of VARIANTs and the absent reference geometry as a Nothing VARIANT: a dispatch array or
    # None / nothing() ended in "Type mismatch" / "The server threw an exception"
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, [f for f, a, b, c in faces])
    e = byref_int(); r = lrm.AddRestraint(0, arr, win32com.client.VARIANT(pythoncom.VT_DISPATCH, None), e)
    say(tag, "AddRestraint err", e.value, r is not None)
    fo = get(st, "FrequencyStudyOptions"); fo.NoOfFrequencies = 10
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, 4.078, 0.204), "nodes", get(mesh, "NodeCount"))
    rc = get(st, "RunAnalysis"); say(tag, "run rc", rc)
    res = get(st, "Results"); e = byref_int(); f = list(res.GetResonantFrequencies(e))
    hz = [round(f[i * 4 + 2], 1) for i in range(len(f) // 4)]
    say(tag, "Hz", hz)
    # the plate's out-of-plane movement, 10 mm cells, scaled to +-9, modes 1..3
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    for mode in (1, 2, 3):
        e = byref_int(); d = list(res.GetTranslationalDisplacement(mode, nothing(), 0, e))
        cells = {}
        for i in range(nn):
            x, y, z = nd[i * 4 + 1] * 1000, nd[i * 4 + 2] * 1000, nd[i * 4 + 3] * 1000
            if y > 4.2: continue
            a = cells.setdefault((int(math.floor(x / 10.0)), int(math.floor(z / 10.0))), [0.0, 0]); a[0] += d[i * 5 + 2]; a[1] += 1
        v = {k: a[0] / a[1] for k, a in cells.items()}; mx = max(abs(q) for q in v.values()) or 1
        xs = sorted(set(k[0] for k in v)); zs = sorted(set(k[1] for k in v))
        say(tag, "mode %d %.1f Hz: plate UY +-9, columns X %d..%d mm, rows Z" % (mode, hz[mode - 1], xs[0] * 10, xs[-1] * 10 + 10))
        for z in zs:
            say("%5d" % (z * 10) + "".join(("%3d" % round(9 * v[(x, z)] / mx)) if (x, z) in v else "  ." for x in xs))
    if frames:
        m.ShowNamedView2("*Dimetric", -1); m.ViewZoomtofit2()
        for mode in (1, 2, 3):
            e = byref_int(); p = res.GetPlot("Amplitude%d" % mode, e)
            for k in range(12):
                s = 0.002 * math.sin(2 * math.pi * k / 12)
                if abs(s) < 1e-6: s = 1e-6
                p.ShowDeformedPlot(True, 2, s, True); get(p, "ActivatePlot"); m.GraphicsRedraw2()
                m.SaveBMP(os.path.join(FR, "%s_m%d_%02d.bmp" % (tag, mode, k)), 900, 640)
    return hz


def build(tag, say, **flags):
    """mid_lower from the model script with the flags (NEW_RIBS, HONEYCOMB), copied to study\\<tag>.SLDPRT"""
    import shutil, time
    t0 = time.time()
    sw.CloseAllDocuments(True)
    g = dict(globals()); g.update({"PART": "mid_lower", "OUT_DIR": r"C:\hw\feeder_try"}); g.update(flags); g["print"] = lambda *a, **k: None
    exec(open(r"C:\hw\feeder_try\build_feeder.py").read(), g)
    sw.CloseAllDocuments(True)
    dst = r"C:\hw\feeder_try\study\%s.SLDPRT" % tag
    shutil.copyfile(r"C:\hw\feeder_try\mid_lower.SLDPRT", dst)
    say(tag, "built in %.0f s" % (time.time() - t0), flags)
    return dst


def _open(path):
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int()
    m = sw.OpenDoc6(path, 1, 1, "", e, w)
    if sw.GetAddInObject("SldWorks.Simulation") is None: sw.LoadAddIn(CW_DLL)
    return m


def _new_study(sm, name, kind, sub=0):
    e = byref_int(); st = sm.CreateNewStudy3(name, kind, sub, e)
    if st is None:                                 # the name is taken: delete and make it again
        sm.DeleteStudy(name); e = byref_int(); st = sm.CreateNewStudy3(name, kind, sub, e)
    return st


def _hold_and_push(m, st, say, tag, R, newton):
    """ABS, held on the chamber's cylinders, `newton` N along +Y (normal to the Top Plane) on ONE face: the straight
    2 x 4 mm flat on the chamber side of the motor's pilot slot (the stepper's boss sits in that slot; the slot is a
    polygon of flats, no cylinder), the same face on every variant"""
    som = get(st, "SolidManager"); comp = som.GetComponentAt(0, byref_int()); body = comp.GetSolidBodyAt(0, byref_int())
    body.SetLibraryMaterial(MAT, "ABS")
    faces, ytop = top_faces(m, R, True)
    lrm = get(st, "LoadsAndRestraintsManager")
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, [f for f, a, b, c in faces])
    e = byref_int(); lrm.AddRestraint(0, arr, win32com.client.VARIANT(pythoncom.VT_DISPATCH, None), e)
    say(tag, "held on", len(faces), "cylinder faces, err", e.value)
    cand = []
    for b in m.GetBodies2(0, True):
        for f in list(get(b, "GetFaces")):
            bx = [v * 1000 for v in get(f, "GetBox")]
            if bx[0] >= PUSH_X - 14 and bx[3] <= PUSH_X + 14 and bx[2] >= PUSH_Z - 12.5 and bx[5] <= PUSH_Z + 12.5 and bx[1] <= 0.01 and bx[4] >= 3.99 and abs(bx[5] - bx[2]) < 0.05 and bx[3] - bx[0] > 1.0:
                cand.append((bx[5], f, [round(v, 1) for v in bx]))
    cand.sort(key=lambda c: c[0])
    say(tag, "push face", cand[-1][2], "of", len(cand))
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, [cand[-1][1]])
    e = byref_int(); fo = lrm.AddForce(0, arr, m.FeatureByName("Top Plane"), e)
    say(tag, "AddForce err", e.value, fo is not None)
    get(fo, "ForceBeginEdit"); fo.Unit = 0        # zero-argument members: read as properties (late binding)
    fo.SetForceComponentValues(False, False, True, 0.0, 0.0, float(newton))
    say(tag, "ForceEndEdit", get(fo, "ForceEndEdit"))
    return fo


PUSH_X, PUSH_Z = -9.0, -76.5                        # the stepper's axis (PINION_X, -PINION_Z)


def _plate(mesh, d, n_per=5):
    """node movements -> (uy at the motor's seat: mean within 14 mm of its axis on the deck, largest |u| and where)"""
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    seat, big = [], (0.0, None)
    for i in range(nn):
        x, y, z = nd[i * 4 + 1] * 1000, nd[i * 4 + 2] * 1000, nd[i * 4 + 3] * 1000
        u = d[i * n_per + 4]
        if abs(u) > big[0]: big = (abs(u), (round(x), round(y), round(z)))
        if y <= 4.2 and math.hypot(x - PUSH_X, z - PUSH_Z) <= 14.0: seat.append(d[i * n_per + 2])
    return sum(seat) / len(seat), big


def push_study(path, tag, say, R=26.5, newton=1.0):
    """static push: micrometres per newton at the motor's seat"""
    m = _open(path); doc, sm = study_manager()
    st = _new_study(sm, "push", 0)
    _hold_and_push(m, st, say, tag, R, newton)
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, 4.078, 0.204), "nodes", get(mesh, "NodeCount"))
    say(tag, "run rc", get(st, "RunAnalysis"))
    res = get(st, "Results"); e = byref_int(); d = list(res.GetTranslationalDisplacement(1, nothing(), 2, e))   # units 2 = metres (0 = mm)
    seat, big = _plate(mesh, d)
    say(tag, "STATIC um/N: seat %.2f, largest %.2f at X Y Z %s" % (seat * 1e6 / newton, big[0] * 1e6 / newton, big[1]))
    m.Save3(1, byref_int(), byref_int())
    return seat * 1e6 / newton, big[0] * 1e6 / newton


def shake_study(path, tag, say, R=26.5, newton=1.0, f0=50.0, f1=700.0, zeta=0.02, modes=12):
    """harmonic study: `newton` N at the motor's seat at every frequency f0..f1 Hz, modal damping zeta (ASSUMED);
    the movement of three points over the frequency"""
    m = _open(path); doc, sm = study_manager()
    st = _new_study(sm, "shake", 8, 1)              # 8 linear dynamic, sub-option 1 harmonic
    say(tag, "study", st is not None, "subtype", get(st, "DynamicAnalysisSubType"))
    _hold_and_push(m, st, say, tag, R, newton)
    do = get(st, "DynamicStudyOptions")
    say(tag, "modes", do.SetFrequencyOption2(0, float(modes)))
    do.HarmonicFrequencyUnits = 1; do.HarmonicFrequencyLowerLimit = f0; do.HarmonicFrequencyUpperLimit = f1; do.HarmonicNoOfPoints = 30
    say(tag, "harmonic options", [get(do, k) for k in ("HarmonicFrequencyUnits", "HarmonicFrequencyLowerLimit", "HarmonicFrequencyUpperLimit", "HarmonicNoOfPoints")])
    # damping MUST be defined or the solver stops with a popup "damping is not defined" (2026-11-28). Modal ratios:
    # SetDampingRatios returned 4 for a double array, 0 for a VARIANT array, but nothing read back either way;
    # Rayleigh reads back. alpha, beta for the ratio zeta at 150 and 400 Hz (about 10 % less between them)
    w1, w2 = 2 * math.pi * 150.0, 2 * math.pi * 400.0
    dmp = get(st, "DampingOptions"); dmp.DampingType = 1
    dmp.SetRayleighDampingCoefficients(2 * zeta * w1 * w2 / (w1 + w2), 2 * zeta / (w1 + w2))
    a, b = out_double(), out_double(); dmp.GetRayleighDampingCoefficients(a, b)
    say(tag, "damping Rayleigh, read back:", get(dmp, "DampingType"), a.value, b.value)
    assert get(dmp, "DampingType") == 1 and a.value > 0 and b.value > 0, "damping not set"
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, 4.078, 0.204), "nodes", get(mesh, "NodeCount"))
    say(tag, "run rc", get(st, "RunAnalysis"))
    res = get(st, "Results")
    n = get(res, "GetMaximumAvailableSteps"); say(tag, "steps", n)
    e = byref_int(); fr = list(res.GetTimeOrFrequencyAtEachStep2(False, e)); say(tag, "freq err", e.value, len(fr), [round(v, 1) for v in fr[:6]])
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    curves = {}
    pts = {"seat": (PUSH_X + 16.0, PUSH_Z), "corner": (80.0, -95.0), "tongue": (98.0, 0.0)}
    for name, (px, pz) in pts.items():
        best = min((math.hypot(nd[i * 4 + 1] * 1000 - px, nd[i * 4 + 3] * 1000 - pz) + 100 * abs(nd[i * 4 + 2] * 1000), int(nd[i * 4])) for i in range(nn))
        e = byref_int(); a = list(res.GetDisplacementComponentForAllStepsAtNode(1, best[1], nothing(), 2, e))
        # the answer is [step, Hz, value] per step
        hz, um = [a[i * 3 + 1] for i in range(len(a) // 3)], [abs(a[i * 3 + 2]) * 1e6 for i in range(len(a) // 3)]
        curves[name] = (hz, um)
        peaks = [(round(hz[i], 1), round(um[i], 1)) for i in range(1, len(um) - 1) if um[i] > um[i - 1] and um[i] >= um[i + 1]]
        say(tag, "SHAKE", name, "um/N at %.0f Hz: %.2f; peaks (Hz, um/N): %s; largest %.1f" % (hz[0], um[0], peaks, max(um)))
    with open(r"C:\hw\feeder_try\study\shake_%s.csv" % tag, "w") as fcsv:
        fcsv.write("Hz," + ",".join("%s_um_per_N" % k for k in curves) + "\n")
        hz = curves["seat"][0]
        for i in range(len(hz)):
            fcsv.write("%.2f," % hz[i] + ",".join("%.4f" % curves[k][1][i] for k in curves) + "\n")
    m.Save3(1, byref_int(), byref_int())

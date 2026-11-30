"""studies of the DRIVE as assembled (user 2026-11-29: "maybe we need to analyze assembly as well? with motor and
shafts?", "first assemble original and then assemble fixed base. and we need to see imrovement in vibrations"):
the base (mid_lower) with the stepper (the pinion's 2.8 g added to it), the middle gear on its two bearings and spacers and the trapezoid
holder; exec in solidworks-mcp run_python after cwlib.py and cwrun.py.
asm_prepare(tag, base, holder, say) makes C:\\hw\\feeder_try\\drive_<tag>\\drive.SLDASM: a copy of the V1 assembly with
its own copies of the kept parts (the base and the holder from the given files), every other component suppressed.
asm_freq(tag, say) -> Hz; asm_shake(tag, say) writes shake_drive_<tag>.csv.
Held on the base's chamber cylinders as the part studies; touching faces bonded (the study's global contact); prints
ABS, bearings steel, the stepper one solid with the density that gives MOTOR_G (103 g, weighed by the user).
Shaken with 1 N along the pipe axis (the base's normal) on the stepper's back face.
The WHOLE feeder's fixed structure (user 2026-11-29: "ok measure whole assembly then"): asm_prepare(..., keep=KEEP_WHOLE,
board=True) adds the upper half, the battery tray with the cell and its clip, the vibrator and the controller board
as one plate (board_plate, made here: Altium's board has 500 bodies). Weights of the cell, the board and the vibrator
are ASSUMED (WHOLE_G). Left out: the two discs and the coupling on their bearings (they turn; the discs touch nothing in
the model), caps, spacers, pipes (the fixture stays the chamber, to compare), sensor boards, plug, wires, bolts.
The upper half is bonded to the base over their whole touching face; the real one is held by screws: stiffer than real.
The whole unit with the upper part run out over the whole base (build_feeder_v1.py UPPER_FULL, built in
C:\\hw\\feeder_try\\v1_full with two cells): set V1_DIR and ASM_SRC to that folder before asm_prepare (whole_run.py
V1_OVERRIDE). The four M4 rods are steel bodies with their nuts (rod_m4), the nuts' faces bonded to the upper deck
and to the holder's plate; "tightened" means here: every face where the two halves, the holder and the nuts touch is
bonded (the joint fully closed). No preload force is in a frequency study, and none is needed for that."""
ASM_SRC = r"C:\hw\feeder_try\v1\feeder_v1_gear2.SLDASM"
V1_DIR = r"C:\hw\feeder_try\v1"
KEEP = ("mid_lower", "motor_16HS2405L20", "pinion", "idler", "idler_spacer", "idler_spacer_outer", "idler_holder", "bearing_625")
AXIS = (36.0, -76.5)                                # the middle gear's axis (plan X, Z)
MOTOR_G = 103.0
PINION_G = 2.8  # the pinion is NOT a body of the study: in the model it touches nothing (clearance on the shaft), a free body, and
                # the solver stopped with "matrices not positive definite" behind a message box of dstar.exe that SolidWorks'
                # call waits on for ever (2026-11-29; C:\hw\feeder_try\dstar_ok.py presses it). Its weight rides on the stepper.
SOLVER = 7      # swsSolverTypeINTEL (direct sparse); the two drive assemblies were solved with it (26-31 s per frequency run).
                # Not the cure of the 100 min stall of 2026-11-29: that was the free pinion (above), on this solver too.
KEEP_WHOLE = KEEP + ("mid_upper", "battery_tray", "battery", "battery_clip", "vibrator", "rod_m4")
WHOLE_G = {"battery": 20.0, "board_plate": 12.0, "vibrator": 12.0}   # ASSUMED, none weighed: 1000 mAh pouch cell; the board with its parts; a 29 x 6.3 disc motor
BOARD_E = 22e9                                      # FR4, Pa (ASSUMED)
SPOTS = {"motor": (-9.0, -76.5, 19.0), "middle gear's axis": (36.0, -76.5, 9.0), "far corner": (80.0, -95.0, 8.0), "tongue's end": (98.0, 0.0, 8.0)}
POINTS = {"seat": (7.0, -76.5), "corner": (80.0, -95.0), "tongue": (98.0, 0.0)}      # on the base's bed face, as the part studies


def _base(name):
    return name.rsplit("-", 1)[0]


def _asm_path(tag):
    return r"C:\hw\feeder_try\drive_%s\drive.SLDASM" % tag


def _board_plate(a, d, say, tag):
    """the controller board as one plate where Altium's board (pcb_real) lies: its largest body's box"""
    c = [c for c in a.GetComponents(True) if _base(get(c, "Name2")) == "pcb_real"][0]
    b = max(c.GetBodies2(0), key=lambda b: b.GetMassProperties(1000.0)[3])
    bx = list(get(b, "GetBodyBox")); t = list(c.Transform2.ArrayData)
    pts = [[sum(q[k] * t[k * 3 + i] for k in range(3)) + t[9 + i] for i in range(3)] for q in (bx[0:3], bx[3:6])]
    lo = [min(pts[0][i], pts[1][i]) for i in range(3)]; hi = [max(pts[0][i], pts[1][i]) for i in range(3)]
    say(tag, "board plate box mm", [round(v * 1000, 2) for v in lo + hi])
    c.SetSuppression2(0)
    path = os.path.join(d, "board_plate.SLDPRT")
    p = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
    assert p.Extension.SelectByID2("Top Plane", "PLANE", 0, 0, 0, False, 0, nothing(), 0)
    sm = get(p, "SketchManager"); sm.InsertSketch(True); sm.AddToDB = True
    lx, ly, lz = [hi[i] - lo[i] for i in range(3)]
    sm.CreateCornerRectangle(-lx / 2, -lz / 2, 0, lx / 2, lz / 2, 0); sm.AddToDB = False
    f = get(p, "FeatureManager").FeatureExtrusion3(True, False, False, 0, 0, ly, 0, False, False, False, False, 0, 0, False, False, False, False, True, True, True, 0, 0, False)
    assert f is not None, "board plate not extruded"
    e, w = byref_int(), byref_int(); say(tag, "board plate saved", p.Extension.SaveAs(path, 0, 1, nothing(), e, w), e.value)
    title = get(p, "GetTitle"); sw.ActivateDoc3(os.path.basename(get(a, "GetPathName")), False, 0, byref_int())
    mid = [(lo[i] + hi[i]) / 2 for i in range(3)]
    n = a.AddComponent5(path, 0, "", False, "", mid[0], mid[1], mid[2])   # the part must be open in SolidWorks: None otherwise
    sw.CloseDoc(title)
    assert n is not None, "board plate not added"
    nb = [round(v * 1000, 2) for v in n.GetBox(False, False)]
    say(tag, "board plate in the assembly, box mm", nb)
    assert max(abs(nb[i] - (lo + hi)[i] * 1000) for i in range(6)) < 0.05, "board plate not where the board is"


def asm_prepare(tag, base, holder, say, keep=KEEP, board=False):
    import shutil
    sw.CloseAllDocuments(True)
    d = os.path.dirname(_asm_path(tag)); os.makedirs(d, exist_ok=True)
    for n in keep:
        shutil.copyfile({"mid_lower": base, "idler_holder": holder}.get(n, os.path.join(V1_DIR, n + ".SLDPRT")), os.path.join(d, n + ".SLDPRT"))
    shutil.copyfile(ASM_SRC, _asm_path(tag))
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(_asm_path(tag), 2, 1, "", e, w)
    kept = []
    for c in a.GetComponents(True):
        n = get(c, "Name2"); t = list(c.Transform2.ArrayData)
        x, z = t[9] * 1000, t[11] * 1000
        kp = get(c, "GetSuppression2") != 0 and _base(n) in keep and (     # a part suppressed in the source assembly (the clip, with the full upper part) stays out
            _base(n) != "bearing_625" or math.hypot(x - AXIS[0], z - AXIS[1]) < 1.0)
        if kp: kept.append((n, get(c, "GetPathName"), round(x, 1), round(t[10] * 1000, 1), round(z, 1)))
        elif not (board and _base(n) == "pcb_real"): c.SetSuppression2(0)
    if board: _board_plate(a, d, say, tag)
    get(a, "EditRebuild3")
    for k in kept: say(tag, "kept", k)
    stray = [k for k in kept if not k[1].lower().startswith(d.lower())]
    assert not stray, "kept parts not this folder's copies: %s" % stray
    say(tag, "g per kept part (ABS 1.04):", {get(c, "Name2"): [round(b.GetMassProperties(1040.0)[5] * 1000, 1) for b in c.GetBodies2(0)]
                                             for c in a.GetComponents(True) if get(c, "GetSuppression2") != 0 and _base(get(c, "Name2")) in ("mid_lower", "idler_holder", "idler", "pinion")})
    say(tag, "saved", a.Save3(1, byref_int(), byref_int()))


def _asm_setup(tag, st, a, say):
    """materials, the stepper's weight, the fixture; -> (loads manager, the base's bed face Y in mm, the stepper's back face)"""
    som = get(st, "SolidManager"); seen = set()
    weights = {"motor_16HS2405L20": MOTOR_G + PINION_G}
    if any(_base(get(c, "Name2")) == "mid_upper" and get(c, "GetSuppression2") != 0 for c in a.GetComponents(True)): weights.update(WHOLE_G)
    for i in range(get(som, "ComponentCount")):
        comp = som.GetComponentAt(i, byref_int()); n = get(comp, "ComponentName")
        key = _base(n.replace("\\", "/").split("/")[-1]); grams = weights.get(key)
        mat = "1060 Alloy" if key in ("motor_16HS2405L20", "vibrator") else "Plain Carbon Steel" if ("bearing" in n or key == "rod_m4") else "ABS"
        for j in range(get(comp, "SolidBodyCount")):
            b = comp.GetSolidBodyAt(j, byref_int())
            ok = b.SetLibraryMaterial(MAT, mat)
            if grams is not None:
                vol = sum(x.GetMassProperties(1000.0)[3] for c in a.GetComponents(True) if _base(get(c, "Name2")) == key and get(c, "GetSuppression2") != 0 for x in c.GetBodies2(0))
                count = sum(1 for c in a.GetComponents(True) if _base(get(c, "Name2")) == key and get(c, "GetSuppression2") != 0)
                m = get(b, "GetSolidBodyMaterial"); dens = grams * count / 1000.0 / vol        # the weight is each piece's (two cells: 2 x)
                r1 = m.SetPropertyByName("DENS", dens, 0)
                if key == "board_plate": r1 = (r1, m.SetPropertyByName("EX", BOARD_E, 0))
                r2 = b.SetSolidBodyMaterial(m); seen.add(key)
                back = get(b, "GetSolidBodyMaterial").GetPropertyByName(0, "DENS", out_bool())
                say(tag, "%s: volume %.2f cm3 -> density %.0f kg/m3 for %.1f g each; set %s apply %s read back %s" % (key, vol * 1e6, dens, grams, r1, r2, back))
                assert abs(float(back) - dens) < 1.0, "the density of %s did not take" % key
                if key == "board_plate":
                    ex = float(get(b, "GetSolidBodyMaterial").GetPropertyByName(0, "EX", out_bool())); say(tag, "board plate EX read back", ex)
                    assert abs(ex - BOARD_E) < 1e6, "the board's stiffness did not take"
            else:
                say(tag, "material", n, mat, ok)
    assert seen == set(weights), "weights not applied: %s" % (set(weights) - seen)
    comps = {_base(get(c, "Name2")): c for c in a.GetComponents(True) if get(c, "GetSuppression2") != 0}
    faces = []
    for b in comps["mid_lower"].GetBodies2(0):
        for f in list(get(b, "GetFaces")):
            s = get(f, "GetSurface")
            if not get(s, "IsCylinder"): continue
            c = list(get(s, "CylinderParams"))
            if abs(c[4]) > 0.99 and math.hypot(c[0], c[2]) < 1e-4 and c[6] * 1000 <= 26.5: faces.append(f)
    lrm = get(st, "LoadsAndRestraintsManager")
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, faces)
    e = byref_int(); lrm.AddRestraint(0, arr, win32com.client.VARIANT(pythoncom.VT_DISPATCH, None), e)
    say(tag, "held on", len(faces), "chamber cylinder faces, err", e.value)
    flat = []                                       # the stepper's back face: its largest flat face square to the shaft
    for b in comps["motor_16HS2405L20"].GetBodies2(0):
        for f in list(get(b, "GetFaces")):
            s = get(f, "GetSurface")
            if get(s, "IsPlane") and abs(list(get(s, "PlaneParams"))[1]) > 0.99: flat.append((get(f, "GetArea"), f))
    flat.sort(key=lambda q: q[0])
    y0 = list(comps["mid_lower"].Transform2.ArrayData)[10] * 1000
    say(tag, "stepper's back face %.0f mm2 of %d flat faces; the base's bed face at assembly Y %.2f" % (flat[-1][0] * 1e6, len(flat), y0))
    return lrm, y0, flat[-1][1]


def _asm_open(tag):
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(_asm_path(tag), 2, 1, "", e, w)
    for c in a.GetComponents(True):
        if _base(get(c, "Name2")) == "pinion" and get(c, "GetSuppression2") != 0: c.SetSuppression2(0)
    if sw.GetAddInObject("SldWorks.Simulation") is None: sw.LoadAddIn(CW_DLL)
    return a


def asm_freq(tag, say, frames=True, mesh_mm=4.0):
    a = _asm_open(tag); doc, sm = study_manager()
    st = _new_study(sm, "drive", 1)
    _asm_setup(tag, st, a, say)
    fo = get(st, "FrequencyStudyOptions"); fo.NoOfFrequencies = 8
    fo.SolverType = SOLVER; say(tag, "solver type", get(fo, "SolverType"))
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, mesh_mm, mesh_mm / 20), "nodes", get(mesh, "NodeCount"))
    say(tag, "run rc", get(st, "RunAnalysis"))
    res = get(st, "Results"); e = byref_int(); f = list(res.GetResonantFrequencies(e))
    hz = [round(f[i * 4 + 2], 1) for i in range(len(f) // 4)]
    say(tag, "Hz", hz)
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    spots = {k: [i for i in range(nn) if math.hypot(nd[i * 4 + 1] * 1000 - x, nd[i * 4 + 3] * 1000 - z) <= r] for k, (x, z, r) in SPOTS.items()}
    for mode in range(1, min(5, len(hz)) + 1):
        e = byref_int(); d = list(res.GetTranslationalDisplacement(mode, nothing(), 2, e))
        big = max(range(nn), key=lambda i: abs(d[i * 5 + 4])); mx = abs(d[big * 5 + 4]) or 1
        say(tag, "mode %d %.1f Hz, largest at X Y Z %s; share of it:" % (mode, hz[mode - 1], [round(nd[big * 4 + k] * 1000) for k in (1, 2, 3)]),
            {k: round(sum(abs(d[i * 5 + 4]) for i in v) / len(v) / mx, 2) for k, v in spots.items() if v})
    if frames:
        a.ShowNamedView2("*Dimetric", -1); a.ViewZoomtofit2()
        for mode in (1, 2, 3):
            e = byref_int(); p = res.GetPlot("Amplitude%d" % mode, e)
            for k in range(12):
                s = 0.002 * math.sin(2 * math.pi * k / 12)
                if abs(s) < 1e-6: s = 1e-6
                p.ShowDeformedPlot(True, 2, s, True); get(p, "ActivatePlot"); a.GraphicsRedraw2()
                a.SaveBMP(os.path.join(FR, "drive_%s_m%d_%02d.bmp" % (tag, mode, k)), 900, 640)
    a.Save3(1, byref_int(), byref_int())
    return hz


def asm_shake(tag, say, newton=1.0, f0=50.0, f1=700.0, zeta=0.02, modes=12, mesh_mm=4.0):
    a = _asm_open(tag); doc, sm = study_manager()
    st = _new_study(sm, "shake", 8, 1)
    lrm, y0, face = _asm_setup(tag, st, a, say)
    arr = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, [face])
    e = byref_int(); fo = lrm.AddForce(0, arr, a.FeatureByName("Top Plane"), e)
    say(tag, "AddForce err", e.value, fo is not None)
    get(fo, "ForceBeginEdit"); fo.Unit = 0
    fo.SetForceComponentValues(False, False, True, 0.0, 0.0, float(newton))
    say(tag, "ForceEndEdit", get(fo, "ForceEndEdit"))
    do = get(st, "DynamicStudyOptions")
    try: do.SolverType = SOLVER; say(tag, "solver type", get(do, "SolverType"))
    except Exception as ex: say(tag, "solver type not settable on the harmonic study:", str(ex)[:80])
    do.SetFrequencyOption2(0, float(modes))
    do.HarmonicFrequencyUnits = 1; do.HarmonicFrequencyLowerLimit = f0; do.HarmonicFrequencyUpperLimit = f1; do.HarmonicNoOfPoints = 30
    w1, w2 = 2 * math.pi * 150.0, 2 * math.pi * 400.0
    dmp = get(st, "DampingOptions"); dmp.DampingType = 1
    dmp.SetRayleighDampingCoefficients(2 * zeta * w1 * w2 / (w1 + w2), 2 * zeta / (w1 + w2))
    al, be = out_double(), out_double(); dmp.GetRayleighDampingCoefficients(al, be)
    assert get(dmp, "DampingType") == 1 and al.value > 0 and be.value > 0, "damping not set"
    mesh = get(st, "Mesh")
    say(tag, "mesh rc", st.CreateMesh(0, mesh_mm, mesh_mm / 20), "nodes", get(mesh, "NodeCount"))
    say(tag, "run rc", get(st, "RunAnalysis"))
    res = get(st, "Results")
    say(tag, "steps", get(res, "GetMaximumAvailableSteps"))
    nd = list(get(mesh, "GetNodes")); nn = get(mesh, "NodeCount")
    curves = {}
    for name, (px, pz) in POINTS.items():
        best = min((math.hypot(nd[i * 4 + 1] * 1000 - px, nd[i * 4 + 3] * 1000 - pz) + 100 * abs(nd[i * 4 + 2] * 1000 - y0), i) for i in range(nn))
        i = best[1]
        e = byref_int(); q = list(res.GetDisplacementComponentForAllStepsAtNode(1, int(nd[i * 4]), nothing(), 2, e))
        hz, um = [q[k * 3 + 1] for k in range(len(q) // 3)], [abs(q[k * 3 + 2]) * 1e6 / newton for k in range(len(q) // 3)]
        curves[name] = (hz, um)
        peaks = [(round(hz[k], 1), round(um[k], 1)) for k in range(1, len(um) - 1) if um[k] > um[k - 1] and um[k] >= um[k + 1]]
        say(tag, "SHAKE", name, "node at X Y Z %s; um/N at %.0f Hz: %.2f; peaks (Hz, um/N): %s; largest %.1f" % (
            [round(nd[i * 4 + k] * 1000, 1) for k in (1, 2, 3)], hz[0], um[0], peaks, max(um)))
    with open(r"C:\hw\feeder_try\study\shake_drive_%s.csv" % tag, "w") as fcsv:
        fcsv.write("Hz," + ",".join("%s_um_per_N" % k for k in curves) + "\n")
        hz = curves["seat"][0]
        for k in range(len(hz)):
            fcsv.write("%.2f," % hz[k] + ",".join("%.4f" % curves[c][1][k] for c in curves) + "\n")
    a.Save3(1, byref_int(), byref_int())

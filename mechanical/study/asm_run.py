"""studies of the DRIVE as assembled (user 2026-11-29: "maybe we need to analyze assembly as well? with motor and
shafts?", "first assemble original and then assemble fixed base. and we need to see imrovement in vibrations"):
the base (mid_lower) with the stepper, its pinion, the middle gear on its two bearings and spacers and the trapezoid
holder; exec in solidworks-mcp run_python after cwlib.py and cwrun.py.
asm_prepare(tag, base, holder, say) makes C:\\hw\\feeder_try\\drive_<tag>\\drive.SLDASM: a copy of the V1 assembly with
its own copies of the kept parts (the base and the holder from the given files), every other component suppressed.
asm_freq(tag, say) -> Hz; asm_shake(tag, say) writes shake_drive_<tag>.csv.
Held on the base's chamber cylinders as the part studies; touching faces bonded (the study's global contact); prints
ABS, bearings steel, the stepper one solid with the density that gives MOTOR_G (103 g, weighed by the user).
Shaken with 1 N along the pipe axis (the base's normal) on the stepper's back face."""
ASM_SRC = r"C:\hw\feeder_try\v1\feeder_v1_gear2.SLDASM"
V1_DIR = r"C:\hw\feeder_try\v1"
KEEP = ("mid_lower", "motor_16HS2405L20", "pinion", "idler", "idler_spacer", "idler_spacer_outer", "idler_holder", "bearing_625")
AXIS = (36.0, -76.5)                                # the middle gear's axis (plan X, Z)
MOTOR_G = 103.0
SPOTS = {"motor": (-9.0, -76.5, 19.0), "middle gear's axis": (36.0, -76.5, 9.0), "far corner": (80.0, -95.0, 8.0), "tongue's end": (98.0, 0.0, 8.0)}
POINTS = {"seat": (7.0, -76.5), "corner": (80.0, -95.0), "tongue": (98.0, 0.0)}      # on the base's bed face, as the part studies


def _base(name):
    return name.rsplit("-", 1)[0]


def _asm_path(tag):
    return r"C:\hw\feeder_try\drive_%s\drive.SLDASM" % tag


def asm_prepare(tag, base, holder, say):
    import shutil
    sw.CloseAllDocuments(True)
    d = os.path.dirname(_asm_path(tag)); os.makedirs(d, exist_ok=True)
    for n in KEEP:
        shutil.copyfile({"mid_lower": base, "idler_holder": holder}.get(n, os.path.join(V1_DIR, n + ".SLDPRT")), os.path.join(d, n + ".SLDPRT"))
    shutil.copyfile(ASM_SRC, _asm_path(tag))
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(_asm_path(tag), 2, 1, "", e, w)
    kept = []
    for c in a.GetComponents(True):
        n = get(c, "Name2"); t = list(c.Transform2.ArrayData)
        x, z = t[9] * 1000, t[11] * 1000
        keep = _base(n) in KEEP and (_base(n) != "bearing_625" or math.hypot(x - AXIS[0], z - AXIS[1]) < 1.0)
        if keep: kept.append((n, get(c, "GetPathName"), round(x, 1), round(t[10] * 1000, 1), round(z, 1)))
        else: c.SetSuppression2(0)
    get(a, "EditRebuild3")
    for k in kept: say(tag, "kept", k)
    assert all(k[1].lower().startswith(d.lower()) for k in kept), "a kept part is not this folder's copy"
    say(tag, "g per kept part (ABS 1.04):", {get(c, "Name2"): [round(b.GetMassProperties(1040.0)[5] * 1000, 1) for b in c.GetBodies2(0)]
                                             for c in a.GetComponents(True) if get(c, "GetSuppression2") != 0 and _base(get(c, "Name2")) in ("mid_lower", "idler_holder", "idler", "pinion")})
    say(tag, "saved", a.Save3(1, byref_int(), byref_int()))


def _asm_setup(tag, st, a, say):
    """materials, the stepper's weight, the fixture; -> (loads manager, the base's bed face Y in mm, the stepper's back face)"""
    som = get(st, "SolidManager")
    for i in range(get(som, "ComponentCount")):
        comp = som.GetComponentAt(i, byref_int()); n = get(comp, "ComponentName")
        mat = "1060 Alloy" if "motor" in n else "Plain Carbon Steel" if "bearing" in n else "ABS"
        for j in range(get(comp, "SolidBodyCount")):
            b = comp.GetSolidBodyAt(j, byref_int())
            ok = b.SetLibraryMaterial(MAT, mat)
            if "motor" in n:
                vol = sum(x.GetMassProperties(1000.0)[3] for c in a.GetComponents(True) if "motor" in get(c, "Name2") and get(c, "GetSuppression2") != 0 for x in c.GetBodies2(0))
                m = get(b, "GetSolidBodyMaterial"); dens = MOTOR_G / 1000.0 / vol
                r1 = m.SetPropertyByName("DENS", dens, 0); r2 = b.SetSolidBodyMaterial(m)
                back = get(b, "GetSolidBodyMaterial").GetPropertyByName(0, "DENS", out_bool())
                say(tag, "stepper: volume %.2f cm3 -> density %.0f kg/m3 for %.0f g; set %s apply %s read back %s" % (vol * 1e6, dens, MOTOR_G, r1, r2, back))
                assert abs(float(back) - dens) < 1.0, "the stepper's density did not take"
            else:
                say(tag, "material", n, mat, ok)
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
    if sw.GetAddInObject("SldWorks.Simulation") is None: sw.LoadAddIn(CW_DLL)
    return a


def asm_freq(tag, say, frames=True, mesh_mm=4.0):
    a = _asm_open(tag); doc, sm = study_manager()
    st = _new_study(sm, "drive", 1)
    _asm_setup(tag, st, a, say)
    fo = get(st, "FrequencyStudyOptions"); fo.NoOfFrequencies = 8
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

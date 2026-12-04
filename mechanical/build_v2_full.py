"""Version 2 with the full top part, built and assembled from scratch in D (2026-12-02, user: "also change to V2
boards"): every printed part from build_feeder.py (UPPER_FULL), the version 2 boards cut from Altium's STEP
(pcb_real, sensor_emitter, sensor_receiver of C:\\hw\\cat-feeder\\mechanical), the sensor keeper, four M4 rods, two
cells, the wall brackets (v1_gear2/build_wall_bracket.py's parts); then feeder_v2_full.SLDASM placed by assemble.py's
table, and the lists of parts cutting into each other and of parts touching. Run on the SolidWorks PC through
solidworks-mcp run_python as a job (wait=False, timeout 1800) after copying build_feeder.py, assemble.py and this
file into D; log: D\\build.log. STAGES = ("parts", "assembly", "check") may be set to run only some, START_AT = a part of BUILD to go on from it."""
import os, time, traceback, shutil, io, contextlib
SRC, V1, D = r"C:\hw\cat-feeder\mechanical", r"C:\hw\feeder_try\v1_full", r"C:\hw\feeder_try\v2_full"
L = os.path.join(D, "build.log")
STAGES = globals().get("STAGES", ("parts", "assembly", "check"))
BUILD = ["sensor_keeper", "rod_m4", "idler", "idler_spacer", "idler_spacer_outer", "idler_holder", "disc", "disc_plain", "pinion", "coupling",
         "spacer", "axle_spacer", "cap", "bearing", "pipe", "vibrator", "magnet", "battery_tray", "battery", "mid_lower", "mid_upper"]
EXTRA = ["battery", "rod_m4", "rod_m4", "rod_m4", "rod_m4", "sensor_keeper", "wall_bracket_top", "wall_bracket_bottom"]
def say(*a):
    open(L, "a").write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
try:
    if "parts" in STAGES:
        for f in ("pcb_real", "sensor_emitter", "sensor_receiver", "usb_plug", "motor_16HS2405L20"):
            shutil.copyfile(os.path.join(SRC, f + ".SLDPRT"), os.path.join(D, f + ".SLDPRT"))
        for f in os.listdir(SRC):
            if f.endswith(".json"): shutil.copyfile(os.path.join(SRC, f), os.path.join(D, f))     # the plain disc's hole shape
        for f in ("wall_bracket_top", "wall_bracket_bottom"):
            shutil.copyfile(os.path.join(V1, f + ".SLDPRT"), os.path.join(D, f + ".SLDPRT"))
        for part in BUILD[BUILD.index(globals().get("START_AT", BUILD[0])):]:
            sw.CloseAllDocuments(True)
            t0 = time.time(); buf = io.StringIO()
            g = dict(globals()); g.update(PART=part, OUT_DIR=D)
            with contextlib.redirect_stdout(buf):
                exec(open(os.path.join(D, "build_feeder.py")).read(), g)
            say(part, "BUILT in %.0f s;" % (time.time() - t0), [l for l in buf.getvalue().splitlines() if " box " in l][-1:])
        sw.CloseAllDocuments(True)
    src = open(os.path.join(D, "assemble.py")).read().split("model = sw.ActivateDoc3")[0].replace(SRC + r"\build_feeder.py", D + r"\build_feeder.py")
    exec(src)
    names = [n for n in PARTS + FINAL if n != "battery_clip"] + EXTRA      # the full top part's deck holds the cells: no clip
    PLACE.pop("battery_clip-1", None)
    for i, (x, z) in enumerate(HOLDER_LEGS):
        PLACE["rod_m4-%d" % (i + 1)] = (SAME, (x, -MID_H - HOLDER_S0 - HOLDER_T - ROD_NUT_H, z))
    PLACE["battery-2"] = (SAME, (BAT_X0, -MID_H + TRAY_Y + TRAY_T + BAT_T, -BAT_L / 2))
    PLACE["sensor_keeper-1"] = (SAME, (0, KEEP_Y0, 0))
    PLACE["wall_bracket_top-1"] = PLACE["wall_bracket_bottom-1"] = (SAME, (0, 0, 0))
    A = os.path.join(D, "feeder_v2_full.SLDASM")
    e, w = byref_int(), byref_int()
    if "assembly" in STAGES:
        sw.CloseAllDocuments(True)
        a = sw.NewDocument(sw.GetUserPreferenceStringValue(9), 0, 0, 0)
        title = get(a, "GetTitle")
        for n in names:
            p = os.path.join(D, n + ".SLDPRT")
            sw.OpenDoc6(p, 1, 1, "", e, w)
            sw.ActivateDoc3(title, False, 0, e)
            c = a.AddComponent5(p, 0, "", False, "", 0, 0, 0)
            assert c is not None, n
            sw.CloseDoc(n + ".SLDPRT")
        comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
        say("components", len(comps), "not placed by the table:", sorted(set(comps) ^ set(PLACE)))
        assert set(comps) == set(PLACE)
        for c in comps.values():                    # the first one is fixed: free it, or its Transform2 is ignored
            a.ClearSelection2(True); c.Select4(False, nothing(), False); typed(a, "IAssemblyDoc").UnfixComponent()
        for name, (r9, t3) in PLACE.items():
            comps[name].Transform2 = transform(r9, [v * 0.001 for v in t3])
        a.ForceRebuild3(False)
        bad = []
        for name, (r9, t3) in PLACE.items():
            cur = list(typed(get(comps[name], "Transform2"), "IMathTransform").ArrayData)
            if max(abs(p - q) for p, q in zip(cur[:12], list(r9) + [v * 0.001 for v in t3])) > 1e-6: bad.append(name)
        say("not where the table puts them:", bad)
        say("saved", a.Extension.SaveAs(A, 0, 1, nothing(), e, w))
    if "check" in STAGES:
        a = sw.ActivateDoc3("feeder_v2_full.SLDASM", False, 0, e) or sw.OpenDoc6(A, 2, 1, "", e, w)
        for coin in (False, True):
            m = get(a, "InterferenceDetectionManager"); m.TreatCoincidenceAsInterference = coin
            n = get(m, "GetInterferenceCount"); rows = []
            for it in (get(m, "GetInterferences") or []):
                t = typed(it, "IInterference"); rows.append((round(get(t, "Volume") * 1e9, 3), sorted(get(c, "Name2") for c in get(t, "Components"))))
            if coin:
                pairs = {}
                for vol, cs in rows: pairs[tuple(cs)] = pairs.get(tuple(cs), 0) + 1
                for cs in sorted(pairs): say("TOUCH", " + ".join(cs), "x", pairs[cs])
            else:
                say("cutting into each other:", n)
                for vol, cs in sorted(rows, reverse=True): say("CUT", vol, "mm3", " + ".join(cs))
            m.Done()
    say("ALL DONE")
except Exception:
    say("FAILED", traceback.format_exc()[-1800:])

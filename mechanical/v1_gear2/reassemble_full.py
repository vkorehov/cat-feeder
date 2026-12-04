"""Put every component of the full-top assembly back in its place (assemble.py's PLACE + the rods and the second cell of
assemble_full.py), delete the assembly's sketches (the user's marks, already built into build_feeder_v1.py), save, then
list the parts that cut into each other and the pairs that touch, and save pictures. Log: reasm.log."""
import os, time, traceback
D = r"C:\hw\feeder_try\v1_full"; L = os.path.join(D, "reasm.log"); open(L, "w").close()
def say(*a):
    open(L, "a").write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
try:
    src = open(r"C:\hw\cat-feeder\mechanical\v1_gear2\assemble.py").read().split("model = sw.ActivateDoc3")[0]
    src = src.replace(r"C:\hw\cat-feeder\mechanical\v1_gear2\build_feeder_v1.py", D + r"\build_feeder_v1.py")
    exec(src)
    for i, (x, z) in enumerate(HOLDER_LEGS):
        PLACE["rod_m4-%d" % (i + 1)] = (SAME, (x, -MID_H - HOLDER_S0 - HOLDER_T - ROD_NUT_H, z))
    PLACE["sensor_keeper-1"] = (SAME, (0, KEEP_Y0, 0))
    PLACE["battery-2"] = (SAME, (BAT_X0, -MID_H + TRAY_Y + TRAY_T + BAT_T, -BAT_L / 2))
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(os.path.join(D, "feeder_v1_gear2.SLDASM"), 2, 1, "", e, w)
    comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
    say("components", len(comps), "not in the table:", sorted(set(comps) - set(PLACE)), "missing:", sorted(set(PLACE) - set(comps)))
    moved = 0
    for name, (r9, t3) in PLACE.items():
        if name not in comps: continue
        cur = list(typed(get(comps[name], "Transform2"), "IMathTransform").ArrayData)
        want = list(r9) + [v * 0.001 for v in t3]
        dev = max(abs(p - q) for p, q in zip(cur[:9], want[:9])), max(abs(p - q) for p, q in zip(cur[9:12], want[9:12])) * 1000
        if dev[0] > 1e-6 or dev[1] > 1e-4:
            moved += 1; say("OUT OF PLACE", name, "turned by (matrix dev)", round(dev[0], 4), "shifted mm", round(dev[1], 3), "now at mm", [round(v * 1000, 2) for v in cur[9:12]])
        comps[name].Transform2 = transform(r9, [v * 0.001 for v in t3])
    say("out of place before:", moved)
    names = []
    f = get(a, "FirstFeature")
    while f is not None:
        if get(f, "GetTypeName2") == "ProfileFeature": names.append(get(f, "Name"))
        f = get(f, "GetNextFeature")
    say("sketches in the assembly:", names)
    for n in names:
        a.ClearSelection2(True)
        ok = a.Extension.SelectByID2(n, "SKETCH", 0, 0, 0, False, 0, nothing(), 0)
        say("delete", n, "selected", ok, "deleted", a.Extension.DeleteSelection2(0) if ok else None)
    left = []
    f = get(a, "FirstFeature")
    while f is not None:
        if get(f, "GetTypeName2") == "ProfileFeature": left.append(get(f, "Name"))
        f = get(f, "GetNextFeature")
    say("sketches left:", left)
    get(a, "EditRebuild3")
    say("suppressed:", sorted(n for n, c in comps.items() if get(c, "GetSuppression2") == 0), "hidden:", sorted(n for n, c in comps.items() if get(c, "Visible") == 0))
    say("saved", a.Save3(1, byref_int(), byref_int()))
    for coin in (False, True):
        m = get(a, "InterferenceDetectionManager"); m.TreatCoincidenceAsInterference = coin
        n = get(m, "GetInterferenceCount"); say("coincidence counted" if coin else "cutting into each other", n)
        rows = []
        for it in (get(m, "GetInterferences") or []):
            t = typed(it, "IInterference"); cs = sorted(get(c, "Name2") for c in get(t, "Components"))
            rows.append((get(t, "Volume") * 1e9, cs))
        if coin:
            pairs = {}
            for vol, cs in rows: pairs[tuple(cs)] = pairs.get(tuple(cs), 0) + 1
            for cs in sorted(pairs): say("TOUCH", " + ".join(cs), "x", pairs[cs])
        else:
            for vol, cs in sorted(rows, key=lambda r: -r[0]): say("HIT %.2f mm3" % vol, cs)
        get(m, "Done")
    a.ClearSelection2(True)
    for name, view in (("iso", "*Isometric"), ("tri", "*Trimetric"), ("dim", "*Dimetric")):
        a.ShowNamedView2(view, -1); a.ViewZoomtofit2(); a.SaveBMP(os.path.join(D, "reasm_%s.bmp" % name), 1400, 1000)
    say("ALL DONE")
except Exception:
    say("FAILED", traceback.format_exc()[-1500:])

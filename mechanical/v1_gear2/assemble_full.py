"""The assembly with the full top part (build_feeder_v1.py UPPER_FULL, user 2026-11-29): takes feeder_v1_gear2.SLDASM
of the folder D (a copy of this folder with mid_upper, mid_lower, idler_holder and rod_m4 rebuilt with UPPER_FULL),
adds the second cell (stacked on the first) and the four M4 rods with their nuts at the holder's legs, suppresses the
battery clip (the top part's deck holds the cells), puts the top part in its place, saves, and writes the
interference list to asm.log and a picture asm_iso.bmp. Run on the SolidWorks PC through solidworks-mcp run_python
(a job: wait=False); read asm.log over ssh. Expected: 2 hits, both of the board's model (USB plug in its socket
24 mm3, tray against the board 0.01 mm3)."""
import os, time, traceback
D = r"C:\hw\feeder_try\v1_full"; L = os.path.join(D, "asm.log"); open(L, "w").close()
def say(*a):
    open(L, "a").write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
try:
    PART = None
    exec(open(os.path.join(D, "build_feeder_v1.py")).read().split("# ---------------------------------------------------------------- SolidWorks helpers")[0].replace('print(f"{k:66s} {v:7.2f}")', 'pass'))
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(os.path.join(D, "feeder_v1_gear2.SLDASM"), 2, 1, "", e, w)
    comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
    wrong = [n for n, c in comps.items() if not get(c, "GetPathName").lower().startswith(D.lower())]
    say("components", len(comps), "not from this folder:", wrong)
    assert not wrong
    if "battery-2" not in comps:
        p = sw.OpenDoc6(os.path.join(D, "battery.SLDPRT"), 1, 1, "", e, w)
        sw.ActivateDoc3("feeder_v1_gear2.SLDASM", False, 0, byref_int())
        c = a.AddComponent5(os.path.join(D, "battery.SLDPRT"), 0, "", False, "", 0, 0, 0)
        assert c is not None, "second cell not added"
        sw.CloseDoc("battery.SLDPRT")
        say("added", get(c, "Name2"))
        comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
    for i, (x, z) in enumerate(HOLDER_LEGS):
        n = "rod_m4-%d" % (i + 1)
        if n not in comps:
            p = sw.OpenDoc6(os.path.join(D, "rod_m4.SLDPRT"), 1, 1, "", e, w)
            sw.ActivateDoc3("feeder_v1_gear2.SLDASM", False, 0, byref_int())
            c = a.AddComponent5(os.path.join(D, "rod_m4.SLDPRT"), 0, "", False, "", 0, 0, 0)
            assert c is not None, "rod not added"
            sw.CloseDoc("rod_m4.SLDPRT")
            comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
            assert n in comps, (n, sorted(k for k in comps if "rod" in k))
        comps[n].Transform2 = transform([1, 0, 0, 0, 1, 0, 0, 0, 1], [v * 0.001 for v in (x, -MID_H - HOLDER_S0 - HOLDER_T - ROD_NUT_H, z)])
    if "sensor_keeper-1" not in comps:               # behind the -Z sensor board, screwed down through the window (2026-12-02)
        p = sw.OpenDoc6(os.path.join(D, "sensor_keeper.SLDPRT"), 1, 1, "", e, w)
        sw.ActivateDoc3("feeder_v1_gear2.SLDASM", False, 0, byref_int())
        c = a.AddComponent5(os.path.join(D, "sensor_keeper.SLDPRT"), 0, "", False, "", 0, 0, 0)
        assert c is not None, "sensor keeper not added"
        sw.CloseDoc("sensor_keeper.SLDPRT")
        comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
    comps["sensor_keeper-1"].Transform2 = transform([1, 0, 0, 0, 1, 0, 0, 0, 1], [0, KEEP_Y0 * 0.001, 0])
    comps["mid_upper-1"].Transform2 = transform([1, 0, 0, 0, -1, 0, 0, 0, -1], [0, MID_H * 0.001, 0])     # back in its place (the user drags it aside to look and sketch)
    say("rods placed", sorted(k for k in comps if "rod" in k))
    comps["battery-2"].Transform2 = transform([1, 0, 0, 0, 1, 0, 0, 0, 1], [v * 0.001 for v in (BAT_X0, -MID_H + TRAY_Y + TRAY_T + BAT_T, -BAT_L / 2)])
    if get(comps["battery_clip-1"], "GetSuppression2") != 0: comps["battery_clip-1"].SetSuppression2(0)
    get(a, "EditRebuild3")
    for n in ("mid_upper-1", "battery-2", "rod_m4-1", "rod_m4-3"):
        say(n, "box mm", [round(v * 1000, 2) for v in comps[n].GetBox(False, False)])
    say("saved", a.Save3(1, byref_int(), byref_int()))
    m = get(a, "InterferenceDetectionManager"); m.TreatCoincidenceAsInterference = False
    n = get(m, "GetInterferenceCount"); say("interferences", n)
    rows = []
    for it in (get(m, "GetInterferences") or []):
        t = typed(it, "IInterference"); cs = sorted(get(c, "Name2") for c in get(t, "Components"))
        vol = get(t, "Volume") * 1e9
        b = typed(t.GetInterferenceBody(), "IBody2"); bx = [round(v * 1000, 1) for v in get(b, "GetBodyBox")]
        rows.append((vol, cs, bx))
    for vol, cs, bx in sorted(rows, key=lambda r: -r[0]):
        say("HIT %.2f mm3" % vol, cs, "box", bx)
    get(m, "Done")
    a.ShowNamedView2("*Isometric", -1); a.ViewZoomtofit2(); a.SaveBMP(os.path.join(D, "asm_iso.bmp"), 1400, 1000)
    say("ALL DONE")
except Exception:
    say("FAILED", traceback.format_exc()[-1500:])

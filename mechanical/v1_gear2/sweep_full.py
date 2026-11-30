"""Stop arm test for the full top part (user 2026-11-29: "check on assembly this rect magnet is moving freely on all
positions"): turns the coupling with its arm and the magnet round the disc pivot from -HOLE_ANGLE to +HOLE_ANGLE in
5 degree steps in the assembly of folder D and lists the interferences per angle in sweep.log; nothing is saved.
Expected: only coupling-1 against disc-1 (the shaft is turned without the discs: an artefact of the test)."""
import os, time, math, traceback
D = r"C:\hw\feeder_try\v1_full"; L = os.path.join(D, "sweep.log"); open(L, "w").close()
def say(*a):
    open(L, "a").write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
try:
    PART = None
    exec(open(os.path.join(D, "build_feeder_v1.py")).read().split("# ---------------------------------------------------------------- SolidWorks helpers")[0].replace('print(f"{k:66s} {v:7.2f}")', 'pass'))
    sw.CloseAllDocuments(True)
    e, w = byref_int(), byref_int(); a = sw.OpenDoc6(os.path.join(D, "feeder_v1_gear2.SLDASM"), 2, 1, "", e, w)
    comps = {get(c, "Name2"): c for c in a.GetComponents(True)}
    movers = ["coupling-1", "magnet-1"]
    t0 = {n: list(comps[n].Transform2.ArrayData) for n in movers}
    c = (PIVOT_X * 0.001, 0.0, 0.0)
    say("stop arm with its magnet turned round the pivot, both ways to the stop ribs: +-%.0f deg, arm radius %.1f" % (HOLE_ANGLE, ARM_L))
    worst = {}
    step = 5
    angles = sorted(set(list(range(-int(HOLE_ANGLE), int(HOLE_ANGLE) + 1, step)) + [-HOLE_ANGLE, HOLE_ANGLE]))
    for deg in angles:
        th = math.radians(deg); cs, sn = math.cos(th), math.sin(th)
        R = [cs, 0, -sn, 0, 1, 0, sn, 0, cs]
        for n in movers:
            r0, t = t0[n][0:9], t0[n][9:12]
            r9 = [sum(r0[3 * i + k] * R[3 * k + j] for k in range(3)) for i in range(3) for j in range(3)]
            d = [t[i] - c[i] for i in range(3)]
            tn = [sum(d[k] * R[3 * k + j] for k in range(3)) + c[j] for j in range(3)]
            comps[n].Transform2 = transform(r9, tn)
        get(a, "EditRebuild3")
        m = get(a, "InterferenceDetectionManager"); m.TreatCoincidenceAsInterference = False
        hits = []
        for it in (get(m, "GetInterferences") or []):
            tt = typed(it, "IInterference"); cn = sorted(get(x, "Name2") for x in get(tt, "Components"))
            if any(n in cn for n in movers) and not all(n in movers for n in cn):
                vol = get(tt, "Volume") * 1e9
                bx = [round(v * 1000, 1) for v in get(typed(tt.GetInterferenceBody(), "IBody2"), "GetBodyBox")]
                hits.append((round(vol, 2), cn, bx))
        get(m, "Done")
        say("angle %+6.1f deg:" % deg, hits if hits else "free")
        for vol, cn, bx in hits:
            k = tuple(cn); worst[k] = max(worst.get(k, (0, 0, None)), (vol, deg, bx))
        if deg == angles[-1]: a.ShowNamedView2("*Top", -1); a.ViewZoomtofit2()
    for n in movers: comps[n].Transform2 = transform(t0[n][0:9], t0[n][9:12])
    get(a, "EditRebuild3")
    say("SUMMARY", {" / ".join(k): v for k, v in worst.items()} if worst else "free at every angle")
    sw.CloseAllDocuments(True)                  # not saved: the assembly stays at rest
    say("ALL DONE")
except Exception:
    say("FAILED", traceback.format_exc()[-1500:])

#!/usr/bin/env python3
"""test109 (README.md): the battery level in the app's Feeders row over the server channel: the percent from the
check-in's millivolts by the app's curve, on the cells and on USB power, no reading yet, and no redraw while nothing
changes. App + server with a fake board. The board's own reading against a meter: tests/test007; its `bat` / `chg` in
real check-ins on the cells and at the plug: tests/test122. The BLE-only and cable-only channels (steps 3, 4) and the
icon's colours are not judged here.
    tests/test109-app-battery-level/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import ready   # noqa: E402
import appui as ui   # noqa: E402

PHONE = "7e57109a00000109"
CURVE = [(4200, 100), (4100, 90), (4000, 78), (3900, 63), (3800, 48), (3700, 30), (3600, 15), (3500, 7), (3400, 3), (3100, 0)]
checks, steps = [], {}


def percent(mv):
    """BatteryIcon.percent() of the app"""
    if mv >= CURVE[0][0]:
        return 100
    for (v1, p1), (v0, p0) in zip(CURVE, CURVE[1:]):
        if mv >= v0:
            return p0 + (p1 - p0) * (mv - v0) // (v1 - v0)
    return 0


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def row(dev, pred, secs=25):
    """the app's last row line for dev once pred(bat, chg) holds: (bat, chg, seconds) or the last seen and None"""
    t0, last = time.time(), None
    while time.time() - t0 < secs:
        m = re.findall(rf"row {dev} wifi \d red \d bat (-?\d+) chg (\d)", ui.applog())
        if m:
            last = (int(m[-1][0]), int(m[-1][1]))
            if pred(*last):
                return last[0], last[1], time.time() - t0
        time.sleep(0.5)
    return (last or (None, None)) + (None,)


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
b = ui.FakeBoard(PHONE)
try:
    b.register()
    ui.http("PUT", f"/v1/devices/{b.id}/intervals", {"checkin": 10})

    # 6. no reading yet
    b.checkin(bat="-1", chg="0")
    ui.start(PHONE)
    bat, chg, t = row(b.id, lambda p, c: True)
    check("6: no reading yet: the row has no percent", bat == -1, (bat, chg))

    # 1, 5. on the cells: the percent by the app's curve, down to a low level
    for mv in (4180, 3950, 3700, 3450, 3200):
        ui.adb("logcat", "-c")
        b.checkin(bat=str(mv), chg="0")
        bat, chg, t = row(b.id, lambda p, c, mv=mv: p == percent(mv) and c == 0)
        steps[f"check-in {mv} mV -> the row"] = t
        check(f"1: {mv} mV on the cells: the row shows {percent(mv)} %, the battery icon", t is not None, (bat, chg))
    n = ui.dump()
    check("1: the row's icon says it is on its battery", ui.find(n, desc="on its battery"), [x["desc"] for x in n if x["desc"]][:8])

    # 2. on USB power: the plug, the level as last read on the cells
    ui.adb("logcat", "-c")
    b.checkin(bat="4195", chg="1")
    bat, chg, t = row(b.id, lambda p, c: c == 1)
    steps["check-in on USB power -> the row"] = t
    check("2: on USB power: the row says so", t is not None, (bat, chg))
    n, _ = ui.dump_until(lambda n: not ui.find(n, desc="on its battery"), 5)
    check("2: the battery icon gives way to the plug", not ui.find(n, desc="on its battery"), [x["desc"] for x in n if x["desc"]][:8])

    # 7. no redraw while nothing changes: three more identical check-ins, the app's refreshes in between
    ui.adb("logcat", "-c")
    for _ in range(3):
        b.checkin(bat="4195", chg="1")
        time.sleep(11)                       # one of the app's 10 s refreshes each
    redraws = len(re.findall(rf"row {b.id} ", ui.applog()))
    check("7: the row is not redrawn while the level is steady (three refreshes)", redraws == 0, f"{redraws} redraws")
finally:
    b.unregister()
    ui.leave()
for k, v in steps.items():
    r.user_step(k, v)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

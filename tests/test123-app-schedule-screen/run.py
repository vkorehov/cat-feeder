#!/usr/bin/env python3
"""test123 (README.md): the app's Schedule screen with a fake board: the default four times, Save, a time changed with
the picker, a feeding switched off, a portion set to small, all off, two equal times refused, the server not reachable, a change made
elsewhere shown. App + server. Not here: the default written at a setup's Done (step 8) and the screenshots (step 10).
    tests/test123-app-schedule-screen/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import adb, ready, server_start, server_stop   # noqa: E402
import appui as ui   # noqa: E402

PHONE = "7e57123a00000123"
DEFAULT = ["07:00", "12:00", "17:00", "22:00"]
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def shown(n):
    """the four rows: (time, the switch on)"""
    return [(ui.text_of(n, f"schedule_time_{i}"), (ui.find(n, res=f"schedule_on_{i}") or {}).get("checked")) for i in (1, 2, 3, 4)]


def note(n):
    """the Schedule screen's message: the text inside its status block (schedule_status is the block, its text view is
    status_text like every screen's)"""
    return ui.text_of(n, "status_text")


def pss():
    """the app's memory (total PSS, KB) from dumpsys meminfo; None when the app is not running"""
    m = re.search(r"TOTAL PSS:\s+(\d+)|TOTAL\s+(\d+)", adb("shell", "dumpsys", "meminfo", ui.PKG))
    return int(m.group(1) or m.group(2)) if m else None


def portion_shown(n, row):
    """a row's portion as the slider's description says it ("portion 1 small")"""
    return (ui.find(n, res=f"schedule_portion_{row}") or {}).get("desc", "").rsplit(" ", 1)[-1]


def slide(row, small):
    """the portion set with its label (Small / Big beside the row's portion switch)"""
    ui.tap_on(res=f"schedule_small_{row}" if small else f"schedule_big_{row}")


def server_portions(dev):
    st, s = ui.http("GET", f"/v1/devices/{dev}/schedule")
    return [(t["at"], t.get("portion")) for t in s["times"]] if st == 200 else None


def server(dev):
    st, s = ui.http("GET", f"/v1/devices/{dev}/schedule")
    return (st, [(t["at"], t["on"]) for t in s["times"]], s.get("zone")) if st == 200 else (st, None, None)


def open_screen(dev):
    ui.adb("logcat", "-c")
    t0 = time.time()
    ui.tap_on(res="schedule")
    t = ui.wait_log(rf"schedule {dev} read")
    return (time.time() - t0) if t is not None else None


def save(dev):
    """Save tapped: the server's answer code as the app logs it, seconds"""
    ui.adb("logcat", "-c")
    t0 = time.time()
    ui.tap_on(res="schedule_save")
    ui.wait_log(rf"schedule {dev} saved: -?\d+", 20)
    m = re.search(rf"schedule {dev} saved: (-?\d+)", ui.applog())
    return (int(m.group(1)) if m else None), time.time() - t0


def pick(row, hour, minute):
    """the time picker: the hour on the dial, then the minute, then OK"""
    ui.tap_on(res=f"schedule_time_{row}")
    ui.dump_until(lambda n: ui.find(n, res="radial_picker"), 5)
    ui.tap_on(desc=str(hour))
    time.sleep(0.6)
    ui.tap_on(desc=str(minute))
    time.sleep(0.3)
    ui.tap_on(res="button1")
    time.sleep(0.5)


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
b = ui.FakeBoard(PHONE)
stopped = False
try:
    b.register(schedule=False)               # step 1 needs a feeder with no schedule at the server
    b.checkin()
    ui.start(PHONE)
    ui.wait_log(rf"row {b.id}")

    # 1. the default shown for a board with no schedule stored
    steps["open Schedule"] = open_screen(b.id)
    pss0 = pss()
    n = ui.dump()
    check("1: no schedule stored: the default four times, all on", [t for t, _ in shown(n)] == DEFAULT and all(str(on) == "true" or on is True for _, on in shown(n)),
          shown(n))
    check("1: and the screen says they are the default", "default times" in note(n), note(n))

    # 2. Save: the server holds them with the phone's zone
    code, t = save(b.id)
    steps["Save"] = t
    zone = adb("shell", "getprop", "persist.sys.timezone").strip()
    st, times, z = server(b.id)
    check("2: Save: the server holds the four times, all on, in the phone's time zone", code == 200 and times == [(x, True) for x in DEFAULT] and z == zone,
          (code, times, z, zone))

    # 3. a time changed with the picker
    steps["open Schedule again"] = open_screen(b.id)
    pick(2, 12, 30)
    n = ui.dump()
    check("3: the picker's time shows in the row", ui.text_of(n, "schedule_time_2") == "12:30", shown(n))
    code, _ = save(b.id)
    st, times, _ = server(b.id)
    check("3: saved: the server has 12:30", code == 200 and times and ("12:30", True) in times, times)
    open_screen(b.id)
    check("3: reopened: 12:30 shown", ui.text_of(ui.dump(), "schedule_time_2") == "12:30", shown(ui.dump()))

    # 4. one switched off: its time kept
    ui.tap_on(res="schedule_on_3")
    code, _ = save(b.id)
    st, times, _ = server(b.id)
    check("4: 17:00 switched off: the server keeps its time, off", code == 200 and times and ("17:00", False) in times, times)

    # 4b. a portion set to small (user 2026-12-04: Small / Big per time, big the default)
    open_screen(b.id)
    n = ui.dump()
    check("4b: every portion big by default", [portion_shown(n, i) for i in (1, 2, 3, 4)] == ["big"] * 4,
          [portion_shown(n, i) for i in (1, 2, 3, 4)])
    slide(1, True)
    code, _ = save(b.id)
    got = server_portions(b.id)
    check("4b: 07:00 set to Small: the server has it small, the others big", code == 200 and got
          == [("07:00", "small"), ("12:30", "big"), ("17:00", "big"), ("22:00", "big")], got)
    open_screen(b.id)
    check("4b: reopened: 07:00 shows Small", portion_shown(ui.dump(), 1) == "small", portion_shown(ui.dump(), 1))

    # 6. two equal times refused
    open_screen(b.id)
    pick(4, 7, 0)
    n = ui.dump()
    check("6: two feedings at the same time: Save off and the reason said", not (ui.find(n, res="schedule_save") or {}).get("enabled")
          and "Two feedings at the same time" in note(n), (note(n), shown(n)))
    pick(2, 22, 0)                           # the rows are kept in the order of the day: the second 07:00 is row 2 now
    n = ui.dump()
    check("6: put right: Save on again", (ui.find(n, res="schedule_save") or {}).get("enabled"), shown(n))

    # 5. all four off: allowed, the board is told no feeding
    for i in (1, 2, 4):
        ui.tap_on(res=f"schedule_on_{i}")
    code, _ = save(b.id)
    st, times, _ = server(b.id)
    a = b.checkin()
    check("5: all four off: saved, the board's next check-in is told no feeding", code == 200 and times and not any(on for _, on in times)
          and a.get("feed", -1) == -1, (times, a))
    n, _ = ui.dump_until(lambda n: "none planned" in ui.text_of(n, "status_text"), 15)
    check("5: the Feeders status says no feeding planned", "Next feed: none planned" in ui.text_of(n, "status_text"), ui.text_of(n, "status_text"))

    # 9. changed elsewhere while the screen is closed: reopening shows it
    ui.http("PUT", f"/v1/devices/{b.id}/schedule", {"times": [{"at": "06:15", "on": True}, {"at": "12:30", "on": True},
                                                              {"at": "17:00", "on": False}, {"at": "22:00", "on": True}], "zone": zone})
    open_screen(b.id)
    n = ui.dump()
    check("9: a change made elsewhere shows when the screen is opened again", ui.text_of(n, "schedule_time_1") == "06:15", shown(n))

    # 7. the server not reachable: not saved, said within the user's 15 s, the times stay as set
    ui.tap_on(res="schedule_on_3")
    server_stop()
    stopped = True
    code, t = save(b.id)
    n, _ = ui.dump_until(lambda n: "Not saved" in note(n), 20)
    steps["Save with the server down -> said"] = t
    check("7: the server down: Not saved said, the screen stays with the times as set", "Not saved" in note(n)
          and ui.text_of(n, "schedule_time_1") == "06:15", (code, note(n)))
    server_start()
    stopped = False
    code, _ = save(b.id)
    st, times, _ = server(b.id)
    check("7: the server back: Save succeeds", code == 200 and times and ("17:00", True) in times, (code, times))
    pss1 = pss()
    fmt = lambda v: "not seen" if v is None else f"{v:.1f}"
    worst = max((v for v in steps.values() if v is not None), default=None)
    r.set("speed", f"slowest user step {fmt(worst)} s = {100 * worst / 15:.0f} % of the 15 s budget" if worst else "n/a: no step timed")
    r.set(r"^Screen open -> times shown", f"{fmt(steps.get('open Schedule'))} first, {fmt(steps.get('open Schedule again'))} again")
    r.set(r"^Save -> confirmed", fmt(steps.get("Save")))
    r.set(r"^Server down -> named failure", fmt(steps.get("Save with the server down -> said")))
    r.set(r"^App memory \(PSS\)", f"{pss0} / {pss1} KB" if pss0 and pss1 else "n/a: dumpsys meminfo gave no total")
finally:
    if stopped:
        server_start()
    b.unregister()
    ui.leave()
for k, v in steps.items():
    r.user_step(k, v)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

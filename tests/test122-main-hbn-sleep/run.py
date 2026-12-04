#!/usr/bin/env python3
"""test122 (README.md): the main firmware sleeps in HBN between its events on the cell: check-ins on the RTC through
the sleep, a planned feeding's wake (the simulated chamber), the USB plug's wake, the motor's position kept. USB-C 1
through the relay box, a working cell fitted. The motor runs one feeding and one homing.
    tests/test122-*/run.py
"""
import calendar
import datetime
import os
import re
import sys
import time
import zoneinfo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import BL_PORT, bl, log   # noqa: E402
from cable import hand   # noqa: E402
from phone import board_id, device, history, intervals, ready, utc   # noqa: E402
import appui as ui   # noqa: E402

IV = 20
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def con(cmd, pat, secs=4):
    for _ in range(3):
        m = re.search(pat, re.sub(r"\x1b\[[0-9;]*m", "", bl(cmd, secs, pat)))
        if m:
            return m.group(0)
    return ""


def at(s):
    return calendar.timegm(time.strptime(s["at"][:19], "%Y-%m-%dT%H:%M:%S"))


def wait(pred, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        v = pred()
        if v:
            return v
        time.sleep(1)
    return None


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
sched0 = ui.http("GET", f"/v1/devices/{dev}/schedule")[1]
try:
    ui.http("POST", f"/v1/devices/{dev}/clear")   # an alarm left open brings the server's faster check-ins (15 s)
    con("feed mode sim 50", r"feed: mode.*")
    con("bat fake off", r"bat: \d+ mV.*")
    con("motor home", r"motor: home[^\r\n]* at -?\d+|not found", 45)
    intervals(dev, checkin=IV)
    time.sleep(3)

    # 1. on USB it stays awake
    m0 = con("metrics", r"metrics: \S+")
    t0 = utc()
    time.sleep(2 * IV + 5)
    m1 = con("metrics", r"metrics: \S+")
    hw = lambda m: int(re.search(r"hbnw=(\d+)", m).group(1)) if re.search(r"hbnw=(\d+)", m) else -1   # noqa: E731
    h = history(dev, t0)
    check("1: on USB power: awake, the console stays, hbnw does not grow", m1 and hw(m1) == hw(m0), (hw(m0), hw(m1)))
    check("1: check-ins at the interval meanwhile", len(h) >= 2, len(h))

    # 2-3. on the cell: asleep between check-ins, woken by the RTC
    t0 = utc()
    check("2: USB-C 1 out (relay box)", hand("unplug USB-C 1 (the cell stays in)", "unplugged") is not None)
    gone = wait(lambda: not os.path.exists(BL_PORT), IV + 10)
    check("2: the console gone", gone)
    n = 6
    h = wait(lambda: (lambda x: x if len([s for s in x if not s.get("chg")]) >= n + 1 else None)(history(dev, t0)), (n + 3) * (IV + 6))
    cell = [s for s in (h or history(dev, t0)) if not s.get("chg")]
    gaps = [at(b) - at(a) for a, b in zip(cell, cell[1:])]
    wakes = [s["metrics"].get("hbnw") for s in cell]
    boots = [s["metrics"].get("boots") for s in cell]
    ups = [s["metrics"].get("up") for s in cell]
    check(f"3: {n} check-ins through the sleep, each {IV} s + its own time apart (spread <= 2 s)",
          len(gaps) >= n and max(gaps) - min(gaps) <= 2 and min(gaps) >= IV, gaps)
    # hbnw counts the wakes since the last check-in the server answered (metrics.c clears it then): 1 at each
    check("3: each check-in after one wake by the RTC (hbnw 1, the same boots)", len(wakes) > 2 and set(wakes) == {1}
          and len(set(boots)) == 1, (wakes, boots))
    check("3: the uptime starts again at each wake (asleep in between)", ups and max(ups[1:] or [99]) < IV, ups)
    r.set(r"^Check-in through the sleep", f"gaps {gaps} s at a {IV} s interval, hbnw {wakes[:1]}..{wakes[-1:]}, boots {boots[:1]}..{boots[-1:]} ({r.date})")

    # 4. a planned feeding's wake: one of the schedule's times moved to the minute after next, a longer interval
    zone = zoneinfo.ZoneInfo(sched0.get("zone", "UTC"))
    when = (datetime.datetime.now(zone) + datetime.timedelta(seconds=150)).replace(second=0, microsecond=0)
    times = [dict(x) for x in sched0["times"]]
    times[0] = {"at": when.strftime("%H:%M"), "on": True}
    ui.http("PUT", f"/v1/devices/{dev}/schedule", {"times": times, "zone": sched0.get("zone", "UTC")})
    intervals(dev, checkin=300)
    planned = int(when.timestamp())
    after = int(time.time())
    told = wait(lambda: (device(dev).get("next_feed") == planned) and device(dev)["last_seen_s"] < IV + 5, 2 * IV + 10)
    check("4: the feeding planned for the minute after next, told at a check-in", told, (device(dev).get("next_feed"), planned))
    f = wait(lambda: (lambda x: x if x and x["received"] > after and x["at"] >= planned - 5 else None)(device(dev).get("last_feed")),
             planned - time.time() + 120)
    check("4: the board woke for it by its RTC, fed and reported", f and f["result"] == "ok" and abs(f["at"] - planned) <= 60,
          f"planned {planned}, report at {f['at']} ({f['at'] - planned:+d} s incl. the feeding), {f['result']}, home_err {f.get('home_err')}, bat_min {f.get('bat_min')}" if f else "no report")
    if f:
        r.set(r"^Feeding wake", f"planned -> reported {f['at'] - planned:+d} s (the feeding itself ~50 s), bat_min {f.get('bat_min')} mV on the cells ({r.date})")

    # 6. the USB plug wakes it at once, mid-interval
    intervals(dev, checkin=IV)
    wait(lambda: device(dev)["last_seen_s"] < 5, 320)
    time.sleep(IV / 2)
    tplug = utc()
    tp = time.time()
    hand("plug USB-C 1 back in", "plugged")
    back = wait(lambda: os.path.exists(BL_PORT), 15)
    t_back = time.time() - tp
    # the state asked until it is answered: the first line typed into the port just back was once answered
    # "hbn: command not found." (2026-12-03: a stray byte in front of it on the fresh port)
    hb = wait(lambda: (lambda o: o if "this boot" in o else None)(con("hbn", r"hbn: [^\r\n]*", 3)), 8) or ""
    check("6: the plug wakes it at once: the console back", back and t_back < 8, f"{t_back:.1f} s; {hb}")
    check("6: this boot a wake by USB", "wake by USB" in hb, hb)
    # the wake's own check-in carries usbw 1 (the counters are since the last answered check-in)
    first = wait(lambda: [s for s in history(dev, tplug) if s.get("chg")][:1], 30)
    check("6: the check-in after it says usbw 1", first and first[0]["metrics"].get("usbw") == 1,
          first[0]["metrics"] if first else "no check-in on USB power")

    # 7. the position kept through the sleeps
    # after a feeding the disc stands on the rest position: the short homing only succeeds when the sensor's edge
    # comes where the kept count says (within HOME_REST_LIMIT)
    hm = con("motor home", r"motor: home[^\r\n]* at -?\d+|not found", 45)
    check("7: the motor's position kept through the sleeps: the short homing from the rest position finds its edge",
          "home (short) at" in hm, hm)
finally:
    if not os.path.exists(BL_PORT):
        hand("plug USB-C 1 back in", "plugged")
        wait(lambda: os.path.exists(BL_PORT), 20)
    ui.http("PUT", f"/v1/devices/{dev}/schedule", sched0)
    intervals(dev, checkin=0)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

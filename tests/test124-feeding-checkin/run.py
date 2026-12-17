#!/usr/bin/env python3
"""test124 (README.md): feeding driven by the server on the real feeder, the simulated chamber: a feeding planned by
the schedule reaches the board and is fed at its time; a failed one opens the alarm and the fast check-ins; Feed again
closes it; an empty hopper reports `empty`. The app's side of the same cases: tools/test-runner/e2e.py 130, 131.
USB-C 1 on the bench. The motor runs four feedings.
    tests/test124-feeding-checkin/run.py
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
from bench import bl, log   # noqa: E402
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


def wait(pred, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        v = pred()
        if v:
            return v
        time.sleep(1)
    return None


def plan(dev, sched0):
    """one of the schedule's times moved to the minute after next (at least 70 s ahead); its unix time"""
    zone = zoneinfo.ZoneInfo(sched0.get("zone", "UTC"))
    when = (datetime.datetime.now(zone) + datetime.timedelta(seconds=130)).replace(second=0, microsecond=0)
    times = [dict(x) for x in sched0["times"]]
    times[0] = {"at": when.strftime("%H:%M"), "on": True}
    ui.http("PUT", f"/v1/devices/{dev}/schedule", {"times": times, "zone": sched0.get("zone", "UTC")})
    bl("presence now", 1, r"check-in now")
    return int(when.timestamp())


def fed(dev, planned, secs=200):
    """the report of the feeding planned for `planned` (its end time after it), None if not within secs of it"""
    return wait(lambda: (lambda f: f if f and f["at"] >= planned else None)(device(dev).get("last_feed")),
                planned - time.time() + secs)


def gaps(dev, since):
    h = history(dev, since)
    a = [calendar.timegm(time.strptime(s["at"][:19], "%Y-%m-%dT%H:%M:%S")) for s in h]
    return [y - x for x, y in zip(a, a[1:])]


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
sched0 = ui.http("GET", f"/v1/devices/{dev}/schedule")[1]
try:
    ui.http("POST", f"/v1/devices/{dev}/clear")
    con("bat fake off", r"bat: \d+ mV.*")
    con("feed mode sim 50", r"feed: mode.*")
    intervals(dev, checkin=IV)

    # 1-2. the plan reaches the board, an OK feeding at its time
    p = plan(dev, sched0)
    def near():      # the check-in that carries the new plan takes a moment: read until the board has it
        m = re.search(r"in (\d+) s", con("presence", r"presence: next feeding in \d+ s"))
        return m.group(0) if m and abs(int(m.group(1)) - (p - time.time())) <= 5 else None
    told = wait(near, 25)
    if not told:                             # the `presence now` met a check-in already running: asked once more
        bl("presence now", 1, r"check-in now")
        told = wait(near, 30)
    left = int(re.search(r"(\d+) s", told).group(1)) if told else -1
    check("1: the planned feeding reaches the board (`presence`: next feeding in N s)", told and abs(left - (p - time.time())) <= 5,
          f"{told}; planned in {p - time.time():.0f} s")
    f = fed(dev, p)
    took = f["at"] - p if f else None
    check("2: fed at the planned time and reported ok, a big portion (two servings)", f and f["result"] == "ok" and f["servings"] == 2 and took <= 240,
          f"report's end time {took:+d} s after the planned one, home_err {f.get('home_err')}, bat_min {f.get('bat_min')}" if f else "no report")
    d = device(dev)
    check("2: no alarm, the next feeding from the schedule", not d["alarm"].get("open") and d.get("next_feed", 0) > p, (d["alarm"], d.get("next_feed")))
    if f:
        r.set(r"^Planned feeding", f"planned -> the report's end time {took:+d} s (the feeding itself ~35 s) ({r.date})")

    # 3. a failed feeding: nothing leaves the chamber (the simulated stall of the flow: `nofood`)
    con("feed mode sim 50 0", r"feed: mode.*")
    p = plan(dev, sched0)
    f = fed(dev, p)
    d = device(dev)
    check("3: the failed feeding reported, the alarm open with its reason", f and f["result"] == "nofood" and d["alarm"].get("open")
          and d["alarm"].get("reason") == "nofood", (f and f["result"], d["alarm"]))
    t0 = utc()
    time.sleep(50)
    g = gaps(dev, t0)
    check("3: the check-ins come faster while the alarm is open (the server's 15 s)", g and max(g) <= 18, g)

    # 4. Feed again (the server's route; the app's button: e2e.py 130): fed at the next check-in, the alarm closes
    con("feed mode sim 50", r"feed: mode.*")
    after = int(time.time())
    ui.http("POST", f"/v1/devices/{dev}/feed-again")
    f = wait(lambda: (lambda x: x if x and x["received"] > after and x["result"] == "ok" else None)(device(dev).get("last_feed")), 120)
    d = device(dev)
    if f:
        r.set(r"^Feed again", f"POST feed-again -> the ok report at the server {f['received'] - after} s (the wait for the "
              f"check-in + the feeding itself) ({r.date})")
    check("4: Feed again: fed at the next check-in, ok, the alarm closed, the order off the list", f and not d["alarm"].get("open")
          and not d.get("pending"), (f and f["result"], d["alarm"], d.get("pending")))
    t0 = utc()
    time.sleep(2 * IV + 8)
    g = gaps(dev, t0)
    check(f"4: the check-ins back at {IV} s", g and min(g) >= IV, g)

    # 5. out of granules: the chamber never fills
    con("feed mode sim 0", r"feed: mode.*")
    p = plan(dev, sched0)
    f = fed(dev, p, 260)
    d = device(dev)
    check("5: an empty hopper: reported `empty`, 0 servings, the alarm `empty`", f and f["result"] == "empty" and f["servings"] == 0
          and d["alarm"].get("reason") == "empty", (f and (f["result"], f["servings"]), d["alarm"]))
    crash = con("crash", r"crash: .*")
    check("no crash record", "no record" in crash, crash)
finally:
    con("feed mode sim 50", r"feed: mode.*")
    ui.http("PUT", f"/v1/devices/{dev}/schedule", sched0)
    ui.http("POST", f"/v1/devices/{dev}/clear")
    intervals(dev, checkin=0)
    # the run's real pushes (nofood, empty) leave their notifications on the phone: taken away here, or the next
    # test's alarm screen shows this board's "Out of food" (test125 failed on it, 2026-12-03)
    ui.ack_all()
r.set("speed", "170 steps/s (`MOTOR_RATE` on the 48.1 : 1 train, the close too) = 100 % of the chosen speed")
r.set(r"^Feeding start error", "n/a: the report carries the feeding's end time only (row Planned feeding: end - planned)")
r.set(r"^One serving's motor time", "n/a: the motor's own lines are not read by this run (the report has steps, no time)")
r.set(r"^Report -> push", "n/a: this run does not read the phone (test125 times the alarm screen)")
r.set(r"^Offline record", "n/a: steps 6-7 (server stopped at the feeding time, resend) are not in run.py yet")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

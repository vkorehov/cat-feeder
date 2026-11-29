#!/usr/bin/env python3
"""test128 (README.md; also tests/test120's cycle): the server lost: after three failed contacts the board goes to the
setup firmware, which sends it back to the main firmware every fallback period for one serving and one try at the
server; the records wait in the board's feeding log and arrive, once each, when the server is back. The period
shortened by the console (`fallback period`, RAM only: set again after every switch); the real one read at the end.
USB-C 1 on the bench, the simulated chamber. The motor runs three feedings.
    tests/test128-fallback-feeding-without-server/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import bl, bl_back, log   # noqa: E402
from phone import board_id, device, firmware, intervals, ready, server_start, server_stop   # noqa: E402
import appui as ui   # noqa: E402

PERIOD = 40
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


def until(fw, secs):
    """seconds until the board runs firmware fw, None if not within secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if firmware() == fw:
            return time.time() - t0
        time.sleep(1)
    return None


def seqs(dev):
    return sorted(f["seq"] for f in ui.http("GET", f"/v1/devices/{dev}/feeds")[1] if f.get("seq"))


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
stopped = False
try:
    ui.http("POST", f"/v1/devices/{dev}/clear")
    con("feed mode sim 50", r"feed: mode.*")
    con("bat fake off", r"bat: \d+ mV.*")
    con("motor home", r"motor: home[^\r\n]* at -?\d+|not found", 45)
    intervals(dev, checkin=10)
    time.sleep(3)
    s0 = seqs(dev)
    newest0 = int(re.search(r"newest (\d+)", con("feedlog", r"feedlog: newest \d+")).group(1))

    # 1. the server lost: three failed contacts, then the setup firmware
    server_stop()
    stopped = True
    t = until("setup", 90)
    check("1: the server stopped: after three failed contacts the setup firmware", t is not None, f"{t:.0f} s" if t else "still main after 90 s")

    # 2-3. two fallback feedings, each: setup -> main, one serving, one try at the server, back to setup
    times = []
    for k in (1, 2):
        fb = con(f"fallback period {PERIOD}", r"fallback: [^\r\n]*")
        t0 = time.time()
        up = until("main", PERIOD + 30)
        back = until("setup", 150) if up is not None else None
        times.append((up, back))
        check(f"{k + 1}: fallback feeding {k}: to the main firmware when the period is over, back to setup after it",
              up is not None and back is not None, f"{fb}; main after {up and round(up)} s, there for {back and round(back)} s")
        log(f"cycle {k}: {time.time() - t0:.0f} s")

    # 7. the server back: the next fallback run's check-in is answered: it stays, the kept records arrive once each
    server_start()
    stopped = False
    con(f"fallback period {PERIOD}", r"fallback: [^\r\n]*")
    up = until("main", PERIOD + 30)
    time.sleep(60)                           # its feeding (~35 s) and its check-in
    stay = firmware() == "main"
    check("7: the server back: the next fallback run stays in the main firmware", up is not None and stay, (up, firmware()))
    newest = int((re.search(r"newest (\d+)", con("feedlog", r"feedlog: newest \d+")) or [0, 0])[1])
    t0 = time.time()
    while time.time() - t0 < 40 and len([x for x in seqs(dev) if x > newest0]) < newest - newest0:
        time.sleep(2)
    new = [x for x in seqs(dev) if x > newest0]
    check("7: three feedings made without the server (the board's log)", newest - newest0 == 3, (newest0, newest))
    check("7: their reports arrive at the server, once each, in order", new == list(range(newest0 + 1, newest + 1)), (new, s0[-3:]))
    fl = [f for f in ui.http("GET", f"/v1/devices/{dev}/feeds")[1] if f.get("seq", 0) > newest0]
    check("7: each an OK serving with its own time", len(fl) == 3 and all(f["result"] == "ok" for f in fl)
          and len({f["at"] for f in fl}) == 3, [(f["seq"], f["result"], f["at"]) for f in fl])
    d = device(dev)
    check("7: the feeder present again, no alarm left", d.get("online") and not d["alarm"].get("open"), (d.get("state"), d["alarm"]))

    # 8. the real period without the override
    r.reboot()
    fb = con("fallback", r"fallback: [^\r\n]*")
    check("8: after a reset the period is the real one, 25200 s (7 h)", "period 25200 s" in fb and "override" not in fb, fb)
    crash = con("crash", r"crash: .*")
    check("no crash record", "no record" in crash, crash)
finally:
    if stopped:
        server_start()
    if firmware() != "main":
        bl("switch_to_main now", 1)
        bl_back(40)
        until("main", 40)
    ui.http("POST", f"/v1/devices/{dev}/clear")
    intervals(dev, checkin=0)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

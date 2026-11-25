#!/usr/bin/env python3
"""test116: time without NTP.
Every server answer carries X-Time; the BL616 sets its clock from it only when it is more than 5 s off; the clock is
kept on the RTC through resets. The host's UTC is the reference (the bench PC runs NTP). USB-C 1 on the bench, no hand.
    tests/test116-clock-without-ntp/run.py [--day]     (--day: step 12, 24 h)

Not run here (README Open): step 9 (HBN sleeps: the main firmware's HBN is not built), step 11 (a server with a
foreign CA: test113's bench), step 13 (the offline feeding record: the feeding firmware is not built).
"""
import os
import re
import sys
import time
import urllib.error
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import SERVER, board_id, device, firmware, hold_setup, intervals, register, release_setup   # noqa: E402

checks = []
CHECKIN_S = 20          # one asked check-in (`presence now`): ~5-10 s, 2-3x
DAY = "--day" in sys.argv   # step 12: 24 h without a check-in (the RTC's drift per day), never in a regular run
set_times = []          # seconds from the ask to the check-in that set the clock


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def bl_clock():
    """(the BL616's clock, how often the server's answers set it) from `clock`"""
    m = re.search(r"clock: (\d+) \(set (\d+) times\)", bl("clock", 2, r"set \d+ times"))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def next_checkin(secs=CHECKIN_S):
    """the board's next check-in, asked for (`presence now`); seconds until the server saw it (last_seen_s younger
    than the ask)"""
    t0 = time.time()
    bl("presence now", 1, r"check-in now|not found")
    while time.time() - t0 < secs:
        seen = device(dev).get("last_seen_s", -1)
        if 0 <= seen and seen + 1 <= time.time() - t0:
            return time.time() - t0
        time.sleep(0.5)
    return None


r = Run(__file__)
if firmware() != "main":
    r.finish(f"not run: the board runs {firmware() or 'nothing'}, not the main firmware", False)
    sys.exit(1)
dev = board_id()
intervals(dev, checkin=60)          # no check-in of its own between the steps' asked ones
r.sample("start")
try:
    # 1. the server: X-Time on every answer (a good one and an error)
    for path in ("/", "/v1/devices/bad"):
        try:
            resp = urllib.request.urlopen(SERVER + path, timeout=5)
        except urllib.error.HTTPError as e:
            resp = e
        xt = resp.headers.get("X-Time")
        check(f"the server's answer to {path} ({resp.status}) carries X-Time within 2 s of UTC",
              xt is not None and abs(int(xt) - time.time()) <= 2,
              f"X-Time {xt}, off {int(xt) - time.time():+.1f} s" if xt else "none")

    # 2. the BL616's clock from the server (kept on the RTC through resets: after one it may need no set)
    c, sets = bl_clock()
    check("the BL616's clock: within 5 s of UTC", c is not None and abs(c - time.time()) <= 5,
          f"off {c - time.time():+.1f} s, set {sets} times" if c else "no clock line")

    # 3. no step for a small drift: two check-ins leave the count
    got = [next_checkin() for _ in range(2)]
    r.tcp_check("two check-ins")
    c2, sets2 = bl_clock()
    check("two check-ins later: set the same number of times (drift <= 5 s: no step)",
          None not in got and sets2 == sets and c2 is not None and abs(c2 - time.time()) <= 5,
          f"check-ins {got}, set {sets} -> {sets2}, off {c2 - time.time():+.1f} s" if c2 else "no clock")

    # 4. 30 s off: the next check-in's X-Time sets it back
    bl(f"clock {int(time.time()) + 30}", 2)
    c0, s0 = bl_clock()
    got = next_checkin()
    c, s1 = bl_clock()
    check("30 s off: the next check-in sets it back (within 2 s of UTC)",
          got is not None and s1 == s0 + 1 and c is not None and abs(c - time.time()) <= 2,
          f"check-in {got:.0f} s later, set {s0} -> {s1}, off {c - time.time():+.1f} s" if got and c
          else f"no check-in ({got})")
    if got is not None:
        set_times.append(got)
    r.set("^Clock error", f"BL616 {c - time.time():+.1f} s after the server set it ({r.date})" if c else None)

    # 5. 3 s off: the next check-in leaves it (<= 5 s)
    bl(f"clock {int(time.time()) + 3}", 2)
    c0, s0 = bl_clock()
    got = next_checkin()
    c, s1 = bl_clock()
    check("3 s off: the next check-in leaves it (no step)", got is not None and s1 == s0
          and c is not None and 1 <= c - time.time() <= 5,
          f"set {s0} -> {s1}, off {c - time.time():+.1f} s" if c else "no clock")
    bl(f"clock {int(time.time())}", 2)  # back on time

    # 6. kept through a reset (the RTC in HBN RAM)
    r.reboot()
    c, _ = bl_clock()
    check("after a reset: still within 5 s of UTC (kept on the RTC)", c is not None and abs(c - time.time()) <= 5,
          f"off {c - time.time():+.1f} s" if c else "no clock")

    # 7. kept through a firmware switch: the setup firmware reads the same wall-clock pair (the set count is each
    #    image's own, from 0 after the switch: a set there = the clock was lost)
    switch_off = []
    check("main -> setup (no user)", hold_setup(dev) is not None, str(firmware()))
    c, n = bl_clock()
    check("in the setup firmware: within 2 s of UTC, no set needed", c is not None and abs(c - time.time()) <= 2
          and n == 0, f"off {c - time.time():+.1f} s, set {n} times" if c else "no clock")
    if c is not None:
        switch_off.append(c - time.time())

    # 8. set by the setup firmware too: 30 s off there, its check-in sets it, the main firmware reads the same
    bl(f"clock {int(time.time()) + 30}", 2)
    t = release_setup(dev)          # this phone a user again, `switch_to_main now`: the setup's check-in, the switch
    c, _ = bl_clock()
    check("30 s off in the setup firmware: its check-in set it, the main firmware reads it within 2 s of UTC",
          t is not None and c is not None and abs(c - time.time()) <= 2,
          f"main after {t:.0f} s, off {c - time.time():+.1f} s" if t and c else f"main {t}, clock {c}")
    if c is not None:
        switch_off.append(c - time.time())
    r.set("^Clock after a firmware switch", ("switch: " + ", ".join(f"{x:+.1f} s" for x in switch_off) +
                                             f"; 10 HBN wakes: not run (HBN not built) ({r.date})")
          if switch_off else None)

    # 10. no clock at all: `clock 0`, the first check-in (certificate dates ignored only then) sets it
    bl("clock 0", 2)
    c0, s0 = bl_clock()
    got = next_checkin()
    c, s1 = bl_clock()
    check("no clock (0): the first check-in passes and sets it within 2 s of UTC",
          got is not None and s1 == s0 + 1 and c is not None and abs(c - time.time()) <= 2,
          f"check-in {got:.0f} s, set {s0} -> {s1}, off {c - time.time():+.1f} s" if got and c else f"no check-in ({got})")
    if got is not None:
        set_times.append(got)
    r.tcp_check("the check-in without a clock")

    # 12. the drift over a day (--day only)
    if DAY:
        intervals(dev, checkin=86400)
        bl("presence now", 1, r"check-in now|not found")       # takes the 24 h interval now
        log("step 12: 24 h without a check-in; the clock read then")
        time.sleep(86400)           # deliberate: the drift needs the day to pass (only with --day)
        c0, _ = bl_clock()
        r.set("^RTC drift per day", f"{c0 - time.time():+.1f} s over 24 h ({r.date})" if c0 else None)
    else:
        r.set("^RTC drift per day", "n/a: measured only with --day (24 h, step 12)")
finally:
    # the bench as found: the clock on time, this phone the user, the main firmware, the product interval
    bl(f"clock {int(time.time())}", 2)
    register(dev)
    if firmware() != "main":
        release_setup(dev)
    intervals(dev)
if set_times:
    st = max(set_times)
    r.set("speed", f"a wrong clock set right {st:.1f} s after `presence now` (the next check-in's X-Time); top: one "
                   "check-in (test115)")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

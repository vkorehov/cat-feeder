#!/usr/bin/env python3
"""test114: the server drives the main firmware's check-in interval per device, on USB power
at the bench, no hand: PUT /v1/devices/<id>/intervals, the board's `presence`, the server's last_seen_s.
The check-ins at 5 s are the repeated operation: 8 of them
are the leak test (a `mem` after each, mem_leak.py) and each one's TCP check (no connection left).
    tests/test114-server-checkin-schedule/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import board_checkin, board_id, device, firmware, intervals, server_start, server_stop   # noqa: E402

DEFAULT_S = 60                  # the bench deploy's FEEDER_CHECKIN_S (server/deploy.sh)
CYCLES = 8                      # check-ins for the leak verdict (mem_leak.py's minimum)
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def check_in_times(n, secs):
    """the times of the next n check-ins (the server's last_seen_s falling back), within secs"""
    t0, got, prev = time.time(), [], None
    while time.time() - t0 < secs and len(got) < n:
        s = device(dev).get("last_seen_s", -1)
        if prev is not None and s < prev:
            got.append(time.time())
        prev = s
        time.sleep(0.3)
    return got


def wait(pred, secs, step=0.3):
    t0 = time.time()
    while time.time() - t0 < secs:
        if pred():
            return time.time() - t0
        time.sleep(step)
    return None


def bl_free():
    m = re.search(r"free (\d+) largest \d+ min (\d+)", bl("mem", 1.5, r"min \d+"))
    return (int(m.group(1)), int(m.group(2))) if m else None


def checkin_now(secs=10):
    """a check-in asked now, read to its end ([WIFI_CHK] line, as test113): its seconds, None if not in secs"""
    t0 = time.time()
    out = bl("presence now", secs, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    return time.time() - t0 if "[WIFI_CHK]" in out else None


r = Run(__file__)
dev = board_id()
fw = firmware()
if fw != "main":
    r.finish(f"not run: the board runs {fw or 'nothing'}, not the main firmware", False)
    sys.exit(1)
took5 = gaps = None
durations = []
try:
    intervals(dev)                           # the defaults (a run before may have left an override)
    wait(lambda: board_checkin() == DEFAULT_S and "check-in state 0x" in bl("presence", 2, r"missed \d+"), 15)
    mem0 = bl_free()                         # after a check-in: the Wi-Fi's memory is taken by then
    r.sample("start")

    # 1. the default
    check(f"default: check-in every {DEFAULT_S} s (the bench server's)", board_checkin() == DEFAULT_S,
          f"check-in every {board_checkin()} s")

    # 2. the check-in interval per device: 5 s, taken at the check-in asked at once (intervals(): `presence now`)
    intervals(dev, checkin=5)
    took5 = wait(lambda: board_checkin() == 5, 15)
    times = check_in_times(3, 30)            # 3 check-ins 5 s + ~2 s apart: ~15 s, bound 2x
    gaps = [round(b - a) for a, b in zip(times, times[1:])]
    check("PUT checkin 5: the board on it at its next check-in (asked at once)", took5 is not None,
          f"{took5:.1f} s after the PUT" if took5 is not None else "not in 15 s")
    # the interval runs from the end of a check-in to the next start: 5 s + the check-in's join and TLS session
    check("PUT checkin 5: check-ins 5 s + the check-in apart", len(gaps) == 2 and all(4 <= g <= 15 for g in gaps),
          f"gaps {gaps} s")

    # 2b. the repeated check-ins: the leak test and the TCP check of each (skill feeder-test-metrics 5b)
    r.leak_from = len(r.samples)
    r.sample("before the check-ins")
    for i in range(CYCLES):
        d = checkin_now()
        check(f"check-in {i + 1}: ends within 10 s", d is not None, f"{d:.1f} s" if d else "no [WIFI_CHK] line")
        if d:
            durations.append(d)
        r.tcp_check(f"check-in {i + 1}")    # also the cycle's `mem` sample

    # 3. kept across a reset with the server down: the main firmware keeps the server's interval in HBN RAM
    #    (presence.c, metrics_checkin_set: built). Read right after the start: three starts without a check-in send it
    #    to setup (the boot guard), so one start only
    server_stop()
    try:
        r.reboot(20)
        kept = 0
        t = time.time()
        while not kept and time.time() - t < 10:
            kept = board_checkin()
            time.sleep(0.2)
    finally:
        server_start()
        intervals(dev, checkin=5)            # kept by the server through its restart (state.go); set again all the same
    check("a reset with the server down: the board keeps the server's 5 s", kept == 5,
          f"check-in every {kept} s after the reset (0: no interval kept)")
    back = wait(lambda: firmware() == "main" and board_checkin() == 5, 30)
    check("the server back: the main firmware on 5 s", back is not None, f"{back:.1f} s" if back else str(firmware()))
    d = checkin_now()
    check("the server back: a check-in ends", d is not None)
    r.tcp_check("the check-in after the reset")

    # 4. back to the default
    intervals(dev)
    took = wait(lambda: board_checkin() == DEFAULT_S, 15)
    check(f"PUT 0: back on {DEFAULT_S} s", took is not None, f"{took:.0f} s" if took is not None else "not in 15 s")
    # a check-in under way holds the TLS session's heap: read once it is over
    wait(lambda: mem0 and (bl_free() or (0,))[0] >= mem0[0] - 1024, 10)
    mem1 = bl_free()
    check("the BL616's free heap kept", mem0 and mem1 and mem1[0] >= mem0[0] - 1024, f"{mem0} -> {mem1}")
    r.sample("end")
finally:
    server_start()
    intervals(dev)                           # the bench default again, whatever failed
if took5 is not None:
    r.set("Interval taken", f"check-in 5 s taken {took5:.1f} s after the PUT; check-ins then {gaps} s apart ({r.date})")
if durations:
    r.set("speed", f"check-in asked -> ended (`presence now` -> [WIFI_CHK]) min {min(durations):.2f} / max "
                   f"{max(durations):.2f} s over {len(durations)}; the interval taken at the next check-in (top: at once, "
                   f"one check-in) ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

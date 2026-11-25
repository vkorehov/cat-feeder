#!/usr/bin/env python3
"""test009: the Hall sensor alone, assisted (README steps 1-4 and 6). The runner tells the person to bring the magnet
over U2 with one face, take it away, turn it over, ...; `hall` (motor.c: `hall: on` = IO11 low) is polled until the
change is seen, then read 5 times more (no bounce). 4 rounds x 2 poles = 8 on/off cycles, a `mem` sample after each.
Step 6 (distances) is asked only when run in a terminal (the person types the ruler's mm). Step 5 needs `hall watch`
(to add). Main firmware on USB-C 1.
    tests/test009-hall-sensor/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402

HAND_S = 30            # a person reads one line and moves a magnet: seconds (skill feeder-test-speed 3)
ROUNDS = 4
checks = []
hand_s = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def hall():
    """True (magnet), False, None without an answer"""
    m = re.search(r"hall: (on|off)", bl("hall", 1, r"hall: (?:on|off)|not found"))
    return None if m is None else m.group(1) == "on"


def wait(r, what, want):
    """a hand step: tell the person, poll `hall` until want, then 5 reads the same (no bounce); True/False"""
    t0 = time.time()
    got = r.hand(what, lambda: hall() is want or None, HAND_S)
    if got is None:
        return False
    hand_s.append(time.time() - t0)
    reads = [hall() for _ in range(5)]
    check(f"{'on' if want else 'off'} held, no bounce (5 reads)", all(x is want for x in reads), str(reads))
    return all(x is want for x in reads)


def ask_mm(what):
    """a ruler reading from the person (a terminal only), None otherwise"""
    if not sys.stdin.isatty():
        return None
    try:
        v = input(f"{what} - type the distance in mm (Enter to skip): ").strip()
        return float(v) if v else None
    except (ValueError, EOFError):
        return None


r = Run(__file__)
r.sample("start")
dist = {}
try:
    reads = [hall() for _ in range(5)]
    check("at rest: `hall: off` in 5 reads", reads == [False] * 5, str(reads))
    if reads != [False] * 5:
        raise SystemExit
    r.leak_from = len(r.samples)
    for rnd in range(1, ROUNDS + 1):
        for face in ("one face", "the other face"):
            ok = wait(r, f"round {rnd}: hold the magnet with {face} flat over U2, about 3 mm above", True)
            check(f"round {rnd}, {face}: `hall: on`", ok)
            back = wait(r, f"round {rnd}: take the magnet away, over 5 cm from U2", False)
            check(f"round {rnd}, {face}: `hall: off` again", back)
            r.sample(f"round {rnd} {face}")
            if not (ok and back):
                raise SystemExit
    if sys.stdin.isatty():
        for face in ("one face", "the other face"):
            on = r.hand(f"distances, {face}: lay the magnet on the ruler at 30 mm from U2 and slide it slowly "
                        "towards U2 until the runner says seen", lambda: hall() is True or None, 60)
            op = ask_mm(f"{face}: where the magnet is now (operate)") if on else None
            off = r.hand(f"{face}: now slide it slowly back until the runner says seen",
                         lambda: hall() is False or None, 60)
            rel = ask_mm(f"{face}: where the magnet is now (release)") if off else None
            dist[face] = (op, rel)
except SystemExit:
    log("stopped: a step failed (stop on any issue)")
r.sample("end")
r.set("^On / off seen", f"{sum(1 for c in checks if c[1] and '`hall: on`' in c[0])} on, "
                        f"{sum(1 for c in checks if c[1] and 'off` again' in c[0])} off of {ROUNDS * 2} each, both "
                        f"faces ({r.date})")
r.set("^Operate / release", ("; ".join(f"{f}: operate {d[0]} mm, release {d[1]} mm" for f, d in dist.items())
                             if dist else "n/a: not run in a terminal (the ruler's mm are typed in)") + f" ({r.date})")
if hand_s:
    r.set("^Hand step", f"{max(hand_s):.1f} / {sum(hand_s) / len(hand_s):.1f} s over {len(hand_s)} (bound {HAND_S} s)"
                        f" ({r.date})")
r.set("speed", f"n/a: the 20 Hz sampling needs `hall watch` (to add), README step 5 ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

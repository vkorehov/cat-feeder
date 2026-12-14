#!/usr/bin/env python3
"""test010: the fill sensors covered by hand, one part at a time (assisted; user 2026-11-25: "ask me to cover the LEDs
one by one"). The runner says which phototransistor (Q1..Q4) or IR LED (D2 D3 D5 D6) to cover, polls `level raw 1`
until exactly one beam reads blocked, records it, asks to uncover, waits for all free. Main firmware on USB-C 1.
    tests/test010-fill-sensor-by-hand/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402

HAND_S = 60            # a person reads the line and covers a part: seconds, not minutes (skill feeder-test-speed)
PERCENT = {0: 20, 1: 40, 2: 60, 3: 80}       # LEVELn -> the beam's height in % of the serving (Q1 = LEVEL0 lowest: V1, 2026-11-25)
QS = [("Q1", 0), ("Q2", 1), ("Q3", 2), ("Q4", 3)]
LEDS = ["D2", "D3", "D5", "D6"]
LINE_RE = r"level: (-?\d+) (-?\d+) (-?\d+) (-?\d+) mV, blocked ([0-9a-f]+)"
checks = []
hand_s = []            # covered -> seen per hand step (the Metrics row)


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def read():
    """(the four lit mV, the blocked mask) from one `level raw 1`, None without an answer"""
    m = re.search(LINE_RE, bl("level raw 1", 2, LINE_RE))
    return ([int(m.group(i)) for i in range(1, 5)], int(m.group(5), 16)) if m else None


def wait_mask(r, what, want_one=None, want_mask=None):
    """a hand step: tell the person `what`, poll until the mask is want_mask, or (want_one) exactly one beam blocked;
    returns (mV, mask) or None at the bound"""
    def seen():
        v = read()
        if v is None:
            return None
        mv, mask = v
        if want_mask is not None:
            return v if mask == want_mask else None
        return v if mask and mask & (mask - 1) == 0 and (want_one is None or mask == 1 << want_one) else None
    t0 = time.time()
    v = r.hand(what, seen, HAND_S)
    if v is not None:
        hand_s.append(time.time() - t0)
    return v


r = Run(__file__)
r.sample("start")
r.leak_from = len(r.samples)          # a `mem` after every uncover: 16 snapshots over a few hundred reads
qmv, leds = {}, {}
amb, read_us = [], None
try:
    # 1. all free
    base = [read() for _ in range(5)]
    ok = all(b is not None and b[1] == 0 for b in base)
    check("all four beams free, nothing covered (5 reads)", ok, str([b and b[1] for b in base]))
    if not ok:
        raise SystemExit
    out = bl("level", 2, r"read in \d+ us[^\n]*\n")
    amb = re.findall(r"LEVEL(\d) \(\d+ %\) ambient (-?\d+) mV, lit (-?\d+) mV", out)
    m = re.search(r"read in (\d+) us", out)
    read_us = int(m.group(1)) if m else None
    check("`level` answers with four beams and its read time", len(amb) == 4 and read_us is not None, str(amb))
    log("ambient / lit per beam:", amb)
    for rnd in (1, 2):
        # 2. each phototransistor covered: only its own LEVEL goes blocked
        for q, lv in QS:
            got = wait_mask(r, f"pass {rnd}: cover phototransistor {q} (LEVEL{lv}, the {PERCENT[lv]} % beam) with a "
                               "finger, leave the others free", want_one=lv)
            check(f"pass {rnd}: {q} covered -> only LEVEL{lv} blocked", got is not None,
                  f"{got[0][lv]} mV covered" if got else f"not seen in {HAND_S} s")
            if got:
                qmv.setdefault(q, []).append(got[0][lv])
            back = wait_mask(r, f"pass {rnd}: uncover {q}", want_mask=0)
            check(f"pass {rnd}: {q} uncovered -> all free", back is not None,
                  f"{back[0][lv]} mV free" if back else "")
            r.sample(f"pass {rnd} {q}")
            if got is None or back is None:
                raise SystemExit
        # 3. each IR LED covered: exactly one beam goes blocked; which one is the map
        for d in LEDS:
            got = wait_mask(r, f"pass {rnd}: cover IR LED {d} (emitter board) with a finger, leave the others free")
            lv = got[1].bit_length() - 1 if got else None
            check(f"pass {rnd}: {d} covered -> exactly one beam blocked", got is not None,
                  f"LEVEL{lv} ({PERCENT[lv]} %)" if got else f"not seen in {HAND_S} s")
            if got:
                leds.setdefault(d, []).append(lv)
            back = wait_mask(r, f"pass {rnd}: uncover {d}", want_mask=0)
            check(f"pass {rnd}: {d} uncovered -> all free", back is not None)
            r.sample(f"pass {rnd} {d}")
            if got is None or back is None:
                raise SystemExit
    # the map: four LEDs on four beams, the same both passes; D2 expected on the lowest (electronics/README.md)
    first = {d: v[0] for d, v in leds.items()}
    check("each IR LED lights a different beam", len(set(first.values())) == len(LEDS), str(first))
    check("the same LED -> beam map on both passes", all(len(set(v)) == 1 for v in leds.values()), str(leds))
    check("D2 lights the lowest beam (LEVEL0, 20 %)", first.get("D2") == 0, f"D2 -> LEVEL{first.get('D2')}")
    for q, v in qmv.items():
        check(f"{q} covered mV within 10 % on both passes", len(v) == 2 and abs(v[0] - v[1]) <= 0.1 * max(v), str(v))
except SystemExit:
    log("stopped: a step failed (stop on any issue)")
r.sample("end")
r.set("^Free / covered mV per phototransistor", "; ".join(f"{q} covered {v} mV" for q, v in qmv.items()) or None)
if read_us is not None:   # the cycle reads while the disc moves: 10 ms = 3 steps at 320 steps/s on 30 : 1 (5 at 513 on 48.1 : 1: the same disc angle; DESIGN.md 10)
    r.set("speed", f"one `level` read {read_us / 1000:.1f} ms = {read_us / 100:.0f} % of the 10 ms budget (3 steps at "
                   f"320 steps/s) ({r.date})")
r.set("^Ambient mV per beam", ("room: " + ", ".join(f"LEVEL{n} {a} mV" for n, a, _ in amb) +
                               "; dark / torch: n/a, not in run.py (the board cannot tell the room's light changed: "
                               "README step 4 by hand)") if amb else None)
r.set("^Hand step", f"{max(hand_s):.1f} s max, {sum(hand_s) / len(hand_s):.1f} s mean over {len(hand_s)} (bound "
                    f"{HAND_S} s)" if hand_s else None)
r.set("^LED -> beam map", ", ".join(f"{d} -> LEVEL{v[0]} ({PERCENT[v[0]]} %)" for d, v in leds.items()) or None)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""The four fill-level beams live on the terminal, about five reads a second, until Ctrl-C (a look while a hand, a
card or granules go through the chamber, or while a plug is wiggled). One line per read: the time, each beam's lit
reading in mV with FREE / BLOCKED (the firmware's threshold), a bar. Reads `level raw 1` on the main firmware's
console (/dev/feeder-bl616); nothing else may use the console meanwhile. The motor is not moved.
    tools/level_live.py          all four beams
    tools/level_live.py 1        only LEVEL1 (any of 0 1 2 3, several allowed), with a long bar
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "test-runner"))
from bench import bl  # noqa: E402

NAMES = ("LEVEL0 20%", "LEVEL1 40%", "LEVEL2 60%", "LEVEL3 80%")
SHOW = [int(a) for a in sys.argv[1:] if a in ("0", "1", "2", "3")] or [0, 1, 2, 3]
BAR = 8 if len(SHOW) > 1 else 60
try:
    while True:
        m = re.search(r"level: (-?\d+) (-?\d+) (-?\d+) (-?\d+) mV, blocked ([0-9a-f]+)",
                      bl("level raw 1", 1.0, r"level: -?\d+ -?\d+ -?\d+ -?\d+ mV, blocked [0-9a-f]+"))
        if not m:
            print(time.strftime("%H:%M:%S"), "no answer from the board", flush=True)
            continue
        mask = int(m[5], 16)
        cells = []
        for i in SHOW:
            mv = int(m[i + 1])
            cells.append(f"{NAMES[i]} {mv:4d} mV {'BLOCKED' if mask >> i & 1 else 'free   '} {'#' * (mv * BAR // 3200):{BAR}s}")
        print(time.strftime("%H:%M:%S"), " | ".join(cells), flush=True)
except KeyboardInterrupt:
    pass

#!/usr/bin/env python3
"""How long the cells took to charge after each plug-in, from the server's metrics.jsonl (every check-in's `bat` and
`chg`; chg = USB power present, not the charger's own state, so "full" is the reading reaching --full).
On the Pi, nothing to install:
  ssh pi@192.168.1.159 'python3 - 7C3E8262BA4F feeder-server/metrics.jsonl' < tools/charge_time.py
One line per time on USB: the start, the last reading on the cell, the minutes to 3400 mV (a retry is allowed again,
server/watch.go RetryMinMV), 4100 and full, and the end. The readings on USB sit above the cell's rest voltage."""
import argparse
import datetime as dt
import json

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("device")
ap.add_argument("metrics")
ap.add_argument("--full", type=int, default=4175, help="mV that counts as full (it settles at 4176-4181 on USB)")
ap.add_argument("--min", type=float, default=10, help="leave out plug-ins shorter than this many minutes")
ap.add_argument("--from-mv", type=int, default=9999, help="only charges starting at or under this")
a = ap.parse_args()

runs, prev = [], None
for line in open(a.metrics):
    if a.device not in line:
        continue
    x = json.loads(line)
    if x.get("device") != a.device or x.get("bat", -1) < 0:
        continue
    t = dt.datetime.fromisoformat(x["at"].replace("Z", "+00:00"))
    if x["chg"]:
        if prev is None or not prev[2]:
            runs.append({"start": t, "from": prev[1] if prev else x["bat"], "on": [], "end": None})
        runs[-1]["on"].append((t, x["bat"]))
    elif prev and prev[2]:
        runs[-1]["end"] = t
    prev = (t, x["bat"], x["chg"])

for r in runs:
    last = r["on"][-1]
    if (last[0] - r["start"]).total_seconds() / 60 < a.min and r["end"] or r["from"] > a.from_mv:
        continue
    marks = []
    for mv in (3400, 4100, a.full):
        hit = next((t for t, b in r["on"] if b >= mv), None)
        marks.append(f"{mv} mV " + (f"after {(hit - r['start']).total_seconds() / 60:.0f} min" if hit else "not reached"))
    end = f"unplugged after {(r['end'] - r['start']).total_seconds() / 60:.0f} min" if r["end"] else \
        f"still on USB, {last[1]} mV at the last check-in ({(last[0] - r['start']).total_seconds() / 60:.0f} min)"
    print(f"{r['start'].astimezone():%Y-%m-%d %H:%M} from {r['from']} mV: {', '.join(marks)}; {end}")

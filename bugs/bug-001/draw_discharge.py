"""discharge.png: the live discharge of the feeder's two cells from the full charge of 2026-12-14 on: the resting
voltage and the lowest voltage in each feeding. Data in discharge/ (from the server's metrics.jsonl and feeds.jsonl:
rest.csv is the median `bat` per 10 minutes, feedings.csv one row per feeding, Riga time).
~/.local/opt/plot-venv/bin/python draw_discharge.py"""
import csv, os
import datetime as d
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as md

os.chdir(os.path.dirname(os.path.abspath(__file__)))
def t(s): return d.datetime.strptime(s, "%Y-%m-%d %H:%M")
rest = list(csv.DictReader(open("discharge/rest.csv")))
allf = list(csv.DictReader(open("discharge/feedings.csv")))
feeds = [f for f in allf if f["bat_min_mv"] not in ("", "0", "None")]
end = next(f for f in allf if f["result"] == "reset")          # the board lost its power in it: no lowest reading
INK, MUTED, GRID, REST, LOAD = "#1f2328", "#59636e", "#e6e8eb", "#2a78d6", "#eb6834"

fig, ax = plt.subplots(figsize=(9, 5.4))
cell = [r for r in rest if r["charging"] == "0"]
ax.plot([t(r["riga_time"]) for r in cell], [int(r["bat_mv"]) / 1000 for r in cell], color=REST, lw=2, label="At rest (check-ins)")
fx, fy = [t(f["riga_time"]) for f in feeds], [int(f["bat_min_mv"]) / 1000 for f in feeds]
ax.plot(fx, fy, color=LOAD, lw=1, alpha=.5)
ax.plot(fx, fy, color=LOAD, ls="", marker="o", ms=6, mec="white", mew=1, label="Lowest in a feeding (motor on)")
ax.axvline(t(end["riga_time"]), color=INK, lw=1)
ax.text(t(end["riga_time"]) - d.timedelta(hours=3), 4.0, "24 Dec 22:00:\nthe feeding resets\nthe board", ha="right", va="top", fontsize=9, color=INK)
ax.axhline(3.5, color=MUTED, lw=1, ls=(0, (3, 3)))
ax.text(fx[0], 3.49, "3.5 V: full motor supply down to here (bench, 2026-12-13)", fontsize=9, color=MUTED, va="top")
for day, h in ((16, 8.6), (20, 22.3)):                       # the two short plug-ins
    x = d.datetime(2026, 12, day) + d.timedelta(hours=h)
    y = min(cell, key=lambda r: abs(t(r["riga_time"]) - x))
    ax.annotate("USB, a few minutes", (x, int(y["bat_mv"]) / 1000), xytext=(0, 26), textcoords="offset points", ha="center",
                fontsize=9, color=MUTED, arrowprops=dict(arrowstyle="-", color=MUTED, lw=.8))
i = fy.index(min(fy))
ax.annotate("%.2f V" % fy[i], (fx[i], fy[i]), xytext=(-9, 0), textcoords="offset points", ha="right", va="center", fontsize=10, color=INK)
last = [r for r in cell if t(r["riga_time"]) < t(end["riga_time"]).replace(minute=0)][-1]
ax.annotate("%.2f V" % (int(last["bat_mv"]) / 1000), (t(last["riga_time"]), int(last["bat_mv"]) / 1000), xytext=(7, 0),
            textcoords="offset points", ha="left", va="center", fontsize=10, color=INK)
ax.set_ylim(min(2.6, min(fy) - .1), 4.3)
ax.set_xlim(right=t(last["riga_time"]) + d.timedelta(hours=20))
ax.set_ylabel("Battery (V)", color=INK)
ax.xaxis.set_major_locator(md.DayLocator())
ax.xaxis.set_major_formatter(md.DateFormatter("%-d Dec"))
ax.grid(axis="y", color=GRID, lw=1)
ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(GRID)
ax.tick_params(colors=MUTED, length=0)
ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=INK)
fig.suptitle("Feeder battery from the full charge of 14 Dec 2026: two cells, %d feedings served" % len(feeds), x=0.02, ha="left", fontsize=12, color=INK)
fig.tight_layout(rect=(0, 0, 1, .98))
fig.savefig("discharge.png", dpi=130, facecolor="white")

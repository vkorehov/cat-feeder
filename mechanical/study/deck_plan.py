"""Plan of the lower part's ribs and honeycomb, drawn from build_feeder.py's own numbers -> deck_ribs_plan.png.
   <venv with matplotlib>/bin/python deck_plan.py"""
import io, contextlib, os
D = os.path.dirname(os.path.abspath(__file__))
g = {"PART": None}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(os.path.join(D, "..", "build_feeder.py")).read(), g)
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle
fig, ax = plt.subplots(figsize=(15, 8.5), dpi=110)
P = lambda pts, **k: ax.add_patch(Polygon([(x, -z) for x, z in pts], closed=True, **k))
deck = P(g["DECK_LOWER"], fc="none", ec="none")
for i, c in enumerate(g["HEX_CELLS"]):
    h = P(c, fc="#e9eef5", ec="none"); h.set_clip_path(deck)
bg = ax.add_patch(Rectangle((-60, -60), 200, 200, fc="#f08c00", ec="none", zorder=0.5, label="NEW honeycomb walls 1.2 mm, 8 mm high (top level with the bearing block)")); bg.set_clip_path(deck)
P(g["DECK_LOWER"], fc="none", ec="#44546a", lw=1.5)
for r in g["HEX_KEEP_RECTS"].values():
    k = ax.add_patch(Rectangle((r[0], -r[3]), r[2] - r[0], r[3] - r[1], fc="#e9eef5", ec="none")); k.set_clip_path(deck)
for x, z, d in g["HEX_KEEP_CIRCLES"].values():
    ax.add_patch(Circle((x, -z), d / 2, fc="#e9eef5", ec="none"))
for n, c in (("A", "ROOT_A"), ("B", "ROOT_B"), ("C", "ROOT_C")):
    P(g["_strip"](*g[c]), fc="#7048e8", ec="none", label="NEW root ribs A, B, C from the chamber" if n == "A" else None)
r = g["IDLER_BLOCK_EXT"]; ax.add_patch(Rectangle((r[0], -r[3]), r[2] - r[0], r[3] - r[1], fc="#9aa5b5", ec="#44546a", lw=0.8, label="NEW bearing block run on to the motor"))
for i, r in enumerate([g["MOTOR_WALL2"]] + g["MOTOR_TIES"]):
    ax.add_patch(Rectangle((r[0], -r[3]), r[2] - r[0], r[3] - r[1], fc="#0b7285", ec="none", label="NEW second wall beside the motor + two ties, full height" if i == 0 else None))
P(g["MOTOR_RIBS"], fc="#7f8fa6", ec="none", label="motor walls (as today)")
P(g["BACK_RIB"], fc="#a9b4c4", ec="none", label="back rib (as today)")
P(g["EDGE_RIB"], fc="#d6336c", ec="none", label="NEW edge rib, full height (to the parting face)")
P(g["EDGE_RIB_LOW"], fc="#f4a3c0", ec="#d6336c", lw=0.8, label="NEW edge rib under the battery tray (1.5 mm lower: the tray is above)")
P(g["EDGE_RIB_TONGUE"], fc="#ffd43b", ec="#d6336c", lw=0.8, label="NEW edge rib along the tongue into the tray screw column (same height)")
P(g["INNER_RIB"], fc="#1c7ed6", ec="none", label="NEW inner rib, full height")
P(g["INNER_RIB_LOW"], fc="#74c0fc", ec="#1c7ed6", lw=0.8, label="NEW inner rib, low (under the stop arm)")
for i, w in enumerate(g["VIB_WEBS"]):
    ax.add_patch(Rectangle((w[0], -w[3]), w[2] - w[0], w[3] - w[1], fc="#2f9e44", ec="none", label="NEW webs: vibrator ring to the ribs" if i == 0 else None))
for q in g["PCB_POSTS"]:
    ax.add_patch(Rectangle((q[0], -q[3]), q[2] - q[0], q[3] - q[1], fc="#868e96", ec="#343a40", lw=0.6))
er = g["EDGE_POST"]; ax.add_patch(Rectangle((er[0], -er[3]), er[2] - er[0], er[3] - er[1], fc="#868e96", ec="#343a40", lw=0.8)); ax.text(er[2] + 1, -(er[1] + er[3]) / 2, "tray screw\ncolumn", fontsize=7, va="center")
r = g["IDLER_BLOCK_RECT"]; ax.add_patch(Rectangle((r[0], -r[3]), r[2] - r[0], r[3] - r[1], fc="#c8cfda", ec="#44546a", lw=0.8)); ax.text((r[0] + r[2]) / 2, -(r[1] + r[3]) / 2, "middle gear's\nbearing block", ha="center", va="center", fontsize=8)
ax.add_patch(Circle((g["VIB_X"], -g["VIB_Z"]), g["VIB_RING_OD"] / 2, fc="#fff3bf", ec="#b08900", lw=1.2)); ax.text(g["VIB_X"], -g["VIB_Z"], "vibration\nmotor\n(not moved)", ha="center", va="center", fontsize=8)
mb = g["MOTOR_BODY"] / 2; ax.add_patch(Rectangle((g["PINION_X"] - mb, g["PINION_Z"] - mb), 2 * mb, 2 * mb, fc="none", ec="#44546a", ls="--", lw=1)); ax.text(g["PINION_X"], g["PINION_Z"], "stepper", ha="center", va="center", fontsize=9)
ax.add_patch(Rectangle((g["PCB_X0"], -g["PCB_W"] / 2), g["PCB_L"], g["PCB_W"], fc="#d3f9d8", ec="#2b8a3e", lw=1, alpha=0.7)); ax.text(g["PCB_X0"] + g["PCB_L"] / 2, 0, "controller board", ha="center", va="center", fontsize=9)
ax.add_patch(Circle((0, 0), g["CHAMBER_OD"] / 2, fc="none", ec="#44546a", lw=1)); ax.text(0, 0, "chamber\n(pipe)", ha="center", va="center", fontsize=9)
for x, z in g["HOLDER_LEGS"]:
    ax.add_patch(Circle((x, -z), 3.2, fc="white", ec="#44546a", lw=0.8))
ax.text(g["HOLDER_LEGS"][2][0] - 5, -g["HOLDER_LEGS"][2][1], "holder leg screws", ha="right", va="center", fontsize=7)
old = [(g["EDGE_X"], 57.0), (g["VIB_DECK"][0], 57.0), (g["VIB_DECK"][0], g["TONGUE_Z"])]
ax.plot([p[0] for p in old], [p[1] for p in old], color="#868e96", ls=":", lw=1.2, label="deck edge before (stepped in 2.3 mm)")

ax.set_aspect("equal"); ax.set_xlim(-50, 120); ax.set_ylim(-50, 118); ax.invert_yaxis()
ax.set_xlabel("X, mm (plan)"); ax.set_ylabel("-Z, mm"); ax.set_title("Cat feeder lower deck: ribs and honeycomb (plan view, after the review 2026-11-29)")
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7, frameon=True); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(os.path.join(D, "deck_ribs_plan.png")); print("saved")

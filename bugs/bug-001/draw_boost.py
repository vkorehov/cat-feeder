"""boost_sweep.png: the 2026-12-13 sweep on short leads (HISTORY.md): VMOT, the torque against full and the supply's
current and the power taken over the voltage at the board, both windings held on. python3 draw_boost.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# supply set (= at the board, short leads), VMOT in the hold on the scope, the supply's current (user's reading)
D = [(4.4, 10.06, 1.83), (4.3, 10.03, 1.91), (4.2, 10.02, 1.95), (4.1, 10.03, 2.01), (4.0, 10.01, 2.08),
     (3.9, 10.01, 2.16), (3.8, 10.02, 2.26), (3.7, 10.00, 2.37), (3.6, 9.98, 2.51), (3.5, 9.96, 2.62),
     (3.4, 9.84, 2.67), (3.3, 9.64, 2.73), (3.2, 9.39, 2.86), (3.1, 9.05, 2.70), (3.0, 8.67, 2.50),
     (2.9, 8.26, 2.33), (2.8, 7.81, 2.07), (2.7, 7.30, 1.85), (2.6, 6.75, 1.65), (2.5, 6.19, 1.42)]
HELD = 10.02                      # the level held from 4.4 to 3.7 V (scope)
x = [d[0] for d in D]
INK, MUTED, GRID, LINE = "#1f2328", "#59636e", "#e6e8eb", "#2f6fde"
panels = [("Motor supply VMOT in the hold (V, scope)", [d[1] for d in D], (5, 11), "%.2f"),
          ("Torque against full (%; goes with VMOT, no current regulation)", [100 * d[1] / HELD for d in D], (50, 105), "%.0f"),
          ("Supply current (A)", [d[2] for d in D], (1, 3.2), "%.2f"),
          ("Power taken from the supply (W; voltage x current)", [d[0] * d[2] for d in D], (3, 10), "%.1f")]
fig, axes = plt.subplots(4, 1, figsize=(8, 11.5), sharex=True)
for ax, (title, y, lim, fmt) in zip(axes, panels):
    ax.axvspan(3.5, 4.45, color="#f3f5f7", lw=0)             # the boost regulates here
    ax.axvline(2.4, color=MUTED, lw=1, ls=(0, (3, 3)))
    ax.plot(x, y, color=LINE, lw=2, marker="o", ms=5, mfc=LINE, mec="white", mew=1)
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_ylim(*lim)
    ax.grid(axis="y", color=GRID, lw=1)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    for v in (4.4, 3.5, 3.2, 3.0, 2.5):                       # a few direct labels, not every point
        k = x.index(v)
        ax.annotate(fmt % y[k], (v, y[k]), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9, color=INK)
axes[0].text(3.98, 5.4, "output held: 3.5 V and up", ha="center", fontsize=9, color=MUTED)
axes[0].text(2.42, 10.3, "2.4 V: the boost fails", ha="left", fontsize=9, color=MUTED)
axes[3].set_xlabel("Voltage at the board's battery plug (V; bench supply on short leads)", color=INK)
axes[3].set_xticks([2.4 + 0.2 * i for i in range(11)])
axes[3].set_xlim(2.3, 4.5)
fig.suptitle("Boost under the full load (both windings on), second V1 board, 2026-12-13", x=0.02, ha="left",
             fontsize=12, color=INK)
fig.tight_layout(rect=(0, 0, 1, 0.975))
fig.savefig("boost_sweep.png", dpi=130, facecolor="white")

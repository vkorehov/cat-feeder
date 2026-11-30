"""Graphs of the forced response from the SolidWorks harmonic studies: movement in um per N at three points of the
base over the frequency of a 1 N push, the base held on the chamber's cylinders, damping 2 % ASSUMED.
  shake_response.png  the bare base, variant by variant (cwrun.py shake_study: 1 N at the motor's seat; shake_deck_*.csv)
  shake_drive.png     the drive assembled - base + stepper (105.8 g with the pinion, which is not a body) + middle gear on its bearings + holder -
                      with the original printed parts, with the fixed ones, and the fixed ones with the rest of the
                      feeder's fixed structure (asm_run.py KEEP_WHOLE; asm_shake: 1 N on the
                      stepper's back face; shake_drive_*.csv)
  shake_whole.png     the whole unit before and now: the same parts, only the base and the holder differ (asm_run.py
                      KEEP_WHOLE; shake_drive_whole_orig.csv, shake_drive_whole.csv; weights of cell, board, vibrator ASSUMED),
                      and with the full top part (build_feeder_v1.py UPPER_FULL: honeycomb top over the whole base, locks,
                      two cells stacked, four M4 rods as steel bodies; shake_drive_whole_full.csv)
The grey lines: the step rate 184 Hz and its multiples.      python3 shake_plot.py"""
import csv, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = os.path.dirname(os.path.abspath(__file__))
POINTS = [("seat", "at the motor's seat"), ("corner", "far corner beside the middle gear (X 80, Z -95)"), ("tongue", "tongue's end under the board (X 98, Z 0)")]
FIGS = [("shake_response.png", "Cat feeder base alone, shaken with 1 N at the motor's seat (SolidWorks harmonic study, held at the chamber, 2 % damping assumed)",
         [("deck_base", "base as it was", "#868e96"), ("deck_root", "+ root ribs, block to the motor, second wall", "#1c7ed6"),
          ("deck_root_ribs", "+ edge and inner ribs", "#2f9e44"), ("deck_final", "+ honeycomb over the whole base", "#e8590c"),
          ("deck_review", "after the review 2026-11-29 (the form printed)", "#c2255c")]),
        ("shake_drive.png", "Cat feeder drive assembled (base, stepper 105.8 g with the pinion, middle gear, holder), shaken with 1 N on the stepper (held at the chamber, 2 % damping assumed)",
         [("drive_orig", "original printed base and holder", "#868e96"), ("drive_fixed", "fixed base and holder", "#c2255c"),
          ("drive_whole", "fixed, + upper half, battery in its tray (20 g), board (12 g), vibrator (12 g): weights ASSUMED", "#1c7ed6")]),
        ("shake_whole.png", "Cat feeder, whole unit, shaken with 1 N on the stepper (held at the chamber, 2 % damping assumed)",
         [("drive_whole_orig", "before: old base and holder", "#868e96"), ("drive_whole", "now: new base and holder, short top part", "#c2255c"),
          ("drive_whole_full", "new base and holder + the full top part, two cells, four M4 rods", "#1c7ed6")])]
for out, title, variants in FIGS:
    have = [v for v in variants if os.path.exists(os.path.join(D, "shake_%s.csv" % v[0]))]
    if not have: continue
    fig, axes = plt.subplots(len(POINTS), 1, figsize=(11, 11), dpi=110, sharex=True)
    for ax, (pt, sub) in zip(axes, POINTS):
        for f in (184, 368, 552):
            ax.axvline(f, color="#adb5bd", lw=1.0, ls="--")
        for tag, label, col in have:
            rows = list(csv.DictReader(open(os.path.join(D, "shake_%s.csv" % tag))))
            hz, um = [float(r["Hz"]) for r in rows], [float(r["%s_um_per_N" % pt]) for r in rows]
            ax.semilogy(hz, um, color=col, lw=1.8, label="%s: %.1f um/N at 50 Hz, peak %.0f um/N at %.0f Hz" % (label, um[0], max(um), hz[um.index(max(um))]))
        ax.set_title("Movement %s" % sub, fontsize=10); ax.set_ylabel("um per N"); ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=8, loc="lower left")
    axes[-1].set_xlabel("frequency of the push, Hz (dashed: 184 steps/s and its multiples)"); axes[-1].set_xlim(50, 700)
    fig.suptitle(title, fontsize=10.5)
    fig.tight_layout(); fig.savefig(os.path.join(D, out)); plt.close(fig); print("saved", out)

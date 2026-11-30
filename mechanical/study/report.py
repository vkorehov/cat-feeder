"""The report of the whole unit as a PDF (user 2026-11-29: "create PDF report of whole analysies and comare before now
only"; 2026-11-30: "update pdf with results graphs and puctures" for the full top part): vibration_report.pdf from
shake_drive_whole_orig.csv (before), shake_drive_whole.csv (now: the printed base, short top part),
shake_drive_whole_full.csv (with the full top part), shake_whole.png (shake_plot.py first) and the pictures named
below. HTML printed to PDF by headless Chromium (the snap one reads only under the home folder, so the page is written
beside this script and removed).   python3 report.py"""
import csv, math, os, subprocess, html
D = os.path.dirname(os.path.abspath(__file__))
# asm_run.py asm_freq, logs whole_orig.log / whole.log / whole_full.log on the PC
MODES = {"before": [82.9, 106.2, 223.8, 341.4, 443.5], "now": [143.8, 190.5, 331.8, 430.8, 528.7], "full": [270.3, 315.4, 444.5, 545.9, 635.9]}
NODES = {"before": 132600, "now": 150091, "full": 209330}
STEP = 184


def curve(tag):
    rows = list(csv.DictReader(open(os.path.join(D, "shake_drive_%s.csv" % tag))))
    return [float(r["Hz"]) for r in rows], {p: [float(r[p + "_um_per_N"]) for r in rows] for p in ("seat", "corner", "tongue")}


def at(hz, y, f):
    i = max(k for k in range(len(hz) - 1) if hz[k] <= f); a = (f - hz[i]) / (hz[i + 1] - hz[i])
    return math.exp(math.log(y[i]) * (1 - a) + math.log(y[i + 1]) * a)


def num(v):
    return "%.0f" % v if v >= 20 else "%.1f" % v if v >= 2 else "%.2f" % v


def change(b, n):
    r = b / n
    return '<td class="good">%s times less</td>' % num(r) if r >= 1.15 else '<td class="bad">%s times more</td>' % num(1 / r) if r <= 0.87 else "<td>about the same</td>"


def span(vals):
    lo, hi = min(vals), max(vals)
    return num(lo) if num(lo) == num(hi) else "%s to %s" % (num(lo), num(hi))


B, N, F = curve("whole_orig"), curve("whole"), curve("whole_full")
PTS = [("seat", "at the motor"), ("corner", "far corner beside the middle gear"), ("tongue", "end of the tongue (under the board)")]
SECT = [("Slow push (50 Hz): how stiff the unit is", lambda hz, y: y[0]),
        ("At the step rate, %d Hz" % STEP, lambda hz, y: at(hz, y, STEP)),
        ("At twice the step rate, %d Hz" % (2 * STEP), lambda hz, y: at(hz, y, 2 * STEP)),
        ("At three times the step rate, %d Hz" % (3 * STEP), lambda hz, y: at(hz, y, 3 * STEP))]
rows = []
for title, fn in SECT:
    rows.append('<tr class="sec"><td colspan="6">%s</td></tr>' % title)
    for p, name in PTS:
        b, n, f = fn(B[0], B[1][p]), fn(N[0], N[1][p]), fn(F[0], F[1][p])
        if p == "tongue" and title.startswith("At the step rate"):     # between two far points, through a dip: see the note under the table
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td><b>0.02 to 0.7</b> (uncertain)</td><td>less</td><td>less</td></tr>" % (name, num(b), num(n)))
            assert at(B[0], B[1][p], STEP) > 0.7 and at(N[0], N[1][p], STEP) > 0.7
            continue
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td>%s%s</tr>" % (name, num(b), num(n), num(f), change(b, f), change(n, f)))
rows.append('<tr class="sec"><td colspan="6">Worst case: the highest peak anywhere between 50 and 700 Hz</td></tr>')
for p, name in PTS:
    b, n, f = max(B[1][p]), max(N[1][p]), max(F[1][p])
    pk = lambda c, v: "%s at %.0f Hz" % (num(v), c[0][c[1][p].index(v)])
    rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td>%s%s</tr>" % (name, pk(B, b), pk(N, n), pk(F, f), change(b, f), change(n, f)))
modes = "".join("<tr><td>%d</td><td>%.0f Hz</td><td>%.0f Hz</td><td><b>%.0f Hz</b></td></tr>" % (i + 1, MODES["before"][i], MODES["now"][i], MODES["full"][i]) for i in range(5))
# how many times less with the full top part (inv: how many times more). The solver puts its frequency points close together near the
# resonances and far apart between them: for the full top part 184 Hz lies between the points at 160 and 230 Hz. The seat and the corner
# rise evenly there; the tongue's end passes a dip (0.02 at 160 Hz), so its value at 184 Hz is not resolved and is left out of the ratio.
ratio = lambda X, f, pts=("seat", "corner", "tongue"), inv=False: span([(at(X[0], X[1][p], f) / at(F[0], F[1][p], f)) ** (-1 if inv else 1) for p in pts])
worst = lambda X: max(max(X[1][p]) for p, _ in PTS)
# the step rate scan: the largest movement of the three places at the rate and its two multiples, the rate 10 % off either way included
def scan(X, r):
    return max(at(X[0], X[1][p], k * r * s) for p, _ in PTS for k in (1, 2, 3) for s in (0.9, 0.95, 1.0, 1.05, 1.1) if 50 <= k * r * s <= 700)
rates = "".join("<tr><td>%d steps/s</td><td>%s</td><td>%s</td><td><b>%s</b></td></tr>" % (r, num(scan(B, r)), num(scan(N, r)), num(scan(F, r))) for r in (100, 130, 160, 184, 210, 230))


def pic(name, cap):
    assert os.path.exists(os.path.join(D, name)), name
    return '<figure><img src="%s"><figcaption>%s</figcaption></figure>' % (name, html.escape(cap))


page = """<!doctype html><meta charset="utf-8"><title>Cat feeder vibration: before, now, with the full top part</title><style>
@page { size: A4; margin: 16mm 15mm; } body { font: 10.5pt/1.45 Arial, Helvetica, sans-serif; color: #212529; }
h1 { font-size: 19pt; margin: 0 0 2mm; } h2 { font-size: 13pt; margin: 7mm 0 2mm; border-bottom: 1px solid #adb5bd; padding-bottom: 1mm; break-after: avoid; }
p, li { margin: 1.5mm 0; } .sub { color: #495057; margin-bottom: 4mm; }
table { border-collapse: collapse; width: 100%%; margin: 2mm 0 3mm; break-inside: avoid; } td, th { border: 1px solid #ced4da; padding: 1.3mm 2mm; text-align: left; } table.tight td, table.tight th { padding: 0.7mm 2mm; font-size: 9.5pt; }
th { background: #e9ecef; } tr.sec td { background: #f1f3f5; font-weight: bold; } .good { color: #2b8a3e; font-weight: bold; } .bad { color: #c92a2a; font-weight: bold; }
figure { margin: 2mm 0; break-inside: avoid; } img { width: 100%%; } .two img, .three img { height: 46mm; object-fit: cover; } .chart img { width: auto; max-width: 100%%; height: 158mm; display: block; margin: 0 auto; } figcaption { font-size: 9pt; color: #495057; text-align: center; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; } .three { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 3mm; } .box { border: 1px solid #adb5bd; background: #f8f9fa; padding: 2mm 4mm; margin: 3mm 0; break-inside: avoid; }
.pb { break-before: page; }</style>
<h1>Cat feeder vibration: before, now, and with the full top part</h1>
<div class="sub">Computer study of the whole unit in SolidWorks Simulation, 2026-11-29 and 2026-11-30. Calculated, not yet measured on printed parts.</div>
<div class="box"><b>Result in short.</b> Three designs of the same unit were calculated. <b>Before</b>: the base as first printed.
<b>Now</b>: the ribbed honeycomb base that has just been printed, with the short top part. <b>Full top part</b>: the same base under
a new top part that covers it completely. The first resonance goes %(m1b).0f Hz &rarr; %(m1n).0f Hz &rarr; <b>%(m1f).0f Hz</b>.
With the full top part no resonance lies below or near the step rate (%(step)d Hz) any more: the nearest is %(gap).0f Hz above it.
At the step rate the motor's seat and the far corner then move %(f184n)s times less than now and %(f184b)s times less than before
(the tongue's end moves less too; its value there is not resolved). <b>The gain is at the step rate only.</b> At twice the step rate (368 Hz)
the unit moves about as much as now (%(f368n)s times now's movement) and %(f368b)s times more than before. At three times the step rate
(552 Hz) it moves %(f552n)s times more than now and %(f552b)s times more than before, because resonance 4 (%(m4f).0f Hz) lies %(d552).0f Hz from it.
The highest peak anywhere is %(wf)s thousandths of a millimetre per newton, against %(wn)s now and %(wb)s before.
Weights and damping are assumed, so the printed parts must still be measured.</div>
<h2>What was compared</h2>
<ul><li><b>Before:</b> flat base with a few walls, the first gear holder, short top part.</li>
<li><b>Now:</b> base with ribs and a honeycomb of thin walls (printed 2026-11-29/30), holder with walls between its legs, short top part.</li>
<li><b>Full top part:</b> the same base and holder. The top part has the base's outline, the same honeycomb, a fence round the
battery tray, locks that reach 3 mm into the base (an edge lip, closed rings in the pockets beside the motor, strips along the big
ribs), one window behind a sensor board, and four M4 threaded rods with nuts that clamp top part, base and holder together.
Two battery cells stacked instead of one. The model weighs 132 g as solid plastic; the print uses 89 g.</li></ul>
<p>In the model every time: base, top part, stepper motor (105.8 g with its pinion), middle gear on its two bearings, holder,
battery in its tray, controller board, vibrator.</p>
<div class="three">%(pic_a_b)s%(pic_a_n)s%(pic_a_f)s</div>
<div class="two">%(pic_u_o)s%(pic_u_i)s</div>
%(pic_u_t)s
%(pic_asm)s
<h2 class="pb">Resonances</h2>
<p>A resonance is a frequency at which the unit swings by itself when pushed; pushed at that frequency it moves many times more than
elsewhere. The stepper pushes %(step)d times per second and, weaker, at 2 and 3 times that (368 and 552 Hz). A resonance near one of these is bad.</p>
<table><tr><th>No.</th><th>Before</th><th>Now</th><th>Full top part</th></tr>%(modes)s</table>
<p>With the full top part the first two resonances are the tongue with the board and the far corner swinging; the third is the motor's end.
Twice the step rate (368 Hz) lies between resonances 2 and 3. Three times the step rate (552 Hz) lies %(d552).0f Hz from resonance 4;
what that costs is in the table on the next page.</p>
<div class="three">%(pic_m1_b)s%(pic_m1_n)s%(pic_m1_f)s</div>
<div class="three">%(pic_m2_b)s%(pic_m2_n)s%(pic_m2_f)s</div>
<p style="font-size:9pt;color:#495057">The pictures exaggerate the movement many times so the shape can be seen; red moves most, blue stays still.
Animations: files sw_drive_whole_orig_mode*.gif (before), sw_drive_whole_mode*.gif (now), sw_drive_whole_full_mode*.gif (full top part).</p>
<h2 class="pb">How much it moves</h2>
<p>The stepper's back is pushed up and down with a force of 1 newton at every frequency from 50 to 700 Hz, and the movement is read at three
places on the base. The numbers are thousandths of a millimetre per newton; smaller is better.</p>
<table class="tight"><tr><th>Where</th><th>Before</th><th>Now</th><th>Full top part</th><th>Full top against before</th><th>Full top against now</th></tr>%(rows)s</table>
<p style="font-size:9pt;color:#495057">The solver calculates many frequencies close to each resonance and few between them. For the full top part the
values at 184 Hz are read between its points at 160 and 230 Hz. The seat and the corner rise evenly there. The tongue's end passes a dip
(0.02 at 160 Hz), so its number at 184 Hz is uncertain: it lies somewhere between 0.02 and 0.7.</p>
%(chart)s
<h2 class="pb">Step rate</h2>
<p>For each step rate: the largest movement of the three places at the rate and at 2 and 3 times it, with the rate allowed to be 10 %% off
either way. Thousandths of a millimetre per newton; smaller is better. Values between the solver's frequency points are read off the line
between them, so a narrow dip or rise between two points far apart is not seen.</p>
<table><tr><th>Step rate</th><th>Before</th><th>Now</th><th>Full top part</th></tr>%(rates)s</table>
<h2>How far to trust it</h2>
<ul><li>The weights of a battery cell (20 g), the board with its parts (12 g) and the vibrator (12 g) are assumed, not weighed.</li>
<li>Damping of printed ABS is assumed at 2 %%. The heights of all peaks scale with it; the comparison between the designs does not.</li>
<li>Tightened rods and screws are not a force in this kind of study. Every face where top part, base, holder and nuts touch is glued in the
model, as if the joint were fully closed. A real joint is somewhat softer, so the resonances of the full top part are upper limits.</li>
<li>The rods are steel bodies with their nuts. The M3 screws (tie screws, tray blocks, sensor boards) are holes only.</li>
<li>The unit is held at the chamber's inner wall. Not in the model: the two turning discs with their coupling, the caps, the pipes, the sensor boards and wires.</li>
<li>Plastic stiffness: ABS 2.0 GPa. Mesh: %(nb)d points before, %(nn)d now, %(nf)d with the full top part.</li></ul>
<h2>Checks of the full top part in the assembly</h2>
<ul><li>Fit of all parts: no part cuts into another (the only two reported are the USB plug's model inside its socket and 0.01 mm&sup3; between tray and board model).</li>
<li>Stop arm with its magnet turned from -95 to +95 degrees in 5 degree steps: free of the top part at every angle.</li></ul>
<h2>Next steps</h2>
<ol><li>Knock test and speed sweep by microphone on the printed honeycomb base, to get the real resonances and the real damping.</li>
<li>The full top part is printing since 2026-11-30 (89 g of ABS, 17 hours). It needs four M4 threaded rods cut to 67 mm with eight nuts, two countersunk
M3 x 16 screws, the base's four M3 holes drilled out to 4.4 mm and the holder's legs drilled through.</li>
<li>Weigh a battery cell, the board and the vibrator and repeat the calculation.</li></ol>
""" % dict(step=STEP, modes=modes, rows="".join(rows), rates=rates, m1b=MODES["before"][0], m1n=MODES["now"][0], m1f=MODES["full"][0],
           gap=min(m for m in MODES["full"] if m > STEP) - STEP, d552=min(abs(m - 3 * STEP) for m in MODES["full"]),
           f184n=ratio(N, STEP, ("seat", "corner")), f184b=ratio(B, STEP, ("seat", "corner")), f368n=ratio(N, 2 * STEP, inv=True), f368b=ratio(B, 2 * STEP, inv=True),
           f552n=ratio(N, 3 * STEP, inv=True), f552b=ratio(B, 3 * STEP, inv=True), m4f=MODES["full"][3], wf=num(worst(F)), wn=num(worst(N)), wb=num(worst(B)),
           nb=NODES["before"], nn=NODES["now"], nf=NODES["full"],
           pic_a_b=pic("whole_before_iso.png", "Before"), pic_a_n=pic("whole_now_iso.png", "Now: printed base, short top part"), pic_a_f=pic("whole_full_iso.png", "With the full top part and the four rods"),
           pic_asm=pic("feeder_full_assembled_iso.png", "The whole feeder with the full top part, assembled 2026-11-30: chamber, both discs, caps, pipes, motor, middle gear, board, sensor boards (the vibration study uses only the parts without the discs, caps and pipes)").replace("<figure>", '<figure class="chart">'),
           pic_u_o=pic("mid_upper_full_iso.png", "The full top part, outside"), pic_u_i=pic("mid_upper_full_inside.png", "The full top part, inside: honeycomb, locks, rod pillars"),
           pic_u_t=pic("mid_upper_full_top.png", "The full top part seen from its inside: the window behind the sensor board, the lock rings beside the motor, the battery fence").replace("<figure>", '<figure class="chart" style="--h:1">').replace('<img ', '<img style="height:95mm" '),
           pic_m1_b=pic("sw_drive_whole_orig_mode1_83Hz.png", "Before, resonance 1 at 83 Hz"), pic_m1_n=pic("sw_drive_whole_mode1_144Hz.png", "Now, resonance 1 at 144 Hz"), pic_m1_f=pic("sw_drive_whole_full_mode1_270Hz.png", "Full top part, resonance 1 at 270 Hz"),
           pic_m2_b=pic("sw_drive_whole_orig_mode2_106Hz.png", "Before, resonance 2 at 106 Hz"), pic_m2_n=pic("sw_drive_whole_mode2_190Hz.png", "Now, resonance 2 at 190 Hz"), pic_m2_f=pic("sw_drive_whole_full_mode2_315Hz.png", "Full top part, resonance 2 at 315 Hz"),
           chart=pic("shake_whole.png", "Movement over frequency at the three places. Grey: before. Red: now. Blue: with the full top part. Dashed lines: the step rate and its multiples.").replace("<figure>", '<figure class="chart">'))
tmp = os.path.join(D, "_report.html"); open(tmp, "w").write(page)
out = os.path.join(D, "vibration_report.pdf")
r = subprocess.run(["chromium", "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf=" + out, "file://" + tmp], capture_output=True, text=True)
os.remove(tmp)
assert r.returncode == 0 and os.path.getsize(out) > 20000, r.stderr[-400:]
print("saved", out, os.path.getsize(out) // 1024, "KB")
print("184 seat+corner: times less than now", ratio(N, STEP, ("seat", "corner")), "than before", ratio(B, STEP, ("seat", "corner")), "| 368: times now", ratio(N, 2 * STEP, inv=True), "times before", ratio(B, 2 * STEP, inv=True),
      "| 552: times now", ratio(N, 3 * STEP, inv=True), "times before", ratio(B, 3 * STEP, inv=True), "| worst", num(worst(B)), num(worst(N)), num(worst(F)))

"""Probe maps of the BL616 USB path on the cat-feeder V1 board (USB-C 1, CC resistors, U11 pins 26-29, PR1), drawn
from the V1 ODB++ export (solder-mask pads + silkscreen) into docs/v1-probe-*.png. V1 = git bad6f9c: the working
tree's export is V2 (USB-C area 2 mm higher, JB1 3-pin, no JT), so extract that commit's catfeeder.tgz first:
    git show "bad6f9c:electronics/Project Outputs for catfeeder/catfeeder.tgz" | git lfs smudge > v1.tgz
    tar -xzf v1.tgz -C <dir>; python3 electronics/tools/v1_probe_map.py <dir>/odb/steps/pcb docs
"""
import re, sys, math
from PIL import Image, ImageDraw, ImageFont
L, OUT = sys.argv[1] + "/layers", sys.argv[2]
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def feats(layer):
    syms, pads, lines = {}, [], []
    for l in open(f"{L}/{layer}/features", encoding="latin-1"):
        p = l.split()
        if l.startswith("$"): syms[int(p[0][1:])] = p[1]
        elif l.startswith("P "):
            o = int(p[6]); ang = float(p[7]) if o in (8, 9) else (o % 4) * 90
            pads.append((float(p[1]), float(p[2]), syms[int(p[3])], ang))
        elif l.startswith("L "): lines.append((float(p[1]), float(p[2]), float(p[3]), float(p[4]), syms[int(p[5])]))
    return pads, lines

def size(sym):
    m = re.match(r"rect([\d.]+)x([\d.]+)", sym) or re.match(r"oval([\d.]+)x([\d.]+)", sym)
    if m: return float(m[1]) / 1000, float(m[2]) / 1000, sym.startswith("oval")
    m = re.match(r"[rs]([\d.]+)", sym)
    d = float(m[1]) / 1000; return d, d, sym.startswith("r")

def comps(side):
    out, cur = {}, None
    for l in open(f"{L}/comp_+_{side}/components", encoding="latin-1"):
        p = l.split()
        if l.startswith("CMP "): cur = p[6]
        elif l.startswith("TOP ") and cur: out[(cur, p[-1])] = (float(p[2]), float(p[3]))
    return out

def panel(side, box, K, marks, title, notes, fname, numbers=()):
    x0, y0, x1, y1 = box; mir = side == "bot"
    pads, _ = feats(f"{'top' if side == 'top' else 'bottom'}_solder")
    _, silk = feats(f"{'top' if side == 'top' else 'bottom'}_overlay")
    cp = comps(side); W = int((x1 - x0) * K); Hh = int((y1 - y0) * K)
    img = Image.new("RGB", (W + 880, max(Hh, 160 + 56 * (len(marks) + len(notes))) + 120), "white"); d = ImageDraw.Draw(img)
    ft, fb, f = ImageFont.truetype(FB, 46), ImageFont.truetype(FB, 38), ImageFont.truetype(FR, 34)
    def xy(x, y): return ((x1 - x) if mir else (x - x0)) * K + 10, (y1 - y) * K + 95
    d.rectangle([10, 55, W + 10, Hh + 95], fill=(20, 90, 40))           # board green
    for x, y, s, ang in pads:
        if not (x0 - 2 < x < x1 + 2 and y0 - 2 < y < y1 + 2): continue
        w, h, rnd = size(s)
        if ang % 180 == 90: w, h = h, w
        X, Y = xy(x, y)
        box2 = [X - w * K / 2, Y - h * K / 2, X + w * K / 2, Y + h * K / 2]
        (d.ellipse if rnd and abs(w - h) < 1e-3 else d.rounded_rectangle)(box2, fill=(200, 170, 90)) if not (rnd and abs(w-h)>1e-3) else d.rounded_rectangle(box2, radius=min(w, h) * K / 2, fill=(200, 170, 90))
    for xa, ya, xb, yb, s in silk:
        if not (x0 - 3 < xa < x1 + 3 and y0 - 3 < ya < y1 + 3): continue
        d.line([*xy(xa, ya), *xy(xb, yb)], fill="white", width=max(1, int(0.15 * K)))
    d.rectangle([0, 0, W + 880, 88], fill="white"); d.text((10, 18), title, font=ft, fill="black")
    colx, yy = W + 50, 100
    if numbers:                                  # every pin number of these parts, on its pad
        fn = ImageFont.truetype(FB, 26)
        for (ref, pin), (x, y) in cp.items():
            if ref in numbers and x0 <= x <= x1 and y0 <= y <= y1:
                X, Y = xy(x, y); d.text((X, Y), pin, font=fn, fill="black", anchor="mm")
    # each caption right next to its pad: the nearest free spot (no overlap with other captions or ringed pads)
    ringed = [xy(*cp[k]) for k, _, _ in marks if k in cp]
    r = 0.42 * K; taken = [(X - r, Y - r, X + r, Y + r) for X, Y in ringed]
    cx = sum(X for X, _ in ringed) / max(1, len(ringed)); cy = sum(Y for _, Y in ringed) / max(1, len(ringed))
    def free(b): return all(b[2] < t[0] or b[0] > t[2] or b[3] < t[1] or b[1] > t[3] for t in taken)
    for key, lab, c in marks:
        if key not in cp: continue
        X, Y = xy(*cp[key])
        d.ellipse([X - r, Y - r, X + r, Y + r], outline=c, width=9)
        tw, th = d.textbbox((0, 0), lab, font=fb)[2:]
        out = math.atan2(Y - cy, X - cx)            # prefer pointing away from the group's centre
        best = None
        for dist in range(int(r + 10), 2000, 12):
            for k in range(16):
                a = out + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                lx, ly = X + dist * math.cos(a), Y + dist * math.sin(a)
                bx = lx if math.cos(a) >= -0.2 else lx - tw
                by = ly - th / 2
                b = (bx - 6, by - 4, bx + tw + 6, by + th + 4)
                if b[0] > 0 and b[1] > 90 and b[2] < img.width and b[3] < img.height and free(b):
                    best = (b, lx, ly); break
            if best: break
        b, lx, ly = best; taken.append(b)
        d.line([X + r * math.cos(math.atan2(ly - Y, lx - X)), Y + r * math.sin(math.atan2(ly - Y, lx - X)), lx, ly], fill=c, width=5)
        d.rectangle(b, fill="white", outline=c, width=3); d.text((b[0] + 6, b[1] + 4), lab, font=fb, fill=c)
    yy += 24
    for n in notes: d.text((colx, yy), n, font=f, fill="black"); yy += 46
    img.save(f"{OUT}/{fname}")

RED, BLUE, GRN, BLK, GRY = (230, 20, 20), (30, 80, 255), (0, 170, 0), (0, 0, 0), (140, 140, 140)
panel("top", (25.2, 7.3, 37.3, 17.9), 150,
  [(("USBC1", "A5"), "USB-C A5  CC1", GRN), (("R4", "2"), "R4 5.1k (CC1 side)", GRN), (("R4", "1"), "R4 GND side", BLK),
   (("USBC1", "A6"), "USB-C A6  D+", RED), (("USBC1", "B7"), "USB-C B7  D-", BLUE), (("D4", "1"), "D4 ESD, D+", RED),
   (("USBC1", "A7"), "USB-C A7  D-", BLUE), (("USBC1", "B6"), "USB-C B6  D+", RED), (("D9", "1"), "D9 ESD, D-", BLUE),
   (("USBC1", "B5"), "USB-C B5  CC2", GRN), (("R9", "2"), "R9 5.1k (CC2 side)", GRN), (("R9", "1"), "R9 GND side", BLK)],
  "1. TOP: USB-C 1 and its CC resistors",
  ["CC1/CC2 each 5.1k to GND (R4, R9):", "  measure pad to GND = ~5.1 k",
   "D+ (red) to D- (blue): no beep", "USB-C pins: probe on the", "  pad ends sticking out"], "v1-probe-1-usbc.png")
panel("top", (29.6, 37.9, 37.6, 41.3), 230,
  [(("U11", "26"), "U11.26 VDD11 (must float)", GRY), (("U11", "27"), "U11.27 DP = D+", RED),
   (("U11", "28"), "U11.28 DM = D-", BLUE), (("U11", "29"), "U11.29 NC", GRY)],
  "2. TOP: BL616 module U11, USB pins (bottom edge)",
  ["Continuity, cable unplugged:", "  U11.27 to PR1.1 and USB-C A6", "  U11.28 to PR1.2 and USB-C A7",
   "No beep between 26-27, 27-28, 28-29", "Probe the castellation on the", "  module's side, not only the pad"], "v1-probe-2-u11.png")
panel("top", (25.8, 37.6, 41.0, 56.0), 120,
  [(("U11", "27"), "27 DP = D+", RED), (("U11", "28"), "28 DM = D-", BLUE),
   (("U11", "26"), "26 VDD11 (must float)", GRY), (("U11", "29"), "29 NC", GRY),
   (("U11", "12"), "12 EN (= PR1.5)", (150, 0, 180)), (("U11", "45"), "45 IO2 BOOT (= PR1.4)", (230, 120, 0)),
   (("U11", "9"), "9 VDD33 3V3", (150, 80, 0)), (("U11", "22"), "22 VDDIO 3V3", (150, 80, 0)),
   (("U11", "1"), "1 GND (pin 1)", BLK)],
  "2b. TOP: whole BL616 module U11 (all pin numbers)",
  ["USB pins 27/28: bottom row,", "  near the USB-C side", "Check each ringed pad's solder", "  joint to the module's castellation"],
  "v1-probe-2b-u11-whole.png", numbers=("U11",))
PWR = (200, 0, 120)
panel("top", (24.0, 6.5, 60.5, 40.0), 62,
  [(("C2", "1"), "VUSB: C2 pad 1", PWR), (("C11", "1"), "BAT: C11 pad 1", (230, 120, 0)),
   (("JB1", "2"), "BAT: JB1.2 (cell +)", (230, 120, 0)), (("JB1", "1"), "GND: JB1.1 (cell -)", BLK),
   (("C15", "1"), "VBAT: C15 pad 1", RED), (("C3", "1"), "VBAT: C3 pad 1", RED),
   (("C14", "1"), "3V3_SLEEP: C14 pad 1", (150, 80, 0)), (("C6", "1"), "VMOT: C6 pad 1", BLUE),
   (("R4", "2"), "CC1: R4 pad 2", GRN), (("R9", "2"), "CC2: R9 pad 2", GRN),
   (("JT", "1"), "TS: JT.1 (NTC)", (0, 140, 160)), (("JT", "2"), "GND: JT.2", BLK)],
  "test001: power probe points (V1, top)",
  ["Step 1, everything unplugged,", "  ohms to GND (JB1.1 or PR1.3):", "  VUSB, VBAT, 3V3: > 1 k",
   "  BAT ~2 M, VMOT ~107 k", "  CC1, CC2: 5.1 k each", "  JT.1 to JT.2: open",
   "Steps 2-9: DC volts, same points", "3V3_SLEEP also on PR1.6 (bottom)"],
  "v1-probe-0-power.png")
panel("top", (24.5, 46.0, 40.5, 57.5), 120,
  [(("R23", "2"), "PGOOD: R23 pad 2 (IO3 side)", (200, 0, 120)), (("R23", "1"), "3V3_SLEEP: R23 pad 1", (150, 80, 0)),
   (("U11", "7"), "U11.7 IO3 = PGOOD", (200, 0, 120))],
  "PGOOD: R23 (100k pull-up) next to U11's top edge",
  ["USB in: PGOOD < 0.2 V", "Cell only: PGOOD = 3V3 (3.3 V)", "The firmware reads it too:", "  `bat` says PGOOD low/high"],
  "v1-probe-0b-pgood.png")
panel("bot", (28.9, 39.9, 32.8, 52.4), 150,
  [(("PR1", "1"), "PR1.1  D+", RED), (("PR1", "2"), "PR1.2  D-", BLUE), (("PR1", "3"), "PR1.3  GND", BLK),
   (("PR1", "4"), "PR1.4  BOOT (IO2) -> 3V3", (230, 120, 0)), (("PR1", "5"), "PR1.5  EN (tap to GND)", (150, 0, 180)),
   (("PR1", "6"), "PR1.6  3V3_SLEEP", (150, 80, 0))],
  "3. BOTTOM: header PR1 (seen from below)", ["2 mm pitch, all pads round", "PR1.1 = the end towards USB-C 1"], "v1-probe-3-pr1.png")
panel("top", (34.0, 44.5, 49.0, 56.5), 120,
  [(("R26", "1"), "R26 pad 1", RED), (("R26", "2"), "R26 pad 2", BLUE), (("U11", "37"), "U11.37 IO21 = RED_LED", RED)],
  "test004: R26 (100 R) between IO21 and the red LED D10 (top)",
  ["`led on`: the IO21 side 3.3 V,", "  the LED side ~2.0 V", "Both 3.3 V: LED open / reversed", "Both 0 V: no drive from IO21"],
  "v1-probe-4-led-r26.png")
panel("bot", (37.0, 45.5, 51.5, 56.5), 120,
  [(("D10", "1"), "D10.1 anode (from R26)", RED), (("D10", "2"), "D10.2 cathode = GND", BLK)],
  "test004: red LED D10 (bottom, seen from below)",
  ["`led on`: ~2.0 V across the LED", "THT 3 mm LED: long leg = anode,", "  flat on the rim = cathode"],
  "v1-probe-4b-led-d10.png")
panel("top", (36.0, 22.0, 54.0, 39.5), 100,
  [(("C6", "1"), "VMOT: C6 pad 1 (red probe)", BLUE), (("C8", "1"), "VMOT: C8 pad 1 (same net)", BLUE),
   (("C6", "2"), "GND: C6 pad 2 (black probe)", BLK)],
  "test013: VMOT, the boost's output (top)",
  ["Boost off: VBAT - 0.1 V (~4.1 V)", "`vmot on`: 9.42 V (9.14-9.70 V)", "U3 = MT3608, L1 = its coil,", "  D8 = its diode"],
  "v1-probe-5-vmot.png")

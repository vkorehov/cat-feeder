"""Hand-soldering map of the cat-feeder version 1 board (through-hole parts), from its ODB++ export.

Usage: python3 draw_tht.py <odb step dir> <out dir>
Writes v1_tht_top.png (seen from the top layer) and v1_tht_bottom.png (seen from the bottom layer, mirrored).
"""
import math, sys, os
from PIL import Image, ImageDraw, ImageFont

STEP, OUT = sys.argv[1], sys.argv[2]
K = 18                      # px per mm
MARGIN_L, MARGIN_T, LEGEND_W = 40, 90, 620
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f_lab = ImageFont.truetype(FONTB, 16)
f_s, f_m, f_b, f_t = (ImageFont.truetype(FONT, 15), ImageFont.truetype(FONT, 19),
                      ImageFont.truetype(FONTB, 19), ImageFont.truetype(FONTB, 26))


def rl(p):
    return open(p, encoding="latin-1").read().split("\n")


nets = [l.split()[1] for l in rl(f"{STEP}/eda/data") if l.startswith("NET ")]

# package outlines (CT ... OB/OS polygons) per package index
pkgs, cur = [], None
for l in rl(f"{STEP}/eda/data"):
    p = l.split()
    if l.startswith("PKG "):
        cur = {"name": p[1], "outline": [], "pins": {}}
        pkgs.append(cur)
        mode = "body"
    elif cur is None:
        continue
    elif l.startswith("PIN "):
        mode = "pin"
        pin = p[1]
    elif mode == "pin" and l.startswith(("CR", "CT")):
        cur["pins"].setdefault(pin, "round" if l.startswith("CR") else "square")
    elif l.startswith("OB ") and mode == "body":
        cur["outline"] = [(float(p[1]), float(p[2]))]
    elif l.startswith("OS ") and mode == "body":
        cur["outline"].append((float(p[1]), float(p[2])))

comps = []
for side in ("top", "bot"):
    c = None
    for l in rl(f"{STEP}/layers/comp_+_{side}/components"):
        p = l.split()
        if l.startswith("CMP "):
            c = dict(side=side, pkg=int(p[1]), x=float(p[2]), y=float(p[3]), rot=float(p[4]), ref=p[6], pins=[])
            comps.append(c)
        elif l.startswith("TOP ") and c:
            c["pins"].append((p[8], float(p[2]), float(p[3]), nets[int(p[6])]))


def place(c, lx, ly):
    """Package-local to board: rotate clockwise by rot, then mirror X for bottom parts (checked on J3, J4, D10 pins)."""
    a = math.radians(c["rot"])
    x, y = lx * math.cos(a) + ly * math.sin(a), -lx * math.sin(a) + ly * math.cos(a)
    if c["side"] == "bot":
        x = -x
    return c["x"] + x, c["y"] + y


profile = [(float(l.split()[1]), float(l.split()[2])) for l in rl(f"{STEP}/profile") if l.startswith(("OB ", "OS "))]
X0, X1 = min(p[0] for p in profile), max(p[0] for p in profile)
Y0, Y1 = min(p[1] for p in profile), max(p[1] for p in profile)


def feats(layer):
    sym, out = {}, []
    for l in rl(f"{STEP}/layers/{layer}/features"):
        p = l.split(";")[0].split()
        if not p:
            continue
        if p[0].startswith("$"):
            sym[p[0][1:]] = p[1]
        elif p[0] in ("L", "A", "P"):
            out.append((p, sym))
    return out


def symw(s):
    s = s.lstrip("rs")
    try:
        return float(s) / 1000
    except ValueError:
        return 0.15


holes = [(float(p[1]), float(p[2]), symw(sym[p[3]])) for p, sym in feats("drill_plated_bottom_layer-top_layer") if p[0] == "P"]

THT = {
    "D2": "IR", "D3": "IR", "D5": "IR", "D6": "IR",
    "Q1": "PT", "Q2": "PT", "Q3": "PT", "Q4": "PT",
    "D10": "RED", "JT": "NTC",
    "J1": "PH", "J2": "PH", "J3": "PH", "J4": "PH", "J5": "PH", "JB1": "PH", "JB2": "PH",
}
# what each pin is (nets checked in the V1 export: IR anode via R to J4.1, cathode to Q5; PT pin 1 to J3.5 = GND;
# D10 pin 2 GND; J5 = DRV8833 AOUT1, AOUT2, BOUT2, BOUT1; J3.6 = the collector pull-ups' 3V3)
ROLE = {
    "IR": {"1": "+ A", "2": "- K"}, "PT": {"1": "E", "2": "C"}, "RED": {"1": "+ A", "2": "- K"},
    "JT": {"1": "NTC"},
    "JB1": {"1": "- GND", "2": "+ BAT"}, "JB2": {"1": "- motor", "2": "+ VBAT"},
    "J1": {"1": "LEVEL0", "2": "LEVEL1", "3": "LEVEL2", "4": "LEVEL3", "5": "GND", "6": "3V3"},
    "J2": {"1": "3V3", "2": "LED ON", "3": "GND"},
    "J5": {"1": "A1", "2": "A2", "3": "B2", "4": "B1"},
    "J3": {"1": "LEVEL0 (Q1 C)", "2": "LEVEL1 (Q2 C)", "3": "LEVEL2 (Q3 C)", "4": "LEVEL3 (Q4 C)", "5": "GND (all E)", "6": "3V3 (pull-ups)"},
    "J4": {"1": "3V3 (LED +)", "2": "LED ON", "3": "GND"},
}
COL = {"IR": (200, 40, 40), "PT": (30, 30, 30), "RED": (230, 0, 0), "NTC": (0, 120, 200), "PH": (240, 240, 235)}


def render(view):
    mirror = view == "bottom"
    W = int((X1 - X0) * K) + MARGIN_L * 2 + LEGEND_W
    H = int((Y1 - Y0) * K) + MARGIN_T + 230
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)

    def T(x, y):
        u = (X1 - x) if mirror else (x - X0)
        return MARGIN_L + u * K, MARGIN_T + (Y1 - y) * K

    d.polygon([T(*p) for p in profile], fill=(20, 110, 60), outline=(0, 0, 0))
    # silkscreen of the side we look at
    for p, sym in feats("bottom_overlay" if mirror else "top_overlay"):
        w = max(1, int(symw(sym[p[5] if p[0] == "L" else p[7] if p[0] == "A" else p[3]]) * K))
        if p[0] == "L":
            d.line([T(float(p[1]), float(p[2])), T(float(p[3]), float(p[4]))], fill=(235, 235, 235), width=w)
        elif p[0] == "A":
            xs, ys, xe, ye, xc, yc = map(float, p[1:7])
            cw = p[-1] == "Y"
            r = math.hypot(xs - xc, ys - yc)
            a0, a1 = math.atan2(ys - yc, xs - xc), math.atan2(ye - yc, xe - xc)
            if cw:
                a0, a1 = a1, a0
            while a1 <= a0:
                a1 += 2 * math.pi
            n = max(4, int((a1 - a0) * r * 4))
            pts = [T(xc + r * math.cos(a0 + (a1 - a0) * i / n), yc + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
            d.line(pts, fill=(235, 235, 235), width=w)
    for x, y, dia in holes:
        cx, cy = T(x, y)
        r = max(dia / 2 * K, 2)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(205, 170, 60) if dia < 2 else (255, 255, 255))
        if dia < 2:
            d.ellipse([cx - r / 2, cy - r / 2, cx + r / 2, cy + r / 2], fill=(255, 255, 255))

    here = "top" if not mirror else "bot"
    for c in comps:
        kind = THT.get(c["ref"])
        if not kind:
            continue
        pk = pkgs[c["pkg"]]
        body = [T(*place(c, *q)) for q in pk["outline"]]
        if c["side"] != here:
            # part on the other side: dashed hint only (its legs come through here)
            for i in range(len(body)):
                a, b = body[i], body[(i + 1) % len(body)]
                n = int(math.hypot(b[0] - a[0], b[1] - a[1]) / 8) + 1
                for k in range(0, n, 2):
                    d.line([(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n),
                            (a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n)], fill=(255, 220, 0), width=2)
            if kind == "PH" and c["ref"] in ("J3", "J4"):
                for name, x, y, net in c["pins"]:
                    px, py = T(x, y)
                    role = ROLE[c["ref"]][name]
                    tx, an = (px - 16, "rm") if c["ref"] == "J4" else (px + 16, "lm")
                    bb = d.textbbox((tx, py), role, font=f_lab, anchor=an)
                    d.rectangle([bb[0] - 2, bb[1] - 1, bb[2] + 2, bb[3] + 1], fill=(255, 255, 210))
                    d.text((tx, py), role, fill=(0, 70, 200) if "GND" in role else (0, 0, 0), font=f_lab, anchor=an)
            continue
        if kind in ("IR", "PT", "RED"):
            # 3 mm round body with the flat (package outline is the circle cut by the flat at +x local)
            cx, cy = T(c["x"], c["y"])
            r = 1.5 * K
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COL[kind], outline=(255, 255, 0), width=2)
            fx = place(c, pk["outline"][0][0], 0)          # flat line at local x of the outline's right edge
            p1, p2 = T(*place(c, pk["outline"][0][0], -2.2)), T(*place(c, pk["outline"][0][0], 2.2))
            d.line([p1, p2], fill=(255, 255, 0), width=4)
        elif kind == "PH":
            d.polygon(body, fill=COL[kind], outline=(0, 0, 0))
            # mouth: local -y edge of the outline
            ys = [q[1] for q in pk["outline"]]
            ymin = min(ys)
            xs = [q[0] for q in pk["outline"]]
            a, b = T(*place(c, min(xs), ymin)), T(*place(c, max(xs), ymin))
            d.line([a, b], fill=(255, 120, 0), width=6)
        elif kind == "NTC":
            pass
        for name, x, y, net in c["pins"]:
            px, py = T(x, y)
            r = 0.75 * K
            if pk["pins"].get(name) == "square":
                d.rectangle([px - r, py - r, px + r, py + r], fill=(205, 170, 60), outline=(0, 0, 0))
            else:
                d.ellipse([px - r, py - r, px + r, py + r], fill=(205, 170, 60), outline=(0, 0, 0))
            role = (ROLE.get(c["ref"]) or ROLE.get(kind) or {}).get(name)
            if role:
                col = (200, 0, 0) if role.startswith("+") else (0, 70, 200) if role.startswith(("-", "E", "GND")) or "GND" in role else (0, 0, 0)
                if kind in ("IR", "PT", "RED", "NTC"):
                    tx, ty, an = px, py + r + 12, "mm"            # under the pad (pads side by side)
                else:
                    tx, ty, an = px - r - 6, py, "rm"             # left of the pad (pads in a column)
                bb = d.textbbox((tx, ty), role, font=f_lab, anchor=an)
                d.rectangle([bb[0] - 2, bb[1] - 1, bb[2] + 2, bb[3] + 1], fill=(255, 255, 255))
                d.text((tx, ty), role, fill=col, font=f_lab, anchor=an)
    return im, d, T


def label(d, T, x, y, text, dx, dy, col=(0, 0, 0), font=None):
    px, py = T(x, y)
    tx, ty = px + dx, py + dy
    d.line([(px, py), (tx, ty)], fill=(255, 210, 0), width=2)
    bb = d.multiline_textbbox((tx, ty), text, font=font or f_m, anchor="lm" if dx >= 0 else "rm")
    d.rectangle([bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], fill=(255, 255, 255), outline=col, width=2)
    d.multiline_text((tx, ty), text, fill=col, font=font or f_m, anchor="lm" if dx >= 0 else "rm")


def legend(d, x, y, lines):
    for kind, t in lines:
        d.text((x, y), t, fill=(0, 0, 0), font=f_b if kind == "h" else f_m)
        y += 30 if kind == "h" else 26
    return y


def part_drawing(d, x, y, body, title, long_txt, short_txt, src):
    """Side view of a 3 mm LED / phototransistor as in the Everlight drawings: lead 1 longer, flat on lead 2's side."""
    k = 20
    cx = x + 130
    d.text((x, y), title, fill=(0, 0, 0), font=f_b)
    top = y + 40
    w, h = 3.0 * k, 4.2 * k
    d.rectangle([cx - w / 2, top + w / 2, cx + w / 2, top + h], fill=body, outline=(0, 0, 0), width=2)
    d.pieslice([cx - w / 2, top, cx + w / 2, top + w], 180, 360, fill=body, outline=(0, 0, 0), width=2)
    d.line([cx - w / 2 + 2, top + w / 2, cx + w / 2 - 2, top + w / 2], fill=body, width=4)
    fy = top + h
    d.rectangle([cx - 2.0 * k, fy, cx + 1.65 * k, fy + 1.0 * k], fill=body, outline=(0, 0, 0), width=2)   # flange, cut on the right
    d.line([cx + 1.65 * k, fy - 6, cx + 1.65 * k, fy + 1.0 * k + 6], fill=(255, 200, 0), width=5)
    d.text((cx + 1.65 * k + 8, fy - 4), "flat", fill=(150, 110, 0), font=f_lab)
    ly = fy + 1.0 * k
    lx1, lx2 = cx - 1.27 * k, cx + 1.27 * k
    d.rectangle([lx1 - 4, ly, lx1 + 4, ly + 8.0 * k], fill=(150, 150, 150), outline=(0, 0, 0))            # long lead
    d.rectangle([lx2 - 4, ly, lx2 + 4, ly + 6.3 * k], fill=(150, 150, 150), outline=(0, 0, 0))            # short lead
    d.multiline_text((lx1 - 12, ly + 8.0 * k - 30), long_txt, fill=(200, 0, 0) if "+" in long_txt else (0, 70, 200), font=f_b, anchor="rd")
    d.multiline_text((lx2 + 12, ly + 6.3 * k - 10), short_txt, fill=(0, 70, 200) if "- " in short_txt else (0, 0, 0), font=f_b, anchor="ld")
    d.text((x, ly + 8.0 * k + 12), src, fill=(90, 90, 90), font=f_s)
    return ly + 8.0 * k + 40


C = {c["ref"]: c for c in comps}

# ---------------- top ----------------
im, d, T = render("top")
d.text((MARGIN_L, 20), "Cat-feeder V1 board, TOP side (Altium top layer, silkscreen side of the LEDs)", fill=(0, 0, 0), font=f_t)
d.text((MARGIN_L, 55), "Parts below go in from THIS side, solder on the other side. Polarity checked against the schematic.", fill=(0, 0, 0), font=f_m)
label(d, T, 8.73, 2.34, "IR LEDs D2 D3 D5 D6:\nLONG leg = + anode -> SQUARE pad (left)\nshort leg + flat = - cathode -> right", 260, -10, (200, 40, 40))
label(d, T, 8.73, 50.02, "Phototransistors Q1-Q4 (both pads round):\nLONG leg = E emitter -> LEFT pad\nshort leg + flat = C collector -> right", 230, 20, (0, 0, 0))
label(d, T, 57.6, 13.89, "JT = NTC (film MF55 10k):\nany way round", -20, 280, (0, 120, 200))
label(d, T, 29.5, 22.5, "JB1 battery: square pad = - GND,\nround pad = + BAT", 90, 150, (180, 0, 0))
label(d, T, 53.66, 9.92, "JB2 vibration motor", -150, 60, (0, 0, 0))
label(d, T, 53.56, 18.96, "J2 sensor power", -130, -15, (0, 0, 0))
label(d, T, 53.46, 27.99, "J5 stepper", -120, -15, (0, 0, 0))
label(d, T, 53.5, 40.0, "J1 sensor signals", -150, -15, (0, 0, 0))
label(d, T, 44.23, 51.0, "D10 red LED is on the\nBOTTOM side (see other picture)", -40, 100, (230, 0, 0))
lx = MARGIN_L + int((X1 - X0) * K) + 50
legend(d, lx, MARGIN_T, [
    ("h", "Legend"),
    ("t", "pin names: + A = anode, - K = cathode,"),
    ("t", "  E = emitter, C = collector"),
    ("t", "pads drawn as on the board"),
    ("t", "  (Q1-Q4 and D10 have two ROUND pads)"),
    ("t", "yellow bar on an LED = its FLAT side"),
    ("t", "white block = JST PH header body,"),
    ("t", "  orange edge = the plug's mouth"),
    ("t", "dashed yellow = part on the other side"),
    ("h", ""),
    ("h", "LEDs (D2 D3 D5 D6 IR, D10 red)"),
    ("t", "long leg = + = anode"),
    ("t", "  (IR: square pad, board has a + mark)"),
    ("t", "flat side / short leg = - = cathode"),
    ("h", "Phototransistors Q1-Q4 (black)"),
    ("t", "OPPOSITE habit: long leg = emitter (GND)"),
    ("t", "  -> left pad, same side as LED +"),
    ("t", "  short leg = collector -> right pad"),
    ("t", "  (your bench parts measured 2026-11-15:"),
    ("t", "   short leg collector, long leg emitter)"),
    ("t", "Rule for the whole sensor strip:"),
    ("t", "  LONG legs all LEFT, flats all RIGHT"),
    ("h", "Headers (JST PH side entry)"),
    ("t", "the board was drawn with the mouths"),
    ("t", "as shown. Turning a header 180 deg"),
    ("t", "swaps its wires: for JB1 that swaps"),
    ("t", "the battery + and -!"),
    ("h", "Sensor board connectors (cable 1:1)"),
    ("t", "J4 emitter board  <->  J2 main board:"),
    ("t", "  3V3 (LED +) | LED ON | GND"),
    ("t", "J3 receiver board  <->  J1 main board:"),
    ("t", "  LEVEL0..3 = Q1..Q4 collector,"),
    ("t", "  GND = all emitters, 3V3 = pull-ups"),
    ("t", "  (J3/J4 sit on the bottom side)"),
    ("h", "NTC (JT)"),
    ("t", "film NTC legs into JT, no polarity;"),
    ("t", "stand it 4 mm, bend towards the tray"),
])
part_drawing(d, lx, 1120, (200, 40, 40), "IR LED (D2 D3 D5 D6)", "LONG\n+ A\nanode", "short\n- K\ncathode", "Everlight HIR204C drawing")
part_drawing(d, lx + 300, 1120, (35, 35, 35), "Phototransistor (Q1-Q4)", "LONG\nE\nemitter", "short\nC\ncollector", "Everlight PT204-6B drawing")
im.save(f"{OUT}/v1_tht_top.png")

# ---------------- bottom ----------------
im, d, T = render("bottom")
d.text((MARGIN_L, 20), "Cat-feeder V1 board, BOTTOM side (board turned over, left-right mirrored)", fill=(0, 0, 0), font=f_t)
d.text((MARGIN_L, 55), "These three go in from THIS side, solder on the top side.", fill=(0, 0, 0), font=f_m)
label(d, T, 42.96, 51.0, "D10 red LED (two round pads): LONG leg\n= + anode -> right pad here; flat = - cathode\n-> left pad (GND).\nKeep legs long: bent over into the\nbattery tray's notch", 40, 120, (230, 0, 0))
label(d, T, 6.0, 20.0, "J4 emitter header", 120, 60, (0, 0, 0))
label(d, T, 14.0, 35.0, "J3 phototransistor header", 120, -60, (0, 0, 0))
lx = MARGIN_L + int((X1 - X0) * K) + 50
legend(d, lx, MARGIN_T, [
    ("h", "Bottom side parts"),
    ("t", "D10 red 3 mm LED (fault light)"),
    ("t", "J4 3-pin PH header, emitter board"),
    ("t", "J3 6-pin PH header, receiver board"),
    ("h", ""),
    ("t", "+ A = anode (long leg), - K = cathode"),
    ("t", "E = emitter, C = collector"),
    ("t", "pads as on the board (D10: both round)"),
    ("t", "yellow bar = LED flat side (cathode)"),
    ("t", "orange edge = header mouth"),
    ("t", "dashed yellow = top-side parts"),
    ("h", ""),
    ("h", "Sensor board connectors (cable 1:1)"),
    ("t", "J4 (emitter board) -> main J2"),
    ("t", "J3 (receiver board) -> main J1"),
])
part_drawing(d, lx, 540, (230, 0, 0), "Red LED (D10)", "LONG\n+ A\nanode", "short\n- K\ncathode", "Everlight 204-10SURD (same 3 mm package)")
im.save(f"{OUT}/v1_tht_bottom.png")
print("ok")

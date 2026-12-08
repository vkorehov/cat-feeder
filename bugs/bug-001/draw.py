#!/usr/bin/env python3
"""bug-001's pictures from the board's ODB++ export: the top layer round the charger and the boost with the cut,
the wire and the capacitor places marked.
**The V1 board's export, not the working tree's** (that one is V2, laid out differently round the boost):
  git show "9bfecff:electronics/Project Outputs for catfeeder/catfeeder.tgz" | git lfs smudge > /tmp/v1.tgz
  python3 bugs/bug-001/draw.py /tmp/v1.tgz bugs/bug-001
Needs Pillow and the skill analyze-altium-pcb's odbpp.py."""
import os, sys, math
sys.path.insert(0, os.path.expanduser('~/.claude/skills/analyze-altium-pcb/scripts'))
import odbpp
from PIL import Image, ImageDraw, ImageFont

o = odbpp.Odb(sys.argv[1])
out = sys.argv[2]
COL = {'VBAT': (214, 60, 50), 'BAT': (40, 150, 60), 'VMOT': (50, 100, 220), 'GND': (150, 150, 150)}
OTHER = (190, 175, 140)


def font(px):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.exists(f):
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def pads():
    """top-layer pads with their turn (the P records' orientation, which odbpp.py drops)"""
    syms, res = {}, []
    for l in odbpp.rl(os.path.join(o.step, 'layers', 'top_layer', 'features')):
        if l.startswith('$'):
            k, v = l[1:].split(None, 1); syms[int(k)] = v.strip()
        elif l.startswith('P '):
            p = l.split(';')[0].split()
            s = odbpp.sym_size(syms.get(int(p[3]), ''))
            if not s:
                continue
            rot = float(p[7]) if p[6] in ('8', '9') and len(p) > 7 else (int(p[6]) % 4) * 90
            res.append((float(p[1]), float(p[2]), s[1], s[2], rot, syms.get(int(p[3]), '')))
    return res


def picture(name, x0, y0, x1, y1, s, marks, title):
    W, H = int((x1 - x0) * s), int((y1 - y0) * s)
    im = Image.new('RGB', (W, H + 70), (250, 250, 246))
    d = ImageDraw.Draw(im, 'RGBA')
    X = lambda x: (x - x0) * s
    Y = lambda y: (y1 - y) * s + 70
    for f in o.feat['top_layer']:                     # pours first
        n = o.nn(f['net'])
        if f['t'] == 'S' and n in COL and n != 'GND':
            for p in f['polys']:
                d.polygon([(X(a), Y(b)) for a, b in p['outer'][:-1]], fill=COL[n] + (70,))
    for f in o.feat['top_layer']:                     # tracks
        if f['t'] != 'L':
            continue
        n = o.nn(f['net']); c = COL.get(n, OTHER)
        w = max(1, int(f['w'] * s))
        d.line([X(f['x1']), Y(f['y1']), X(f['x2']), Y(f['y2'])], fill=c + (200 if n in COL else 110,), width=w)
        for a, b in ((f['x1'], f['y1']), (f['x2'], f['y2'])):
            d.ellipse([X(a) - w / 2, Y(b) - w / 2, X(a) + w / 2, Y(b) + w / 2], fill=c + (200 if n in COL else 110,))
    pin_net = {}
    for c in o.comps:
        if c['side'] == 'TOP':
            for p in c['pins']:
                pin_net[(round(p['x'], 2), round(p['y'], 2))] = o.nn(p['net'])
    for x, y, w, h, rot, sym in pads():               # pads, coloured by their pin's net
        if not (x0 - 2 < x < x1 + 2 and y0 - 2 < y < y1 + 2):
            continue
        n = pin_net.get((round(x, 2), round(y, 2)))
        if n is None:
            continue
        if round(rot) % 180 == 90:
            w, h = h, w
        c = COL.get(n, (120, 105, 70))
        box = [X(x - w / 2), Y(y + h / 2), X(x + w / 2), Y(y - h / 2)]
        if sym.startswith('r') and not sym.startswith('rect'):
            d.ellipse(box, fill=c + (255,), outline=(30, 30, 30))
        else:
            d.rectangle(box, fill=c + (255,), outline=(30, 30, 30))
    f1 = font(int(s * 0.9))
    for c in o.comps:                                 # designators
        if c['side'] == 'TOP' and x0 < c['x'] < x1 and y0 < c['y'] < y1:
            t = c['desig']
            tw = d.textlength(t, font=f1)
            d.text((X(c['x']) - tw / 2, Y(c['y']) - s * 0.5), t, fill=(0, 0, 0), font=f1, stroke_width=2, stroke_fill=(255, 255, 255))
    marks(d, X, Y, s)
    d.rectangle([0, 0, W, 70], fill=(255, 255, 255))
    d.text((10, 8), title, fill=(0, 0, 0), font=font(22))
    d.text((10, 40), 'top layer, seen from the top side.  red: VBAT (charger output)   green: BAT (cells)   blue: VMOT (9.4 V)   grey: GND',
           fill=(60, 60, 60), font=font(15))
    im.save(os.path.join(out, name))
    print(name, im.size)


def label(d, x, y, text, s, col=(0, 0, 0), size=1.0):
    px = 20 if size >= 0.7 else 17              # one size on every picture, whatever its scale
    f = font(px)
    w = d.textlength(text, font=f)
    x = max(6, min(x, d.im.size[0] - w - 10))   # kept inside the picture
    d.rectangle([x - 4, y - 3, x + w + 4, y + px * 1.2 + 3], fill=(255, 255, 210, 235), outline=col)
    d.text((x, y), text, fill=col, font=f)


def pin(des, name):
    for c in o.comps:
        if c['desig'] == des:
            for p in c['pins']:
                if p['name'] == name:
                    return p['x'], p['y']
    raise KeyError((des, name))


CUT = (39.0, 29.45, 31.6)       # x, y from, y to: V1's VBAT pour and track between the 3.3 V's branch and C7
MAG = (200, 0, 200)


def cut_marks(d, X, Y, s):
    x, ya, yb = CUT
    d.line([X(x), Y(ya), X(x), Y(yb)], fill=MAG + (255,), width=max(3, int(s * 0.18)))
    label(d, X(x) - 330, Y(ya) + 12, '1. cut the copper here (2.2 mm, pour + track)', s, MAG, 0.75)


def wire_marks(d, X, Y, s):
    cut_marks(d, X, Y, s)
    a, b = pin('JB1', '2'), pin('L1', '1')
    pts = [a, (33.0, 26.5), (33.0, 37.0), (42.5, 38.5), b]
    d.line([(X(p[0]), Y(p[1])) for p in pts], fill=(255, 140, 0, 255), width=max(4, int(s * 0.35)), joint='curve')
    for p in (a, b):
        d.ellipse([X(p[0]) - s * .5, Y(p[1]) - s * .5, X(p[0]) + s * .5, Y(p[1]) + s * .5], outline=(255, 140, 0), width=4)
    label(d, X(a[0]) + 24, Y(a[1]) + 22, 'JB1.2 = cells plus', s, (200, 100, 0), 0.9)
    label(d, X(b[0]) - 20, Y(b[1]) - 52, 'L1.1', s, (200, 100, 0), 0.9)
    label(d, X(33.0) - 150, Y(38.2), '2. wire 0.5 mm2, any route', s, (200, 100, 0), 0.9)


def cap_marks(d, X, Y, s):
    cut_marks(d, X, Y, s)
    for des, txt, col, lx, ly in (('C7', 'A. boost input: 220-470 uF, 10 V or more\n   + on C7.1 (or L1.1), - on C7.2', (160, 0, 0), -7.6, 4.3),
                                  ('C6', 'B. motor supply: 100 uF, 16 V or more\n   + on C6.1 (or D8 cathode), - on C6.2', (0, 40, 160), -4.5, -3.0)):
        p1, p2 = pin(des, '1'), pin(des, '2')
        for p, sign in ((p1, '+'), (p2, '-')):
            d.ellipse([X(p[0]) - s * .45, Y(p[1]) - s * .45, X(p[0]) + s * .45, Y(p[1]) + s * .45], outline=col, width=4)
            d.text((X(p[0]) - s * .2, Y(p[1]) - s * 1.5), sign, fill=col, font=font(int(s * 1.0)), stroke_width=2, stroke_fill=(255, 255, 255))
        cx, cy = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        tx, ty = X(cx + lx), Y(cy + ly)
        d.line([X(cx), Y(cy), tx + 120, ty + 20], fill=col + (255,), width=3)
        for k, line in enumerate(txt.split('\n')):
            label(d, tx, ty + k * 30, line, s, col, 0.7)


picture('rework-1-overview.png', 25, 14, 56, 42, 30, wire_marks, 'bug-001 rework, V1 board: the cut, and the wire from the cells to L1.1')
picture('rework-2-cut.png', 34, 27, 46, 37, 90, cut_marks, 'bug-001 rework, V1 board: the cut')
picture('rework-3-caps.png', 34, 24, 54, 40, 60, cap_marks, 'bug-001, V1 board: where the extra capacitors go')

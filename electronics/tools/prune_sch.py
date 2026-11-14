#!/usr/bin/env python3
"""Cut a LEAKCAM schematic sheet down to the components the cat feeder keeps. Deletes only: the other components,
then every wire run left with fewer than two ends (pins, power ports, net labels), then the ports, labels,
junctions, No-ERC and directive marks left touching nothing. Nothing kept is moved or changed.

  prune_sch.py SRC.SchDoc DST.SchDoc --keep U1,R5,... [--drop-label NAME,...]

Needs the Altium helpers of the skills (altium_sch_edit.py, cfb_rewrite.py) and olefile.
"""
import sys, os, re, struct, argparse
sys.path.insert(0, os.path.expanduser('~/.claude/skills/edit-altium-schematic/scripts'))
from altium_sch_edit import load, dump
from cfb_rewrite import rewrite


def kv(b):
    return {k.upper(): v for k, v in (x.split('=', 1) for x in b.rstrip(b'\0').decode('latin1').split('|') if '=' in x)}


def on_seg(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    return (x2 - x1) * (y - y1) == (y2 - y1) * (x - x1) and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2)


ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--keep', required=True); ap.add_argument('--drop-label', default='')
a = ap.parse_args()
keep, drop_labels = set(a.keep.split(',')), set(filter(None, a.drop_label.split(',')))
recs = load(a.src)
R = [kv(b) for t, b in recs]
T = [r.get('RECORD') for r in R]
kids = {}
for i, r in enumerate(R):
    if 'OWNERINDEX' in r: kids.setdefault(int(r['OWNERINDEX']) + 1, []).append(i)
loc = lambda r: (int(r.get('LOCATION.X', 0)), int(r.get('LOCATION.Y', 0)))
dead = set()


def kill(i):
    dead.add(i)
    for j in kids.get(i, []): kill(j)


names, pins = {}, []                                    # designator -> component record; ends of the kept pins
for i, t in enumerate(T):
    if t == '1': names[next(R[j]['TEXT'] for j in kids[i] if T[j] == '34')] = i
assert keep <= set(names), sorted(keep - set(names))
for n, i in names.items():
    if n not in keep: kill(i); continue
    for j in kids[i]:
        if T[j] == '2' and R[j].get('OWNERPARTID') in (R[i].get('CURRENTPARTID'), '0', '-1'):
            (x, y), L = loc(R[j]), int(R[j].get('PINLENGTH', 0))
            dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][int(R[j].get('PINCONGLOMERATE', 0)) & 3]
            pins.append((x + dx * L, y + dy * L))
wires = {i: [(int(R[i][f'X{k}']), int(R[i][f'Y{k}'])) for k in range(1, int(R[i]['LOCATIONCOUNT']) + 1)] for i, t in enumerate(T) if t == '27'}
segs = lambda i: list(zip(wires[i], wires[i][1:]))
touches = lambda p, i: any(on_seg(p, s, e) for s, e in segs(i))
for i, t in enumerate(T):
    if t == '25' and R[i].get('TEXT') in drop_labels: kill(i)
while True:                                              # wire runs: groups of wires that touch at an end
    live = [i for i in wires if i not in dead]
    grp = {i: i for i in live}
    def find(i):
        while grp[i] != i: i = grp[i]
        return i
    for i in live:
        for j in live:
            if i < j and (any(touches(p, j) for p in (wires[i][0], wires[i][-1])) or any(touches(p, i) for p in (wires[j][0], wires[j][-1]))):
                grp[find(i)] = find(j)
    for i, t in enumerate(T):                            # a junction joins the wires crossing at it
        if t == '29' and i not in dead:
            on = [j for j in live if touches(loc(R[i]), j)]
            for j in on[1:]: grp[find(j)] = find(on[0])
    ends, npins = {}, {}
    for i in live:
        g = find(i)
        for p in pins:
            if touches(p, i): ends[g] = ends.get(g, 0) + 1; npins[g] = npins.get(g, 0) + 1
    for i, t in enumerate(T):
        if t in ('17', '25') and i not in dead:
            for j in live:
                if touches(loc(R[i]), j): ends[find(j)] = ends.get(find(j), 0) + 1; break
    gone = [i for i in live if ends.get(find(i), 0) < 2 or not npins.get(find(i))]
    if not gone: break
    for i in gone: kill(i)
live = [i for i in wires if i not in dead]
for i, t in enumerate(T):                                # marks left on nothing
    if t in ('17', '25', '29', '22', '43') and i not in dead and 'OWNERINDEX' not in R[i]:
        p = loc(R[i])
        if not (p in pins or any(touches(p, j) for j in live)): kill(i)
new, out = {}, []
for i in range(len(recs)):
    if i not in dead: new[i] = len(out); out.append(list(recs[i]))
for k, (t, b) in enumerate(out):
    m = re.search(rb'\|OwnerIndex=(\d+)', b)
    if m: out[k][1] = b[:m.start(1)] + str(new[int(m.group(1)) + 1] - 1).encode() + b[m.end(1):]
out[0][1] = re.sub(rb'\|Weight=\d+', b'|Weight=%d' % (len(out) - 1), out[0][1])
rewrite(a.src, {'FileHeader': dump(out)}, a.dst)
chk = load(a.dst); assert len(chk) == len(out)
print(f'{a.dst}: {len(recs)} -> {len(out)} records; components kept {sorted(keep)}')
print('  deleted components:', ' '.join(sorted(set(names) - keep)))
print('  deleted labels/ports:', ' '.join(sorted({R[i].get("TEXT", "?") for i in dead if T[i] in ("17", "25") and "OWNERINDEX" not in R[i]})))

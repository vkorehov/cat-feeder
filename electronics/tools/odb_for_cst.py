#!/usr/bin/env python3
"""Reduce Altium's ODB++ export of the board to the antenna model for CST Studio (ODB++ import).

    odb_for_cst.py EXPORT.tgz|EXPORT.zip|EXPORT_FOLDER OUT.tgz|OUT.zip [--left X_MM] [--gnd-above Y_MM] [--solid] [--no-components] [--full]

Input: File > Fabrication Outputs > ODB++ Files in Altium (all layers), as written (folder, .zip or .tgz).

Kept on the copper layers:
- the GND pours as poured, with every hole and cut-out in them (surfaces of net GND);
- all copper without a net that is no component pad (footprint copper: the antenna element);
- the tracks and arcs of GND and of the feed net (FEED);
- the pads of the parts in PADS only: the antenna, the matching capacitor's place and the module's three feed pads
  (ground - signal - ground: the port goes between pad 2 and pads 1 / 3); no other component pad;
- GND vias (pad and hole) and holes without a net (mounting holes).
Kept as they are: board outline, stack-up (dielectric), solder masks, components, netlist.
Removed: every other pour, track, pad, via and hole, silkscreen and paste.
--left X_MM: the panel is cut at that x (mm from the board origin): the outline starts there and nothing left of it
stays (the fill sensor boards in the panel's left strip are cut off before use: 23.6).

--gnd-above Y_MM: GND vias and GND tracks stay only from that y on (the fence and the vias at the antenna's ground
pads and the four beside the module's ground - signal - ground pads, 50.0); the stitching vias, via stubs and GND islands under 25 mm2 over the rest of the
board go.

--solid: the ground pours without their holes and cut-outs (solid planes: far fewer mesh cells; small notches in a
pour's edge closed too), and no holes without
a net (mounting holes: pads without a net on both copper layers). The vias that stay are plated through the solid plane.
--no-components: no component layers, packages or pins (CST makes a lumped element with leads out of every
component it finds); the pads that stay are kept in their nets as plain copper.

--full: the whole board's copper as routed (every net's pours, tracks, pads, vias and holes); only --left's panel cut,
--no-components, silkscreen and paste still apply. For the full-board simulation; the model above is the fast one.

ODB++ refers to features by their index in each layer's features file (eda/data "FID C|H <layer> <index>"), so the
references are renumbered and those to removed features dropped. Fab outputs are not touched.
Based on LEAKCAM tools/strip_odb_for_cst.py.
"""
import collections, os, re, shutil, sys, tarfile, tempfile, zipfile

GND, FEED = 'GND', 'NetANT1_1'
PADS = {'ANT1': None, 'CT1': None, 'U11': {'1', '2', '3'}}        # None = every pad of the part
NO_NET = (None, '$NONE$')
EMPTY_TYPES = {'SILK_SCREEN', 'SOLDER_PASTE'}
RECORD = re.compile(r'^(L|P|A|T|B|S) ')


def read_matrix(root):
    layers, cur = {}, {}
    for l in open(os.path.join(root, 'matrix', 'matrix'), encoding='latin1'):
        l = l.strip()
        if l.startswith('LAYER'): cur = {}
        elif '=' in l:
            k, v = l.split('=', 1); cur[k] = v
        elif l == '}' and 'NAME' in cur: layers[cur['NAME'].lower()] = cur.get('TYPE', '')
    return layers


def split_features(path):
    """header lines, records (each a list of lines; anything else as ('RAW', line)) and whether the file ends with a line end"""
    text = open(path, encoding='latin1', newline='').read()
    lines = text.split('\n')
    if text.endswith('\n'): lines.pop()
    head, recs, i = [], [], 0
    while i < len(lines) and not RECORD.match(lines[i]):
        head.append(lines[i]); i += 1
    while i < len(lines):
        l = lines[i]
        if RECORD.match(l):
            rec = [l]; i += 1
            if l.startswith('S '):
                while i < len(lines) and lines[i].strip() != 'SE':
                    rec.append(lines[i]); i += 1
                if i < len(lines):
                    rec.append(lines[i]); i += 1
            recs.append(rec)
        else:
            if l.strip(): recs.append(('RAW', l))
            i += 1
    return head, recs, text.endswith('\n')


def pins(step, layer):
    """(component index, toeprint index) -> (designator, pin name) of one component layer"""
    out, f = {}, os.path.join(step, 'layers', layer, 'components')
    if not os.path.exists(f): return out
    ci = -1
    for l in open(f, encoding='latin1'):
        p = l.split()
        if l.startswith('CMP '): ci += 1; ref, ti = p[6], -1
        elif l.startswith('TOP '): ti += 1; out[(ci, ti)] = (ref, p[8] if len(p) > 8 else p[1])
    return out


def hulled(rec):
    """a surface whose island contours differ from their convex hull by notches of under 2 % of the area: the hull"""
    out, i = [], 0
    while i < len(rec):
        if not rec[i].startswith('OB'): out.append(rec[i]); i += 1; continue
        j = next(k for k in range(i, len(rec)) if rec[k].startswith('OE'))
        pts = [(float(q.split()[1]), float(q.split()[2])) for q in rec[i:j]]
        area = lambda P: abs(sum(P[k][0] * P[(k + 1) % len(P)][1] - P[(k + 1) % len(P)][0] * P[k][1] for k in range(len(P)))) / 2
        def half(P):
            h = []
            for q in P:
                while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0: h.pop()
                h.append(q)
            return h[:-1]
        P = sorted(set(pts)); hull = half(P) + half(P[::-1])
        if area(pts) and area(hull) <= 1.02 * area(pts) and len(hull) < len(pts):
            eol = '\r' if rec[i].endswith('\r') else ''
            hull = hull[::-1] if rec[i].split()[3].strip() == 'I' else hull          # islands run clockwise in ODB++
            out.append('OB %s %s I%s' % (hull[0][0], hull[0][1], eol))
            out += ['OS %s %s%s' % (x, y, eol) for x, y in hull[1:] + hull[:1]]
            out.append(rec[j])
        else: out += rec[i:j + 1]
        i = j + 1
    return out


def first_x(rec):
    p = (rec[1] if rec[0].startswith('S ') else rec[0]).split()
    return float(p[1])


def main():
    src, dst = sys.argv[1], sys.argv[2]
    left = float(sys.argv[sys.argv.index('--left') + 1]) if '--left' in sys.argv else None
    above = float(sys.argv[sys.argv.index('--gnd-above') + 1]) if '--gnd-above' in sys.argv else None
    solid, no_comp, full = '--solid' in sys.argv, '--no-components' in sys.argv, '--full' in sys.argv
    tmp = tempfile.mkdtemp()
    if os.path.isdir(src): shutil.copytree(src, os.path.join(tmp, 'odb'))
    elif zipfile.is_zipfile(src): zipfile.ZipFile(src).extractall(tmp)
    else: tarfile.open(src).extractall(tmp)
    root = next(os.path.join(d) for d, sub, _ in os.walk(tmp) if 'matrix' in sub and 'steps' in sub)
    types = read_matrix(root)
    step = os.path.join(root, 'steps', os.listdir(os.path.join(root, 'steps'))[0])
    eda = os.path.join(step, 'eda', 'data')
    eda_lines = open(eda, encoding='latin1', newline='').read().split('\n')
    assert any(l.startswith('UNITS=MM') or l.startswith('U MM') for l in open(os.path.join(step, 'profile'), encoding='latin1')), 'export the ODB++ in millimetres'
    toe = {'T': pins(step, 'comp_+_top'), 'B': pins(step, 'comp_+_bot')}

    # feature -> net and what it is: a pour (PLN), a track (TRC), a via (VIA) or a component pad (designator, pin)
    lyr = next(l.split()[1:] for l in eda_lines if l.startswith('LYR '))
    feat, net, kind = {}, None, None
    for l in eda_lines:
        p = l.split()
        if l.startswith('NET '): net, kind = p[1], None
        elif l.startswith('SNT '): kind = toe[p[2]].get((int(p[3]), int(p[4])), ('?', '?')) if p[1] == 'TOP' else p[1]
        elif l.startswith('FID ') and net is not None: feat[(lyr[int(p[2])], int(p[3]))] = (net, kind)

    holes, seen = set(), collections.Counter()                    # mounting holes: pads without a net at one place on several copper layers
    for name, t in types.items():
        f = os.path.join(step, 'layers', name, 'features')
        if t == 'SIGNAL' and os.path.exists(f):
            for fi, r in enumerate(x for x in split_features(f)[1] if not isinstance(x, tuple)):
                if r[0][0] == 'P' and feat.get((name, fi), (None, None))[0] in NO_NET: seen[tuple(round(float(v), 3) for v in r[0].split()[1:3])] += 1
    holes = {k for k, v in seen.items() if v > 1}

    def wanted(t, rec, ref):
        net, kind = feat.get(ref, (None, None))
        if solid and t in ('SIGNAL', 'DRILL') and net in NO_NET and rec[0][0] == 'P' and tuple(round(float(v), 3) for v in rec[0].split()[1:3]) in holes: return False
        if left is not None and t in ('SIGNAL', 'DRILL', 'SOLDER_MASK') and first_x(rec) < left: return False
        if t in EMPTY_TYPES: return False
        if full or t not in ('SIGNAL', 'DRILL'): return True      # dielectric, mask, keep-out, component layers; --full: all copper
        if isinstance(kind, tuple):                               # a component's pad (and its hole), also an unconnected one
            return kind[0] in PADS and (PADS[kind[0]] is None or kind[1] in PADS[kind[0]])
        if net in NO_NET: return True                             # antenna copper, mounting holes
        if rec[0].startswith('S '):
            pts = [(float(q.split()[1]), float(q.split()[2])) for q in rec if q.startswith(('OB', 'OS', 'OC'))]
            small = (max(x for x, _ in pts) - min(x for x, _ in pts)) * (max(y for _, y in pts) - min(y for _, y in pts)) < 25
            return net == GND and not (above is not None and small and max(y for _, y in pts) < above)      # no islands left without their via
        if above is not None and net == GND and max(float(v) for v in rec[0].split()[2:(5 if rec[0][0] in 'LA' else 3):2]) < above: return False
        return net == GND or (net == FEED and kind != 'VIA')

    remap, stats, kept_pads = {}, collections.OrderedDict(), collections.Counter()
    for name, t in types.items():
        f = os.path.join(step, 'layers', name, 'features')
        if not os.path.exists(f): continue
        head, recs, final_eol = split_features(f)
        out, keep_idx, fi = head[:], [], 0
        for r in recs:
            if isinstance(r, tuple): out.append(r[1]); continue
            if wanted(t, r, (name, fi)):
                if solid and t == 'SIGNAL' and r[0].startswith('S ') and feat.get((name, fi), (None, None))[0] == GND:
                    r2, skip = [], False                          # the pour's outer contours only
                    for q in r:
                        if q.startswith('OB'): skip = q.split()[3].strip() == 'H'
                        if not skip: r2.append(q)
                        if q.startswith('OE'): skip = False
                    r = hulled(r2)
                keep_idx.append(fi); out.extend(r)
                k = feat.get((name, fi), (None, None))[1]
                if t == 'SIGNAL' and isinstance(k, tuple): kept_pads[k] += 1
            fi += 1
        remap[name] = {old: new for new, old in enumerate(keep_idx)}
        open(f, 'w', encoding='latin1', newline='').write('\n'.join(out) + ('\n' if final_eol else ''))
        if fi != len(keep_idx): stats[name] = (fi, len(keep_idx))

    out, dropped = [], 0
    for l in eda_lines:
        if l.startswith('FID '):
            p = l.split(); ln = lyr[int(p[2])]
            if ln in remap:
                new = remap[ln].get(int(p[3]))
                if new is None: dropped += 1; continue
                p[3] = str(new); l = ' '.join(p) + ('\r' if l.endswith('\r') else '')
        out.append(l)
    if no_comp:
        cut = next((i for i, l in enumerate(out) if l.startswith(('# PKG', 'PKG ', 'FGR '))), len(out))       # packages, pins, text groups
        out2 = []
        for i, l in enumerate(out[:cut]):
            if l.startswith('SNT '):
                if not (i + 1 < cut and out[i + 1].startswith('FID ')): continue          # a subnet with nothing left
                if l.startswith('SNT TOP'): l = 'SNT TRC' + ('\r' if l.endswith('\r') else '')
            out2.append(l)
        out = out2
        for name, t in list(types.items()):
            if t == 'COMPONENT': shutil.rmtree(os.path.join(step, 'layers', name), ignore_errors=True)
        mf = os.path.join(root, 'matrix', 'matrix'); m = open(mf, encoding='latin1', newline='').read()
        m = re.sub(r'LAYER \{[^}]*TYPE=COMPONENT[^}]*\}\s*', '', m)
        row = iter(range(1, 10000)); m = re.sub(r'ROW=\d+', lambda _: 'ROW=%d' % next(row), m)
        open(mf, 'w', encoding='latin1', newline='').write(m)
    open(eda, 'w', encoding='latin1', newline='').write('\n'.join(out))

    if left is not None:                                          # the outline: nothing left of the cut
        pf = os.path.join(step, 'profile'); text = open(pf, encoding='latin1', newline='').read()
        def clamp(m): return '%s %s %s' % (m.group(1), ('%.8f' % left).rstrip('0').rstrip('.') if float(m.group(2)) < left else m.group(2), m.group(3))
        open(pf, 'w', encoding='latin1', newline='').write(re.sub(r'\b(OB|OS) (-?[\d.]+) (-?[\d.]+)', clamp, text))

    if os.path.exists(dst): os.remove(dst)
    if dst.lower().endswith('.zip'):
        with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
            for d, _, files in os.walk(root):
                for f in files: z.write(os.path.join(d, f), os.path.join('odb', os.path.relpath(os.path.join(d, f), root)))
    else:
        with tarfile.open(dst, 'w:gz') as tf: tf.add(root, arcname='odb')
    shutil.rmtree(tmp)
    for name, (a, b) in stats.items(): print('  %-40s %5d -> %5d features' % (name, a, b))
    print('component pads kept:', ', '.join('%s.%s' % k for k in sorted(kept_pads)) or 'none')
    print('netlist feature references dropped: %d' % dropped)
    for ref, want in PADS.items():
        have = {k[1] for k in kept_pads if k[0] == ref}
        assert have and (want is None or want <= have), 'pads of %s not found in the export: %s' % (ref, sorted(want or []))


if __name__ == '__main__':
    assert len(sys.argv) >= 3, __doc__
    main()

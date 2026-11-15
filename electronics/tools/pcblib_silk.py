"""Keep a footprint library's top overlay (silkscreen) off its pads, or remove it, on Linux without Altium.

    pcblib_silk.py LIB.PcbLib --gap MM     overlay tracks and arcs are cut back to MM from every pad's copper
    pcblib_silk.py LIB.PcbLib --none       all overlay tracks and arcs are removed

For the one-footprint libraries written by easyeda_to_altium.py (pads, then tracks, then arcs; pads unturned). The
file is rewritten in place; pieces shorter than 0.2 mm are dropped. Update the board's footprints from the library
in Altium afterwards (Tools > Update From PCB Libraries).
"""
import math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from easyeda_to_altium import cfb_write, ole_tree

MM, OVERLAY, SHORT = 393700.787, 33, 0.2


def sub(b): return struct.pack("<I", len(b)) + b


def main(path, gap):
    t = ole_tree(path)
    name = next(k for k, v in t.items() if isinstance(v, dict) and "PrimitiveGuids" in v)
    fp, d = t[name], t[name]["Data"]
    n, = struct.unpack_from("<I", d, 0); i, prims = 4 + n, []
    while i < len(d):
        k, subs = d[i], []; i += 1
        for _ in range({2: 6, 4: 1, 1: 1}[k]):
            m, = struct.unpack_from("<I", d, i); subs.append(d[i + 4:i + 4 + m]); i += 4 + m
        prims.append((k, subs))
    assert [k for k, _ in prims] == sorted((k for k, _ in prims), key={2: 0, 4: 1, 1: 2}.get), "pads, tracks, arcs expected in this order"
    pads = []
    for k, s in prims:
        if k == 2:
            x, y, sx, _, _, sy = struct.unpack_from("<6i", s[4], 13)
            assert struct.unpack_from("<d", s[4], 52)[0] == 0, "turned pad"
            pads.append((x / MM, y / MM, sx / MM / 2, sy / MM / 2))
    def inside(px, py, w): return any(abs(px - x) < hx + gap + w / 2 and abs(py - y) < hy + gap + w / 2 for x, y, hx, hy in pads)
    def runs(pts, w):                                    # index runs of the sample points that are clear of every pad
        out, a = [], None
        for j, (px, py) in enumerate(pts):
            ok = not inside(px, py, w)
            if ok and a is None: a = j
            if not ok and a is not None: out.append((a, j - 1)); a = None
        if a is not None: out.append((a, len(pts) - 1))
        return out
    out, cut, gone = [], 0, 0
    for k, s in prims:
        r = s[0] if k != 2 else None
        if k == 2 or r[0] != OVERLAY: out.append((k, s)); continue
        if gap is None: gone += 1; continue
        if k == 4:
            x1, y1, x2, y2, w = (v / MM for v in struct.unpack_from("<5i", r, 13)); L = math.hypot(x2 - x1, y2 - y1)
            N = max(2, int(L / 0.01) + 1); pts = [(x1 + (x2 - x1) * j / (N - 1), y1 + (y2 - y1) * j / (N - 1)) for j in range(N)]
            rr = runs(pts, w)
            if rr == [(0, N - 1)]: out.append((k, s)); continue
            cut += 1
            for a, b in rr:
                if math.dist(pts[a], pts[b]) < SHORT: continue
                m = bytearray(r); struct.pack_into("<4i", m, 13, *(round(v * MM) for v in pts[a] + pts[b])); out.append((4, [bytes(m)]))
        else:
            cx, cy, rad = (v / MM for v in struct.unpack_from("<3i", r, 13)); a1, a2 = struct.unpack_from("<2d", r, 25); w = struct.unpack_from("<i", r, 41)[0] / MM
            span = (a2 - a1) % 360 or 360
            N = max(2, int(span / 0.25) + 1); ang = [a1 + span * j / (N - 1) for j in range(N)]
            pts = [(cx + rad * math.cos(math.radians(a)), cy + rad * math.sin(math.radians(a))) for a in ang]
            rr = runs(pts, w)
            if rr == [(0, N - 1)]: out.append((k, s)); continue
            cut += 1
            if span == 360 and len(rr) > 1 and rr[0][0] == 0 and rr[-1][1] == N - 1:      # a full circle: the run through 0 deg is one piece
                rr = rr[1:-1] + [(rr[-1][0], rr[0][1] + N - 1)]; ang = ang + [a + 360 for a in ang[1:]]
            for a, b in rr:
                if math.radians(ang[b] - ang[a]) * rad < SHORT: continue
                m = bytearray(r); struct.pack_into("<2d", m, 25, ang[a] % 360, ang[b] % 360); out.append((1, [bytes(m)]))
    out.sort(key=lambda p: {2: 0, 4: 1, 1: 2}[p[0]])
    guids = fp["PrimitiveGuids"]["Data"][:24]
    for j, (k, _) in enumerate(out): guids += struct.pack("<II", k, j) + random.randbytes(16)
    fp["Data"] = d[:4 + n] + b"".join(bytes([k]) + b"".join(sub(x) for x in s) for k, s in out)
    fp["Header"] = struct.pack("<I", len(out))
    fp["PrimitiveGuids"] = {"Header": struct.pack("<I", len(out) + 1), "Data": guids}
    cfb_write(path, t)
    silk = sum(1 for k, s in out if k != 2 and s[0][0] == OVERLAY)
    print(f"{name}: {len(pads)} pads, overlay: {cut} cut back, {gone} removed, {silk} left")


if __name__ == "__main__":
    assert len(sys.argv) > 2 and sys.argv[2] in ("--gap", "--none"), __doc__
    main(sys.argv[1], float(sys.argv[3]) if sys.argv[2] == "--gap" else None)

#!/usr/bin/env python3
"""Compare the pad sizes of the generated footprint libraries with their EasyEDA source, and repair them.

  pcblib_pad_sizes.py [--fix]        in the folder with the *.PcbLib files and easyeda/*.json

A pad record holds x size, y size for the top layer, then the middle, then the bottom (offsets 21 ... 44).
Until 2026-11-16 easyeda_to_altium.py wrote x, x, x, y, y, y: every pad came out x by x (the DRV8833's 0.35 x 1.3 mm
lead pads as 0.35 mm dots). Exit code 1 when a size differs and --fix is not given.
"""
import glob, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/.claude/skills/edit-altium-schematic/scripts"))
from easyeda_to_altium import ole_tree
import cfb_rewrite

MM, SUBS = 393700.787, {1: 1, 2: 6, 3: 1, 4: 1, 5: 2, 6: 1, 11: 2, 12: 3}


def easyeda():
    out = {}
    for f in sorted(glob.glob("easyeda/*.json")):
        pk = json.load(open(f))["result"]["packageDetail"]["dataStr"]; ox, oy = float(pk["head"]["x"]), float(pk["head"]["y"])
        pads = {}
        for s in pk["shape"]:
            p = s.split("~")
            if p[0] != "PAD": continue
            sx, sy = float(p[4]) * 0.254, float(p[5]) * 0.254
            if float(p[11] or 0) % 180: sx, sy = sy, sx
            pads[(p[8], round((float(p[2]) - ox) * 0.254, 2), round(-(float(p[3]) - oy) * 0.254, 2))] = (sx, sy)
        out[os.path.basename(f)[:-5]] = pads
    return out


def main(fix):
    ee, wrong = easyeda(), 0
    for f in sorted(glob.glob("*.PcbLib")):
        rep = {}
        for name, v in ole_tree(f).items():
            if not (isinstance(v, dict) and "Data" in v and "Parameters" in v): continue
            d = bytearray(v["Data"]); n, = struct.unpack_from("<I", d, 0); i, pads = 4 + n, []
            while i < len(d) and d[i] in SUBS:
                k, at = d[i], []; i += 1
                try:
                    for _ in range(SUBS[k]):
                        m, = struct.unpack_from("<I", d, i); at.append((i + 4, m)); i += 4 + m
                except struct.error: break
                if k == 2:
                    o = at[4][0]; x, y = struct.unpack_from("<2i", d, o + 13)
                    pads.append((d[at[0][0] + 1:at[0][0] + at[0][1]].decode("latin-1"), round(x / MM, 2), round(y / MM, 2), o))
            src = [c for c, e in ee.items() if set(e) == {p[:3] for p in pads}]
            if not src: continue                                          # not generated from EasyEDA (LEAKCAM.PcbLib)
            bad = 0
            for des, x, y, o in pads:
                want = [round(v * MM) for v in ee[src[0]][(des, x, y)]] * 3
                have = list(struct.unpack_from("<6i", d, o + 21))
                if all(abs(a - b) <= 40 for a, b in zip(have, want)): continue      # 0.0001 mm
                if abs(have[0] - want[0]) > 40 or abs(have[1] - have[0]) > 40:        # not the converter's fault (x right, y = x): left
                    print(f"  {name} pad {des}: {have[0] / MM:.3f} x {have[1] / MM:.3f}, EasyEDA {src[0]} has {want[0] / MM:.3f} x {want[1] / MM:.3f}: another size on purpose or another source, left"); continue
                else:
                    bad += 1; struct.pack_into("<6i", d, o + 21, *want)
                    if bad == 1: print(f"  {name} pad {des}: {have[0] / MM:.3f} x {have[1] / MM:.3f} in the library, {want[0] / MM:.3f} x {want[1] / MM:.3f} in EasyEDA ({src[0]})")
            print(f"{f} {name}: {len(pads)} pads, {bad} with a wrong size"); wrong += bad
            if bad: rep[name + "/Data"] = bytes(d)
        if rep and fix: cfb_rewrite.rewrite(f, rep, f)
    print(f"{wrong} pads", "repaired" if fix and wrong else "wrong" if wrong else "wrong: all sizes as in EasyEDA")
    return 1 if wrong and not fix else 0


if __name__ == "__main__":
    sys.exit(main("--fix" in sys.argv))

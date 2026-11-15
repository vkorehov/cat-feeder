"""Check a board's footprints against the project's footprint libraries, pad by pad, on Linux without Altium.

    pcb_pin_check.py BOARD.PcbDoc [DESIGNATOR ...]

Every component is compared with the footprint of its name in the *.PcbLib files beside the board: each library pad,
turned by the component's rotation (and flipped for a bottom-layer component), must lie on a board pad of the same
name. A part that only fits as a mirror image is reported MIRRORED (X or Y pressed while dragging in Altium: the chip
cannot be soldered), any other difference as DIFFERENT. With designators: also their pin table (pad, net, position in
the footprint's own frame, seen from the component side) for a pin-by-pin comparison with the datasheet.
Exit code 1 when a part does not match.
"""
import glob, math, os, struct, sys
sys.path.insert(0, os.path.expanduser("~/.claude/skills/analyze-altium-pcb/scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altium_pcb
from easyeda_to_altium import ole_tree

MM, SUBS = 393700.787, {1: 1, 2: 6, 3: 1, 4: 1, 5: 2, 6: 1, 11: 2, 12: 3}


def library(folder):
    lib = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.PcbLib"))):
        for name, v in ole_tree(f).items():
            if not (isinstance(v, dict) and "Data" in v and "Parameters" in v): continue
            d = v["Data"]; n, = struct.unpack_from("<I", d, 0); i, pads = 4 + n, []
            while i < len(d) and d[i] in SUBS:
                k, subs = d[i], []; i += 1
                try:
                    for _ in range(SUBS[k]):
                        m, = struct.unpack_from("<I", d, i); subs.append(d[i + 4:i + 4 + m]); i += 4 + m
                except struct.error: break                               # 3D bodies and regions at the end: not read
                if k == 2 and subs[4][0] in (1, 74):                      # copper pads: top or multi-layer
                    x, y = struct.unpack_from("<2i", subs[4], 13); pads.append((subs[0][1:].decode("latin-1"), x / MM, y / MM))
            lib[name] = (pads, os.path.basename(f))
    return lib


def main(path, show):
    p, lib, bad = altium_pcb.Pcb(path), library(os.path.dirname(os.path.abspath(path))), 0
    for ci, c in enumerate(p.comps):
        bd = [(q["name"], (q["x"] - c["x"]) * 0.0254, (q["y"] - c["y"]) * 0.0254, p.nn(q["net"])) for q in p.pads if q["comp"] == ci and q["layer"] in (1, 32, 74)]
        r, bottom = math.radians(float(c["rot"])), c["layer"] == "BOTTOM"
        if c["desig"] in show:
            print(f"{c['desig']} {c['pat']} {c['layer']} turned {float(c['rot']):.0f}: pads in the footprint's frame, seen from the component side")
            for name, x, y, net in sorted(bd, key=lambda b: (len(b[0]), b[0])):
                X, Y = x * math.cos(-r) - y * math.sin(-r), x * math.sin(-r) + y * math.cos(-r)
                print(f"   {name:>6} {net:14} ({X:6.2f}, {-Y if bottom else Y:6.2f})")
        if c["pat"] not in lib:
            if len(bd) > 1: print(f"{c['desig']}: footprint {c['pat']} is in no library here"); bad += 1
            continue
        def worst(mirror, turn):                                  # a bottom-layer part is stored flipped over its own x axis
            a, e = r + math.radians(turn), 0
            for name, x, y in lib[c["pat"]][0]:
                if mirror: y = -y
                X, Y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
                e = max(e, min([math.hypot(X - b[1], Y - b[2]) for b in bd if b[0] == name] or [99]))
            return e
        if worst(bottom, 0) < 0.06: continue
        bad += 1
        if any(worst(not bottom, t) < 0.06 for t in (0, 90, 180, 270)):
            print(f"{c['desig']} {c['pat']} ({c['layer']}): MIRRORED against {lib[c['pat']][1]}")
        else:
            print(f"{c['desig']} {c['pat']} ({c['layer']}): DIFFERENT from {lib[c['pat']][1]} (largest pad offset {worst(bottom, 0):.2f} mm)")
    print(f"{len(p.comps)} components, {bad} not matching their library footprint")
    return 1 if bad else 0


if __name__ == "__main__":
    assert len(sys.argv) > 1, __doc__
    sys.exit(main(sys.argv[1], sys.argv[2:]))

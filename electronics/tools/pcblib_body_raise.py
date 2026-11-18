"""Lift 3D bodies that sit inside the board up onto its surface, in a footprint library, on Linux without Altium.

    pcblib_body_raise.py LIB.PcbLib [LIB.PcbLib ...] [--dry-run]

A body whose STANDOFFHEIGHT is below zero (part of the model under the board's surface: the board's 3D export then
shows it buried, and SolidWorks reports it as an interference with the board) is moved up by that amount: MODEL.3D.DZ
and OVERALLHEIGHT grow by it, STANDOFFHEIGHT becomes 0. Only these three values change; the embedded model, its
checksum and the outline stay as they are (embedding new models from Linux crashed Altium, 2026-11-16; changing values
of an attached body is a different, plain edit). Bodies less than 0.06 mm under the surface are leads drawn touching
their pads and are left alone. Update the board from the library in Altium afterwards (Tools > Update From PCB
Libraries). Found 2026-11-18: PT26-21C 1.17 mm, H5VUD5BB 0.71, XL-1606SURC 0.31, both 0402 capacitors 0.25, SS34 0.10.

Body record in a footprint's Data stream: type byte 0x0C, u32 record length, 18 header bytes, u32 text length,
"|KEY=VALUE|..." text, the outline after it.
"""
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from easyeda_to_altium import cfb_write, ole_tree

MIN_MM = 0.06


def mil(s): return float(s[:-3])


def fix_text(t, report):
    kv = dict(re.findall(r"([A-Z0-9.]+)=([^|]*)", t))
    so = mil(kv["STANDOFFHEIGHT"])
    if so >= -MIN_MM / 0.0254: return None
    up = -so
    new = {"STANDOFFHEIGHT": "0mil", "OVERALLHEIGHT": f"{mil(kv['OVERALLHEIGHT']) + up:.4f}mil",
           "MODEL.3D.DZ": f"{mil(kv['MODEL.3D.DZ']) + up:.4f}mil"}
    for k, v in new.items():
        t, n = re.subn(rf"(\|{re.escape(k)}=)[^|]*", lambda m: m.group(1) + v, t)
        assert n == 1, k
    report.append(f"{kv.get('MODEL.NAME', '?')}: raised {up * 0.0254:.2f} mm (standoff {so:.4f}mil -> 0)")
    return t


def fix_stream(d, report):
    out, i, changed = bytearray(d), 0, False
    while True:
        idx = bytes(out).find(b"|MODEL.3D.DZ=", i)
        if idx < 0: break
        for p in range(idx - 1, max(idx - 4000, 27), -1):          # the text length field just before the text
            L, = struct.unpack_from("<I", out, p)
            if p + 4 + L > idx and p + 4 + L <= len(out) and out[p - 23] == 0x0C:
                R, = struct.unpack_from("<I", out, p - 22)
                if R >= L + 22 and p - 18 + R <= len(out): break
        else:
            raise SystemExit("body record not found round offset %d" % idx)
        text = bytes(out[p + 4:p + 4 + L]).decode("latin1")
        new = fix_text(text, report)
        if new is not None:
            nb = new.encode("latin1"); delta = len(nb) - L
            out[p + 4:p + 4 + L] = nb
            struct.pack_into("<I", out, p, len(nb)); struct.pack_into("<I", out, p - 22, R + delta)
            changed = True; idx = p + 4 + len(nb)
        i = idx + 1
    return bytes(out) if changed else None


def main(paths, dry):
    for path in paths:
        t = ole_tree(path); report = []
        for name, v in t.items():
            if isinstance(v, dict) and "Data" in v and "PrimitiveGuids" in v:
                d = fix_stream(v["Data"], report)
                if d is not None: v["Data"] = d
        print(f"{path}: " + ("; ".join(report) if report else "no buried body"))
        if report and not dry: cfb_write(path, t)


if __name__ == "__main__":
    a = sys.argv[1:]
    main([p for p in a if not p.startswith("--")], "--dry-run" in a)

"""Embed the part's EasyEDA 3D model (STEP) in a one-footprint library written by easyeda_to_altium.py, on Linux.

    pcblib_model.py LIB.PcbLib EASYEDA.json [--on-pads] [--round]

The model named by the EasyEDA footprint (its SVGNODE) is downloaded once to electronics/models/<footprint>.step (kept
in git; never fetched twice) and added to the library as Altium keeps an embedded model: the compressed file in
Library/Models, and a 3D body in the footprint that points at it. Placement as EasyEDA does it: the model's bounding
box, turned by EasyEDA's rotation, is centred on EasyEDA's model origin (given from the footprint's origin) and its
lowest point put at EasyEDA's z (negative for leads that go through the board). --on-pads: centre on the pads' middle
instead (EasyEDA's origin is unusable for some parts: DRV8833).
--round: a round body (3 mm LED) whose widest point is no vertex of the model: EasyEDA's size about the same centre.
The bounding box is taken from the STEP file's edge vertices (or all its points, whichever fits), and must agree with
the size EasyEDA states for the model.

Altium's own checksum of a model is not known here: the body and the model list carry the same made-up number, which
is what ties them together. Open the library in Altium once and check the body before relying on it.
"""
import json, math, os, re, struct, sys, urllib.request, uuid, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from easyeda_to_altium import cfb_write, ole_tree

MM, MIL = 393700.787, 0.0254
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = "https://modules.lceda.cn/qAxj6KHrDKw4blvCG8QJPs7Y/{}"
BODY_HEAD = bytes.fromhex("450c00ffffffffffffffffffff0000000000")          # as the bodies of LEAKCAM.PcbLib (Mechanical 13)
PROPS = ("V7_LAYER=MECHANICAL13|NAME= |KIND=0|SUBPOLYINDEX=-1|UNIONINDEX=0|ARCRESOLUTION=0.5mil|ISSHAPEBASED=FALSE|CAVITYHEIGHT=0mil"
         "|STANDOFFHEIGHT={so:.4f}mil|OVERALLHEIGHT={oh:.4f}mil|BODYPROJECTION=0|ARCRESOLUTION=0.5mil|BODYCOLOR3D=8421504|BODYOPACITY3D=1.000"
         "|IDENTIFIER={ident}|TEXTURE=|TEXTURECENTERX=0mil|TEXTURECENTERY=0mil|TEXTURESIZEX=0mil|TEXTURESIZEY=0mil"
         "|TEXTUREROTATION= 0.00000000000000E+0000|MODELID={mid}|MODEL.CHECKSUM={cs}|MODEL.EMBED=TRUE|MODEL.NAME={name}"
         "|MODEL.2D.X={x:.4f}mil|MODEL.2D.Y={y:.4f}mil|MODEL.2D.ROTATION=0.000|MODEL.3D.ROTX={rx:.3f}|MODEL.3D.ROTY={ry:.3f}|MODEL.3D.ROTZ={rz:.3f}"
         "|MODEL.3D.DZ={dz:.4f}mil|MODEL.MODELTYPE=1|MODEL.MODELSOURCE=Undefined")


def sub(b): return struct.pack("<I", len(b)) + b


def fetch(path, model):
    if not os.path.exists(path):
        req = urllib.request.Request(STEP.format(model), headers={"User-Agent": "Mozilla/5.0"})
        for n in range(4):
            try:
                data = urllib.request.urlopen(req, timeout=120).read(); break
            except OSError:
                if n == 3: raise
        assert data.startswith(b"ISO-10303-21"), "not a STEP file"
        open(path, "wb").write(data)
    return open(path, "rb").read()


def main(lib, ee, on_pads, round_body):
    r = json.load(open(ee))["result"]["packageDetail"]["dataStr"]
    a = json.loads(next(s for s in r["shape"] if s.startswith("SVGNODE~")).split("~", 1)[1])["attrs"]
    t = ole_tree(lib)
    name = next(k for k, v in t.items() if isinstance(v, dict) and "PrimitiveGuids" in v)
    fp, d = t[name], t[name]["Data"]
    step = fetch(os.path.join(HERE, "models", name + ".step"), a["uuid"])
    assert b"SI_UNIT(.MILLI.,.METRE.)" in step.replace(b" ", b""), "the model is not in millimetres"
    P = {int(m[0]): tuple(float(v) for v in m[1:]) for m in re.findall(rb"#(\d+)\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-+\d.Ee]+)\s*,\s*([-+\d.Ee]+)\s*,\s*([-+\d.Ee]+)\s*\)", step)}
    verts = [P[int(v)] for v in re.findall(rb"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)", step) if int(v) in P]
    want = (float(a["c_width"]) * 0.254, float(a["c_height"]) * 0.254)
    def box(pts):
        lo, hi = [min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]
        return lo, hi, max(abs(hi[0] - lo[0] - want[0]), abs(hi[1] - lo[1] - want[1]))
    lo, hi, err = min((box(verts), box(list(P.values()))), key=lambda b: b[2])       # edge vertices, or every point (round bodies)
    if round_body and err >= 0.05 * max(want) + 0.15:        # a round flange has no vertex at its widest point: EasyEDA's size, same centre
        for k in (0, 1):
            m = (lo[k] + hi[k]) / 2; lo[k], hi[k] = m - want[k] / 2, m + want[k] / 2
        err = 0
    assert err < 0.05 * max(want) + 0.15, f"model {hi[0] - lo[0]:.2f} x {hi[1] - lo[1]:.2f} mm, EasyEDA states {want[0]:.2f} x {want[1]:.2f}"
    rx, ry, rz = (float(v) for v in a.get("c_rotation", "0,0,0").split(","))
    assert rx == 0 and ry == 0 and rz % 90 == 0, "only quarter turns round z are handled: " + a["c_rotation"]
    c, s = round(math.cos(math.radians(rz))), round(math.sin(math.radians(rz)))
    corners = [(x * c - y * s, x * s + y * c) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
    bx, by = (min(p[0] for p in corners), max(p[0] for p in corners)), (min(p[1] for p in corners), max(p[1] for p in corners))
    n, = struct.unpack_from("<I", d, 0); i, pads, count = 4 + n, [], 0
    while i < len(d):
        k = d[i]; i += 1; count += 1; assert k in (1, 2, 4), "the footprint already has a body or other records"
        for q in range({2: 6, 4: 1, 1: 1}[k]):
            m, = struct.unpack_from("<I", d, i)
            if k == 2 and q == 4: pads.append(tuple(v / MM for v in struct.unpack_from("<2i", d, i + 4 + 13)))
            i += 4 + m
    if on_pads: ox, oy = (min(p[0] for p in pads) + max(p[0] for p in pads)) / 2, (min(p[1] for p in pads) + max(p[1] for p in pads)) / 2
    else:
        cx, cy = (float(v) for v in a["c_origin"].split(","))
        ox, oy = (cx - float(r["head"]["x"])) * 0.254, -(cy - float(r["head"]["y"])) * 0.254
    z = float(a.get("z", 0)) * 0.254
    X, Y, DZ = ox - (bx[0] + bx[1]) / 2, oy - (by[0] + by[1]) / 2, z - lo[2]              # where the model's own origin goes
    x0, x1, y0, y1 = bx[0] + X, bx[1] + X, by[0] + Y, by[1] + Y
    px, py = [p[0] for p in pads], [p[1] for p in pads]
    cs = zlib.crc32(step); mid = "{" + str(uuid.uuid4()).upper() + "}"; fname = name + ".step"
    props = PROPS.format(so=z / MIL, oh=(z + hi[2] - lo[2]) / MIL, ident=",".join(str(ord(ch)) for ch in name), mid=mid, cs=cs, name=fname,
                         x=X / MIL, y=Y / MIL, rx=rx, ry=ry, rz=rz, dz=DZ / MIL).encode("latin-1") + b"\0"
    body = BODY_HEAD + sub(props) + struct.pack("<I", 4) + b"".join(struct.pack("<2d", x * MM, y * MM) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    fp["Data"] = d + bytes([12]) + sub(body)
    fp["Header"] = struct.pack("<I", count + 1)
    g = fp["PrimitiveGuids"]["Data"] + struct.pack("<II", 90, count) + os.urandom(16)
    fp["PrimitiveGuids"] = {"Header": struct.pack("<I", len(g) // 24), "Data": g}
    fp["Parameters"] = re.sub(rb"HEIGHT=[^|]*", b"HEIGHT=%.4fmil" % ((z + hi[2] - lo[2]) / MIL), fp["Parameters"][4:], count=1)
    fp["Parameters"] = sub(fp["Parameters"])
    mods = t["Library"]["Models"]; k, = struct.unpack("<I", mods["Header"])
    rec = f"EMBED=TRUE|MODELSOURCE=Undefined|ID={mid}|ROTX=0.000|ROTY=0.000|ROTZ=0.000|DZ=0|CHECKSUM={cs - (1 << 32) if cs >= 1 << 31 else cs}|NAME={fname}".encode("latin-1") + b"\0"
    t["Library"]["Models"] = dict(mods, Header=struct.pack("<I", k + 1), Data=mods["Data"] + sub(rec), **{str(k): zlib.compress(step)})
    cfb_write(lib, t)
    print(f"{name}: {a.get('title', '')}, body x {x0:.2f}..{x1:.2f} y {y0:.2f}..{y1:.2f} z {z:.2f}..{z + hi[2] - lo[2]:.2f} mm, turned {rz:.0f}; "
          f"pads x {min(px):.2f}..{max(px):.2f} y {min(py):.2f}..{max(py):.2f}")


if __name__ == "__main__":
    assert len(sys.argv) >= 3, __doc__
    main(sys.argv[1], sys.argv[2], "--on-pads" in sys.argv, "--round" in sys.argv)

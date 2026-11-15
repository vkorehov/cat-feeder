"""Edit catfeeder.PcbDoc on Linux without Altium: add the controller board's four M3 mounting holes and set the
2-layer stack's core to JLCPCB's standard 1.6 mm figures.

    pcb_holes_stack.py catfeeder.PcbDoc [--holes] [--stack]      (close the board in Altium first; it is rewritten in place)

Holes: four free pads MH1..MH4, multi-layer, round 3.2 mm with a 3.2 mm unplated hole (no copper ring), no net.
The board file is a panel: the controller board (36.9 wide) is its right part, the LED boards on the left are cut
off later. So the holes are placed from the panel's RIGHT edge and its bottom edge (the board's inner end):
3.5 mm from each long edge; from the inner end 3.5 (both edges), 28.4 (left edge, the BL616's side), 47.0 (right edge)
- the positions of mechanical/build_feeder.py (PCB_HOLES_LOCAL).

Stack: Dielectric 1 (the core) 1.5 mm, Dk 4.5; copper (35 um) and solder masks stay. Written into every copy of
the stack in the Board6 stream (V9, V8, the old LAYER1 fields, the layer cache and the Layer Stack Manager's XML).

Needs olefile and cfb_rewrite.py of the Altium skills.
"""
import base64, os, random, re, struct, sys, zlib
sys.path.insert(0, os.path.expanduser('~/.claude/skills/edit-altium-schematic/scripts'))
import olefile
from cfb_rewrite import rewrite

U = 10000 / 0.0254                              # internal units per mm
BOARD_W, EDGE = 36.9, 3.5                       # controller board's width; holes from its long edges
HOLES_Y = [(0, 3.5), (1, 3.5), (0, 28.4), (1, 47.0)]      # (0 left / 1 right edge, from the inner end)
HOLE_D = 3.2
CORE_MM, CORE_MIL, CORE_DK = "1.5mm", "59.0551mil", "4.500"


def text(b):
    n, = struct.unpack_from("<I", b, 0)
    assert n == len(b) - 4, "Board6: more than one block"
    return b[4:4 + n].decode("latin-1")


def block(s):
    return struct.pack("<I", len(s)) + s.encode("latin-1")


def pads(d):
    i, out = 0, []
    while i < len(d):
        assert d[i] == 2, "Pads6: not a pad record"
        i += 1; subs = []
        for _ in range(6):
            m, = struct.unpack_from("<I", d, i); subs.append(d[i + 4:i + 4 + m]); i += 4 + m
        out.append(subs)
    return out


def add_holes(o, rep):
    rd = lambda *p: o.openstream(list(p)).read()
    kv = dict(x.split("=", 1) for x in text(rd("Board6", "Data")).split("|") if "=" in x)
    mil = lambda s: float(s.replace("mil", "")) * 0.0254
    ox, oy = mil(kv["ORIGINX"]), mil(kv["ORIGINY"])
    vx = [mil(kv[f"VX{i}"]) for i in range(1000) if f"VX{i}" in kv]
    vy = [mil(kv[f"VY{i}"]) for i in range(1000) if f"VY{i}" in kv]
    right, bottom = max(vx), min(vy)
    assert right - min(vx) >= BOARD_W, "panel narrower than the controller board"
    ps = pads(rd("Pads6", "Data"))
    assert not any(p[0][1:].startswith(b"MH") for p in ps), "the holes MH1.. are there already"
    n0, = struct.unpack("<I", rd("Pads6", "Header"))
    assert n0 == len(ps)
    th = next(p for p in ps if p[4][0] == 74 and struct.unpack_from("<i", p[4], 45)[0] > 0 and len(p[4]) == 202)     # a through-hole pad
    free = next(p for p in ps if struct.unpack_from("<H", p[4], 7)[0] == 0xFFFF and len(p[4]) == 202)                   # a free pad
    data, guids, uids = rd("Pads6", "Data"), rd("PrimitiveGuids", "Data"), rd("UniqueIDPrimitiveInformation", "Data")
    gtype = {struct.unpack_from("<II", guids, i) for i in range(0, len(guids), 24)}
    pad_type = next(t for t, i in gtype if (t & 0xFF) == 2 and i == n0 - 1)       # the pads' type code in PrimitiveGuids
    size = int(round(HOLE_D * U)); placed = []
    for k, (side, y) in enumerate(HOLES_Y):
        x = right - EDGE if side else right - BOARD_W + EDGE
        m = bytearray(th[4])
        m[1:13] = free[4][1:13]                                        # flags and owners of a free pad
        struct.pack_into("<H", m, 3, 0xFFFF)                           # no net
        struct.pack_into("<H", m, 7, 0xFFFF)                           # no component
        struct.pack_into("<ii6ii", m, 13, int(round(x * U)), int(round((bottom + y) * U)), *([size] * 6), size)
        m[49:52] = b"\1\1\1"                                           # round on every layer
        struct.pack_into("<d", m, 52, 0.0)                             # not turned
        m[60] = 0                                                      # not plated
        name = f"MH{k + 1}".encode()
        subs = [bytes([len(name)]) + name, th[1], th[2], th[3], bytes(m), th[5]]
        data += b"\2" + b"".join(struct.pack("<I", len(s)) + s for s in subs)
        guids += struct.pack("<II", pad_type, n0 + k) + random.randbytes(16)
        u = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(8))
        s = f"|PRIMITIVEINDEX={n0 + k}|PRIMITIVEOBJECTID=Pad|UNIQUEID={u}\0"
        uids += block(s)
        placed.append((name.decode(), round(x - ox, 3), round(bottom + y - oy, 3)))
    bump = lambda *p: struct.pack("<I", struct.unpack("<I", rd(*p))[0] + len(HOLES_Y))
    rep.update({"Pads6/Data": data, "Pads6/Header": bump("Pads6", "Header"),
                "PrimitiveGuids/Data": guids, "PrimitiveGuids/Header": bump("PrimitiveGuids", "Header"),
                "UniqueIDPrimitiveInformation/Data": uids, "UniqueIDPrimitiveInformation/Header": bump("UniqueIDPrimitiveInformation", "Header")})
    print(f"holes dia {HOLE_D}, unplated, from the board origin (mm); panel right edge at {right - ox:.3f}, bottom at {bottom - oy:.3f}:")
    for p in placed: print("  ", *p)


def set_stack(o, rep):
    t = text(o.openstream(["Board6", "Data"]).read())
    names = re.findall(r"\|(V9_STACK_LAYER\d+|LAYER_V8_\d+)_?NAME=Dielectric 1(?=\|)", t)
    assert len(names) == 2, names
    cu = re.findall(r"\|V9_STACK_LAYER\d+_COPTHICK=", t)
    assert len(cu) == 2, "not a 2-layer stack: remove the inner layers in Altium first"
    old_h = re.search(r"\|V9_STACK_LAYER\d+_DIELHEIGHT=([^|]*)\|V9_STACK_LAYER\d+_DIELMATERIAL=([^|]*)", t[t.index("NAME=Dielectric 1"):])
    height, material = old_h.group(1), old_h.group(2)
    n = 0
    for prefix in (names[0] + "_", names[1], "LAYER1"):
        for key, val in (("DIELCONST", CORE_DK), ("DIELHEIGHT", CORE_MIL)):
            t, k = re.subn(r"(\|%s%s=)[^|]*" % (re.escape(prefix), key), lambda m_: m_.group(1) + val, t)
            assert k == 1, (prefix, key, k); n += k
    for c in re.findall(r"\|(V9_CACHE_LAYER\d+)_DIELMATERIAL=%s(?=\|)" % re.escape(material), t):     # the same material in the layer cache
        if re.search(r"\|%s_DIELHEIGHT=%s\|" % (c, re.escape(height)), t):
            for key, val in (("DIELCONST", CORE_DK), ("DIELHEIGHT", CORE_MIL)):
                t, k = re.subn(r"(\|%s_%s=)[^|]*" % (c, key), lambda m_: m_.group(1) + val, t); n += k
    m = re.search(r"\|V9_STACKCUSTOMDATA=([^|]*)", t)
    xml = zlib.decompress(base64.b64decode(m.group(1))).decode("utf-8")
    a = xml.index('Name="Dielectric 1"'); b = xml.index("</Layer>", a)
    layer = xml[a:b]
    layer, k1 = re.subn(r'(<Property Name="Thickness" Type="LengthValue">)[^<]*', lambda m_: m_.group(1) + CORE_MM, layer)
    layer, k2 = re.subn(r'(<Property Name="DielectricConstant" Type="String">)[^<]*', lambda m_: m_.group(1) + CORE_DK.rstrip("0"), layer)
    assert k1 == 1 and k2 == 1, (k1, k2)
    xml = xml[:a] + layer + xml[b:]
    t = t[:m.start(1)] + base64.b64encode(zlib.compress(xml.encode("utf-8"))).decode() + t[m.end(1):]
    rep["Board6/Data"] = block(t)
    print(f"stack: core {height} / {material} -> {CORE_MIL} ({CORE_MM}), Dk {CORE_DK}; {n} text fields + the Layer Stack Manager's XML")


if __name__ == "__main__":
    path, what = sys.argv[1], sys.argv[2:]
    o, rep = olefile.OleFileIO(path), {}
    if "--holes" in what: add_holes(o, rep)
    if "--stack" in what: set_stack(o, rep)
    o.close()
    assert rep, "nothing to do: --holes and / or --stack"
    rewrite(path, rep, path)

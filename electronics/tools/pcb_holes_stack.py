"""Edit catfeeder.PcbDoc on Linux without Altium: add the controller board's four M3 mounting holes and set the
2-layer stack's core to JLCPCB's standard 1.6 mm figures.

    pcb_holes_stack.py catfeeder.PcbDoc [--holes] [--stack] [--move DESIGNATOR X Y] [--sensors] [--shift-bodies DESIGNATOR DX DY]
                                          [--vias PAD HOLE] [--fence NET YMIN YMAX Y X,X,...] [--drop-empty-pour NET]
                                          (close the board in Altium first; it is rewritten in place)

--move: put a component's origin at X, Y (mm from the board origin) with its pads, texts, tracks and 3D bodies (layer
and turn kept); it stops if the component owns anything else (arcs, fills, vias, regions).
--shift-bodies DESIGNATOR DX DY: move only a component's 3D bodies (repair: U2's body was left behind by an earlier
--move that did not know bodies).

--vias PAD HOLE: give every via that pad diameter and hole (mm), on all layers; the changed ones are listed (re-pour the
polygons in Altium afterwards).

--fence NET YMIN YMAX Y X,X,...: the vias of that net whose centres lie between YMIN and YMAX (an approximate row) are put
on one line at Y, at the given X positions (mm from the board origin); vias left over are removed.

--drop-empty-pour NET: remove the polygon pours of that net that hold no poured copper (an outline left behind with
nothing to connect: invisible in Altium); pours with copper stop the run.

--sensors: lay out the two fill sensor boards (mechanical/build_feeder.py: sensor_board, 21.0 x 25.68) in the panel's
left strip, one above the other with a 1 mm cutting gap, their left edge on the panel's edge: emitters D2 D3 D5 D6 on
the lower board, phototransistors Q1..Q4 on the upper one, each in one column on the board's centre line, 7 mm apart,
leads along x, all on the top layer (= the LED side) turned the same way (pad 1 left); two 3.2 mm unplated holes per
board (MH5..MH8) on a diagonal; cut lines on the top overlay round the two boards, and the panel's long line between
the strip and the controller board is put on the controller board's edge (36.9 from the panel's right edge). Q1 / LEVEL0 (and D2) are at the Altium-top end, which is
the lower end in the feeder. Each part's primitives are rewritten from a part of the same footprint that lies unturned
on the top layer (D3, Q3).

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


def owned(o, rep, name, idx):
    """Records of a region / 3D body stream owned by component idx: (offset of the record's length field, its body)."""
    d = rep.get(name + "/Data") or o.openstream([name, "Data"]).read()
    i, out = 0, []
    while i < len(d):
        n, = struct.unpack_from("<I", d, i + 1)
        if struct.unpack_from("<H", d, i + 5 + 7)[0] == idx: out.append((i + 1, d[i + 5:i + 5 + n]))
        i += 5 + n
    return d, out


def shift_bodies(o, rep, idx, dx, dy):
    """Move a component's 3D bodies (outline + model position) by dx, dy mm, in both body streams."""
    n = 0
    for name, shaped in (("ComponentBodies6", False), ("ShapeBasedComponentBodies6", True)):
        d, recs = owned(o, rep, name, idx)
        for at, b in reversed(recs):                                   # from the end: offsets stay valid
            pl, = struct.unpack_from("<I", b, 18)
            props, rest = b[22:22 + pl].decode("latin-1"), bytearray(b[22 + pl:])
            for a, dv in (("MODEL.2D.X", dx), ("MODEL.2D.Y", dy)):
                props, k = re.subn(r"(\|%s=)(-?[\d.]+)mil" % re.escape(a), lambda m: "%s%.4fmil" % (m.group(1), float(m.group(2)) + dv / 0.0254), props, count=1)
                assert k == 1, (name, a)
            nv, = struct.unpack_from("<I", rest, 0)
            if shaped:
                assert len(rest) >= 4 + 37 * (nv + 1)
                for q in range(nv + 1):
                    px, py = struct.unpack_from("<ii", rest, 4 + 37 * q + 1)
                    struct.pack_into("<ii", rest, 4 + 37 * q + 1, px + int(round(dx * U)), py + int(round(dy * U)))
            else:
                assert len(rest) >= 4 + 16 * nv
                for q in range(nv):
                    px, py = struct.unpack_from("<dd", rest, 4 + 16 * q)
                    struct.pack_into("<dd", rest, 4 + 16 * q, px + dx * U, py + dy * U)
            nb = b[:18] + struct.pack("<I", len(props)) + props.encode("latin-1") + bytes(rest)
            d = d[:at] + struct.pack("<I", len(nb)) + nb + d[at + 4 + len(b):]; n += 1
        rep[name + "/Data"] = d
    return n


def move(o, rep, des, x, y):
    rd = lambda *p: o.openstream(list(p)).read()
    kv = dict(q.split("=", 1) for q in text(rd("Board6", "Data")).split("|") if "=" in q)
    mil = lambda v: float(v.replace("mil", "")) * 0.0254
    ox, oy = mil(kv["ORIGINX"]), mil(kv["ORIGINY"])
    c, j, out, idx, d = rd("Components6", "Data"), 0, b"", None, None
    k = 0
    while j < len(c):
        m, = struct.unpack_from("<I", c, j); t = c[j + 4:j + 4 + m].decode("latin-1"); j += 4 + m
        if f"|SOURCEDESIGNATOR={des}|" in t:
            assert idx is None, "two components " + des
            idx = k
            cx, cy = (mil(re.search(r"\|%s=([^|]*)" % a, t).group(1)) for a in ("X", "Y"))
            d = (ox + x - cx, oy + y - cy)
            for a, v in (("X", ox + x), ("Y", oy + y)):
                t, n = re.subn(r"(\|%s=)[^|]*" % a, lambda m_: m_.group(1) + "%.4fmil" % (v / 0.0254), t, count=1); assert n == 1
        out += struct.pack("<I", len(t)) + t.encode("latin-1"); k += 1
    assert idx is not None, "no component " + des
    rep["Components6/Data"] = out
    di = (int(round(d[0] * U)), int(round(d[1] * U)))
    moved = {}
    for name, nsub, main in (("Pads6", 6, 4), ("Texts6", 2, 0), ("Tracks6", 1, 0), ("Arcs6", 1, 0), ("Fills6", 1, 0), ("Vias6", 1, 0)):
        data = bytearray(rep.get(name + "/Data") or rd(name, "Data")); i = 0; n = 0
        while i < len(data):
            i += 1; subs = []
            for _ in range(nsub):
                m, = struct.unpack_from("<I", data, i); subs.append(i + 4); i += 4 + m
            if struct.unpack_from("<H", data, subs[main] + 7)[0] == idx:
                assert name in ("Pads6", "Texts6", "Tracks6"), f"{des} owns something in {name}: not handled"
                for q in range(2 if name == "Tracks6" else 1):         # a track: both ends
                    px, py = struct.unpack_from("<ii", data, subs[main] + 13 + 8 * q)
                    struct.pack_into("<ii", data, subs[main] + 13 + 8 * q, px + di[0], py + di[1])
                n += 1
        if n: rep[name + "/Data"] = bytes(data); moved[name] = n
    for name in ("Regions6", "ShapeBasedRegions6"):
        assert not owned(o, rep, name, idx)[1], f"{des} owns something in {name}: not handled"
    moved["3D bodies"] = shift_bodies(o, rep, idx, *d)
    print(f"{des}: moved by ({d[0]:.3f}, {d[1]:.3f}) mm to ({x}, {y}); {moved}")


SENS_W, SENS_H, SENS_GAP = 21.0, 25.68, 1.0     # sensor board (build_feeder.py SENS_PCB_W, SENS_PCB_H); cutting gap between the two
SENS_LED_Y = (10.5, 3.5, -3.5, -10.5)           # beams from the board's middle, first = LEVEL0 = lowest in the feeder
SENS_SCREWS = ((7.25, 7.0), (-7.25, -7.0))      # seen from the LED side (top layer)
SENS_PARTS = (("D3", ("D2", "D3", "D5", "D6")), ("Q3", ("Q1", "Q2", "Q3", "Q4")))      # (reference part, parts bottom board / top board)
SENS_NAME_AT = (3.6, -0.5)                      # designator text from the part's centre
LINE_W = 0.2


def records(data, nsub):
    i, out = 0, []
    while i < len(data):
        i += 1; subs = []
        for _ in range(nsub):
            m, = struct.unpack_from("<I", data, i); subs.append(data[i + 4:i + 4 + m]); i += 4 + m
        out.append(subs)
    return out


def pack(tb, recs):
    return b"".join(bytes([tb]) + b"".join(struct.pack("<I", len(x)) + x for x in subs) for subs in recs)


def sensors(o, rep):
    rd = lambda *p: rep.get("/".join(p)) or o.openstream(list(p)).read()
    kv = dict(q.split("=", 1) for q in text(rd("Board6", "Data")).split("|") if "=" in q)
    mil = lambda v: float(v.replace("mil", "")) * 0.0254
    ox, oy = mil(kv["ORIGINX"]), mil(kv["ORIGINY"])
    left = min(mil(kv[f"VX{i}"]) for i in range(1000) if f"VX{i}" in kv)
    bottom = min(mil(kv[f"VY{i}"]) for i in range(1000) if f"VY{i}" in kv)
    iu = lambda v: int(round(v * U))
    centres = [(left + SENS_W / 2, bottom + SENS_H / 2 + k * (SENS_H + SENS_GAP)) for k in (0, 1)]
    want = {d: (cx, cy + y) for (ref, ds), (cx, cy) in zip(SENS_PARTS, centres) for d, y in zip(ds, SENS_LED_Y)}
    refs = {d: ref for ref, ds in SENS_PARTS for d in ds}
    # components: position, unturned, top layer
    c, j, comps, at = rd("Components6", "Data"), 0, [], {}
    while j < len(c):
        m, = struct.unpack_from("<I", c, j); comps.append(c[j + 4:j + 4 + m].decode("latin-1")); j += 4 + m
    idx = {re.search(r"\|SOURCEDESIGNATOR=([^|]*)", t).group(1): k for k, t in enumerate(comps)}
    for d in want:
        t = comps[idx[d]]
        at[d] = tuple(mil(re.search(r"\|%s=([^|]*)" % a, t).group(1)) for a in ("X", "Y"))
    for d, (x, y) in want.items():
        t = comps[idx[d]]
        for a, v in (("X", "%.4fmil" % (x / 0.0254)), ("Y", "%.4fmil" % (y / 0.0254)), ("ROTATION", " 0.00000000000000E+0000"), ("LAYER", "TOP")):
            t, n = re.subn(r"(\|%s=)[^|]*" % a, lambda m_: m_.group(1) + v, t, count=1); assert n == 1, (d, a)
        comps[idx[d]] = t
    rep["Components6/Data"] = b"".join(struct.pack("<I", len(t)) + t.encode("latin-1") for t in comps)
    for name in ("ComponentBodies6", "ShapeBasedComponentBodies6", "Regions6", "ShapeBasedRegions6"):
        for d in want:
            assert not owned(o, rep, name, idx[d])[1], f"{d} owns something in {name}: not handled"
    # primitives: each part's rewritten from its reference part's, shifted
    for name, tb, nsub, main, npos in (("Pads6", 2, 6, 4, 1), ("Texts6", 5, 2, 0, 1), ("Tracks6", 4, 1, 0, 2), ("Arcs6", 1, 1, 0, 1)):
        recs = records(rd(name, "Data"), nsub)
        own = {}
        for k, subs in enumerate(recs): own.setdefault(struct.unpack_from("<H", subs[main], 7)[0], []).append(k)
        refmain = {ref: [recs[k] for k in own[idx[ref]]] for ref, _ in SENS_PARTS}       # before any is changed
        refmain = {ref: [[bytes(x) for x in subs] for subs in v] for ref, v in refmain.items()}
        for d, (x, y) in want.items():
            mine, theirs = own[idx[d]], refmain[refs[d]]
            assert len(mine) == len(theirs), (d, name)
            if name == "Pads6":                                        # by pad name, not by order
                theirs = [next(s for s in theirs if s[0] == recs[k][0]) for k in mine]
            for n, (k, src) in enumerate(zip(mine, theirs)):
                m = bytearray(src[main])
                m[3:5] = recs[k][main][3:5]                            # own net
                m[7:9] = recs[k][main][7:9]                            # own component
                rx, ry = at[refs[d]]
                for q in range(npos):
                    px, py = struct.unpack_from("<ii", m, 13 + 8 * q)
                    struct.pack_into("<ii", m, 13 + 8 * q, px + iu(x - rx), py + iu(y - ry))
                if name == "Texts6" and n == 0:                        # the designator: beside the part
                    struct.pack_into("<ii", m, 13, iu(x + SENS_NAME_AT[0]), iu(y + SENS_NAME_AT[1]))
                recs[k] = recs[k][:main] + [bytes(m)] + recs[k][main + 1:]
        rep[name + "/Data"] = pack(tb, recs)
    # cut lines on the top overlay
    tracks = records(rep["Tracks6/Data"], 1)
    line = next(s[0] for s in tracks if s[0][0] == 33 and struct.unpack_from("<H", s[0], 7)[0] == 0xFFFF)   # a free top overlay track
    x1, top = left + SENS_W, bottom + 2 * SENS_H + SENS_GAP
    lines = [(x1, bottom, x1, top)] + [(left, y, x1, y) for y in (bottom + SENS_H, bottom + SENS_H + SENS_GAP, top)]
    right = max(mil(kv[f"VX{i}"]) for i in range(1000) if f"VX{i}" in kv)
    for s_ in tracks:                                                  # the drawn line strip | controller board: onto the board's edge
        ax, ay, bx, by = (v / U for v in struct.unpack_from("<iiii", s_[0], 13))
        if s_[0][0] == 33 and struct.unpack_from("<H", s_[0], 7)[0] == 0xFFFF and ax == bx and x1 < ax < right - BOARD_W + 1.0 and abs(by - ay) > 2 * SENS_H:
            m = bytearray(s_[0]); struct.pack_into("<i", m, 13, iu(right - BOARD_W)); struct.pack_into("<i", m, 21, iu(right - BOARD_W)); s_[0] = bytes(m)
            print(f"line strip | controller board: x {ax - ox:.2f} -> {right - BOARD_W - ox:.2f}")
    n0 = len(tracks)
    assert struct.unpack("<I", rd("Tracks6", "Header"))[0] == n0
    guids = rd("PrimitiveGuids", "Data")
    ttype = next(t for t, i in (struct.unpack_from("<II", guids, i) for i in range(0, len(guids), 24)) if (t & 0xFF) == 4 and i == n0 - 1)
    for k, l in enumerate(lines):
        m = bytearray(line); struct.pack_into("<iiiii", m, 13, *(iu(v) for v in l), iu(LINE_W))
        tracks.append([bytes(m)]); guids += struct.pack("<II", ttype, n0 + k) + random.randbytes(16)
    rep["Tracks6/Data"] = pack(4, tracks); rep["Tracks6/Header"] = struct.pack("<I", len(tracks))
    rep["PrimitiveGuids/Data"] = guids; rep["PrimitiveGuids/Header"] = struct.pack("<I", len(guids) // 24)
    # mounting holes
    ps = pads(rep["Pads6/Data"])
    first = 1 + max(int(p[0][3:]) for p in ps if p[0][1:3] == b"MH")
    hole = next(p for p in ps if p[0][1:3] == b"MH")
    data, uids = rep["Pads6/Data"], rd("UniqueIDPrimitiveInformation", "Data")
    ptype = next(t for t, i in (struct.unpack_from("<II", guids, i) for i in range(0, len(guids), 24)) if (t & 0xFF) == 2 and i == len(ps) - 1)
    k = 0
    for cx, cy in centres:
        for sx, sy in SENS_SCREWS:
            m = bytearray(hole[4]); struct.pack_into("<ii", m, 13, iu(cx + sx), iu(cy + sy))
            nm = b"MH%d" % (first + k)
            subs = [bytes([len(nm)]) + nm] + hole[1:4] + [bytes(m), hole[5]]
            data += b"\2" + b"".join(struct.pack("<I", len(x)) + x for x in subs)
            guids += struct.pack("<II", ptype, len(ps) + k) + random.randbytes(16)
            u = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(8))
            uids += block(f"|PRIMITIVEINDEX={len(ps) + k}|PRIMITIVEOBJECTID=Pad|UNIQUEID={u}\0")
            print(f"   {nm.decode()} {cx + sx - ox:.3f} {cy + sy - oy:.3f}"); k += 1
    rep.update({"Pads6/Data": data, "Pads6/Header": struct.pack("<I", len(ps) + k),
                "PrimitiveGuids/Data": guids, "PrimitiveGuids/Header": struct.pack("<I", len(guids) // 24),
                "UniqueIDPrimitiveInformation/Data": uids,
                "UniqueIDPrimitiveInformation/Header": struct.pack("<I", struct.unpack("<I", rd("UniqueIDPrimitiveInformation", "Header"))[0] + k)})
    for (ref, ds), (cx, cy) in zip(SENS_PARTS, centres):
        print(f"board x {cx - SENS_W / 2 - ox:.2f}..{cx + SENS_W / 2 - ox:.2f} y {cy - SENS_H / 2 - oy:.2f}..{cy + SENS_H / 2 - oy:.2f}:",
              ", ".join(f"{d} ({want[d][0] - ox:.2f}, {want[d][1] - oy:.2f})" for d in ds))


def set_vias(o, rep, pad, hole):
    recs, mm = records(o.openstream(["Vias6", "Data"]).read(), 1), 393700.787
    kv = dict(q.split("=", 1) for q in text(o.openstream(["Board6", "Data"]).read()).split("|") if "=" in q)
    ox, oy = (float(kv[k].replace("mil", "")) * 0.0254 for k in ("ORIGINX", "ORIGINY"))
    d, h, n = round(pad * mm), round(hole * mm), 0
    for subs in recs:
        r = bytearray(subs[0]); x, y, d0, h0 = struct.unpack_from("<4i", r, 13)
        if (d0, h0) == (d, h) and all(struct.unpack_from("<i", r, 75 + 4 * k)[0] == d for k in range(32)): continue
        struct.pack_into("<2i", r, 21, d, h); struct.pack_into("<32i", r, 75, *[d] * 32)      # the pad on every layer too
        subs[0] = bytes(r); n += 1
        print(f"via at ({x / mm - ox:.2f}, {y / mm - oy:.2f}): pad {d0 / mm:.2f} hole {h0 / mm:.2f} -> {pad} / {hole}")
    print(f"{n} of {len(recs)} vias changed")
    if n: rep["Vias6/Data"] = pack(3, recs)


def fence(o, rep, net, ymin, ymax, y, xs):
    recs, mm = records(o.openstream(["Vias6", "Data"]).read(), 1), 393700.787
    kv = dict(q.split("=", 1) for q in text(o.openstream(["Board6", "Data"]).read()).split("|") if "=" in q)
    ox, oy = (float(kv[k].replace("mil", "")) * 0.0254 for k in ("ORIGINX", "ORIGINY"))
    nets, d, j = [], o.openstream(["Nets6", "Data"]).read(), 0
    while j < len(d):
        m, = struct.unpack_from("<I", d, j); nets.append(re.search(r"\|NAME=([^|]*)", d[j + 4:j + 4 + m].decode("latin-1")).group(1)); j += 4 + m
    ni = nets.index(net)
    row = [k for k, subs in enumerate(recs) if struct.unpack_from("<H", subs[0], 3)[0] == ni
           and ymin <= struct.unpack_from("<i", subs[0], 17)[0] / mm - oy <= ymax]
    assert len(row) >= len(xs), f"{len(row)} vias in the row, {len(xs)} positions"
    row.sort(key=lambda k: struct.unpack_from("<i", recs[k][0], 13)[0])
    for k, x in zip(row, sorted(xs)):
        r = bytearray(recs[k][0]); struct.pack_into("<2i", r, 13, round((x + ox) * mm), round((y + oy) * mm)); recs[k][0] = bytes(r)
    drop = sorted(row[len(xs):])
    guids, out = o.openstream(["PrimitiveGuids", "Data"]).read(), b""
    vtype = next(t for t, i in (struct.unpack_from("<II", guids, j) for j in range(0, len(guids), 24)) if (t & 0xFF) == 3 and i == len(recs) - 1)
    for j in range(0, len(guids), 24):                       # the vias' entries: the removed ones go, the later ones move up
        t, i = struct.unpack_from("<II", guids, j)
        if t == vtype:
            if i in drop: continue
            i -= sum(1 for q in drop if q < i)
        out += struct.pack("<II", t, i) + guids[j + 8:j + 24]
    recs = [r for k, r in enumerate(recs) if k not in drop]
    rep.update({"Vias6/Data": pack(3, recs), "Vias6/Header": struct.pack("<I", len(recs)),
                "PrimitiveGuids/Data": out, "PrimitiveGuids/Header": struct.pack("<I", len(out) // 24)})
    print(f"fence: {len(xs)} vias on y {y}, {len(drop)} removed, {len(recs)} vias left")


def drop_empty_pour(o, rep, net):
    rd = lambda *p: o.openstream(list(p)).read()
    nets, d, j = [], rd("Nets6", "Data"), 0
    while j < len(d):
        m, = struct.unpack_from("<I", d, j); nets.append(re.search(r"\|NAME=([^|]*)", d[j + 4:j + 4 + m].decode("latin-1")).group(1)); j += 4 + m
    polys, d, j = [], rd("Polygons6", "Data"), 0
    while j < len(d):
        m, = struct.unpack_from("<I", d, j); polys.append(d[j:j + 4 + m]); j += 4 + m
    drop = [k for k, r in enumerate(polys) if nets[int(re.search(rb"\|NET=(\d+)", r).group(1))] == net]
    assert drop, "no pour of net " + net
    new = {k: k - sum(1 for q in drop if q < k) for k in range(len(polys))}
    for name in ("Regions6", "ShapeBasedRegions6", "Tracks6", "Arcs6", "Fills6"):      # what a pour is made of points at it by its index
        raw, j, changed = bytearray(rd(name, "Data")), 0, False
        while j < len(raw):
            m, = struct.unpack_from("<I", raw, j + 1); k, = struct.unpack_from("<H", raw, j + 5 + 5)
            assert k not in drop, f"the pour holds copper ({name}): not removed"
            if k != 0xFFFF and new[k] != k: struct.pack_into("<H", raw, j + 5 + 5, new[k]); changed = True
            j += 5 + m
        if changed: rep[name + "/Data"] = bytes(raw)
    guids, out = rd("PrimitiveGuids", "Data"), b""
    ptype = [t for t, i in (struct.unpack_from("<II", guids, j) for j in range(0, len(guids), 24)) if (t & 0xFF) == 10 and i == len(polys) - 1]
    assert len(ptype) == 1, "the pours' entries in PrimitiveGuids not found"
    for j in range(0, len(guids), 24):
        t, i = struct.unpack_from("<II", guids, j)
        if t == ptype[0]:
            if i in drop: continue
            i = new[i]
        out += struct.pack("<II", t, i) + guids[j + 8:j + 24]
    rep.update({"Polygons6/Data": b"".join(r for k, r in enumerate(polys) if k not in drop), "Polygons6/Header": struct.pack("<I", len(polys) - len(drop)),
                "PrimitiveGuids/Data": out, "PrimitiveGuids/Header": struct.pack("<I", len(out) // 24)})
    print(f"{len(drop)} empty pour(s) of {net} removed, {len(polys) - len(drop)} pours left")


if __name__ == "__main__":
    path, what = sys.argv[1], sys.argv[2:]
    o, rep = olefile.OleFileIO(path), {}
    if "--holes" in what: add_holes(o, rep)
    if "--stack" in what: set_stack(o, rep)
    if "--shift-bodies" in what:
        i = what.index("--shift-bodies"); c, j, k = o.openstream(["Components6", "Data"]).read(), 0, 0
        while j < len(c):
            m, = struct.unpack_from("<I", c, j)
            if b"|SOURCEDESIGNATOR=%s|" % what[i + 1].encode() in c[j + 4:j + 4 + m]: print("3D bodies moved:", shift_bodies(o, rep, k, float(what[i + 2]), float(what[i + 3])))
            j += 4 + m; k += 1
    if "--move" in what:
        i = what.index("--move"); move(o, rep, what[i + 1], float(what[i + 2]), float(what[i + 3]))
    if "--sensors" in what: sensors(o, rep)
    if "--vias" in what:
        i = what.index("--vias"); set_vias(o, rep, float(what[i + 1]), float(what[i + 2]))
    if "--fence" in what:
        i = what.index("--fence"); fence(o, rep, what[i + 1], float(what[i + 2]), float(what[i + 3]), float(what[i + 4]), [float(v) for v in what[i + 5].split(",")])
    if "--drop-empty-pour" in what: drop_empty_pour(o, rep, what[what.index("--drop-empty-pour") + 1])
    o.close()
    assert rep, "nothing to change"
    rewrite(path, rep, path)

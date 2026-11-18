"""Make an Altium symbol library and footprint library for one simple part (surface-mount or through-hole) from its
EasyEDA data, on Linux without Altium.

    easyeda_to_altium.py EASYEDA.json TEMPLATE.SCHLIB TEMPLATE.PcbLib OUT_BASENAME DESIGNATOR_PREFIX [NAME [SYMBOL.json]]
    easyeda_to_altium.py EASYEDA.json TEMPLATE.SCHLIB --footprint FOOTPRINT OUT_BASENAME DESIGNATOR_PREFIX [NAME]

--footprint: symbol library only, for a surface-mount part whose footprint is already in a project library (DRV5032FA
on FP-SOT23-MFG of LEAKCAM.PcbLib); its pin names are shown.
NAME: the part's name in both libraries when EasyEDA's title is not wanted (IR26-21C for C131280 "IR26-21C/L110/CT").
SYMBOL.json: EasyEDA data of another part whose symbol drawing is used instead (the SMD WAFER-PH2.0-xPWB headers, e.g.
C3029442 WAFER-PH2.0-4PWB, keep the straight B*B-PH-K-S symbols, already placed and wired in the sheets).

EASYEDA.json: https://lceda.cn/api/products/<C number>/components?version=6.4.19.5 (kept in electronics/easyeda/).
The two templates are existing libraries (LEAKCAM.SCHLIB / LEAKCAM.PcbLib): their file-level streams are copied,
and one 2-pin symbol (CON2P) and one through-hole pad (footprint CON_2P), one overlay track and one overlay arc
serve as record templates. Writes OUT_BASENAME.SchLib and OUT_BASENAME.PcbLib, each holding the one part.

The symbol's Comment and the footprint's Description are "<part> <LCSC number>", the symbol's Description the LCSC number.
Handles what the generated parts need (IR26-21C, PT26-21C, XL-1606 LEDs, WAFER-PH2.0 headers): symbol pins, polylines, polygons, rectangles,
ellipses, filled paths, arcs; footprint surface-mount rectangular or oval pads (1N5819WS, SMD9018, DRV8833), round or square
through-hole pads, top overlay tracks, arcs, circles, outlined rectangles and filled rectangles (drawn as one track). Anything else in the EasyEDA data stops the run (no silent skipping), except the footprint's
texts, solid regions (also silk ones that are not rectangles), 3D outline, hole circle and the vias in a thermal pad,
which are listed as left out.
"""
import json, math, random, re, struct, sys
import olefile

SS, MSS, CUTOFF = 512, 64, 4096
END, FREE, FATSECT = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD


def cfb_write(path, tree):
    """tree: {name: bytes | {..}} -> compound file (version 3, 512-byte sectors)."""
    entries = [dict(name="Root Entry", type=5, data=None, child=FREE, left=FREE, right=FREE)]

    def key(n): return (len(n.encode("utf-16-le")), n.upper())

    def add(node):                                   # -> sid of the root of this storage's sibling tree
        names = sorted(node, key=key)
        sids = []
        for n in names:
            v = node[n]
            e = dict(name=n, type=1 if isinstance(v, dict) else 2, data=None if isinstance(v, dict) else bytes(v),
                     child=FREE, left=FREE, right=FREE)
            entries.append(e); sids.append(len(entries) - 1)
        for n, s in zip(names, sids):
            if isinstance(node[n], dict): entries[s]["child"] = add(node[n])

        def bst(lo, hi):
            if lo >= hi: return FREE
            m = (lo + hi) // 2
            entries[sids[m]]["left"], entries[sids[m]]["right"] = bst(lo, m), bst(m + 1, hi)
            return sids[m]
        return bst(0, len(sids))

    entries[0]["child"] = add(tree)
    mini, minifat = b"", []
    for e in entries:
        if e["type"] == 2 and len(e["data"]) < CUTOFF:
            n = (len(e["data"]) + MSS - 1) // MSS
            e["start"] = len(minifat) if n else END
            minifat += [len(minifat) + i + 1 for i in range(n - 1)] + ([END] if n else [])
            mini += e["data"].ljust(n * MSS, b"\0")
    ndir = (len(entries) * 128 + SS - 1) // SS
    nminifat = (len(minifat) * 4 + SS - 1) // SS
    blobs = [("mini", mini)] + [(i, e["data"]) for i, e in enumerate(entries) if e["type"] == 2 and len(e["data"]) >= CUTOFF]
    ndata = sum((len(b) + SS - 1) // SS for _, b in blobs)
    nfat = 1
    while nfat * (SS // 4) < nfat + ndir + nminifat + ndata: nfat += 1
    assert nfat <= 109
    fat = [FATSECT] * nfat
    def chain(n):
        s = len(fat)
        fat.extend([s + i + 1 for i in range(n - 1)] + [END] if n else [])
        return s if n else END
    dir_start, minifat_start = chain(ndir), chain(nminifat)
    body = b""
    for who, b in blobs:
        s = chain((len(b) + SS - 1) // SS)
        body += b.ljust((len(b) + SS - 1) // SS * SS, b"\0")
        if who == "mini": entries[0]["start"], entries[0]["size"] = s, len(b)
        else: entries[who]["start"] = s
    d = b""
    for e in entries:
        nm = e["name"].encode("utf-16-le") + b"\0\0"
        size = e.get("size", len(e["data"]) if e["type"] == 2 else 0)
        d += struct.pack("<64sHBBIII16sIQQIQ", nm, len(nm), e["type"], 1, e["left"], e["right"], e["child"], b"\0" * 16,
                         0, 0, 0, e.get("start", 0 if e["type"] == 1 else END), size)
    while len(d) % SS: d += struct.pack("<64sHBBIII16sIQQIQ", b"", 0, 0, 0, FREE, FREE, FREE, b"\0" * 16, 0, 0, 0, 0, 0)
    fat += [FREE] * (nfat * (SS // 4) - len(fat))
    hdr = struct.pack("<8s16sHHHHHHIIIIIIIIII", bytes.fromhex("d0cf11e0a1b11ae1"), b"\0" * 16, 0x3E, 3, 0xFFFE, 9, 6, 0, 0, 0,
                      nfat, dir_start, 0, CUTOFF, minifat_start if nminifat else END, nminifat, END, 0)
    hdr += struct.pack("<109I", *(list(range(nfat)) + [FREE] * (109 - nfat)))
    out = hdr + struct.pack("<%dI" % len(fat), *fat) + d
    out += struct.pack("<%dI" % len(minifat), *minifat).ljust(nminifat * SS, b"\xff") + body
    open(path, "wb").write(out)


def ole_tree(path):
    o = olefile.OleFileIO(path); tree = {}
    for p in o.listdir(streams=True, storages=False):
        n = tree
        for part in p[:-1]: n = n.setdefault(part, {})
        n[p[-1]] = o.openstream(p).read()
    return tree


def uid(): return "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(8))
def text_block(s): return struct.pack("<I", len(s) + 1) + s.encode("latin-1") + b"\0"
def pstr(s): return bytes([len(s)]) + s.encode("latin-1")


# ---------------------------------------------------------------- symbol
def records(data):
    i, out = 0, []
    while i < len(data):
        n, = struct.unpack_from("<I", data, i)
        out.append((n >> 24, data[i + 4:i + 4 + (n & 0xFFFFFF)])); i += 4 + (n & 0xFFFFFF)
    return out


def svg_arc(path):
    """Centre (y up), radius, start and end angle (counter-clockwise, degrees) of an SVG circular arc 'M x1 y1 A r r 0 large sweep x2 y2' (y down)."""
    m_ = re.match(r"M\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*A\s*([\d.]+)[\s,]+([\d.]+)\s+0\s+([01])\s+([01])\s+(-?[\d.]+)[\s,]+(-?[\d.]+)", path)
    x1, y1, r, r2, large, sweep, x2, y2 = (float(v) for v in m_.groups())
    assert abs(r - r2) <= 0.03 * r, "only circular arcs: " + path[:70]
    y1, y2 = -y1, -y2                                                  # y up: SVG sweep 1 = clockwise
    d = math.hypot(x2 - x1, y2 - y1) / 2
    h = math.sqrt(max(r * r - d * d, 0.0))
    side = 1 if (sweep == 0) != (large == 1) else -1                   # centre left of the chord: short counter-clockwise or long clockwise arc
    cx = (x1 + x2) / 2 - side * h * (y2 - y1) / (2 * d)
    cy = (y1 + y2) / 2 + side * h * (x2 - x1) / (2 * d)
    a1, a2 = (math.degrees(math.atan2(y - cy, x - cx)) % 360 for x, y in ((x1, y1), (x2, y2)))
    if sweep == 1: a1, a2 = a2, a1                                     # drawn counter-clockwise from the start angle
    return cx, cy, r, a1, a2


def build_schlib(ee, template, dst, name, lcsc, footprint, prefix, names=False):
    t = ole_tree(template)
    tr = records(t["CON2P"]["Data"])
    pin_t = next(b for k, b in tr if k == 1)
    recs = []                                                    # (kind, bytes)
    def txt(s): recs.append((0, s.encode("latin-1") + b"\0"))
    npins = sum(1 for s in ee["shape"] if s.startswith("P~"))
    txt(f"|RECORD=1|LibReference={name}|ComponentDescription={lcsc}|PartCount=2|DisplayModeCount=1|IndexInSheet=-1|OwnerPartId=-1"
        f"|CurrentPartId=1|LibraryPath=*|SourceLibraryName=*|TargetFileName=*|UniqueID={uid()}|AreaColor=11599871|Color=128"
        f"|PartIDLocked=T|DesignItemId={name}|AllPinCount={npins}")
    ends = sorted((s.split("~")[3], [float(v) for v in s.split("^^")[1].split("~")]) for s in ee["shape"] if s.startswith("P~"))
    cx, cy = (sum(e[i] for _, e in ends) / len(ends) for i in (0, 1))
    ox = ends[0][1][0] + 10 * round((cx - ends[0][1][0]) / 10)   # origin: near the middle of the pins, pin ends on the 10 grid
    oy = ends[0][1][1] + 10 * round((cy - ends[0][1][1]) / 10)
    pins, xmax = [], 0
    for s in ee["shape"]:
        f = s.split("~")
        if f[0] in ("PL", "PG", "PT"):                           # EasyEDA y is down; PT: a closed path of straight lines
            c = [float(v) for v in (re.findall(r"-?[\d.]+", f[1]) if f[0] == "PT" else f[1].split())]
            assert f[0] != "PT" or re.fullmatch(r"M[\d\s.\-L]+Z\s*", f[1]), "only straight closed paths: " + s[:60]
            pts = [(int(round(c[i] - ox)), int(round(oy - c[i + 1]))) for i in range(0, len(c), 2)]
            xmax = max([xmax] + [x for x, _ in pts])
            loc = "".join(f"|X{i + 1}={x}|Y{i + 1}={y}" for i, (x, y) in enumerate(pts))
            if f[0] == "PL": txt(f"|RECORD=6|IsNotAccesible=T|OwnerPartId=1|LineWidth=1|Color=128|LocationCount={len(pts)}{loc}|UniqueID={uid()}")
            else: txt(f"|RECORD=7|IsNotAccesible=T|OwnerPartId=1|LineWidth=1|Color=128|AreaColor=128|IsSolid=T|LocationCount={len(pts)}{loc}|UniqueID={uid()}")
        elif f[0] == "A":                                        # A~M x1 y1 A rx ry 0 large sweep x2 y2 (an inductor's humps)
            cx, cy, r, a1, a2 = svg_arc(f[1])
            xmax = max(xmax, int(round(cx + r - ox)))
            txt(f"|RECORD=12|IsNotAccesible=T|OwnerPartId=1|Location.X={int(round(cx - ox))}|Location.Y={int(round(cy + oy))}|Radius={max(1, int(round(r)))}"
                f"|LineWidth=1|StartAngle={a1:.3f}|EndAngle={a2:.3f}|Color=128|UniqueID={uid()}")
        elif f[0] == "R":                                        # R~x~y~rx~ry~w~h
            x, y, w, h = (float(f[i]) for i in (1, 2, 5, 6))
            xmax = max(xmax, int(round(x + w - ox)))
            txt(f"|RECORD=14|IsNotAccesible=T|OwnerPartId=1|Location.X={int(round(x - ox))}|Location.Y={int(round(oy - y - h))}|Corner.X={int(round(x + w - ox))}"
                f"|Corner.Y={int(round(oy - y))}|LineWidth=1|Color=128|AreaColor=11599871|IsSolid=T|UniqueID={uid()}")
        elif f[0] == "E":                                        # E~cx~cy~rx~ry (pin 1 dot)
            txt(f"|RECORD=8|IsNotAccesible=T|OwnerPartId=1|Location.X={int(round(float(f[1]) - ox))}|Location.Y={int(round(oy - float(f[2])))}|Radius={max(1, int(round(float(f[3]))))}"
                f"|SecondaryRadius={max(1, int(round(float(f[4]))))}|LineWidth=1|Color=128|AreaColor=128|IsSolid=T|UniqueID={uid()}")
        elif f[0] == "P":
            seg = s.split("^^")
            number = f[3]
            ex, ey = (int(round(float(v) - o)) for v, o in zip(seg[1].split("~"), (ox, oy)))   # electrical end
            m = re.match(r"M\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*([hv])\s*(-?[\d.]+)", seg[2].split("~")[0])
            L = float(m.group(4)); dx, dy = (L, 0) if m.group(3) == "h" else (0, L)
            px, py = float(m.group(1)) - ox, float(m.group(2)) - oy   # the path starts at the electrical end, or at the body
            bx, by = (ex + dx, ey + dy) if abs(px - ex) < 0.5 and abs(py - ey) < 0.5 else (px, py)   # body end (EasyEDA coordinates)
            pname = seg[3].split("~")[4]
            rot = {(1, 0): 0, (0, 1): 1, (-1, 0): 2, (0, -1): 3}[((ex > bx) - (ex < bx), (-ey > -by) - (-ey < -by))]
            pins.append((number, pname, int(bx), int(-by), int(abs(L)), rot)); xmax = max(xmax, int(bx), ex)
        else:
            sys.exit("symbol shape not handled: " + s[:60])
    for number, pname, x, y, L, rot in sorted(pins):
        b = bytearray(pin_t[:14])                                 # record, owner part, symbols, description as in the template
        b += bytes([4, (0x38 if names else 0x30) | rot]) + struct.pack("<Hhh", L, x, y) + pin_t[22:26]     # passive; designator shown, name hidden
        b += pstr(pname) + pstr(number) + pin_t[-6:]
        recs.append((1, bytes(b)))
    txt(f"|RECORD=34|IndexInSheet=-1|OwnerPartId=-1|Location.X={xmax + 10}|Location.Y=10|Color=8388608|FontID=1|Text={prefix}?|Name=Designator|ReadOnlyState=1|UniqueID={uid()}")
    txt(f"|RECORD=41|IndexInSheet=-1|OwnerPartId=-1|Location.X={xmax + 10}|Location.Y=0|Color=8388608|FontID=1|Text={name} {lcsc}|Name=Comment|UniqueID={uid()}")
    txt("|RECORD=44")
    i44 = len(recs) - 1
    txt(f"|RECORD=45|OwnerIndex={i44}|IndexInSheet=-1|ModelName={footprint}|ModelType=PCBLIB|DatafileCount=1|ModelDatafileEntity0={footprint}|ModelDatafileKind0=PCBLib|IsCurrent=T|UniqueID={uid()}")
    txt(f"|RECORD=46|OwnerIndex={i44 + 1}")
    txt(f"|RECORD=48|OwnerIndex={i44 + 1}")
    data = b"".join(struct.pack("<I", len(b) | k << 24) + b for k, b in recs)
    fh = t["FileHeader"][4:-1].decode("latin-1")
    fh = fh[:fh.index("|CompCount=")]
    fh = re.sub(r"\|Weight=\d+", f"|Weight={len(recs)}", fh)
    fh = re.sub(r"\|UniqueID=\w+", f"|UniqueID={uid()}", fh)
    fh += f"|CompCount=1|LibRef0={name}|CompDescr0={lcsc}|PartCount0=2"
    cfb_write(dst, {"FileHeader": text_block(fh), "Storage": t["Storage"], name: {"Data": data}})
    return len(recs), pins


# ---------------------------------------------------------------- footprint
def first(t, fp, kind):
    d = t[fp]["Data"]; n, = struct.unpack_from("<I", d, 0); i = 4 + n
    while i < len(d):
        k = d[i]; i += 1; subs = []
        for _ in range({2: 6, 1: 1, 4: 1}[k]):
            m, = struct.unpack_from("<I", d, i); subs.append(d[i + 4:i + 4 + m]); i += 4 + m
        if k == kind and (k == 2 or subs[0][0] == 33): return subs
    sys.exit(f"no template primitive {kind} in {fp}")


def build_pcblib(ee, template, dst, name, lcsc):
    t = ole_tree(template)
    pad_t, track_t, arc_t = first(t, "CON_2P", 2), first(t, "AHT30", 4)[0], first(t, "FP-DLA0010A-MFG", 1)[0]
    smd_t = first(t, "FP-SOT23-MFG", 2)                           # a top layer rectangular pad
    assert smd_t[4][0] == 1 and len(smd_t[4]) == 202 and bytes(smd_t[4][49:52]) == b"\2\2\2" and struct.unpack_from("<d", smd_t[4], 52)[0] == 0
    assert len(pad_t[4]) == 202 and len(track_t) == 49 and len(arc_t) == 60, (len(pad_t[4]), len(track_t), len(arc_t))
    ox, oy = float(ee["head"]["x"]), float(ee["head"]["y"])
    U = 100000                                                   # EasyEDA unit 10 mil -> Altium 1/10000 mil
    def X(v): return int(round((float(v) - ox) * U))
    def Y(v): return int(round(-(float(v) - oy) * U))
    def sub(b): return struct.pack("<I", len(b)) + b
    out, left = [], []                                            # (kind, bytes)
    for s in ee["shape"]:
        f = s.split("~")
        if f[0] == "PAD" and f[6] == "1":                        # surface-mount, top layer
            assert f[1] in ("RECT", "OVAL") and float(f[11] or 0) % 90 == 0, "only rectangular or oval surface-mount pads turned by quarter turns: " + s[:60]
            sx, sy = int(round(float(f[4]) * U)), int(round(float(f[5]) * U))
            if float(f[11] or 0) % 180: sx, sy = sy, sx                # a quarter turn: written unturned with the sizes swapped
            m = bytearray(smd_t[4])
            struct.pack_into("<ii6i", m, 13, X(f[2]), Y(f[3]), sx, sy, sx, sy, sx, sy)       # x, y size on top, then mid, then bottom
            if f[1] == "OVAL": m[49:52] = b"\1\1\1"                    # round shape with unequal sizes = oval
            out.append((2, sub(pstr(f[8])) + sub(smd_t[1]) + sub(smd_t[2]) + sub(smd_t[3]) + sub(bytes(m)) + sub(smd_t[5]), f[8]))
        elif f[0] == "PAD":
            assert f[1] in ("ELLIPSE", "RECT") and f[6] == "11" and (f[4] == f[5] or f[1] == "RECT" and float(f[11] or 0) % 180 == 0), \
                "only round or unturned rectangular through-hole pads: " + s[:60]
            sx, sy, hole = int(round(float(f[4]) * U)), int(round(float(f[5]) * U)), int(round(float(f[9]) * 2 * U))
            m = bytearray(pad_t[4])
            struct.pack_into("<ii6ii", m, 13, X(f[2]), Y(f[3]), sx, sy, sx, sy, sx, sy, hole)       # x, y size on top, then mid, then bottom
            assert bytes(m[49:52]) == b"\1\1\1"                                # top / mid / bottom shape: 1 round, 2 rectangle
            m[49:52] = bytes([2 if f[1] == "RECT" else 1]) * 3
            out.append((2, sub(pstr(f[8])) + sub(pad_t[1]) + sub(pad_t[2]) + sub(pad_t[3]) + sub(bytes(m)) + sub(pad_t[5]), f[8]))
        elif f[0] == "TRACK" and f[2] == "3":
            c = f[4].split(); w = int(round(float(f[1]) * U))
            for i in range(0, len(c) - 2, 2):
                m = bytearray(track_t); struct.pack_into("<iiiii", m, 13, X(c[i]), Y(c[i + 1]), X(c[i + 2]), Y(c[i + 3]), w)
                out.append((4, sub(bytes(m)), None))
        elif f[0] == "ARC" and f[2] == "3":
            cx, cy, r, a1, a2 = svg_arc(f[4])
            m = bytearray(arc_t)
            struct.pack_into("<iiiddi", m, 13, X(cx), Y(-cy), int(round(r * U)), a1, a2, int(round(float(f[1]) * U)))
            out.append((1, sub(bytes(m)), None))
        elif f[0] == "CIRCLE" and f[5] == "3":
            m = bytearray(arc_t)
            struct.pack_into("<iiiddi", m, 13, X(f[1]), Y(f[2]), int(round(float(f[3]) * U)), 0.0, 360.0, int(round(float(f[4]) * U)))
            out.append((1, sub(bytes(m)), None))
        elif f[0] == "RECT" and f[5] == "3":                    # outlined rectangle: four tracks
            x, y, w, h = (float(f[i]) for i in (1, 2, 3, 4))
            for a, b in (((x, y), (x + w, y)), ((x + w, y), (x + w, y + h)), ((x + w, y + h), (x, y + h)), ((x, y + h), (x, y))):
                m = bytearray(track_t); struct.pack_into("<iiiii", m, 13, X(a[0]), Y(a[1]), X(b[0]), Y(b[1]), int(round(float(f[8]) * U)))
                out.append((4, sub(bytes(m)), None))
        elif f[0] == "SOLIDREGION" and f[1] == "3":             # a silk rectangle (polarity mark) = one track along it
            c = [round(float(v), 1) for v in re.findall(r"-?[\d.]+", f[3])]      # to 0.025 mm: nearly rectangular counts
            xs, ys = sorted(set(c[0::2])), sorted(set(c[1::2]))
            if not (len(c) == 8 and len(xs) == 2 and len(ys) == 2):        # a silk triangle or other shape (drawn mark): left out
                left.append("SOLIDREGION (silk, not a rectangle)"); continue
            th = min(xs[1] - xs[0], ys[1] - ys[0])
            a, b = ((xs[0] + th / 2, ys[0] + th / 2), (xs[1] - th / 2, ys[1] - th / 2))
            m = bytearray(track_t); struct.pack_into("<iiiii", m, 13, X(a[0]), Y(a[1]), X(b[0]), Y(b[1]), int(round(th * U)))
            out.append((4, sub(bytes(m)), None))
        elif f[0] in ("TEXT", "SOLIDREGION", "SVGNODE", "CIRCLE", "VIA"):
            left.append(f[0])
        else:
            sys.exit("footprint shape not handled: " + s[:60])
    out.sort(key=lambda p: {2: 0, 4: 1, 1: 2}[p[0]])
    data = sub(pstr(name)) + b"".join(bytes([k]) + b for k, b, _ in out)
    guids = struct.pack("<II", 85, 0) + random.randbytes(16)
    uids = b""
    for i, (k, _, des) in enumerate(out):
        guids += struct.pack("<II", k, i) + random.randbytes(16)
        if k == 2: uids += text_block(f"|PRIMITIVEINDEX={i}|PRIMITIVEOBJECTID=Pad|UNIQUEID={uid()}")
    npads = sum(1 for k, _, _ in out if k == 2)
    lib = t["Library"]
    ld = lib["Data"]; n, = struct.unpack_from("<I", ld, 0)
    cnt, = struct.unpack_from("<I", ld, 4 + n); i = 8 + n
    for _ in range(cnt):
        m, = struct.unpack_from("<I", ld, i); i += 4 + m
    assert i == len(ld), "Library/Data: something follows the footprint list"
    toc = lib["ComponentParamsTOC"]["Data"]
    assert toc[4:].startswith(b"Name=") and struct.unpack_from("<I", toc, 0)[0] == len(toc) - 4
    one = f"Name={name}|Pad Count={npads}|Height=0|Description={name} {lcsc}".encode()
    toc_tail = toc[4:].rsplit(b"Description=", 1)[1]             # what closes the last line in the template
    tree = {
        "FileHeader": t["FileHeader"], "FileVersionInfo": t["FileVersionInfo"], "SectionKeys": struct.pack("<I", 0),
        "Library": {
            "Header": lib["Header"], "Data": ld[:4 + n] + struct.pack("<I", 1) + sub(pstr(name)),
            "ComponentParamsTOC": {"Header": lib["ComponentParamsTOC"]["Header"], "Data": sub(one + toc_tail)},
            "Models": {"Header": struct.pack("<I", 0), "Data": b""},
            "ModelsNoEmbed": lib["ModelsNoEmbed"], "Textures": lib["Textures"], "PadViaLibrary": lib["PadViaLibrary"],
            "LayerKindMapping": lib["LayerKindMapping"], "EmbeddedFonts": lib["EmbeddedFonts"],
        },
        name: {
            "Data": data, "Header": struct.pack("<I", len(out)),
            "Parameters": text_block(f"|PATTERN={name}|HEIGHT=0mil|DESCRIPTION={name} {lcsc}|ITEMGUID=|REVISIONGUID="),
            "WideStrings": t["CON_2P"]["WideStrings"],
            "PrimitiveGuids": {"Header": struct.pack("<I", len(out) + 1), "Data": guids},
            "UniqueIDPrimitiveInformation": {"Header": struct.pack("<I", npads), "Data": uids},
        },
    }
    cfb_write(dst, tree)
    return out, left


if __name__ == "__main__":
    src, sch_t, pcb_t, base, prefix = sys.argv[1:6]
    r = json.load(open(src))["result"]
    if pcb_t == "--footprint":
        src, sch_t, _, fp, base, prefix = sys.argv[1:7]
        name, lcsc = (sys.argv[7:8] or [r["title"]])[0], r["dataStr"]["head"]["c_para"]["Supplier Part"]
        n, pins = build_schlib(r["dataStr"], sch_t, base + ".SchLib", name, lcsc, fp, prefix, names=True)
        sys.exit(print(f"{base}.SchLib: {name} ({lcsc}), footprint {fp}, {n} records, pins: {pins}"))
    name, lcsc = (sys.argv[6:7] or [r["title"]])[0], r["dataStr"]["head"]["c_para"]["Supplier Part"]
    sym = json.load(open(sys.argv[7]))["result"]["dataStr"] if len(sys.argv) > 7 else r["dataStr"]
    named = any(s_.split("^^")[3].split("~")[4] != s_.split("~")[3] for s_ in sym["shape"] if s_.startswith("P~"))    # an IC: show the pin names
    n, pins = build_schlib(sym, sch_t, base + ".SchLib", name, lcsc, name, prefix, names=named)
    print(f"{base}.SchLib: {name} ({lcsc}), {n} records, pins (number, name, x, y, length, quarter turns): {pins}")
    out, left = build_pcblib(r["packageDetail"]["dataStr"], pcb_t, base + ".PcbLib", name, lcsc)
    print(f"{base}.PcbLib: {name}, {sum(k == 2 for k, _, _ in out)} pads, {sum(k == 4 for k, _, _ in out)} tracks, "
          f"{sum(k == 1 for k, _, _ in out)} arcs; left out: {sorted(set(left))}")

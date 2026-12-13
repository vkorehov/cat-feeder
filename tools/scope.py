#!/usr/bin/env python3
"""Rigol DS2072 over LXI (raw SCPI, TCP 5555).

  scope.py fit                 scale every shown channel so its whole trace, spikes included, is on the screen
  scope.py shot [file.bmp]     fit, then save the screen (default scope_<time>.bmp); --nofit keeps the scales

Always fit before a picture or a reading, and once before any work on a board while the scope is connected (user
2026-12-13, after a sweep whose spikes left the screen and had to be taken again): a trace that leaves the screen is
clipped, and the scope's own Avg / Min / Max are then wrong. fit() with the signal as it will be measured (in the
load, not at idle).
  scope.py q ':CHAN1:SCAL?'    send one command, print the answer if it is a query

The scope has the static address 10.0.0.2 (gateway 10.0.0.1) and hangs on the USB Ethernet adapter
enx00e04c027729, which needs 10.0.0.1/24:  sudo ip addr add 10.0.0.1/24 dev enx00e04c027729
"""
import socket, sys, time

HOST, PORT = "10.0.0.2", 5555


def conn():
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.settimeout(10)
    return s


def query(s, cmd):
    s.sendall(cmd.encode() + b"\n")
    if "?" not in cmd:
        return b""
    data = b""
    while not data.endswith(b"\n"):
        data += s.recv(65536)
    return data.strip()


def block(s, cmd):
    """A query answered with an IEEE 488.2 block: #<n><n digits of length><data>."""
    s.sendall(cmd.encode() + b"\n")
    buf = b""
    while len(buf) < 2:
        buf += s.recv(65536)
    if buf[:1] != b"#":
        raise SystemExit("no block header: %r" % buf[:40])
    n = int(buf[1:2])
    while len(buf) < 2 + n:
        buf += s.recv(65536)
    size = int(buf[2:2 + n])
    while len(buf) < 2 + n + size:
        buf += s.recv(65536)
    return buf[2 + n:2 + n + size]


SCALES = [m * d for d in (0.001, 0.01, 0.1, 1, 10, 100) for m in (1, 2, 5)]


def _num(s, cmd):
    try:
        v = float(query(s, cmd).decode().strip())
    except ValueError:
        return None
    return None if abs(v) > 1e30 else v          # 9.9e37: no reading (off the screen, or the screen being read)


def fit(s, passes=4, settle=0.8):
    """Every shown channel into its own band of the screen (one channel: the middle 6 divisions; two: channel 1 the
    lower half, channel 2 the upper), its Min..Max within 3 divisions of the band (6 for one channel). Volts are the
    scope's own (the probe ratio is in them). Returns {channel: (V/div, offset V, min, max)}."""
    chans = [c for c in (1, 2) if query(s, f":CHAN{c}:DISP?").decode().strip() in ("1", "ON")]
    out = {}
    for _ in range(passes):
        changed = False
        for c in chans:
            lo, hi = _num(s, f":MEAS:VMIN? CHAN{c}"), _num(s, f":MEAS:VMAX? CHAN{c}")
            scale = float(query(s, f":CHAN{c}:SCAL?").decode())
            offs = float(query(s, f":CHAN{c}:OFFS?").decode())
            if lo is None or hi is None:         # nothing readable: twice as coarse, the zero line in the band
                want, mid = min(SCALES[-1], scale * 2.5), 0.0
            else:
                room = 6.0 if len(chans) == 1 else 3.0
                # a trace touching the screen's edge is clipped: its real span is larger, go coarser first
                clipped = hi >= -offs + 3.9 * scale or lo <= -offs - 3.9 * scale
                span = max(hi - lo, 1e-3) * (2.0 if clipped else 1.0)
                want, mid = next(x for x in SCALES if x >= span / room), (hi + lo) / 2
            centre = 0.0 if len(chans) == 1 else (-2.0 if c == chans[0] else 2.0)   # divisions from the middle
            new_offs = round(centre * want - mid, 3)
            if abs(want - scale) > 1e-9 or abs(new_offs - offs) > 0.1 * want:
                s.sendall(f":CHAN{c}:SCAL {want}\n:CHAN{c}:OFFS {new_offs}\n".encode())
                changed = True
            out[c] = (want, new_offs, lo, hi)
        if not changed:
            break
        time.sleep(settle)
    return out


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    s = conn()
    if sys.argv[1] == "fit":
        for c, (sc, of, lo, hi) in fit(s).items():
            print(f"channel {c}: {sc} V/div, offset {of} V, trace {lo} .. {hi} V")
    elif sys.argv[1] == "shot":
        args = [a for a in sys.argv[2:] if a != "--nofit"]
        if "--nofit" not in sys.argv:
            fit(s)
        name = args[0] if args else time.strftime("scope_%Y%m%d_%H%M%S.bmp")
        data = block(s, ":DISP:DATA?")
        open(name, "wb").write(data)
        print(name, len(data), "bytes")
    elif sys.argv[1] == "q":
        print(query(s, sys.argv[2]).decode(errors="replace"))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

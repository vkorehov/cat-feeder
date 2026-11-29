#!/usr/bin/env python3
"""test113: the main firmware's check-in over mTLS (SOFTWARE.md "Server"), on
USB power at the bench, no hand: the credentials in flash as provisioned (tools/provision_tls.py), every check-in a TLS
session (version, suite, handshake time, session heap), no answer on the boards' port without a device certificate,
another device's certificate refused for this ID, the date rule (no clock: the first check-in ignores only the dates and
sets the clock; a clock past the certificates' end: refused; no clock again: taken), the heap over repeated sessions.
    tests/test113-secure-server/run.py
"""
import os
import re
import socket
import ssl
import sys
import time
import zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import REPO, Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import BOARD_SERVER, as_board, board_id, firmware, intervals   # noqa: E402

REPEATS = 10                     # sessions for the heap check
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def plain(s):
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def session(secs=10, no_clock=False):
    """a check-in now; its TLS line (tls: <version> <suite> in N ms[, no clock...], session heap N B) or the refusal,
    read to the check-in's end ([WIFI_CHK] check of ...: state) so the answer's X-Time is in before the clock is read
    (a clock read right after the tls line raced the answer)"""
    want = r"tls: (TLSv\S+ \S+ in \d+ ms, no clock[^\n]*|[^\n]*(refused|handshake)[^\n]*)\n" if no_clock else \
        r"tls: (TLSv\S+ \S+ in \d+ ms[^\n]*|[^\n]*(refused|handshake)[^\n]*)\n"
    out = plain(bl("presence now", secs, "(?s)" + want + r".*?\[WIFI_CHK\] check of [^\n]*state 0x"))
    m = re.search(r"tls: (TLSv\S+) (\S+) in (\d+) ms(, no clock: dates not checked)?, session heap (\d+) B", out)
    r.tcp_check("a check-in" if m else "a refused check-in")   # no connection left either way (5b)
    return m, out


def clock():
    m = re.search(r"clock: (\d+) \(set (\d+) times\)", plain(bl("clock", 1.5, r"set \d+ times")))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def bl_free():
    m = re.search(r"free (\d+) largest \d+ min (\d+)", bl("mem", 1.5, r"min \d+"))
    return (int(m.group(1)), int(m.group(2))) if m else None


r = Run(__file__)
dev = board_id()
fw = firmware()
if fw != "main":
    r.finish(f"not run: the board runs {fw or 'nothing'}, not the main firmware", False)
    sys.exit(1)
intervals(dev)
pki = os.path.join(REPO, ".secrets", "pki")
if not os.path.exists(os.path.join(pki, "devices", f"{dev}.crt.der")):
    r.obstacle(f"no .secrets/pki/devices/{dev}.crt.der: issue and store the board's identity (tools/pki/feeder_pki.py, "
               "tools/provision_tls.py)")
    r.finish("not run: no device certificate in .secrets/pki.", False)
    sys.exit(1)

times = []
try:
    # 1. provisioned: the CA, the board's certificate and key in flash, the same bytes as .secrets/pki
    want = {"ca": open(os.path.join(pki, "ca.der"), "rb").read(),
            "crt": open(os.path.join(pki, "devices", f"{dev}.crt.der"), "rb").read(),
            "key": open(os.path.join(pki, "devices", f"{dev}.key.der"), "rb").read()}
    have = {}
    for _ in range(3):              # read again until all three lines are in (check-in logs can cut a read short)
        out = plain(bl("provision", 5, r"tls_key (none|len \d+ crc \S+)"))
        have = {n: (int(a), c) for n, a, c in re.findall(r"tls_(ca|crt|key) len (\d+) crc ([0-9a-f]{8})", out)}
        if len(have) == 3:
            break
    check("provisioned: tls_ca, tls_crt, tls_key in flash match .secrets/pki (length + CRC only)",
          have == {n: (len(b), "%08x" % zlib.crc32(b)) for n, b in want.items()}, str(have))

    # 2. a check-in is a TLS 1.3 session with the board's certificate
    m, out = session()
    check("a check-in over TLS 1.3, ECDHE + AES-GCM", m is not None and m.group(1) == "TLSv1.3" and "GCM" in m.group(2),
          m.group(0) if m else out.strip()[-160:])
    if m:
        r.set(r"^Handshake$", f"{m.group(1)} {m.group(2)}: handshake {m.group(3)} ms, session heap {m.group(5)} B")

    # 3. the boards' port: no answer without a device certificate (the server's side)
    ctx = ssl.create_default_context(cafile=os.path.join(pki, "ca.crt"))
    try:
        with socket.create_connection(BOARD_SERVER, timeout=5) as s, ctx.wrap_socket(s, server_hostname="feeder-server") as t:
            t.sendall(b"POST /v1/poll?id=" + dev.encode() + b" HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n")
            refused = not t.recv(64)
    except (ssl.SSLError, OSError):
        refused = True
    check("the boards' port: a client without a device certificate gets nothing", refused)
    st, _ = as_board("000000000001", f"/v1/poll?id={dev}", b"ssid=t109")
    check("another device's certificate cannot report for this board (403)", st == 403, str(st))

    # 4. the date rule: no clock -> the first check-in ignores only the dates and sets the clock
    bl("clock 0", 1)
    m, out = session(no_clock=True)
    now, sets = clock()
    check("no clock: the check-in taken (dates not checked) and its X-Time sets the clock",
          m is not None and m.group(4) is not None and now and abs(now - time.time()) <= 5,
          (m.group(0) if m else out.strip()[-160:]) + f"; clock {now} vs {int(time.time())}")
    # a clock past the certificates' end: the server's certificate refused, the clock stays wrong. A refused check-in is a
    # failed one: one only (presence is lost after three in a row)
    bl("clock 2500000000", 1)
    m, out = session()
    check("a clock in 2049 (past the certificates' end): the server's certificate refused, nothing sent",
          m is None and "refused" in out, out.strip()[-160:])
    now, _ = clock()
    check("the refused session did not move the clock", now and now >= 2500000000, str(now))
    bl("clock 0", 1)
    m, out = session(no_clock=True)
    now, _ = clock()
    check("no clock again: taken, the clock set from the verified answer", m is not None and now and
          abs(now - time.time()) <= 5, f"clock {now}")

    # 5. repeated sessions: heap kept (each session freed at its end); a sample after every session (mem_leak.py)
    times, frees = [], []
    r.leak_from = len(r.samples)
    for i in range(REPEATS):
        m, _ = session()
        if m:
            times.append(int(m.group(3)))
        f = bl_free()
        if f:
            frees.append(f)                     # session() took this cycle's `mem` sample (r.tcp_check)
    mem0 = frees[0] if frees else None
    mem1 = max(frees[-3:]) if len(frees) >= 3 else None
    check(f"{REPEATS} sessions: every one up, the heap kept (after the 1st vs the best of the last three)",
          len(times) == REPEATS and mem0 and mem1 and mem1[0] >= mem0[0] - 1024,
          f"{len(times)}/{REPEATS} up, free {mem0} -> {mem1}")
    if times:
        r.set(r"^Handshake times", f"{REPEATS} check-ins: handshake min {min(times)} / avg {sum(times) // len(times)} / "
              f"max {max(times)} ms (TLS 1.3, P-256, the BL616's ECC/AES/SHA hardware)")
finally:
    if (clock()[0] or 0) >= 2500000000 or not clock()[0]:   # a stop mid-way left the 2049 clock or none: the
        bl("clock 0", 1)                                     # next check-in sets it from the server again
        session(no_clock=True)
if times:
    r.set("speed", f"TLS 1.3 handshake avg {sum(times) // len(times)} ms over {len(times)} check-ins against "
                   f"a 310 ms mTLS check-in measured on the same BL616: "
                   f"{100 * (sum(times) / len(times)) / 310:.0f} % ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

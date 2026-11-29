#!/usr/bin/env python3
"""test117: crash records reach the server over Wi-Fi at the first check-in after the crash,
from either firmware, once; the board clears its record only after the server confirmed it. No phone.

    tests/test117-crash-record-to-server/run.py [steps]      default "1 2 3 5 7"; the main firmware running, USB-C 1 in

1 an exception in the main firmware -> its check-in after the reset sends it; 2 the same for a watchdog hang; 3 the
server stopped at that check-in -> kept on the board, sent once it is back, one copy; 5 a crash in the main firmware,
then the setup firmware before any check-in (the server stopped across both) -> the setup firmware's check-in sends it
with the main firmware's build; 7 two crashes before a send -> one record, count 2. Each server copy is decoded with
tools/crash_decode.py (the kept ELF of its build). The main firmware's boot guard (three starts without a check-in ->
setup) bounds steps 3 and 7: at most two crash resets with the server down before a check-in passes.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import REPO, Run, bl, checks_summary   # noqa: E402
from bench import bl_back, log   # noqa: E402
from phone import (SERVER, board_id, firmware, hold_setup, intervals, register, release_setup, unregister,   # noqa: E402
                   server_start, server_stop, to_firmware)

# bounds 2-3x the expected (skill feeder-test-speed 6): a check-in at `presence now` with the 5 s interval ~5-10 s;
# a crash reset = the reset + the USB re-enumeration (~5.5 s), a hang + the watchdog's ~8 s first
SEND_WAIT_S = 30
RESET_S = 25
SETUP_SEND_S = 45       # the setup firmware's check-in after the switch: its Wi-Fi join first
sends = []              # seconds from the console back to the record at the server
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def crashes():
    with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}/crashes", timeout=5) as f:
        return json.loads(f.read()) or []


def rec():
    """the board's record line, or None"""
    o = re.sub(r"\x1b\[[0-9;]*m", "", bl("crash", 3, r"crash: no record|crash #[^\n]*"))
    m = re.search(r"crash #[^\r\n]*", o)
    return m.group(0) if m else None


def reset_by(cmd):
    """a crash command; seconds until the console answers again, or None"""
    bl(cmd, 1)
    return bl_back(RESET_S)


def wait_sent(before, secs=SEND_WAIT_S):
    """seconds until the server has a new record and the board cleared its own, or None"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if len(crashes()) > before and rec() is None:
            return time.time() - t0
        time.sleep(0.5)
    return None


def decode(c):
    p = subprocess.run([sys.executable, os.path.join(REPO, "tools", "crash_decode.py")], input=c["record"],
                       capture_output=True, text=True)
    m = re.search(r"^\s+mepc 0x[0-9a-f]+\s+(\S+)", p.stdout, re.M)
    return m.group(1) if m else (p.stderr.strip() or "no decode")


def crash_and_send(cmd, kind, step):
    n0 = len(crashes())
    back = reset_by(cmd)
    log(f"step {step}: `{cmd}`, console back in {back:.1f} s" if back else f"step {step}: no console after `{cmd}`")
    bl("presence now", 1, r"check-in now|not found")
    secs = wait_sent(n0)
    got = crashes()
    c = got[-1] if len(got) > n0 else None
    check(f"step {step}: {kind} at the server, cleared on the board", secs is not None and c and kind in c["record"],
          f"{secs:.1f} s after the console was back; {c['build']} #{c['count']}; decoded mepc: {decode(c)}"
          if secs is not None and c else f"server {len(got)} records, board: {rec()}")
    if secs is not None:
        sends.append(secs)
    r.tcp_check(f"step {step}'s crash upload")


r = Run(__file__)
dev = board_id()
steps = sys.argv[1].split() if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ["1", "2", "3", "5", "7"]
if firmware() == "setup":
    release_setup(dev)
if firmware() != "main":
    r.finish(f"not run: the board runs {firmware() or 'nothing'}, not the main firmware", False)
    sys.exit(1)
intervals(dev, checkin=5)
# a record left from before is not this test's: harness.Run stopped the run on it already (skill
# firmware-crash-recorder 3); every crash below is this test's own and must be gone (sent, confirmed) at the end,
# which Run.finish checks
r.sample("start")
try:
    if "1" in steps:
        crash_and_send("crash test", "exception", 1)
    if "2" in steps:
        crash_and_send("crash hang", "watchdog hang", 2)
    if "3" in steps:
        n0 = len(crashes())
        server_stop()
        try:
            reset_by("crash test")
            t0 = time.time()                     # its check-in at the start fails at the server
            while time.time() - t0 < SEND_WAIT_S and not re.search(r"missed [1-9]",
                                                                   bl("presence", 3, r"missed \d+|not found")):
                time.sleep(0.3)
            kept = rec()
            check("step 3: kept on the board while the server is down", kept is not None, kept or "")
        finally:
            server_start()
            intervals(dev, checkin=5)
        bl("presence now", 1, r"check-in now|not found")
        t0 = time.time()
        while time.time() - t0 < SEND_WAIT_S and rec() is not None:
            time.sleep(0.5)
        got = crashes()[n0:]
        r.tcp_check("step 3's late upload")
        check("step 3: sent at the check-in once the server is back, one copy", rec() is None and len(got) == 1,
              f"{time.time() - t0:.1f} s after the server was back; {len(got)} new on the server")
    if "5" in steps:
        # the server down across the crash and the switch: neither firmware can send it; with the server back the
        # setup firmware's check-in (`switch_to_main now`) sends the main firmware's record, then hands over
        n0 = len(crashes())
        unregister(dev)                          # hold_setup()'s first half, while the server still answers
        server_stop()
        try:
            reset_by("crash test")
            at = to_firmware("setup", "switch_to_setup unused", 90)
            kept = rec() if firmware() == "setup" else None
            log("step 5: crashed in the main firmware; the setup firmware after", at, "s; it holds", kept)
        finally:
            server_start()
        release_setup(dev)
        secs = wait_sent(n0, SETUP_SEND_S)
        got = crashes()
        c = got[-1] if len(got) > n0 else None
        check("step 5: the setup firmware's check-in sent the main firmware's record", kept is not None and
              c is not None and c["build"].startswith("main "),
              f"{secs:.1f} s; {c['build']} #{c['count']}, decoded mepc: {decode(c)}" if c and secs else f"board {rec()}")
        t = to_firmware("main", secs=SEND_WAIT_S)
        check("step 5: then the hand-over to the main firmware", t is not None, f"{t:.0f} s" if t else str(firmware()))
        intervals(dev, checkin=5)
    if "7" in steps:
        n0 = len(crashes())
        server_stop()
        try:
            reset_by("crash test")
            reset_by("crash test")              # two starts without a check-in: the boot guard's third is not reached
            log("step 7: two crashes, board:", rec())
        finally:
            server_start()
            intervals(dev, checkin=5)
        bl("presence now", 1, r"check-in now|not found")
        t0 = time.time()
        while time.time() - t0 < SEND_WAIT_S and rec() is not None:
            time.sleep(0.5)
        got = crashes()[n0:]
        r.tcp_check("step 7's upload")
        check("step 7: one record with count 2", len(got) == 1 and got[0]["count"] == 2,
              f"{[(c['build'], c['count']) for c in got]}")
finally:
    # the bench as found: the product interval, this phone the user, the main firmware (step 5 held the setup one)
    intervals(dev)
    register(dev)
    if firmware() != "main":
        release_setup(dev)
if sends:
    s = sorted(sends)
    r.set("^Crash -> record", f"{s[0]:.1f} / {s[len(s) // 2]:.1f} / {s[-1]:.1f} s (min / median / max of {len(s)}) "
                              f"after the console was back ({r.date})")
    r.set("speed", f"median {s[len(s) // 2]:.1f} s from the console back to the record at the server, sent at the "
                   "first check-in (`presence now`); top: that one check-in (test115's scan + join + DHCP + mTLS)")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

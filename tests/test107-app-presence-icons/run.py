#!/usr/bin/env python3
"""test107: the app's Feeders row follows the board's presence: the Wi-Fi icon while it is
present at the server, the row red when it has none. The app logs every redraw of a row ("row <id> wifi 0|1 red
0|1"); the runner reads those. No board needed: a fake Feeder (an ID no board has) checks in from here over mTLS with its
own test certificate, every CHECKIN_S while "present", and stops; this phone is its only user for the run. No
BLE-icon steps: the Feeders list shows no Bluetooth since the app's
2026-11-07 screens. The phone on adb, unlocked.
    tests/test107-app-presence-icons/run.py
"""
import fcntl
import os
import re
import sys
import threading
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import PKG, adb, applog, as_board, intervals, ready, register, unregister   # noqa: E402

CHECKIN_S = 10                      # the fake board's interval (offline after three missed)
FAKE = "02" + os.urandom(5).hex().upper()

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test107: another run.py is running")

r = Run(__file__)
checks = []
present = threading.Event()      # set: the bench checks in for the fake board every CHECKIN_S


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def checkin():
    try:
        as_board(FAKE, f"/v1/poll?id={FAKE}", b"ssid=t118&main=none")
    except OSError as e:
        log("check-in failed", repr(e))


def checker():
    while True:
        if present.is_set():
            checkin()
        time.sleep(CHECKIN_S)           # the fake board's own period: what is being tested, not a wait


def row():
    """the app's last redraw of the fake board's row: (wifi, red) or None"""
    m = re.findall(rf"row {FAKE} wifi (\d) red (\d)", applog())
    return tuple(int(x) for x in m[-1]) if m else None


def wait_row(name, want, secs):
    t0, got = time.time(), None
    while time.time() - t0 < secs:
        got = row()
        if got == want:
            check(name, True, f"{time.time() - t0:.0f} s, row {got}")
            return time.time() - t0
        time.sleep(0.3)
    check(name, False, f"not within {secs} s, row {got}")
    return None


why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
threading.Thread(target=checker, daemon=True).start()
took = {}
try:
    register(FAKE)
    intervals(FAKE, checkin=CHECKIN_S)
    present.set()
    as_board(FAKE, f"/v1/poll?id={FAKE}", b"ssid=t118&main=none")
    adb("shell", "am", "force-stop", PKG)
    adb("logcat", "-c")
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")   # the Feeders screen: presence every 10 s (3x fast)
    # app opened -> the row drawn: user-facing (15 s)
    took["start"] = wait_row("present: the Wi-Fi icon, not red", (1, 0), 15)
    r.user_step("app opened -> the row with its icon", took["start"])
    present.clear()
    # the server's timer: offline after three missed intervals, then one app refresh (10 s / 3 in the fast timing)
    took["gone"] = wait_row("presence gone (three missed check-ins): no Wi-Fi icon, the row red", (0, 1),
                            3 * CHECKIN_S + 10)
    present.set()
    checkin()                           # at once, not at the checker's next period
    took["back"] = wait_row("presence back: the Wi-Fi icon again, not red", (1, 0), 10)
    r.set(r"^Each change", "presence -> row: " + ", ".join(f"{k} {v:.1f} s" for k, v in took.items() if v is not None)
          + f" (check-in every {CHECKIN_S} s, offline after three missed) ({r.date})")
    if took.get("back") is not None:
        r.set("speed", f"a check-in -> the row back {took['back']:.1f} s against one app refresh (10 s / 3 = 3.3 s): "
                       f"{100 * took['back'] / (10 / 3):.0f} % ({r.date})")
finally:
    present.clear()
    unregister(FAKE)
    adb("shell", "am", "force-stop", PKG)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

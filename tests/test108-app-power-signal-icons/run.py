#!/usr/bin/env python3
"""test108: the app shows the board's power and signal as icons. The setup firmware advertises
its USB power in the flags byte (bit 1) -> the setup list's row shows the plug (the battery icon green on USB
power); the signal as 1-4 bars, never the dB value; a long press on the row shows it ("dbm <n>" in the log). The app
logs every redraw of a row ("setup row <id> power plug|battery|- bars <n> rssi <dBm>"); the runner reads those. The
board is held in the setup firmware with its network kept (no user: phone.hold_setup) and handed back at the end.
    tests/test108-app-power-signal-icons/run.py [--battery]   --battery: USB-C 1 out (relay box) -> the battery icon,
                                                                 then back in (relay box)
"""
import fcntl
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import BL_PORT, log   # noqa: E402
from cable import hand, usb_seen   # noqa: E402
from phone import PKG, adb, applog, board_id, firmware, hold_setup, release_setup, ready, screen_xml   # noqa: E402

BARS = ((-60, 4), (-70, 3), (-80, 2))           # the app's barCount(): >= -60 4 bars, >= -70 3, >= -80 2, else 1

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test108: another run.py is running")

r = Run(__file__)
checks = []


class Stop(Exception):
    """a step failed: the later steps depend on it"""


def check(name, ok, detail="", stop=False):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)
    if stop and not ok:
        raise Stop(name)


def bars_for(dbm):
    return next((n for floor, n in BARS if dbm >= floor), 1)


def row(dev):
    """the setup list's row for the board as the app last logged it: (power, bars, rssi) or None"""
    m = re.findall(rf"setup row {dev} power (\S+) bars (\d) rssi (-?\d+)", applog())
    return (m[-1][0], int(m[-1][1]), int(m[-1][2])) if m else None


ICON_S = 30            # an icon change seen by a person: 15 s is the user's bound (r.user_step), 2x for the diagnosis
icon_times = {}


def wait_power(dev, name, power, secs=ICON_S):
    """the row's power icon polled from the app's log; the time a person would wait for it, under 15 s (user_step)"""
    t0, got = time.time(), None
    while time.time() - t0 < secs:
        got = row(dev)
        if got and got[0] == power:
            took = time.time() - t0
            icon_times[power] = took
            check(name, True, f"{took:.1f} s, row {got}")
            r.user_step(name, took)
            return got
        time.sleep(0.3)
    r.user_step(name, None)
    check(name, False, f"not within {secs} s, row {got}", stop=True)


def long_press_signal(dev):
    """a long press on the board's setup row (its icons are one drawable after the serial); the dB value it logged"""
    for attempt in (1, 2):
        # the found boards sit under the status block, below the fold on a phone: scrolled to (a dump has only
        # what is on the screen)
        adb("shell", "input", "swipe", "540", "1800", "540", "500", "300", secs=15)
        time.sleep(0.4)                  # the scroll's fling settles (the dump would read a moving list)
        xml = screen_xml()           # not uiautomator dump: 10 s per dump on the setup screen (its spinner)
        m = re.search(rf'text="{dev}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
        if not m:
            log("long press", attempt, "no row for the board in the screen dump", f"({len(xml)} B)")
            time.sleep(0.5)
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        x, y = str((x1 + x2) // 2), str((y1 + y2) // 2)
        adb("logcat", "-c")
        adb("shell", "input", "swipe", x, y, x, y, "800", secs=15)
        t1, app = time.time(), ""
        while time.time() - t1 < 3 and not re.search(r"dbm -?\d+", app):     # the app's own line, polled
            app = applog()
            time.sleep(0.1)
        got = re.findall(r"dbm (-?\d+)", app)
        if got:
            return int(got[-1])
        log("long press", attempt, f"at {x},{y}: no dbm line")
    return None


BATTERY = "--battery" in sys.argv
if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup"):
    r.obstacle(f"the product pair is needed (the board runs {firmware()})")
    r.finish("not run: not the product pair.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
try:
    # 1. the setup firmware on USB power, advertising flags bit 1; no user: a new board for this phone, so the app
    #    opens on the setup screen, where the board's row shows its power and signal
    t = hold_setup(dev)
    check("the setup firmware on USB", t is not None, f"{t:.0f} s" if t else str(firmware()), stop=True)
    adb("shell", "am", "force-stop", PKG)
    adb("logcat", "-c")
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")
    # 2. the plug icon and the bars matching the signal
    r.sample("setup firmware on USB")
    got = wait_power(dev, "USB power: the plug icon", "plug")
    check("signal as bars, matching the dB value", got[1] == bars_for(got[2]), f"{got[1]} bars at {got[2]} dBm")
    # 3. the long press shows the dB value
    dbm = long_press_signal(dev)
    check("long press on the bars: the dB value", dbm is not None and -110 < dbm < 0, f"{dbm} dBm")
    # 4. on battery: the battery icon (the relay box unplugs and plugs)
    if BATTERY:
        if hand("unplug USB-C 1 (the cell stays in)", "unplugged") is None:
            raise Stop("no hand step: unplug")
        wait_power(dev, "on battery: the battery icon", "battery")
        if hand("plug USB-C 1 back in", "plugged") is None:
            raise Stop("no hand step: plug")
        check("plugged back: the board's own USB edge", usb_seen(True) is not None)
    r.sample("after the checks")
except Stop as e:
    log("stopped at:", e)
finally:
    # the bench as found: this phone a user again, the main firmware (the network was never changed)
    adb("shell", "am", "force-stop", PKG)
    t = release_setup(dev)
    check("end: the main firmware again", t is not None, f"{t:.0f} s" if t else str(firmware()))

if icon_times:
    txt = ", ".join(f"{k} {v:.1f} s" for k, v in icon_times.items())
    r.set("^Each change -> its icon", f"{txt} (app open / unplug -> the row's icon) ({r.date})")
    worst = max(icon_times.values())
    r.set("speed", f"slowest icon {worst:.1f} s against the 15 s a person waits (target 10 s) = "
                   f"{100 * worst / 15:.0f} % of the budget")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

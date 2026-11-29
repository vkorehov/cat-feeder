#!/usr/bin/env python3
"""test112: the setup firmware hands over to the main
firmware on a USB plug only after its check-in passed (join, address, the server's answer over mTLS) and slot 0 holds a
main firmware; every other outcome keeps the setup firmware, awake on USB power and advertising, its reason in
`switch_to_main`. The relay box unplugs and plugs USB-C 1 (no hands); the server is stopped over ssh for step 2.
    tests/test112-usb-handover-to-main/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from cable import hand   # noqa: E402
from phone import (board_id, creds, firmware, hold_setup, op, ready, register, seen, server_start,   # noqa: E402
                   server_stop, to_firmware, unregister, want)

checks, times = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


CHECKIN_S = 30          # one setup check-in (join, DHCP, mTLS answer or its failure): ~10 s expected, 3x
PLUG_MAIN_S = 40        # the plug -> wake, check-in, switch, the VM's USB attach: ~15 s expected


def state(secs=CHECKIN_S):
    """the setup firmware's last check-in outcome (`switch_to_main`), polled while one is running"""
    t0, st = time.time(), "check-in running"
    # also while the shell gives no answer line yet (right after the plug's wake one read came back empty, 2026-11-27)
    while time.time() - t0 < secs and ("check-in running" in st or "no check-in yet" in st
                                       or "switch_to_main: " not in st):
        st = re.sub(r"\x1b\[[0-9;]*m", "", bl("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found"))
        time.sleep(0.3)
    m = re.search(r"switch_to_main: [^\n]*", st)
    return m.group(0).strip() if m else st.strip()[-90:]


def asleep_then_plug(what, before_plug=None, user=True):
    """the setup firmware held (no user), USB-C 1 out (it sleeps, advertising every 2 s), this phone a user again,
    USB-C 1 in: (seconds from the plug to the main firmware's console or None, the plug time). before_plug: called
    just before the plug (the server stopped there: the steps before it need the server's answers). user=False: this
    phone stays removed (with a user again and the server still up the setup firmware checked in, switched to the main
    firmware before the plug, and the plug then met the main firmware, 2026-11-27)"""
    hold_setup(dev)
    hand("unplug USB-C 1 (the cell stays in)", "unplugged")
    t = seen(dev, 30)
    check(f"{what}: asleep on the cell, the phone finds it", t is not None, f"{t:.1f} s" if t is not None else "")
    if user:
        register(dev)
    if before_plug:
        before_plug()
    t_plug = hand("plug USB-C 1 back in", "plugged")
    check(f"{what}: the relay box plugged USB-C 1", t_plug is not None)
    return t_plug


r = Run(__file__)
ssid, psk = wifi_credentials()
if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup") or creds() != want(ssid, psk):
    r.obstacle("needs the pair with the bench network stored")
    r.finish("not run: not the pair with the bench network.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
try:
    # 1. asleep on the cell, the server up: the plug -> the check-in passes -> the main firmware
    r.sample("start")
    t_plug = asleep_then_plug("plug, server up")
    t = to_firmware("main", secs=PLUG_MAIN_S) if t_plug else None
    times["plug -> main"] = time.time() - t_plug if t is not None else None
    r.sample("main after the plug")
    check("plug, server up: the main firmware", t is not None,
          f"{times['plug -> main']:.1f} s after the plug" if t is not None else str(firmware()))

    # 2. the same with the server stopped: the check-in fails, the setup firmware stays, awake and advertising
    try:
        asleep_then_plug("plug, server down", server_stop, user=False)
        st = state()
        ok = "check-in failed" in st and firmware() == "setup"
        check("plug, server down: the check-in fails, the setup firmware stays", ok, st)
        if not ok:                              # what the board did around the plug, for the cause
            ev = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
            log("evlog after the failed step:\n" + "\n".join(l for l in ev.splitlines() if " reg " not in l)[-1200:])
        res = op("scan", secs=10)
        check("plug, server down: awake and advertising", res.get("found") and res.get("name") == dev,
              f"{res.get('name')} after {res.get('ms', 0) / 1000:.1f} s")
        r.tcp_check("the failed check-in (server down)")
    finally:
        server_start()

    # 3. no user left: 410, the setup firmware stays
    unregister(dev)
    bl("switch_to_main now", 1, r"check-in now|not found")
    st = state()
    check("no user (410): the setup firmware stays", "410" in st and firmware() == "setup", st)
    r.tcp_check("the 410 check-in")

    # 4. no network stored: no check-in, the setup firmware stays
    bl("provision erase", 2, r"erased|erase failed")
    bl("switch_to_main now", 1, r"check-in now|not found")
    t0, st = time.time(), state()
    while time.time() - t0 < 5 and "no network stored" not in st:    # the task takes the request a moment later
        time.sleep(0.2)
        st = state()
    check("no network stored: the setup firmware stays", "no network stored" in st and firmware() == "setup", st)
finally:
    # the bench as found: the network set again from the app (registers this phone), the main firmware
    if firmware() != "main":
        from phone import only_boards
        only_boards()
        res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=45)
        r.user_step("restore: the setup from the app (open -> Done)", res.get("ms_end", 0) / 1000 or None)
        register(dev)
    t = to_firmware("main", "switch_to_main now", secs=CHECKIN_S)
    check("end: the bench network, the main firmware", t is not None and creds() == want(ssid, psk), str(firmware()))
if times.get("plug -> main"):
    pm = times["plug -> main"]
    r.set("^USB plug -> the main", f"{pm:.1f} s (wake, check-in, switch, the VM's USB attach) ({r.date})")
    r.set("speed", f"plug -> main {pm:.1f} s against the 15 s a person waits (target 10 s) = {100 * pm / 15:.0f} % "
                   "of the budget")
r.sample("end")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

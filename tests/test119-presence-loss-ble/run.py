#!/usr/bin/env python3
"""test119: presence lost brings BLE back, so a phone nearby can set the Wi-Fi at once. On
the product pair (the main firmware has no BLE). DESIGN.md 3.3 / 11 (user 2026-11-25): the main firmware goes to the
setup firmware after THREE failed server contacts in a row (check-in or feeding report), reason `lost`; the
setup firmware advertises; its next check-in that reaches the server switches it back to the
main firmware by itself. Step 1: the server stopped, the failed contacts counted on the console (1, 2: still the main
firmware; 3: the switch), the app's scan sees the board, the server back: the setup firmware's next check-in (asked at
once: `switch_to_main now`) -> the main firmware, present. Step 2: the stored network gone (a missing one saved
without checking from the app): the setup firmware's own check-in fails and it stays, advertising; the phone sets the
real network -> the main firmware, present, no BLE. USB-C 1 on the bench, the phone on adb.
--battery: the same with USB-C 1 out (the relay box) after the first setup: no console on battery, so the phone's scan
stands for "the setup firmware" and the server for "the main firmware" (the failed contacts are not counted).
    tests/test119-presence-loss-ble/run.py [--battery]
"""
import fcntl
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from cable import hand, plug_back, usb_seen   # noqa: E402
from phone import (board_checkin, board_id, creds, device, firmware, hold_setup, intervals, online, only_boards,   # noqa: E402
                   op, ready, register, seen, server_start, server_stop, to_firmware, unregister, want)

MISSED = 3                       # presence lost after 3 failed check-ins in a row (the main firmware's rule)
CHECKIN_S = 5                    # for the run (the firmware's minimum); the bench default is 60
GONE = "t117-gone"               # a network that is not there
BATTERY = "--battery" in sys.argv
SETUP_S = 45 if BATTERY else 30  # one setup's bound: 2-3x its expected time (on the cell 17-26 s)
FAIL_S = 15                      # one failed contact with the server stopped (refused at once): join + connect

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test119: another run.py is running")

r = Run(__file__)
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def lost(name, secs):
    """the main firmware gave up its presence: the setup firmware, found by the phone; seconds or None"""
    if BATTERY:                                 # no console: the radio is the sign
        t = seen(dev, secs)
        check(name, t is not None, f"found {t:.0f} s" if t is not None else f"not found within {secs} s")
        return t
    t = to_firmware("setup", secs=secs)
    check(name, t is not None, f"{t:.0f} s" if t is not None else f"not within {secs} s: {firmware()}")
    if t is not None:
        res = op("scan", secs=10)       # advertising every 100 ms on USB: found at once
        check(name.split(":")[0] + ": the phone finds the board at once", res.get("found") and res.get("name") == dev,
              f"{res.get('name')} rssi {res.get('rssi')} after {res.get('ms', 0) / 1000:.1f} s")
    return t


def present(name, t0, secs=30):
    while time.time() - t0 < secs and not online(dev):
        time.sleep(0.3)
    check(name, online(dev), f"{time.time() - t0:.0f} s after the setup started")


def setup(s, k, anyway=False):
    """one setup through the app, the board deleted from the phone first (Setup lists new devices only); a stored
    network switches the board to the main firmware: waited for here (on USB: its console; on battery: the server's
    next check-in shows it, checked by the caller)"""
    only_boards()
    res = op("app", ssid=s.encode().hex(), psk=k.encode().hex(), anyway="1" if anyway else "", secs=SETUP_S)
    helps = res.get("help", [])
    last = helps[-1]["help"] if helps else res.get("error", "no help text")
    secs = res.get("ms_end", 0) / 1000
    exc, what = "the setup on the cell (user)" if BATTERY else None, 'the bench network' if s == ssid else s
    if res.get("ms_anyway") and res.get("ms_end"):
        # two results the user waits for, each with its own tap: "cannot see the network", then Save without checking
        r.user_step(f"setup ({what}): app opened -> the network not seen", res["ms_anyway"] / 1000, exception=exc)
        r.user_step(f"setup ({what}): Save without checking -> result", (res["ms_end"] - res["ms_anyway"]) / 1000,
                    exception=exc)
    else:
        r.user_step(f"setup ({what}): app opened -> result", secs or None, exception=exc)
    times.append(secs)
    log("setup", s if s != ssid else "<network>", f"{secs:.1f} s", last[:70].replace(ssid, "<network>"))
    if not BATTERY and last.startswith("Done."):
        t = to_firmware("main", secs=20)
        check("stored: back in the main firmware", t is not None, f"{t:.0f} s" if t else str(firmware()))
    return last, secs


ssid, psk = wifi_credentials()
if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup"):
    r.obstacle("no feeder firmware on the BL616 console")
    r.finish("not run: no feeder firmware on the console.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
t_lost, times = [], []
secs = 0.0
try:
    intervals(dev, checkin=CHECKIN_S)
    # 0. set up and present: the main firmware, no BLE
    hold_setup(dev)
    last, secs = setup(ssid, psk)
    check("start: set up from the app", last.startswith("Done."), f"{secs:.1f} s")
    t0 = time.time()
    while time.time() - t0 < 30 and board_checkin() != CHECKIN_S:
        time.sleep(0.3)
    check(f"the board checks in every {CHECKIN_S} s", board_checkin() == CHECKIN_S, f"every {board_checkin()} s")
    check("present at the server", online(dev))
    res = op("scan", secs=8)   # silent: 4 advertising intervals (2 s on battery)
    check("present: the phone does not find the board (no BLE in the main firmware)", not res.get("found"),
          str(res.get("name")))
    if BATTERY:
        check("USB-C 1 out (relay box)", hand("unplug USB-C 1 (the cell stays in)", "unplugged") is not None)
        # one check-in on the cell seen by the server (its last_seen_s falls back; no console to ask one now)
        t0, prev, seen_ci = time.time(), None, False
        while time.time() - t0 < 2 * CHECKIN_S + 10 and not seen_ci:
            s_ = device(dev).get("last_seen_s", -1)
            seen_ci = prev is not None and s_ < prev
            prev = s_
            time.sleep(0.3)
        check("on battery: a check-in on the cell, still present (the main firmware)", seen_ci and online(dev))

    # 1. the server down: failed contacts 1 and 2 keep the main firmware, the 3rd switches to the setup firmware
    #    (`lost`); the server back: the setup firmware's next check-in switches to the main firmware by itself
    # the lost rule's hour (LOST_AFTER_S, since 2026-12-12) shortened to the three contacts alone: RAM only, so on the
    # cell (an HBN wake is a reset) the product's hour holds and BATTERY runs wait for it
    if not BATTERY:
        bl("presence lostafter 0", 1, r"presence: lost after|not found")
    server_stop()
    try:
        if not BATTERY:
            for n in (1, 2):
                bl("presence now", 1, r"check-in now|not found")
                t0, st = time.time(), ""
                while time.time() - t0 < FAIL_S and not re.search(rf"missed {n} \(", st):
                    st = bl("presence", 2, r"missed \d+ \(lost at[^)]*\)|not found")
                    time.sleep(0.3)
                check(f"server down: failed contact {n}, still the main firmware",
                      re.search(rf"missed {n} \(", st) is not None and firmware() == "main",
                      (re.search(r"missed \d+ \(lost at[^)]*\)", st) or re.search("", "")).group(0) or st.strip()[-80:])
                # the failed contact leaves no connection behind (LAST_ACK once filled the lwIP heap)
                r.tcp_check(f"failed contact {n}")
            bl("presence now", 1, r"check-in now|not found")
        # on USB the 3rd asked now (FAIL_S + the switch); on the cell three of its own check-ins (5 s + a failed
        # contact each) + the switch and the first advertisements
        t = lost("server down: the 3rd failed contact -> the setup firmware (lost), advertising",
                 FAIL_S + 15 if not BATTERY else MISSED * (CHECKIN_S + FAIL_S) + 15)
        if t is not None:
            t_lost.append(t)
    finally:
        server_start()
        intervals(dev, checkin=CHECKIN_S)          # the server keeps per-device intervals in memory only
    t0 = time.time()
    if not BATTERY:
        bl("switch_to_main now", 1, r"check-in now|not found")   # its next check-in, asked at once
        t = to_firmware("main", secs=20)
        check("server back: the setup firmware's next check-in -> the main firmware", t is not None,
              f"{t:.0f} s" if t is not None else str(firmware()))
    else:                       # on the cell the setup firmware checks in seldom: the phone sets the network
        last, secs = setup(ssid, psk)
        check("server back, on battery: the phone sets the network", last.startswith("Done."), f"{secs:.1f} s")
    present("server back: present at the server", t0, secs=SETUP_S + 30 if BATTERY else 30)
    if not BATTERY:
        out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
        check("server back: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
        r.tcp_check("the check-in with the server back")

    # 2. the stored network gone (a missing one saved without checking): the setup
    #    firmware checks in itself before it switches: the check-in fails and
    #    it stays in setup, advertising; the phone sets the real network -> present, no BLE again. The setup firmware
    #    is reached first (`switch_to_setup lost`; on battery a delete: 410)
    if not BATTERY:
        hold_setup(dev)
    else:
        unregister(dev)
        t = seen(dev, 3 * CHECKIN_S + 15)
        check("on battery, no user: the setup firmware found (410)", t is not None,
              f"{t:.0f} s" if t is not None else "not found")
    last, secs = setup(GONE, psk, anyway=True)
    check("network gone: saved without checking", last.startswith("Saved without checking."), last[:70])
    if BATTERY:
        t = seen(dev, 30)
        check("network gone: the setup firmware stays, advertising", t is not None, f"found {t:.0f} s" if t else "")
    else:
        bl("switch_to_main now", 1, r"check-in now|not found")   # its check-in on the missing network, asked now
        t0 = time.time()
        st = ""
        while time.time() - t0 < 30 and "check-in failed" not in st:   # a scan for a missing network: ~5-10 s
            st = bl("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found")
            time.sleep(0.3)
        check("network gone: the setup firmware's check-in fails, it stays in setup",
              "check-in failed" in st and firmware() == "setup", st.strip()[-90:])
        r.tcp_check("the setup firmware's check-in on a missing network")
    t0 = time.time()
    last, secs = setup(ssid, psk)
    check("network gone: the phone sets the real network at once", last.startswith("Done."), f"{secs:.1f} s")
    present("network back: present at the server", t0)
    res = op("scan", secs=8)
    check("network back: no BLE again", not res.get("found"), str(res.get("name")))
    r.set(r"^Presence lost", "presence lost -> setup firmware " + ", ".join(f"{t:.0f} s" for t in t_lost)
          + f" (check-in every {CHECKIN_S} s); set up again from the app {secs:.1f} s"
          + (" (on battery)" if BATTERY else "") + f" ({r.date})")
    if times:
        r.set("speed", f"set up again from the app: slowest {max(times):.1f} s = {100 * max(times) / 15:.0f} % of the "
                       f"15 s user limit (target 10 s" + ("; the cell is the limit's one exception" if BATTERY else "")
              + f") ({r.date})")
finally:
    server_start()
    if BATTERY:
        check("USB-C 1 back in (relay box)", hand("plug USB-C 1 back in", "plugged") is not None)
        check("USB-C 1 back in: the board's own plug edge", usb_seen(True, 15) is not None)
    plug_back()
    intervals(dev)
    register(dev)                       # the bench as found: this phone a user, the main firmware, the bench network
    if firmware() != "main" or creds() != want(ssid, psk):
        hold_setup(dev)
        setup(ssid, psk)
        to_firmware("main", secs=20)    # on USB now, also after a --battery run
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))
r.sample("after the checks")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

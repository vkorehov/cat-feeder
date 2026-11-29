#!/usr/bin/env python3
"""test103: the whole setup over BLE alone, no USB, on the product pair (firmware/bl616_main in
slot 0, bl616_setup in slot 1): a board with no network on its cell runs the setup firmware asleep in PDS, advertising
every 2 s; the phone finds it, the app sets it up on battery, the stored network switches it to the main firmware (no
BLE), which checks in; configured, it is silent on battery; sent back to setup on battery (no user left: the server's
410), the setup firmware starts on the cell (the path that once wedged the BLE core) and it is set up again;
with USB-C 1 back in it stays the main firmware, silent. The relay box takes USB-C 1 out and puts it back (the cell
stays in). On battery the board has no console (USB-C 1 carries it): the phone's scan and the server tell the state.
    tests/test103-ble-only-setup/run.py
"""
import fcntl
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from cable import hand as relay_hand, plug_back, usb_seen   # noqa: E402
from phone import (board_id, creds, firmware, hold_setup, intervals, online, only_boards, op, ready,   # noqa: E402
                   register, to_firmware, unregister, want)

CHECKIN_S = 5
SETUP_S = 45            # a setup on the cell: 2x the expected 17-26 s (the sleeping setup firmware, GATT retries)
ADV_S = 2               # the setup firmware's advertising period on the cell

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test103: another run.py is running")

r = Run(__file__)
checks, times = [], {}


class Stop(Exception):
    """a step failed: the later steps depend on it"""


def check(name, ok, detail="", stop=False):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)
    if stop and not ok:
        raise Stop(name)


def hand(action, word):
    t = relay_hand(action, word)
    if t is None:
        raise Stop(f"the relay box did not answer: {action}")
    return t


def found(name, t0, key, secs=20):
    """the phone's scan until the board (its serial) shows; the time from t0"""
    while time.time() - t0 < secs:
        res = op("scan", secs=20)
        if res.get("found") and res.get("name") == dev:
            times[key] = time.time() - t0
            check(name, True, f"rssi {res.get('rssi')}, {times[key]:.1f} s")
            return
    check(name, False, f"not within {secs} s", stop=True)


def setup_on_battery(what):
    """the app sets the network on battery: Done, then the main firmware online at the server and silent"""
    only_boards()   # Setup lists new boards only: this one off the phone's list first
    res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=SETUP_S)
    helps = res.get("help", [])
    last = helps[-1]["help"] if helps else res.get("error", "no help text")
    times.setdefault("setup", []).append(res.get("ms_end", 0) / 1000)
    r.user_step(f"{what}: app opened -> result", times["setup"][-1] or None,
                exception="the setup on the cell (user)")
    check(f"{what}: set up from the app on battery (PIN, no dialog)", last.startswith("Done."),
          f"{times['setup'][-1]:.1f} s, pairing {res.get('pairing')}", stop=True)
    t0 = time.time()
    while time.time() - t0 < 30 and not online(dev):     # the phone leaves (<= 15 s), the switch, the first check-in
        time.sleep(0.3)
    check(f"{what}: the main firmware present at the server", online(dev), f"{time.time() - t0:.0f} s after Done",
          stop=True)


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
stopped = ""
try:
    intervals(dev, checkin=CHECKIN_S)
    # 1. a new board: the setup firmware, no network
    t = hold_setup(dev)
    check("the setup firmware", t is not None, str(firmware()), stop=True)
    bl("provision erase", 2, r"erased|erase failed")
    check("no network stored", creds() == (None, None), stop=True)

    # 2. on its cell: USB-C 1 out while awake: back to 2 s advertising and the sleep (setup_sleep.c's unplug path)
    t_unplug = hand("unplug USB-C 1 (the cell stays in)", "unplugged")
    found("unplugged: the phone finds the board asleep", t_unplug, "found_unplug")
    setup_on_battery("unplugged")

    # 3. configured, on battery: no BLE (4 battery advertising intervals of 2 s are enough)
    res = op("scan", secs=8)
    check("configured, on battery: silent (8 s scan)", not res.get("found"), str(res.get("name")))

    # 4. no user left, on battery: the 410 sends the main firmware to the setup firmware on the cell (BLE started
    #    before any sleep: setup_boot.c); found and set up again
    unregister(dev)
    t_gone = time.time()
    found("battery start: the phone finds the setup firmware (410 -> setup on the cell)", t_gone, "found_start",
          secs=3 * CHECKIN_S + 15)    # the 410 at its next check-in (no console to ask one now), the switch, BLE
    setup_on_battery("battery start")

    # 5. USB-C 1 back in: still the main firmware, still silent, still present
    t_plug = hand("plug USB-C 1 back in", "plugged")
    check("USB back in: the board's own plug edge", usb_seen(True, 15) is not None, stop=True)
    check("USB back in: the main firmware", firmware() == "main", str(firmware()))
    check("USB back in: the network stored", creds() == want(ssid, psk))
    res = op("scan", secs=8)
    check("USB back in: silent", not res.get("found"), str(res.get("name")))
    check("USB back in: present at the server", online(dev), f"{time.time() - t_plug:.0f} s after the plug")
    out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("USB back in: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
    r.tcp_check("the main firmware's check-in")
    r.set(r"^Setup on battery", f"found {times['found_unplug']:.1f} s after the unplug, {times['found_start']:.1f} s "
                                f"after the user left (410 -> setup); app opened -> Done "
                                f"{', '.join(f'{t:.1f}' for t in times['setup'])} s ({r.date})")
    r.set("speed", f"found {times['found_unplug']:.1f} s after the unplug = {times['found_unplug'] / ADV_S:.1f} "
                   f"advertising periods of {ADV_S} s (top: one); setup on the cell "
                   f"{max(times['setup']):.1f} s against the 15 s user limit (the cell is its one exception) ({r.date})")
except Stop as e:
    stopped = str(e)
    log("stopped at:", e)
finally:
    intervals(dev)
    plug_back()                         # the bench as found: USB-C 1 in, this phone a user, the main firmware with the
    usb_seen(True, 15)                  # bench network (set up again over USB when not)
    register(dev)
    if firmware() != "main" or creds() != want(ssid, psk):
        hold_setup(dev)
        only_boards()
        op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=30)
        to_firmware("main", secs=20)
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))
    r.sample("after the run")

summary, ok = checks_summary(checks)
if stopped:   # the later steps never ran: not a pass
    summary += f" Stopped at: {stopped}."
    ok = False
r.finish(summary, ok)
sys.exit(0 if ok else 1)

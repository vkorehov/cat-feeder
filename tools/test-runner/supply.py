"""The feeder on a variable bench supply in place of its cells (tests/test021, test129): USB-C 1 is out (it would power
the board, and must not be in while the supply sits on the cell's terminals), so there is no console. The board is read
through its check-ins at the server (GET /v1/devices/<id>: bat, chg, vdd, up, boots, rst, crash, hbnw, free) and a
person sets the supply: each hand step is told in one line (harness.Run.hand) and detected here from the next
check-in, bounded.

  snap(dev)                         the board's last check-in as the server holds it (None: never seen / no server)
  next_checkin(dev, after, secs)    the first check-in received after `after` (host s), None if not within secs
  level(r, dev, volts)              hand: "set the supply to X V": ("up", snap) at the first check-in read at that
                                    voltage, ("down", snap) when the board went silent instead, None at the bound
  restarted(s, t)                   that check-in came from a start (power-on, reset) after t, not from a sleep's wake
  power_cycle(r, dev, what)         hand: a cut of the supply, detected as a check-in from a start after it
  to_supply(r, dev, volts, amps)    USB-C 1 out by the relay box, then hand: the supply in place of the cells
  to_cells(r, dev)                  hand: the cells back, then USB-C 1 in by the relay box and the console's answer;
                                    USB-C 1 stays OUT when the cells were not seen back (never USB onto the supply)
  ask(what)                         a reading of the supply's meter typed by the person (a terminal only)
The console's part, before the swap and after it (USB-C 1 in, on the cells):
  con(cmd, pattern)                 one console answer by its pattern ("" when it did not come in three asks)
  reference()                       what a brown-out or a shutdown must not change: `slot`, `provision`'s CRCs
  checkin_now()                     `presence now` read to the check-in's end; its seconds
"""
import os
import re
import sys
import time

import cable
from bench import BL_PORT, bl
from phone import device, firmware

IV = 10                 # check-in interval on the supply, s (the 2026-11-27 runs: one answer per 10 s)
DOWN_S = 3 * IV + 10    # no check-in for three intervals and a margin: the board is down (README: 3 intervals)
LEAD_MV = 35            # the board's `bat` reads this much under the supply's display at ~50 mA (2026-11-27: 4.0 ->
#                         3.974, 3.4 -> 3.364, 2.6 -> 2.551 V: 26-49 mV in the clip leads and the reading)
TOL_MV = 70             # a reading this near the level asked is that level (the levels are 100 mV apart, or 50)
HAND_S = 90             # a person reads one line and turns a knob, then one check-in: 2-3x (IV + ~15 s)
SWAP_S = 300            # the cells off and the supply's leads on (or back): a few minutes of a person's hands


def snap(dev):
    try:
        d = device(dev)
    except (OSError, ValueError):
        return None
    if d.get("last_seen_s", -1) < 0:
        return None
    m = d.get("metrics") or {}
    # last_seen_s is whole seconds, rounded down: `at` is the check-in's time or up to 1 s after it
    s = {"at": time.time() - d["last_seen_s"], "bat": d.get("battery_mv", -1), "chg": bool(d.get("charging")),
         "alarm": d.get("alarm") or {}, "state": d.get("state"), "offline_since": d.get("offline_since", 0)}
    for k in ("vdd", "up", "boots", "rst", "crash", "hbnw", "free", "minfree", "tdie"):
        s[k] = m.get(k)
    return s


def next_checkin(dev, after, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        s = snap(dev)
        if s and s["at"] > after + 1:
            return s
        time.sleep(0.5)
    return None


def restarted(s, t):
    """the check-in s was made by a board that started after t: its uptime is shorter than the time since t, and the
    start was not a wake from its own HBN sleep (hbnw 0: the sleep's wakes count there, and a power loss clears it;
    boots counts resets only while the supply stays on)"""
    return s.get("up") is not None and s["at"] - s["up"] > t - 2 and not s.get("hbnw")


def level(r, dev, volts, what=None, secs=HAND_S):
    t0, want = time.time(), volts * 1000 - LEAD_MV

    def detect():
        s = snap(dev)
        if s is None:
            return None
        if s["at"] > t0 + 1 and abs(s["bat"] - want) <= TOL_MV and not s["chg"]:
            return "up", s
        if time.time() - s["at"] > DOWN_S and time.time() - t0 > DOWN_S:
            return "down", s
        return None
    return r.hand(what or f"set the bench supply to {volts:.2f} V", detect, secs)


def power_cycle(r, dev, what, volts=None, secs=HAND_S):
    """the board's first check-in after a cut of its supply (a start after the step was told; at `volts` when given)"""
    t0 = time.time()

    def detect():
        s = snap(dev)
        if s and s["at"] > t0 + 1 and restarted(s, t0) and not s["chg"] and (
                volts is None or abs(s["bat"] - (volts * 1000 - LEAD_MV)) <= TOL_MV):
            return s
        return None
    return r.hand(what, detect, secs)


def to_supply(r, dev, volts, amps):
    """USB-C 1 out (relay box), the board seen on its cells, then the person swaps the cells for the supply; the first
    check-in on the supply, None when a step failed (the reason logged as an obstacle)"""
    t0 = time.time()
    if cable.hand("unplug USB-C 1 (the supply replaces the cells next)", "unplugged") is None:
        r.obstacle("the relay box did not take USB-C 1 out: the supply must not meet USB power, not started")
        return None
    s = next_checkin(dev, t0, DOWN_S)
    if s is None or s["chg"]:
        r.obstacle(f"no check-in on the cells within {DOWN_S} s of the unplug (USB power still there?): {s}")
        return None
    return power_cycle(r, dev, f"USB-C 1 is out (relay box). Take the cells off JB1 and connect the bench supply there "
                               f"(pin 2 +, pin 1 -): {volts:.2f} V, current limit {amps:g} A, output on", volts, SWAP_S)


def to_cells(r, dev):
    """the cells back and USB-C 1 in again; the firmware that answers on the console, None when not. Without the
    cells seen back USB-C 1 is left out and harness.finish() is kept from plugging it (cable.relay_left)"""
    s = power_cycle(r, dev, "switch the supply off, take its leads off JB1 and put the cells back on JB1 (USB-C 1 "
                            "comes back by itself once the board runs on the cells)", None, SWAP_S)
    if s is None:
        cable.relay_left[0] = None      # finish() must not plug USB-C 1 onto a supply that may still be connected
        r.obstacle("the cells were not seen back: USB-C 1 LEFT OUT on the relay box (the supply may still be on JB1). "
                   "Put the cells back, then plug it: tools/test-runner/run_tests.py does it at its start")
        return None
    if cable.hand("plug USB-C 1 back in", "plugged") is None:
        r.obstacle("the relay box did not plug USB-C 1 back in")
        return None
    t0 = time.time()
    while time.time() - t0 < 40:        # the plug's wake or the running board's enumeration: ~6 s through the VM
        if os.path.exists(BL_PORT):
            fw = firmware()
            if fw:
                return fw
        time.sleep(0.3)
    r.obstacle("no console within 40 s of the USB-C 1 plug")
    return None


def ask(what):
    """a reading only a person can take (the supply's ammeter): typed in a terminal, None in an unattended run"""
    if not sys.stdin.isatty():
        return None
    try:
        v = input(f"Read now: {what} (Enter to skip): ").strip()
        return float(v) if v else None
    except (ValueError, EOFError):
        return None


def con(cmd, pat, secs=4):
    for _ in range(3):
        m = re.search(pat, re.sub(r"\x1b\[[0-9;]*m", "", bl(cmd, secs, pat + "|not found")))
        if m:
            return m.group(0)
    return ""


def reference():
    """the slot table (`slot`: active, age) and every stored setting's length and CRC (`provision`)"""
    prov = re.findall(r"provision: (\S+) len (\d+) crc ([0-9a-f]{8})", bl("provision", 3, r"pairing PIN[^\n]*\n|not found"))
    return {"slot": con("slot", r"slot: active \d+ \(0x[0-9a-f]+\), age \d+, other 0x[0-9a-f]+"), "prov": sorted(prov)}


def checkin_now(secs=15):
    """a check-in asked now, read to its end (the [WIFI_CHK] line, as tests/test114): its seconds, None if not in secs"""
    t0 = time.time()
    out = bl("presence now", secs, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    return time.time() - t0 if "[WIFI_CHK]" in out else None

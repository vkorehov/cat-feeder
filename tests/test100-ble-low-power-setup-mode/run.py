#!/usr/bin/env python3
"""test100: the BLE low-power setup mode of the product setup firmware (PDS + lpfw, a connectable advertisement
every 2 s), seen from outside: on the cell the board has no console (USB-C 1 carries it), so the phone's scan says
"advertising" and the evlog read after the next plug says "it slept" (`sleep begins`, `sleep ends, N advertising
wakes`). The board is held in setup with no network stored: nothing but a phone or the plug can end the sleep (no
check-in, no fallback feeding). Step 1: asleep, found by 10 scans; step 2: the plug, the sleep in the evlog, no wedge;
step 4: 8 unplug / plug cycles with `mem` at each plug (the leak test). Step 3 (a phone connecting wakes it) is
test103's setup on the cell. The relay box takes USB-C 1 out and in (the cell stays in).
    tests/test100-ble-low-power-setup-mode/run.py
"""
import fcntl
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from cable import hand as relay_hand, plug_back, usb_seen   # noqa: E402
from mem_leak import leak_verdict   # noqa: E402
from phone import (board_id, creds, firmware, hold_setup, only_boards, op, ready, register, to_firmware,   # noqa: E402
                   want, wedge)

ADV_S = 2               # the setup firmware's advertising period asleep (setup_boot.h SETUP_ADV_SLEEP_MS)
FIND_S = 3 * ADV_S      # one scan's bound: three advertising periods
SCANS = 10
CYCLES = 8              # unplug / plug cycles: the leak test (mem_leak.py needs >= 8)
PLUG_S = 15             # the plug -> the console and the board's own plug edge: 2-3x the ~5.5 s re-enumeration
SLEEP_START_S = 3       # the unplug -> asleep: PGOOD read once a second while awake, the sleep 1 s after (settle())
SCAN_GAP_S = 7          # between two scan starts (scan())

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test100: another run.py is running")

r = Run(__file__)
checks, finds, plugs, mems = [], [], [], []
_scan_at = [0.0]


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


def settle():
    """USB-C 1 just out: until the firmware has read PGOOD (once a second while awake) and begun the sleep 1 s after
    its 2 s advertising restarted (setup_sleep.c usb_plug_task) it is still awake, advertising every 100 ms, and a
    scan would find that instead of the sleeping board. No event can end this wait: the cell has no console and a
    scan result does not carry the interval; the evlog read after the plug proves the sleep (window())"""
    time.sleep(SLEEP_START_S)


def scan():
    """one phone scan, at most FIND_S: seconds until the board (its serial) was found, None when not. Scan starts
    are kept SCAN_GAP_S apart: Android lets an app start 5 scans in 30 s and gives the 6th no results without an
    error (a false "not found"); LEAKCAM's 10 scans 7 s apart all ran. Nothing signals the limit's end, so the gap is
    waited out, in short slices"""
    while time.time() - _scan_at[0] < SCAN_GAP_S:
        time.sleep(min(0.5, max(0.0, SCAN_GAP_S - (time.time() - _scan_at[0]))))
    _scan_at[0] = time.time()
    res = op("scan", secs=FIND_S)
    if res.get("found") and res.get("name") == dev:
        return res.get("ms", 0) / 1000
    log("scan: not found:", res.get("error") or f"name {res.get('name')}")
    return None


def window():
    """the evlog since the last `usb unplugged` (evlog.c's lines): (sleeps begun, [advertising wakes of each sleep
    ended]). Read on USB only"""
    text = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
    lines = [ln for ln in text.splitlines() if re.match(r"\s*\d+ ms ", ln)]
    cut = [i for i, ln in enumerate(lines) if re.search(r" usb +unplugged", ln)]
    after = lines[cut[-1]:] if cut else []
    return (sum(1 for ln in after if re.search(r" sleep +begins", ln)),
            [int(m.group(1)) for ln in after for m in [re.search(r" sleep +ends, (\d+) advertising wakes", ln)] if m])


def plug(what, t_out):
    """USB-C 1 in after a sleep: the board's own plug edge within PLUG_S, and the sleep it just left in the evlog with
    its advertising wakes; True when both hold"""
    t_in = hand("plug USB-C 1 back in", "plugged")
    edge = usb_seen(True, PLUG_S)
    secs = time.time() - t_in
    ok = edge is not None and secs <= PLUG_S
    check(f"{what}: the board's own plug edge within {PLUG_S} s", ok, f"{secs:.1f} s", stop=True)
    plugs.append(secs)
    begun, wakes = window()
    slept = t_in - t_out
    good = begun >= 1 and len(wakes) >= 1 and sum(wakes) > 0
    check(f"{what}: the sleep logged (`sleep begins`, `sleep ends, N advertising wakes`, N > 0)", good,
          f"{begun} begun, wakes {wakes} in {slept:.0f} s on the cell (one per {ADV_S} s: ~{slept / ADV_S:.0f})")
    return good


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
    # held in setup, nothing stored: no user (410) and then no network at all, so no check-in and no fallback feeding
    # (switch_to_main.c: both need a stored network) can end the sleep or move the motor
    t = hold_setup(dev)
    check("the setup firmware", t is not None, str(firmware()), stop=True)
    bl("provision erase", 2, r"erased|erase failed")
    check("held: no network stored, still the setup firmware", creds() == (None, None) and firmware() == "setup",
          str(firmware()), stop=True)
    r.sample("setup, awake on USB")

    # 1. found asleep: 10 scans, each within three advertising periods
    t_out = hand("unplug USB-C 1 (the cell stays in)", "unplugged")
    settle()
    for i in range(SCANS):
        finds.append(scan())
    got = sorted(t for t in finds if t is not None)
    check(f"asleep: the phone finds the board in {SCANS} of {SCANS} scans, each within {FIND_S} s", len(got) == SCANS,
          f"{len(got)} of {SCANS}: " + ", ".join("-" if t is None else f"{t:.1f}" for t in finds) + " s")
    if got:
        med = got[len(got) // 2]
        r.set(r"^Advertising interval", f"found in {len(got)} of {SCANS} scans, median {med:.2f} s, max {got[-1]:.2f} s "
                                        f"(asleep on the cell, advertising every {ADV_S} s) ({r.date})")
        r.set("speed", f"found in median {med:.2f} s = {med / ADV_S:.2f} advertising periods of {ADV_S} s (top: one "
                       f"period), max {got[-1]:.2f} s ({r.date})")

    # 2. the sleeps logged: the plug, the evlog, no wedge
    slept = plug("first plug", t_out)
    why = wedge()
    check("first plug: no WEDGE in the evlog, the live BLE core clean (`blecore`)", why is None, why or "")
    if len(got) < SCANS or not slept or why:
        raise Stop("the board was not found asleep every time, or its sleep is not in the evlog")

    # 4. 8 unplug / plug cycles, `mem` at each plug (one before the first): the leak test
    mems.append(r.sample("before the cycles")["bl_mem"])
    for n in range(1, CYCLES + 1):
        t_out = hand(f"cycle {n}: unplug USB-C 1", "unplugged")
        settle()
        t = scan()
        check(f"cycle {n}: asleep, found within {FIND_S} s", t is not None, f"{t:.1f} s" if t is not None else "")
        slept = plug(f"cycle {n}", t_out)
        mems.append(r.sample(f"cycle {n}: plugged")["bl_mem"])
        if t is None or not slept:
            raise Stop(f"cycle {n}")
    series = [{"free": b[0], "blocks": b[3], "deleted": b[6]} for b in mems if b]
    leak, verdict = leak_verdict(series) if len(series) > CYCLES else (True, f"only {len(series)} `mem` answers")
    check(f"no leak over the {CYCLES} cycles (mem_leak.py)", not leak, verdict)
    live = [b for b in mems if b]
    r.set("memory", f"BL616 setup firmware free {live[0][0]} / min {min(b[2] for b in live)} / {live[-1][0]} B, blocks "
                    f"{live[0][3]} -> {live[-1][3]}, deleted {max(b[6] for b in live)}; {verdict} (mem_leak.py, "
                    f"{len(series)} snapshots, one per plug); no network operation in the test (no network stored): "
                    f"no TCP to leave ({r.date})")
    why = wedge()
    check(f"after the {CYCLES} cycles: no WEDGE, the BLE core clean", why is None, why or "")
except Stop as e:
    stopped = str(e)
    log("stopped at:", e)
finally:
    # the samples from here on are the main firmware's after the restore (another heap), not the cycles' series: the
    # harness's own verdict window runs to the last sample, so it starts here; the cycles' verdict is the check above
    r.leak_from = len(r.samples)
    plug_back()                         # the bench as found: USB-C 1 in, this phone a user, the main firmware with the
    usb_seen(True, PLUG_S)              # bench network (set from the app: it was erased for the test)
    register(dev)
    if firmware() != "main" or creds() != want(ssid, psk):
        hold_setup(dev)
        only_boards()
        res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=30)
        r.user_step("restore: the setup from the app (open -> Done)", res.get("ms_end", 0) / 1000 or None)
        to_firmware("main", secs=20)
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))
    out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("restored: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
    r.tcp_check("the main firmware's check-in after the restore")
if plugs:
    r.notes.append(f"plug -> the board's plug edge: {min(plugs):.1f} / {sorted(plugs)[len(plugs) // 2]:.1f} / "
                   f"{max(plugs):.1f} s (min / median / max of {len(plugs)})")
summary, ok = checks_summary(checks)
if stopped:   # the later steps never ran: not a pass
    summary += f" Stopped at: {stopped}."
    ok = False
r.finish(summary, ok)
sys.exit(0 if ok else 1)

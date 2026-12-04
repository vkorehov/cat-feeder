#!/usr/bin/env python3
"""test101: USB-C 1 plugged in wakes the setup firmware from its BLE sleep (PDS, advertising every 2 s): VBUS feeds
the charger, PGOOD (IO3) falls, the PDS IO wake. Only the detection: the board is held in setup with no network stored,
so the plug's check-in and the handover (test112) do not follow and no fallback feeding can end the sleep. 8 cycles
(the leak test), each: USB-C 1 out, asleep (the phone finds it); in: the console back, the plug the evlog's latest USB
event, one more plug edge and PDS wake counted (`usb`, `metrics` usbw), the sleep it left in the evlog; with USB in no
sleep begins; `mem`. On the cell the board has no console: the phone's scan tells its state. The relay box moves
USB-C 1 (the cell stays in).
    tests/test101-usb-plug-wake-ble-sleep/run.py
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
CYCLES = 8              # plug cycles: the leak test (mem_leak.py needs >= 8)
PLUG_S = 15             # the plug -> the console and the board's own plug edge: 2-3x the re-enumeration below
TOP_S = 5.5             # the BL616's USB re-enumeration through the VM (LEAKCAM, the same BL616 and bench)
SLEEP_START_S = 3       # the unplug -> asleep: PGOOD read once a second while awake, the sleep 1 s after (settle())
NO_SLEEP_S = 3          # "no sleep with USB in": one advertising period of the sleep + 1 s, which is also three of
#                         the firmware's 1 s looks at PGOOD (a wrong sleep would begin at one of them)
SCAN_GAP_S = 7          # between two scan starts (scan())

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test101: another run.py is running")

r = Run(__file__)
checks, plugs, mems = [], [], []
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
    its 2 s advertising restarted (setup_sleep.c usb_plug_task) it is still awake, advertising every 100 ms, and the
    plug would not be a wake from the sleep. No event can end this wait: the cell has no console and a scan result
    does not carry the interval; the evlog read after the plug proves the sleep (events())"""
    time.sleep(SLEEP_START_S)


def scan():
    """one phone scan, at most FIND_S: seconds until the board (its serial) was found, None when not. Scan starts
    are kept SCAN_GAP_S apart: Android lets an app start 5 scans in 30 s and gives the 6th no results without an
    error (a false "not found"). Nothing signals the limit's end, so the gap is waited out, in short slices"""
    while time.time() - _scan_at[0] < SCAN_GAP_S:
        time.sleep(min(0.5, max(0.0, SCAN_GAP_S - (time.time() - _scan_at[0]))))
    _scan_at[0] = time.time()
    res = op("scan", secs=FIND_S)
    if res.get("found") and res.get("name") == dev:
        return res.get("ms", 0) / 1000
    log("scan: not found:", res.get("error") or f"name {res.get('name')}")
    return None


def events(since):
    """the evlog's lines from the last `usb <since>` on (evlog.c: "<ms> ms  usb    plugged", "sleep  begins",
    "sleep  ends, N advertising wakes"); [] when that edge is not in it"""
    text = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
    lines = [ln for ln in text.splitlines() if re.match(r"\s*\d+ ms ", ln)]
    cut = [i for i, ln in enumerate(lines) if re.search(rf" usb +{since}$", ln.rstrip())]
    return lines[cut[-1]:] if cut else []


def usb():
    """`usb` (usb_sense.c): (power, wake, plug edges, unplug edges) of this boot, None without an answer"""
    m = re.search(r"usb: (power|no power), wake (\w+), edges \d+ \(plugged (\d+), unplugged (\d+)\)",
                  bl("usb", 2, r"usb: [^\n]*\n|not found"))
    return (m.group(1) == "power", m.group(2), int(m.group(3)), int(m.group(4))) if m else None


def usb_wakes():
    """the PDS wakes by PGOOD's edge the firmware counted (`metrics` usbw: since the last good check-in, and this
    test makes none)"""
    m = re.search(r"\busbw=(\d+)", bl("metrics", 3, r"metrics: [^\n]*\n|not found"))
    return int(m.group(1)) if m else None


def cycle(n):
    before, wakes0 = usb(), usb_wakes()
    check(f"cycle {n}: on USB before the unplug (`usb`, `metrics`)", before is not None and before[0]
          and wakes0 is not None, f"{before}, usbw {wakes0}", stop=True)
    # 1 / 4. out: asleep, the phone finds it
    t_out = hand(f"cycle {n}: unplug USB-C 1 (the cell stays in)", "unplugged")
    settle()
    t = scan()
    check(f"cycle {n}: USB-C 1 out: asleep, found within {FIND_S} s", t is not None,
          f"{t:.1f} s" if t is not None else "")
    # 2. in: the console back, the plug the latest USB event
    t_in = hand(f"cycle {n}: plug USB-C 1 back in", "plugged")
    edge = usb_seen(True, PLUG_S)
    secs = time.time() - t_in
    check(f"cycle {n}: plugged: the console back, `usb plugged` the evlog's latest USB event within {PLUG_S} s",
          edge is not None and secs <= PLUG_S, f"{secs:.1f} s", stop=True)
    plugs.append(secs)
    after, wakes1 = usb(), usb_wakes()
    counted = (after is not None and after[0] and after[1] == "usb" and after[2] == before[2] + 1
               and after[3] == before[3] + 1)
    check(f"cycle {n}: one unplug and one plug edge counted, the wake by USB (`usb`)", counted, f"{before} -> {after}")
    check(f"cycle {n}: woken from PDS by PGOOD's edge (`metrics` usbw rose)", wakes1 is not None and wakes1 > wakes0,
          f"usbw {wakes0} -> {wakes1}")
    ev = events("unplugged")
    wakes = [int(m.group(1)) for ln in ev for m in [re.search(r" sleep +ends, (\d+) advertising wakes", ln)] if m]
    slept = any(re.search(r" sleep +begins", ln) for ln in ev) and sum(wakes) > 0
    check(f"cycle {n}: it was asleep when plugged (the evlog's `sleep begins` and `sleep ends`, N > 0)", slept,
          f"advertising wakes {wakes} in {t_in - t_out:.0f} s on the cell")
    # 3. with USB in: no sleep, the console answers every poll
    t0, polls, answered = time.time(), 0, 0
    while time.time() - t0 < NO_SLEEP_S:
        polls += 1
        st = usb()
        answered += bool(st and st[0])
        time.sleep(0.3)
    begun = sum(1 for ln in events("plugged") if re.search(r" sleep +begins", ln))
    awake = answered == polls and begun == 0
    check(f"cycle {n}: with USB in no sleep over {NO_SLEEP_S} s, the console answers every poll", awake,
          f"{answered} of {polls} polls answered, {begun} sleeps begun since the plug")
    mems.append(r.sample(f"cycle {n}: plugged")["bl_mem"])
    if t is None or not (counted and slept and awake):
        raise Stop(f"cycle {n}")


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
    # held in setup, nothing stored: no user (410) and then no network at all, so the plug starts no check-in and no
    # handover (test112), and no fallback feeding (switch_to_main.c: both need a stored network) ends the sleep
    t = hold_setup(dev)
    check("the setup firmware", t is not None, str(firmware()), stop=True)
    bl("provision erase", 2, r"erased|erase failed")
    check("held: no network stored, still the setup firmware", creds() == (None, None) and firmware() == "setup",
          str(firmware()), stop=True)
    mems.append(r.sample("before the cycles")["bl_mem"])
    for n in range(1, CYCLES + 1):
        cycle(n)
    series = [{"free": b[0], "blocks": b[3], "deleted": b[6]} for b in mems if b]
    leak, verdict = leak_verdict(series) if len(series) > CYCLES else (True, f"only {len(series)} `mem` answers")
    check(f"no leak over the {CYCLES} plug cycles (mem_leak.py)", not leak, verdict)
    live = [b for b in mems if b]
    r.set("memory", f"BL616 setup firmware free {live[0][0]} / min {min(b[2] for b in live)} / {live[-1][0]} B, blocks "
                    f"{live[0][3]} -> {live[-1][3]}, deleted {max(b[6] for b in live)}; {verdict} (mem_leak.py, "
                    f"{len(series)} snapshots, one per plug); no network operation in the test (no network stored): "
                    f"no TCP to leave ({r.date})")
    why = wedge()
    check(f"after the {CYCLES} cycles: no WEDGE in the evlog, the live BLE core clean (`blecore`)", why is None,
          why or "")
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
    med = sorted(plugs)[len(plugs) // 2]
    r.set(r"^Plug -> the console", f"min / median / max {min(plugs):.1f} / {med:.1f} / {max(plugs):.1f} s over "
                                   f"{len(plugs)} plugs during the BLE sleep (the relay's switch -> the evlog read) "
                                   f"({r.date})")
    r.set("speed", f"plug -> console median {med:.1f} s against {TOP_S} s (the BL616's re-enumeration through the VM) "
                   f"= {100 * TOP_S / med:.0f} % of the top speed ({r.date})")
summary, ok = checks_summary(checks)
if stopped:   # the later steps never ran: not a pass
    summary += f" Stopped at: {stopped}."
    ok = False
r.finish(summary, ok)
sys.exit(0 if ok else 1)

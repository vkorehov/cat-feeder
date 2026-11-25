#!/usr/bin/env python3
"""test111: the slot switch between the main firmware (slot 0) and the setup firmware (slot 1),
both ways. Which firmware answers and which slot is active, then round trips main -> setup (no user: the setup
firmware stays) -> main (`slot switch`), each timed from the command to the new firmware's console; the
settings both read (the stored network's length and CRC, never the values; the PIN state), the crash record, the heap
at start, the partition table's age +1 per switch. USB-C 1 on the bench, the pair flashed.
    tests/test111-firmware-slot-switch/run.py [--stress]     (2 round trips; --stress 10)
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, xhci_reset   # noqa: E402
from phone import board_id, register, unregister   # noqa: E402

# a switch is a reset + the USB re-enumeration through the VM: ~5.5 s measured (skill leakcam-test-speed 5);
# 2-3x that plus one VM USB controller reset (at 10 s, 4 s) is the bound: both directions are commands now
# (`switch_to_setup unused`, `slot switch`), no check-in to wait for
SWITCH_WAIT_S = 25
TOP_S = 5.5                          # the switch measured on the same BL616 and bench VM (the Top of the Switch row)
ROUNDS = 10 if "--stress" in sys.argv else 2
checks, resets = [], []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def ask(c, secs=3, until=None):
    return re.sub(r"\x1b\[[0-9;]*m", "", bl(c, secs, until))


def slot():
    """(active index, table age or None, FW entry age) from `slot` (slot.c: "slot: active N (0x..), age A, ...")"""
    o = ask("slot", 3, r"slot: active[^\n]*\n")
    m = re.search(r"slot: active (\d) \(0x[0-9a-f]+\), age (\d+)", o)
    t = re.search(r"entryCnt \d+; age (\d+)", o)
    if not m:
        return None
    return int(m.group(1)), int(t.group(1)) if t else None, int(m.group(2))


def which():
    """'main' or 'setup' from the build `slot` names, only when the active slot agrees (main in 0, setup in 1); asked
    up to 5 times (check-in logs drown an answer now and then: callers act only on a definite answer)"""
    for _ in range(5):
        o = ask("slot", 3, r"slot: active[^\n]*\n")
        m, a = re.search(r"feeder-build (main|setup) ", o), re.search(r"slot: active (\d)", o)
        if m and a and {"main": "0", "setup": "1"}[m.group(1)] == a.group(1):
            return m.group(1)
    return None


def settings():
    """the PIN state and the stored network's (len, crc) pairs: compared, never printed"""
    o = ""
    for _ in range(3):
        o = ask("provision", 3, r"wifi_psk[^\n]*\n")
        if "wifi_psk" in o:
            break
    pin = re.search(r"pairing PIN (\w+)", o)
    net = tuple(re.findall(r"(wifi_ssid|wifi_psk) len (\d+) crc ([0-9a-f]{8})", o))
    return (pin.group(1) if pin else None), net


def heap():
    m = re.search(r"mem: free (\d+)", ask("mem", 2, r"mem: free \d+"))
    return int(m.group(1)) if m else None


def crash():
    m = re.search(r"crash: ([^\r\n]*)", ask("crash", 2, r"crash: [^\n]*"))
    return m.group(1) if m else "?"


def switch(want):
    """to the setup firmware: this phone no longer the board's user, then `switch_to_setup unused` (with a user its
    check-in at the start would hand it straight back on USB power; with none it gets 410 and stays); to the main
    one: the user back, then `slot switch` (the main firmware's check-in would get 410 without one). Seconds until the
    next firmware answers `slot`, or None"""
    (unregister if want == "setup" else register)(dev)
    t0 = time.time()
    bl("switch_to_setup unused" if want == "setup" else "slot switch", 1)
    gone, reset = False, False
    while time.time() - t0 < SWITCH_WAIT_S:
        if not os.path.exists(BL_PORT):
            gone = True
            if not reset and time.time() - t0 > 10:   # the VM's USB controller stopped (VMware, not the board)
                log("the BL616 port missing 10 s: the VM's USB controller reset (a bench event)")
                resets.append(1)
                xhci_reset()
                reset = True
        elif gone and slot() is not None:
            return time.time() - t0
        time.sleep(0.2)
    return None


def state(tag):
    fw = which()
    s = slot()
    pin, net = settings()
    st = {"fw": fw, "slot": s, "pin": pin, "net": net, "heap": heap(), "crash": crash()}
    r.sample(tag)                        # heap, die temperature, VBAT / VDD in each firmware
    log(tag, f"firmware {fw}, slot {s}", f"PIN {pin}, network stored {'yes' if net else 'no'}, heap {st['heap']},"
        f" crash: {st['crash']}")
    return st


r = Run(__file__)
dev = board_id()
try:
    if which() == "setup":
        switch("main")
    first = state("start")
    check("start: the main firmware in slot 0", first["fw"] == "main" and first["slot"] and first["slot"][0] == 0,
          f"{first['fw']} in {first['slot']}")
    times = {"main->setup": [], "setup->main": []}
    prev = first
    for n in range(1, ROUNDS + 1):
        for want in ("setup", "main"):
            d = f"{prev['fw']}->{want}"
            secs = switch(want)
            check(f"round {n} {d}: the console back", secs is not None, f"{secs:.1f} s" if secs else
                  f"not within {SWITCH_WAIT_S} s")
            if secs is None:
                break
            st = state(f"round {n} {d} in {secs:.1f} s:")
            times.setdefault(d, []).append(secs)
            check(f"round {n} {d}: {want} answers", st["fw"] == want, str(st["fw"]))
            if st["slot"] and prev["slot"]:          # the FW entry's age (its top byte: boot2's retry count)
                a0, a1 = prev["slot"][2] & 0xFFFFFF, st["slot"][2] & 0xFFFFFF
                check(f"round {n} {d}: the partition table's age +1", a1 == a0 + 1, f"{a0} -> {a1}")
            check(f"round {n} {d}: settings the same in both firmwares", st["pin"] == first["pin"]
                  and st["net"] == first["net"])
            check(f"round {n} {d}: the crash record readable, none", st["crash"] == "no record", st["crash"])
            prev = st
        else:
            continue
        break
finally:
    # the board left as found: this phone its user, the main firmware (a run stopped in a round left it in setup
    # with no user: every check-in 410, skill leakcam-test-speed 4)
    register(dev)
    if which() != "main":
        log("restore: back to the main firmware", switch("main"))
spd = [f"{d}: {min(v):.1f} / {sorted(v)[len(v) // 2]:.1f} / {max(v):.1f} s" for d, v in times.items() if v]
r.set("^Switch time", "min / median / max: " + "; ".join(spd)
      + (f"; {len(resets)} VM USB controller resets" if resets else "") if spd else None)
allt = sorted(t for v in times.values() for t in v)
if allt:
    med = allt[len(allt) // 2]
    r.set("speed", f"switch median {med:.1f} s against {TOP_S} s measured on the same BL616 and VM = "
          f"{100 * TOP_S / med:.0f} % of the top speed")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

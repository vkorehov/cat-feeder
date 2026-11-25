#!/usr/bin/env python3
"""test002 automated part (README steps 5-7 and 9): the console's identity (`version`, `slot`, `crash`, the device ID
on the USB serial number and the setup port), one `make flash` over USB-C with no PR1 (the `isp` path), the board back
in the main firmware, then 8 timed reboots. The first flash through PR1 (steps 1-4) and the OTA of the main firmware
(step 8) are by hand. Start state: the bench's (main firmware, USB-C 1 on the bench PC).
    tests/test002-first-flash-and-console/run.py
"""
import os
import re
import subprocess
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import REPO, Run, bl, checks_summary   # noqa: E402
from bench import SETUP_PORT, bl_back, log   # noqa: E402
from phone import board_id, firmware, to_firmware, version   # noqa: E402

FLASH_S = 180          # `make flash` over USB-C: ~26 s (the container + the flasher); 180 s = the container's
                       # first start included, a hang fails at it
BACK_S = 20            # flash end -> the console: the ROM's reset + the setup firmware's start + the VM's enumeration
SWITCH_S = 90          # setup -> its check-in -> the switch to main (~10-20 s per switch)
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def identity(when):
    """version, slot tag, crash record, device ID: the same build named twice, no crash, one 12-hex ID"""
    v = version()
    tag = re.search(r"feeder-build (\S+) (\S+)", bl("slot", 2, r"active \d+[^\n]*\n|not found"))
    check(f"{when}: `version` and `slot` name the same build", v and tag and v == (tag.group(1), tag.group(2)),
          f"{v} / {tag and tag.groups()}")
    check(f"{when}: no crash record", "crash: no record" in bl("crash", 2, r"crash: no record|crash #|not found"))
    dev = board_id()
    check(f"{when}: device ID = 12 upper-case hex digits (USB serial)", re.fullmatch(r"[0-9A-F]{12}", dev or ""), dev)
    return v, dev


r = Run(__file__)
r.sample("start")
flash_s = back_s = switch_s = rate = None
try:
    v0, dev0 = identity("start")
    if not v0:
        raise SystemExit
    # the setup port names the same ID (DESIGN.md 3.4a: its ID line); the port exists while USB-C 1 is in
    check("the setup port exists (/dev/feeder-setup)", os.path.exists(SETUP_PORT))
    # step 7: one flash over USB-C, no PR1 (tools/bl616_isp.py sends `isp`)
    t0 = time.time()
    p = subprocess.run(["make", "flash"], cwd=os.path.join(REPO, "firmware", "bl616_setup"), capture_output=True,
                       text=True, timeout=FLASH_S)
    flash_s = time.time() - t0
    open(os.path.join(r.dir, "flash.log"), "w").write(p.stdout + p.stderr)
    check(f"`make flash` over USB-C exits 0 within {FLASH_S} s", p.returncode == 0, f"{flash_s:.1f} s, flash.log")
    m = re.search(r"([\d.]+)\s*KB/s", p.stdout)                    # the flasher's own rate line, if it prints one
    rate = float(m.group(1)) if m else None
    if p.returncode:
        raise SystemExit
    back_s = bl_back(BACK_S)
    check(f"the console back within {BACK_S} s of the flash's end", back_s is not None, f"{back_s}")
    if back_s is None:
        raise SystemExit
    fw = firmware()
    check("after the flash: the setup firmware, or the main firmware it switched to", fw in ("setup", "main"), fw)
    switch_s = to_firmware("main", cmd="switch_to_main now", secs=SWITCH_S)
    check(f"back in the main firmware within {SWITCH_S} s (the bench's start state)", switch_s is not None,
          f"{switch_s}")
    if switch_s is None:
        raise SystemExit
    _, dev1 = identity("after the flash")
    check("the device ID unchanged by the flash", dev1 == dev0, f"{dev0} -> {dev1}")
    # step 9: 8 reboots, each timed by the harness (the Boot row)
    for i in range(8):
        t = r.reboot()
        check(f"reboot {i + 1}: the shell back", t is not None, f"{t}")
        if t is None:
            raise SystemExit
        check(f"reboot {i + 1}: still the main firmware", firmware() == "main")
        r.sample(f"reboot {i + 1}")
    identity("after 8 reboots")
except SystemExit:
    log("stopped: a step failed (stop on any issue)")
except subprocess.TimeoutExpired:
    check(f"`make flash` within {FLASH_S} s", False, "timed out")
finally:
    if firmware() not in ("main", None):
        to_firmware("main", cmd="switch_to_main now", secs=SWITCH_S)    # leave the bench's start state
r.sample("end")
if flash_s is not None:
    r.set("speed", (f"the flasher {rate:.0f} KB/s = {rate / 204 * 100:.0f} % of 204 KB/s" if rate else
                    "n/a: the flasher printed no rate (flash.log)") + f" ({r.date})")
    r.set("make flash", f"over USB-C {flash_s:.1f} s total, console back {back_s if back_s is None else round(back_s, 1)}"
                        f" s after, main again {switch_s if switch_s is None else round(switch_s, 1)} s ({r.date}); "
                        "first flash through PR1: by hand")
r.set("^Device ID", f"USB serial {board_id()} ({r.date}); setup port and BLE name: by hand (step 6)")
r.set("^EN tap", "n/a: by hand (step 3), not in run.py")
r.set("^`make publish`", "n/a: by hand (step 8), not in run.py")
summary, ok = checks_summary(checks)
r.finish(summary + " Each reboot starts a fresh heap: no leak verdict.", ok)
sys.exit(0 if ok else 1)

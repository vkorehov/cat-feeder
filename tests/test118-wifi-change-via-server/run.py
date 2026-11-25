#!/usr/bin/env python3
"""test118: a Wi-Fi change through the server, no hand, no phone: PUT /v1/devices/<id>/wifi,
the main firmware takes it from its next check-in's answer (asked at once: `presence now`), tests it with a whole
check-in on the new network, stores it only when it passes; the result in the next check-in (`wchg`) and at the server
(`wifi_change`). A wrong passphrase: the old network kept, the failure reported, the server's check-in at most 300 s
for 24 h (the run's 5 s is under it: not checked); then the right one: stored, back on the run's interval. The credentials from the bench file, never printed.
    tests/test118-wifi-change-via-server/run.py
"""
import json
import os
import re
import sys
import time
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log, wifi_credentials   # noqa: E402
from phone import SERVER, board_checkin, board_id, creds, firmware, intervals, want   # noqa: E402

USER_S = 15
# a change: the check-in's answer, a test join + check-in on the new network, the result: ~10-15 s expected, 2x
CHANGE_S = 30
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def device():
    with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}", timeout=5) as f:
        return json.loads(f.read())


def put_wifi(ssid, psk):
    req = urllib.request.Request(f"{SERVER}/v1/devices/{dev}/wifi", method="PUT",
                                 data=json.dumps({"ssid": ssid, "psk": psk}).encode())
    with urllib.request.urlopen(req, timeout=10) as f:
        return json.loads(f.read())


def change(ssid, psk, want_state):
    """PUT, a check-in now, the board's result line and the server's state; (state byte, seconds to the result)"""
    put_wifi(ssid, psk)
    t0 = time.time()
    out = re.sub(r"\x1b\[[0-9;]*m", "", bl("presence now", CHANGE_S, r"the new Wi-Fi: state 0x[0-9a-f]{2}[^\n]*\n"))
    m = re.search(r"the new Wi-Fi: state 0x([0-9a-f]{2})", out)
    took = time.time() - t0
    t1 = time.time()
    while time.time() - t1 < 20 and device().get("wifi_change") != want_state:
        time.sleep(0.5)
    r.tcp_check(f"the Wi-Fi change ({want_state})")
    return (int(m.group(1), 16) if m else None), took, device().get("wifi_change")


r = Run(__file__)
dev = board_id()
if firmware() != "main":
    r.finish(f"not run: the board runs {firmware() or 'nothing'}, not the main firmware", False)
    sys.exit(1)
ssid, psk = wifi_credentials()
intervals(dev, checkin=5)
r.sample("start")
try:
    # 1. a wrong passphrase: the old network kept, the failure at the server
    st, took, at_server = change(ssid, "wrong-passphrase-1", "failed")   # nothing of the real one in it
    check("wrong passphrase: the board tried it and kept the old network (state 0x11 wrong password)", st == 0x11,
          f"state {st:#04x}" if st is not None else "no result line")
    check("wrong passphrase: the server has the failure (wifi_change failed)", at_server == "failed", str(at_server))
    check("wrong passphrase: still online on the old network", device().get("online") is True, str(device().get("ssid")))
    # 2. the right one: stored, reported
    st, took2, at_server = change(ssid, psk, "saved")
    check("right passphrase: tested and stored (state 0x04 saved)", st == 0x04, f"state {st:#04x}" if st is not None else "none")
    check(f"right passphrase: the result within {USER_S} s of the check-in", took2 < USER_S, f"{took2:.1f} s")
    check("right passphrase: the server has it saved", at_server == "saved", str(at_server))
    t = time.time()
    asked = 0
    while time.time() - t < 15 and board_checkin() != 5:   # polled: taken at the next check-in (asked every 3 s)
        if time.time() - asked > 3:
            bl("presence now", 1)
            asked = time.time()
        time.sleep(0.3)
    check("back on the run's 5 s check-in", board_checkin() == 5, f"check-in every {board_checkin()} s")
    r.set("^PUT -> the board", f"wrong passphrase {took:.1f} s, right {took2:.1f} s (the check-in asked at once) "
                               f"({r.date})")
    r.set("speed", f"right passphrase stored {took2:.1f} s after the check-in against the {USER_S} s budget = "
                   f"{100 * took2 / USER_S:.0f} % of it")
finally:
    # the bench as found: the product interval; the bench network still the stored one (a wrong one is never stored)
    intervals(dev)
    check("end: the bench network stored", creds() == want(ssid, psk))
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

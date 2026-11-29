#!/usr/bin/env python3
"""test115: every metric in every check-in. The form (`metrics` on the
console), the server's copy (GET /v1/devices/<id> and its history FEEDER_METRICS on the Pi), the values' ranges, the
counters across a reset and a switch to setup and back, the heap over the run, the server's own rules (an unknown key
dropped, a GET check-in refused, no check-in on the plain port).
USB-C 1 on the bench, no phone.
    tests/test115-checkin-metrics/run.py
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import (SERVER, as_board, board_id, device, firmware, history, hold_setup, intervals,   # noqa: E402
                   register, release_setup, utc)

# the BL616's keys (firmware/bl616_common/metrics.c metrics_form; wchg only after a Wi-Fi change)
BASE = "chg tdie vdd up boots rst crash free minfree blocks rssi ch scan join dhcp fails sw usbw".split()
SERVER_KEYS = [k for k in BASE if k != "chg"]          # chg and bat are the server's own fields (server/README.md)
checks = []
CHECKIN_S = 20          # one check-in at `presence now` on the 5 s interval: ~5-10 s, 2-3x
TOP_WIFI_MS = 2930 + 3800   # scan + join + DHCP measured on the same BL616 radio
LEAK_CYCLES = 8         # check-ins in the leak phase (mem_leak.py needs >= 8)


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def next_checkin(since, image=None, secs=CHECKIN_S, now=True):
    """the first check-in in the server's history after since (of that image), None if not in secs; asked for at
    once (`presence now` every 5 s on the main firmware) unless now is False"""
    t0, asked = time.time(), 0.0
    while time.time() - t0 < secs:
        for s in history(dev, since):
            if image is None or s.get("image") == image:
                return s
        if now and image != "setup" and time.time() - asked > 5:
            bl("presence now", 1, r"check-in now|not found")
            asked = time.time()
        time.sleep(0.5)
    return None


r = Run(__file__)
dev = board_id()
if firmware() != "main":
    r.finish(f"not run: needs the main firmware ({firmware()})", False)
    sys.exit(1)
intervals(dev, checkin=5)
t_run = utc()
try:
    # 1. the form: the console's metrics and the server's
    t0 = time.time()
    out = bl("metrics", 3, r"metrics: [^\n]*\n")
    r.set("Sensor read", f"<= {(time.time() - t0) * 1000:.0f} ms (the whole `metrics` command over the console)")
    m = re.search(r"metrics: (\S*)", out)
    form = m.group(1) if m else ""
    keys = dict(kv.split("=", 1) for kv in form.strip("&").split("&") if "=" in kv)
    missing = [k for k in BASE if k not in keys]
    check("metrics on the console: every BL616 key", not missing, "missing " + " ".join(missing) if missing
          else f"{len(keys)} keys")
    r.set("Form size", f"{len(form)} B metrics")
    s1 = next_checkin(utc())
    check("a check-in reaches the server with the metrics", s1 is not None)
    if s1 is None:
        raise SystemExit
    mt = s1["metrics"]
    check("the server keeps every BL616 key, integers as numbers",
          all(k in mt for k in SERVER_KEYS) and all(isinstance(mt[k], int) for k in SERVER_KEYS if k != "rst"),
          " ".join(k for k in SERVER_KEYS if k not in mt))
    check("the history line names the image and slot 0's version", s1.get("image") == "main" and s1.get("main")
          not in (None, "", "none"), f"image {s1.get('image')}, main {s1.get('main')}")
    check("GET /v1/devices/{id} gives the last check-in's metrics", device(dev).get("metrics", {}).get("up") is not None)

    # 2. the BL616's die and supply, the battery on USB power
    check("tdie 10-70 C", 100 <= mt["tdie"] <= 700, f"{mt['tdie'] / 10} C")
    check("vdd 3200-3400 mV", 3200 <= mt["vdd"] <= 3400, f"{mt['vdd']} mV")
    check("on USB power: chg 1, a battery reading", s1.get("chg") is True and s1.get("bat", -1) > 0,
          f"chg {s1.get('chg')}, bat {s1.get('bat')} mV")

    # 3. Wi-Fi of this check-in
    check("rssi -90..-20, ch 1-13, scan+join+dhcp > 0",
          -90 <= mt["rssi"] <= -20 and 1 <= mt["ch"] <= 13 and mt["scan"] + mt["join"] + mt["dhcp"] > 0,
          f"rssi {mt['rssi']}, ch {mt['ch']}, scan {mt['scan']} join {mt['join']} dhcp {mt['dhcp']} ms, fails {mt['fails']}")
    wifi_ms = mt["scan"] + mt["join"] + mt["dhcp"]
    r.set("^Check-in Wi-Fi", f"scan {mt['scan']} + join {mt['join']} + DHCP {mt['dhcp']} = {wifi_ms} ms ({r.date})")
    r.set("speed", f"scan + join + DHCP {wifi_ms} ms against {TOP_WIFI_MS} ms on the same radio = "
                   f"{100 * TOP_WIFI_MS / max(1, wifi_ms):.0f} % of the top speed")
    r.tcp_check("the first check-in")

    # 4. uptime, boots, reset cause
    s2 = next_checkin(s1["at"])
    check("up grows between check-ins", s2 and s2["metrics"]["up"] >= mt["up"],
          f"{mt['up']} -> {s2['metrics']['up'] if s2 else '?'} s")
    boots = (s2 or s1)["metrics"]["boots"]
    t = utc()
    r.reboot()
    s3 = next_checkin(t, "main")
    # the firmware's own reset (`reboot`, a firmware switch) sets no bit of the chip's reset record on the BL616: 00,
    # measured after every one of them (HISTORY.md); 08 the watchdog, 7d / 75 a power-on or a wake
    check("reboot: boots +1, up small, rst 00 (the firmware's own reset)", s3 and s3["metrics"]["boots"] == boots + 1
          and s3["metrics"]["up"] < 30 and s3["metrics"]["rst"] in ("00", 0),
          f"boots {boots} -> {s3['metrics']['boots']}, up {s3['metrics']['up']} s, rst {s3['metrics']['rst']}"
          if s3 else "none")

    # 5. counters: the switch to setup and back. The setup firmware's check-in (no user: 410) carries the switch to
    #    it; the main firmware's first check-in after the switch back carries that one; the next none
    t = utc()
    check("held in the setup firmware (no user)", hold_setup(dev) is not None, str(firmware()))
    ss = next_checkin(t, "setup")
    check("the setup firmware's check-in: image setup, sw 1", ss and ss["metrics"].get("sw") == 1,
          f"sw {ss['metrics'].get('sw')}" if ss else "none")
    t = utc()
    release_setup(dev)
    intervals(dev, checkin=5)
    sf = next_checkin(t, "main")
    check("the main firmware's first check-in after it: sw >= 1 (the switch back)", sf and sf["metrics"].get("sw", 0) >= 1,
          f"sw {sf['metrics'].get('sw')}" if sf else "none")
    sn = next_checkin(sf["at"] if sf else utc(), "main")
    check("the one after: sw 0", sn and sn["metrics"]["sw"] == 0, f"sw {sn['metrics']['sw']}" if sn else "none")

    # 6. the server's rules
    fake = "000000000136"
    as_board(fake, f"/v1/poll?id={fake}", b"ssid=t136&main=none&zz=1&tdie=215")
    d = device(fake)
    check("an unknown key is dropped, a known one kept", "zz" not in d["metrics"] and d["metrics"].get("tdie") == 215,
          json.dumps(d["metrics"]))
    code = as_board(fake, f"/v1/poll?id={fake}", method="GET")[0]
    check("a GET check-in is refused (405)", code == 405, str(code))
    try:
        urllib.request.urlopen(urllib.request.Request(f"{SERVER}/v1/poll?id={fake}", data=b"ssid=x"), timeout=5)
        plain_code = 200
    except urllib.error.HTTPError as e:
        plain_code = e.code
    check("no check-in on the plain port (the boards' requests only over mTLS)", plain_code in (404, 405), str(plain_code))

    # 7. the leak test: LEAK_CYCLES check-ins in a row, `mem` after each (mem_leak.py over the board's own snapshots)
    #    and no TCP connection left after any; then the heap over the run as the server saw it
    r.leak_from = len(r.samples)
    r.sample("before the repeated check-ins")
    last = sn["at"] if sn else utc()
    for i in range(LEAK_CYCLES):
        c = next_checkin(last, "main")
        if c is None:
            check(f"leak phase: check-in {i + 1} of {LEAK_CYCLES}", False, f"none within {CHECKIN_S} s")
            break
        last = c["at"]
        r.tcp_check(f"check-in {i + 1} of {LEAK_CYCLES}")
    hist = history(dev, t_run)
    check("every check-in is a history line", len(hist) >= 6, f"{len(hist)} lines in this run")
    fh = [s["metrics"] for s in hist if s.get("image") == "main"]
    frees = [x["free"] for x in fh]
    check("BL616 heap steady over the run (free within 4 KB after the first)",
          frees and max(frees[1:] or frees) - min(frees[1:] or frees) <= 4096,
          f"free {min(frees)}..{max(frees)}, minfree {min(x['minfree'] for x in fh)} over {len(fh)} check-ins"
          if frees else "")
except SystemExit:
    pass
finally:
    # the bench as found: the product interval, this phone the user, the main firmware (step 5 held setup)
    register(dev)
    if firmware() != "main":
        release_setup(dev)
    intervals(dev)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

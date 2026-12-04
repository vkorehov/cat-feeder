#!/usr/bin/env python3
"""test018: the board's radio across the 2.4 GHz band, judged by the bench phone (no RF instruments). The board
transmits on a channel the test chooses, the phone measures: Wi-Fi as a test SoftAP on channel 6, 1, 13, 6 (`wifi ap`,
main firmware), 20 phone scans each, with the home router's RSSI from the same scans as the phone's own drift; BLE on
advertising channel 38, 37, 39, 38 (`ble chan`, setup firmware), 20 scans each (BleOp scan). The receive path: the
board's join RSSI of the home router (`presence now`, `metrics`) beside the phone's. All of it at 1 m, then at 5 m.

The run starts with the phone on its stand 1 m from the board (README Setup); one hand step moves it to 5 m, seen by
the run itself (the board's BLE RSSI at the phone falls). Order: Wi-Fi and BLE at 1 m, the move, BLE and Wi-Fi at 5 m:
one move, two firmware switches.

`wifi ap` and `ble chan` are test commands the firmware has to have (README Needs): a firmware without one fails that
part at once, by name, and the run goes on with what can be measured.
    tests/test018-rf-wifi-ble/run.py
"""
import fcntl
import os
import re
import statistics
import sys
import time
import traceback
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from phone import adb, board_id, creds, firmware, hold_setup, op, ready, release_setup, want   # noqa: E402

SCANS = 20                          # per channel and distance (README steps 1, 5)
WIFI_CH = (6, 1, 13, 6)             # the repeat of 6 shows the drift
MHZ = {1: 2412, 6: 2437, 13: 2472}
BLE_CH = (38, 37, 39, 38)
FLAT_DB = 3                         # channel 1 / 13 within this of channel 6; BLE 37 / 39 of 38
DRIFT_DB = 2                        # the home router's median may move this much between two runs, else the run is void
LEAK_CYCLES = 8                     # SoftAP on / off cycles on one boot of the main firmware (mem_leak.py's minimum)
AP_S = 180                          # the SoftAP's own end, should the run stop: SCANS scans take ~100 s
SCAN_S = 8                          # one phone Wi-Fi scan: ~3-6 s (phone.wifi_scan: 10 scans 6 s apart)
BLE_SCAN_S = 5                      # one BLE scan op: the first advert, under 1 s at 100 ms advertising on one channel
CHECKIN_S = 15                      # `presence now` to its end: scan + join + DHCP 6.7 s + the TLS exchange
STATION_S = 6                       # `wifi ap <ch> 1`: the SoftAP ends in 1 s, the station again
TOP_JOIN_S = 6.73                   # scan + join + DHCP, LEAKCAM on the same BL616 and bench network
MOVE_DB = 6                         # the phone moved from 1 m to 5 m: free space loses 14 dB; under half of it counts
HAND_S = 90                         # a person reads one line, carries the stand 4 m, three scans see it: ~30 s

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test018: another run.py is running")

r = Run(__file__)
checks = []
wifi, ble, rx, drift = {}, {}, {}, {}       # per distance: the medians each part measured
have = {"wifi ap": None, "ble chan": None}  # None: not asked yet; False: the firmware has no such command
state = {"ap_on": False, "home_mhz": None, "join_ms": None}


class Stop(Exception):
    """a step failed: the later steps depend on it"""


def check(name, ok, detail="", stop=False):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)
    if stop and not ok:
        raise Stop(name)


def plain(s):
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def med(v):
    return statistics.median(v) if v else None


def fmt(v):
    return "-" if v is None else f"{v:.0f}"


def missing(command, answer):
    """a command the firmware does not have: its part fails at once, by name; one that answered before and now does
    not is a failed check of its own"""
    last = (plain(answer).strip().splitlines() or ["none"])[-1][:80]
    if have[command] is None:
        check(f"firmware has no `{command}`", False, "the answer: " + last)
        have[command] = False
    else:
        check(f"`{command}` answers as it did before", False, "the answer: " + last)


def phone_scan(names):
    """one phone Wi-Fi scan (`cmd wifi start-scan`, then `list-scan-results` polled until the home router's entry is
    from this scan, as phone.wifi_scan): {ssid: [(rssi dBm, MHz)]} of the 2.4 GHz entries of this scan named in
    names (the home router first). Line format: BSSID, Frequency, RSSI, Age(sec), SSID, [flags]"""
    t0 = time.time()
    adb("shell", "cmd", "wifi", "start-scan", secs=30)
    got = {}
    while time.time() - t0 < SCAN_S:
        got = {}
        for line in adb("shell", "cmd", "wifi", "list-scan-results", secs=30).splitlines():
            m = re.match(r"\s*([0-9a-f:]{17})\s+(\d+)\s+(-?\d+)\s+([\d.]+)\s+(.*?)\s+\[", line)
            if m and m.group(5).strip() in names and 2400 < int(m.group(2)) < 2500 \
                    and float(m.group(4)) <= time.time() - t0:
                got.setdefault(m.group(5).strip(), []).append((int(m.group(3)), int(m.group(2))))
        if names[0] in got:
            return got
        time.sleep(0.5)
    return got


def scans(ap_mhz=None):
    """SCANS phone scans: the home router's RSSI on the channel the board joined (the strongest entry there) and,
    with ap_mhz, the board's SoftAP on that frequency; (SoftAP readings, home readings, SoftAP entries seen on
    another frequency)"""
    ap, home, other = [], [], 0
    names = [home_ssid] + ([ap_ssid] if ap_mhz else [])
    for _ in range(SCANS):
        got = phone_scan(names)
        h = [x for x, f in got.get(home_ssid, []) if state["home_mhz"] in (None, f)]
        if h:
            home.append(max(h))
        a = [x for x, f in got.get(ap_ssid, []) if f == ap_mhz]
        other += len(got.get(ap_ssid, [])) - len(a)
        if a:
            ap.append(max(a))
    return ap, home, other


def checkin(dist):
    """step 4's board half: a check-in now, read to its end, then the join's figures from `metrics` (rssi and ch of
    the access point picked at the scan, scan / join / dhcp ms: metrics.c)"""
    out = plain(bl("presence now", CHECKIN_S, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found"))
    m = re.search(r"\[WIFI_CHK\] check of [^\n]*state 0x([0-9a-f]+)", out)
    # 0x03 (WIFI_CHK_INTERNET): the server answered the check-in (wifi_check.h)
    check(f"{dist} m: the board joins and checks in", m is not None and int(m.group(1), 16) == 0x03,
          f"state 0x{m.group(1)}" if m else "no [WIFI_CHK] line within %d s" % CHECKIN_S)
    r.tcp_check(f"the check-in at {dist} m")
    met = plain(bl("metrics", 3, r"metrics: [^\n]*\n|not found"))
    k = {a: int(b) for a, b in re.findall(r"[&\s](rssi|ch|scan|join|dhcp)=(-?\d+)", met)}
    check(f"{dist} m: `metrics` has the join's rssi and channel", "rssi" in k and 1 <= k.get("ch", 0) <= 13, str(k))
    if 1 <= k.get("ch", 0) <= 13:
        state["home_mhz"] = 2407 + 5 * k["ch"]
    if k.get("scan") and k.get("join") and k.get("dhcp"):
        state["join_ms"] = (k["scan"], k["join"], k["dhcp"])
    return k.get("rssi")


def ap_run(ch, dist, measure=True):
    """one SoftAP run: `wifi ap <ch> <secs>`, SCANS phone scans (measure=False: none, an on / off cycle for the leak
    test), the SoftAP ended at once (`wifi ap <ch> 1`: no wait for its own end), the station again, the heap sampled;
    (SoftAP median, home median), None when the SoftAP did not start (no `wifi ap`)"""
    out = plain(bl(f"wifi ap {ch} {AP_S}", 5, r"wifi: ap ch \d+ for \d+ s|wifi: [^\n]*\n|not found"))
    if not re.search(rf"wifi: ap ch {ch} for {AP_S} s", out):
        missing("wifi ap", out)
        return None
    have["wifi ap"] = True
    state["ap_on"] = True
    ap, home, other = scans(MHZ[ch]) if measure else ([], [], 0)
    out = plain(bl(f"wifi ap {ch} 1", STATION_S, r"wifi: station again|not found"))
    state["ap_on"] = "wifi: station again" not in out
    check(f"{dist} m, channel {ch}: the SoftAP ended, the station again", not state["ap_on"],
          out.strip().splitlines()[-1][:80] if out.strip() else "no answer")
    r.sample(f"after the SoftAP on channel {ch} at {dist} m")
    if not measure:
        return None, None
    check(f"{dist} m, channel {ch}: the SoftAP seen on {MHZ[ch]} MHz in at least half the scans, on no other",
          len(ap) >= SCANS / 2 and not other, f"{len(ap)}/{SCANS} scans, {other} entries elsewhere, home router "
          f"{len(home)}/{SCANS}")
    log(f"{dist} m ch {ch}: SoftAP {fmt(med(ap))} dBm ({len(ap)}), home router {fmt(med(home))} dBm ({len(home)})")
    return med(ap), med(home)


def wifi_part(dist, last=False):
    """steps 1-4 at one distance, on the main firmware. last: this boot of the main firmware runs to the end of the
    test, so its SoftAP cycles are the leak test (step 7): the window starts here and the measured runs are filled up
    to LEAK_CYCLES with on / off cycles without scans (the 1 m runs are on another boot: sampled, not judged)"""
    if last:
        r.leak_from = len(r.samples)
        r.sample(f"before the SoftAP cycles at {dist} m")
    board = checkin(dist)
    runs = []                                # (channel, SoftAP median, home median) in the order run
    if have["wifi ap"] is not False:
        for ch in WIFI_CH:
            got = ap_run(ch, dist)
            if got is None:
                break
            ref = runs[0][2] if runs else got[1]
            if None not in (ref, got[1]) and abs(got[1] - ref) > DRIFT_DB:
                log(f"{dist} m ch {ch}: the home router moved {got[1] - ref:+.1f} dB at the phone: the run is void, "
                    "once more")
                got = ap_run(ch, dist)
                if got is None:
                    break
            runs.append((ch,) + got)
        if last and have["wifi ap"]:
            cycles = len([s for s in r.samples[r.leak_from:] if s["label"].startswith("after the SoftAP")])
            for _ in range(LEAK_CYCLES - cycles):
                if ap_run(6, dist, measure=False) is None:
                    break
    home = [h for _, _, h in runs if h is not None]
    if not runs:                             # no SoftAP runs: the phone's reading of the home router on its own
        _, hs, _ = scans()
        home = [med(hs)] if hs else []
    phone = med(home)
    rx[dist] = (board, phone)
    check(f"{dist} m: board and phone both read the home router", board is not None and phone is not None,
          f"board {board} dBm, phone {fmt(phone)} dBm" + (f", board - phone {board - phone:+.0f} dB"
                                                          if None not in (board, phone) else ""))
    if not runs:
        return
    drift[dist] = [h for _, _, h in runs]
    ok_drift = len(home) == len(runs) and max(home) - min(home) <= DRIFT_DB
    check(f"{dist} m: the phone's drift (home router) within {DRIFT_DB} dB between the runs", ok_drift,
          " / ".join(fmt(h) for _, _, h in runs) + " dBm")
    by = {}
    for ch, a, h in runs:
        by.setdefault(ch, (a, h))            # channel 6: the first run is the reference, the repeat shows the drift
    six = by.get(6)
    again = runs[-1][1] if len(runs) == len(WIFI_CH) else None
    diff = {}
    for ch in (1, 13):
        if ch in by and six and None not in by[ch] + six:
            diff[ch] = (by[ch][0] - six[0]) - (by[ch][1] - six[1])
    wifi[dist] = (by, diff, again)
    for ch in (1, 13):
        check(f"{dist} m: Wi-Fi channel {ch} within {FLAT_DB} dB of channel 6 (corrected by the home router)",
              ch in diff and abs(diff[ch]) <= FLAT_DB, f"{diff[ch]:+.1f} dB" if ch in diff else "not measured")


def ble_scans():
    got = []
    for _ in range(SCANS):
        res = op("scan", secs=BLE_SCAN_S)
        if res.get("found") and res.get("name") == dev:
            got.append(int(res["rssi"]))
    return got


def ble_part(dist):
    """step 5 at one distance, on the setup firmware held on USB power (advertising every 100 ms)"""
    if have["ble chan"] is False:
        return
    by, found, again = {}, 0, None
    for n, ch in enumerate(BLE_CH):
        out = plain(bl(f"ble chan {ch}", 3, r"ble: chan[^\n]*\n|not found"))
        if not re.search(rf"ble: chan {ch}\b", out):
            missing("ble chan", out)
            return
        have["ble chan"] = True
        got = ble_scans()
        found += len(got)
        by.setdefault(ch, med(got))          # 38: the first run is the reference
        if n == len(BLE_CH) - 1:
            again = med(got)
        log(f"{dist} m BLE channel {ch}: {fmt(med(got))} dBm, found in {len(got)}/{SCANS} scans")
    diff = {ch: by[ch] - by[38] for ch in (37, 39) if None not in (by.get(ch), by.get(38))}
    ble[dist] = (by, diff, again, found)
    check(f"{dist} m: every BLE scan finds the board", found == SCANS * len(BLE_CH), f"{found}/{SCANS * len(BLE_CH)}")
    for ch in (37, 39):
        check(f"{dist} m: BLE channel {ch} within {FLAT_DB} dB of 38", ch in diff and abs(diff[ch]) <= FLAT_DB,
              f"{diff[ch]:+.1f} dB" if ch in diff else "not measured")


def ble_all():
    """the advertising on every channel again (the reset at a firmware switch does it too)"""
    if have["ble chan"]:
        out = plain(bl("ble chan all", 3, r"ble: chan[^\n]*\n|not found"))
        check("`ble chan all`: every advertising channel again", re.search(r"ble: chan all\b", out) is not None,
              out.strip().splitlines()[-1][:80] if out.strip() else "no answer")


def moved_away(base):
    """the hand step's own detection: three BLE scans in a row at least MOVE_DB under the 1 m level"""
    last = []

    def detect():
        res = op("scan", secs=BLE_SCAN_S)
        if not (res.get("found") and res.get("name") == dev):
            return None
        last.append(int(res["rssi"]))
        return len(last) >= 3 and all(v <= base - MOVE_DB for v in last[-3:]) and last[-1]
    return detect


ssid, psk = wifi_credentials()
home_ssid = ssid
if not os.path.exists(BL_PORT) or firmware() != "main" or creds() != want(ssid, psk):
    r.obstacle("needs the main firmware on the bench console with the bench network stored (the suite's start state)")
    r.finish("not run: not the main firmware with the bench network.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
ap_ssid = f"FEEDER-TEST-{dev}"
try:
    log("START: the phone stands 1 m from the board, line of sight, the same height (README Setup)")
    r.sample("start")

    # 1, 3, 4 at 1 m: the main firmware
    wifi_part(1)

    # 5 at 1 m: the setup firmware, held (no user: its check-ins get 410), on USB power
    t = hold_setup(dev)
    check("the setup firmware for the BLE part", t is not None, f"{t:.0f} s" if t is not None else str(firmware()),
          stop=True)
    ble_part(1)
    ble_all()

    # the one hand step: the phone to 5 m, seen by the board's BLE RSSI at the phone
    near = [res["rssi"] for res in (op("scan", secs=BLE_SCAN_S) for _ in range(3))
            if res.get("found") and res.get("name") == dev]
    base = med(near)
    check("1 m: the board's advertising level at the phone before the move", base is not None, f"{fmt(base)} dBm",
          stop=True)
    far = r.hand("move the phone on its stand to 5 m from the board, same height, same orientation, line of sight, "
                 "then step out of the line", moved_away(base), HAND_S)
    check(f"the phone moved to 5 m (the board's BLE level fell at least {MOVE_DB} dB)", far is not None,
          f"{fmt(base)} -> {far} dBm" if far else f"not seen within {HAND_S} s", stop=True)

    # 5 at 5 m, then 2, 3, 4 at 5 m on the main firmware
    ble_part(5)
    ble_all()
    t = release_setup(dev)
    check("the main firmware for the Wi-Fi part at 5 m", t is not None, f"{t:.0f} s" if t is not None else
          str(firmware()), stop=True)
    wifi_part(5, last=True)
except Stop as e:
    log("stopped at:", e)
except Exception as e:                      # noqa: BLE001 - the run's verdict and the restore still happen
    traceback.print_exc()
    check("the run ended early on an error", False, repr(e)[:200])
finally:
    # 6. the bench as found: the SoftAP off, every advertising channel, this phone a user, the main firmware, a
    #    check-in that passes
    fw = firmware()
    if fw == "main" and state["ap_on"]:
        bl("wifi ap 6 1", STATION_S, r"wifi: station again|not found")
    if fw == "setup" and have["ble chan"]:
        bl("ble chan all", 3, r"ble: chan[^\n]*\n|not found")
    t = release_setup(dev)
    out = plain(bl("presence now", CHECKIN_S, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found"))
    m = re.search(r"\[WIFI_CHK\] check of [^\n]*state 0x([0-9a-f]+)", out)
    check("end: the main firmware, the station checks in", t is not None and m is not None
          and int(m.group(1), 16) == 0x03, f"{firmware()}, " + (f"state 0x{m.group(1)}" if m else "no check-in"))
    r.tcp_check("the check-in at the end")

for dist in (1, 5):
    if dist in wifi:
        by, diff, again = wifi[dist]
        r.set(rf"^Wi-Fi TX at the phone.*at {dist} m",
              f"ch 1 / 6 / 13: {fmt(by.get(1, (None,))[0])} / {fmt(by.get(6, (None,))[0])} / "
              f"{fmt(by.get(13, (None,))[0])} dBm (median of {SCANS} scans), ch 6 again {fmt(again)} dBm; ch 1 - ch 6 "
              + (f"{diff[1]:+.1f}" if 1 in diff else "-") + " dB, ch 13 - ch 6 "
              + (f"{diff[13]:+.1f}" if 13 in diff else "-") + f" dB, corrected by the home router ({r.date})")
if drift:
    r.set("^The phone's drift", "; ".join(f"{d} m: " + " / ".join(fmt(h) for h in drift[d]) + " dBm" for d in drift)
          + f" (runs ch {', '.join(str(c) for c in WIFI_CH)}) ({r.date})")
if len(rx) == 2 and all(None not in v for v in rx.values()):
    r.set("^Wi-Fi RX", " / ".join(f"{d} m: board {rx[d][0]} dBm, phone {rx[d][1]:.0f} dBm, board - phone "
                                  f"{rx[d][0] - rx[d][1]:+.0f} dB" for d in (1, 5)) + f" ({r.date})")
if len(ble) == 2:
    r.set("^BLE at the phone", " / ".join(
        f"{d} m: ch 37 / 38 / 39 {fmt(ble[d][0].get(37))} / {fmt(ble[d][0].get(38))} / {fmt(ble[d][0].get(39))} dBm, "
        f"38 again {fmt(ble[d][2])}; 37 - 38 " + (f"{ble[d][1][37]:+.1f}" if 37 in ble[d][1] else "-")
        + " dB, 39 - 38 " + (f"{ble[d][1][39]:+.1f}" if 39 in ble[d][1] else "-")
        + f" dB; found {ble[d][3]}/{SCANS * len(BLE_CH)}" for d in (1, 5)) + f" ({r.date})")
if state["join_ms"]:
    s_, j_, d_ = state["join_ms"]
    tot = (s_ + j_ + d_) / 1000
    r.set("speed", f"scan {s_} + join {j_} + DHCP {d_} ms = {tot:.2f} s against the top {TOP_JOIN_S} s: "
                   f"{100 * TOP_JOIN_S / tot:.0f} % of the top's speed ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""test110: more than one Feeder. One device ID on every channel (the board's USB serial
number, the BLE advertisement the app read, its check-ins); the board checks in at the server after a setup; the app
lists it from the server and shows it online; a second Feeder (an ID no board has, checked in from here over mTLS with
its own test certificate) shows online, then offline when it stops; deleted from the phone; the board itself deleted:
the server answers its check-in 410 and it goes back to the setup firmware; set up again. The board's check-in
interval is set short for the run and put back. USB-C 1 on the bench, the phone on adb, unlocked.
    tests/test110-multi-device/run.py
"""
import fcntl
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from phone import (PKG, adb, applog, as_board, board_id, creds, device, firmware, hold_setup, intervals, op,   # noqa: E402
                   phone_boards, only_boards, ready, register, to_firmware, unregister, want)

CHECKIN_S = 5                       # for the run (the firmware's minimum); the bench default is 60
SETUP_S = 30                        # one setup's bound: 2-3x the 10 s target (the user-facing limit is 15 s)
SECOND = "02" + os.urandom(5).hex().upper()   # an ID no board has (locally administered MAC), new each run

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test110: another run.py is running")

r = Run(__file__)
checks = []
ssid, psk = wifi_credentials()


def check(name, ok, detail=""):
    detail = str(detail).replace(f'"{ssid}"', '"<network>"') if ssid else detail   # the network name never in a log
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def app_mine(what="app opened"):
    """the app reopened: its presence lines from logcat ("mine <id>: <line>"), per ID, polled until every Feeder in its
    list (the server's for this phone) has one; each line then ends with its row as drawn (" | wifi 0|1 name <id> ·
    <SSID>": online is the row's Wi-Fi icon and the network its name since the status holds only the three times,
    user 2026-11-26); app opened -> the list shown is user-facing (r.user_step, 15 s)"""
    listed = set(phone_boards())
    adb("logcat", "-c")
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")
    t0, lines, done = time.time(), {}, None
    while time.time() - t0 < 15:
        lines = dict(re.findall(r"mine ([0-9A-F]{12}): (.*)", applog()))
        if listed <= set(lines):
            done = time.time() - t0
            break
        time.sleep(0.3)
    r.user_step(f"{what}: the list with every Feeder's line", done)
    rows = {}
    for i, w, name in re.findall(r"row ([0-9A-F]{12}) wifi (\d) red \d bat -?\d+ chg \d name ([^\n]*)", applog()):
        rows[i] = f" | wifi {w} name {name.strip()}"            # the last redraw of each row
    return {i: line + rows.get(i, "") for i, line in lines.items()}


def app_setup(what):
    """one setup through the app (Setup lists new boards only); (last help text, seconds, the op's result); app opened -> its result
    under 15 s (r.user_step)"""
    res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=SETUP_S)
    helps = res.get("help", [])
    last = helps[-1]["help"] if helps else res.get("error", "no help text")
    secs = res.get("ms_end", 0) / 1000
    r.user_step(f"{what}: app opened -> result", secs if secs else None)
    return last, secs, res


def timed_op(what, name, **kw):
    """a BleOp call a person waits for (a delete); its wall time (the instrumentation's ~2-3 s start included) under
    15 s (r.user_step)"""
    t0 = time.time()
    res = op(name, **kw)
    r.user_step(what, time.time() - t0)
    return res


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
check("the board has a device ID (its USB serial number)", re.fullmatch(r"[0-9A-F]{12}", dev or "") is not None, dev)
try:
    intervals(dev, checkin=CHECKIN_S)
    # starting state: no boards on this phone (Setup lists new devices only); with no user left the main firmware's
    # next check-in gets 410 and it goes to the setup firmware, which advertises
    only_boards()
    users = device(dev).get("phones", -1)
    if users:
        r.obstacle(f"the board has {users} other user(s) at the server: remove them (phones.json on the Pi)")
        r.finish(f"not run: the board has {users} other user(s) at the server.", False)
        sys.exit(1)
    # the 410 at the check-in asked now (`presence now`, resent by to_firmware while the main firmware answers)
    t = to_firmware("setup", "presence now", secs=20)
    check("no user: the setup firmware (410)", t is not None, f"{t:.1f} s" if t else str(firmware()))
    adb("logcat", "-c")
    last, setup_s, res = app_setup("setup")
    check("setup Done", last.startswith("Done."), f"{setup_s:.1f} s")
    logcat = applog()
    system = adb("logcat", "-d")
    check("pairing: the app entered the PIN, no PIN prompt on the phone", "pairing PIN entered by the app" in logcat
          and "bluetooth.BluetoothPairingDialog" not in system,
          f"dialog started {system.count('cmp=com.android.settings/.bluetooth.BluetoothPairingDialog')}x")
    found = re.findall(r"found \S+ id ([0-9A-F]{12}|none)", logcat)
    check("BLE advertisement = the device ID", dev in found, str(found))
    check("no boards: the app opened on the setup screen", not res.get("status_screen"), str(res.get("status_screen")))
    prefs = adb("shell", "run-as", PKG, "ls", "shared_prefs")
    check("the app stores no list (the server's)", "devices.xml" not in prefs, prefs.strip() or "no prefs")
    check("the server lists the board for this phone, by its serial", dev in phone_boards(), str(phone_boards()))

    # 2. the board checks in at the server: online after the setup, from the main firmware
    t0 = time.time()
    back = to_firmware("main", secs=20)     # the switch + the main firmware's start: ~5-6 s
    online = False
    while time.time() - t0 < 30 and not online:   # its first check-in follows at once
        online = device(dev).get("online", False)
        if not online:
            time.sleep(0.3)
    online_s = time.time() - t0
    check("server: the board online after the setup, the main firmware", online and back is not None,
          f"{online_s:.0f} s, main after {back:.0f} s" if back else f"{online_s:.0f} s, no main firmware")
    r.set(r"^Setup Done -> online", f"{online_s:.1f} s, main firmware after {back:.1f} s" if back else None)
    out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("the main firmware: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
    r.tcp_check("the main firmware's check-in")

    # 3. the app shows it online, with its network
    lines = app_mine()
    check("app: the board listed and online", "wifi 1" in lines.get(dev, ""), lines.get(dev))
    check("app: the board's network shown (the SSID from its check-in)", f'· {ssid}' in lines.get(dev, ""),
          lines.get(dev))

    # 4. a second Feeder: listed, online while it checks in, offline when it stops
    adb("shell", "am", "force-stop", PKG)
    register(SECOND)
    lines = app_mine()
    check("app: second Feeder listed, not seen yet", "Last check-in: none yet" in lines.get(SECOND, ""), lines.get(SECOND))
    intervals(SECOND, checkin=CHECKIN_S)    # before its check-in: the answer tells it
    as_board(SECOND, f"/v1/poll?id={SECOND}", b"ssid=t111-second&main=none")
    lines = app_mine()
    check("app: second Feeder online after its check-in", "wifi 1" in lines.get(SECOND, ""), lines.get(SECOND))
    check("app: second Feeder's network shown", '· t111-second' in lines.get(SECOND, ""), lines.get(SECOND))
    check("app: the board still online next to it", "wifi 1" in lines.get(dev, ""), lines.get(dev))
    t0 = time.time()                                            # three check-ins missed: the server says offline
    while time.time() - t0 < 3 * CHECKIN_S + 15 and device(SECOND).get("online", True):   # the server's timer:
        time.sleep(0.3)                                                                      # no trigger exists
    lines = app_mine()
    check("app: second Feeder offline when it stopped", "wifi 0" in lines.get(SECOND, ""), lines.get(SECOND))
    check("app: the board online throughout", "wifi 1" in lines.get(dev, ""), lines.get(dev))

    # 5. deleted from the phone: gone from the list, the board untouched
    res = timed_op("delete the second Feeder", "delete", id=SECOND, secs=10)
    lines = app_mine()
    check("app: second Feeder deleted", res.get("confirmed") and SECOND not in lines, str(sorted(lines)))
    check("app: the board still listed after the delete", "wifi 1" in lines.get(dev, ""), lines.get(dev))

    # 6. the board itself deleted: the delete reaches the server first; it stays out after a reopen; with no phone
    #    left the server answers its check-in 410 and it goes back to the setup firmware
    n = device(dev).get("phones")
    check("server: this phone registered as a user (when it was issued the PIN)", isinstance(n, int) and n >= 1, str(n))
    adb("logcat", "-c")
    res = timed_op("delete the board", "delete", id=dev, secs=10)
    check("server: the delete reached it first, no user left", device(dev).get("phones") == 0,
          str(device(dev).get("phones")))
    check("app: the board deleted", bool(res.get("confirmed")) and f"deleted {dev}" in applog(), str(res))
    lines = app_mine()
    check("app: a deleted board stays out, also after a reopen", dev not in lines and dev not in phone_boards(),
          str(sorted(lines)))
    # its own next check-in (every 5 s) gets the 410: no trigger here, it must happen by itself
    t = to_firmware("setup", secs=3 * CHECKIN_S + 10)
    check("no user left: the board back in the setup firmware by itself (410)", t is not None,
          f"{t:.0f} s after the delete" if t else str(firmware()))
    if t is not None:                          # set up again from the app: the bench as it was (the main firmware)
        app_setup("set up again")
        check("set up again after it: the main firmware", to_firmware("main", secs=20) is not None, str(firmware()))
    r.sample("after the checks")
    r.set("speed", f"app opened -> Done {setup_s:.1f} s = {100 * setup_s / 15:.0f} % of the 15 s user limit (target "
                   f"10 s) ({r.date})")
finally:
    intervals(dev)
    unregister(SECOND)                         # the fake Feeder off this phone, whatever failed
    register(dev)                              # the bench as found: this phone a user, the main firmware, the network
    if firmware() != "main" or creds() != want(ssid, psk):
        hold_setup(dev)
        app_setup("restore")
        to_firmware("main", secs=20)
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))

summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

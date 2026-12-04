#!/usr/bin/env python3
"""test019: the phone sees the board's USB device and talks to its setup port (DESIGN.md 3.4a: USB-C 1 is the BL616's
own USB, a composite device ffff:fee0, serial = the device ID, CDC port 0 the shell, port 1 the setup lines). First
from the bench PC (the device, both ports, `ID`, nothing of the setup lines on port 0), then the relay box moves
USB-C 1 to the phone: the phone lists the device, the plug opens the app, which reads the ID over port 1; 200 `ID`
round trips by the app's driver (BleOp op usb); 8 pulls and replugs, each through the bench (the board has no console
on the phone: its heap and its event log are read there); the main firmware's device at the end. The setup firmware is
held with no network stored (phone.hold_setup + `provision erase`: with one stored every plug starts a check-in, and a
pull during it puts the sleep off until it ends); the bench network is set again from the app at step 6.
    tests/test019-phone-usb-link/run.py
"""
import fcntl
import glob
import os
import re
import statistics
import sys
import time
import traceback
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, SETUP_PORT, Console, cmd, log, openp, wifi_credentials   # noqa: E402
import cable   # noqa: E402
from cable import hand, relay, usb_seen   # noqa: E402
from phone import (PKG, adb, applog, board_id, board_pin, creds, erase, firmware, hold_setup,   # noqa: E402
                   only_boards, op, ready, register, screen_xml, to_firmware, version, want)

VID, PID = 0xFFFF, 0xFEE0           # firmware/bl616_common/usb_console2.c; the phone prints them in decimal
ROUND_TRIPS = 200
REPLUGS = 8                         # the leak verdict's minimum (mem_leak.py)
# USB-C 1 out this long at each pull: the setup firmware reads the pull once a second and sleeps 1 s after its
# advertising restart (setup_sleep.c usb_plug_task)
PULL_MS = 3000
LIST_S = 10                         # relay switch -> the phone lists the device: ~1.5-3 s expected (wake, attach)
APP_S = 15                          # the plug -> the app open with the ID: user-facing
ANSWER_MS = 2000                    # port 1 answers within this of the driver opening the link
CONSOLE_S = 15                      # USB-C 1 back on the bench -> the console's plug edge: ~3-5 s through the VM
CHECKIN_S = 30                      # one check-in (join, DHCP, the server's answer): ~10 s expected
SETUP_S = 30                        # the setup from the app over Bluetooth (the restore): 2-3x its 10 s target
MARKER = "t019-marker".encode().hex()   # sent as an SSID on port 1 before PIN: must never show on port 0

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test019: another run.py is running")

r = Run(__file__)
checks, times = [], {}


class Stop(Exception):
    """a step failed: the later steps depend on it"""


def check(name, ok, detail="", stop=False):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)
    if stop and not ok:
        raise Stop(name)


def plain(s):
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def pc_usb():
    """the board's USB device as the bench PC sees it (sysfs, what lsusb prints): (serial, ACM ports); (None, 0)
    when ffff:fee0 is not there"""
    for d in glob.glob("/sys/bus/usb/devices/*"):
        try:
            if (open(d + "/idVendor").read().strip(), open(d + "/idProduct").read().strip()) != ("ffff", "fee0"):
                continue
            return open(d + "/serial").read().strip(), len(glob.glob(d + "/*:*/tty/ttyACM*"))
        except OSError:
            continue
    return None, 0


def port1(lines, secs=2):
    """lines sent one by one on the setup port from the bench PC (/dev/feeder-setup, opened raw), each one's answer
    line ("" when none in secs). A line with a PIN is never logged by the callers: only the answers are"""
    fd = openp(SETUP_PORT)
    try:
        return [next((a.strip() for a in cmd(fd, ln, secs, r"\n").splitlines() if a.strip()), "") for ln in lines]
    finally:
        os.close(fd)


def phone_usb():
    """the phone's USB state (`dumpsys usb`): (the board's device listed by the host manager, power_role, data_role)"""
    out = adb("shell", "dumpsys", "usb", secs=15)
    host = out.split("host_manager=", 1)[-1].split("port_manager=", 1)[0]
    listed = f"vendor_id={VID}" in host and f"product_id={PID}" in host
    status = out.split("port_manager=", 1)[-1]
    p = re.search(r"power_role=([\w-]+)", status)
    d = re.search(r"data_role=([\w-]+)", status)
    return listed, p.group(1) if p else "?", d.group(1) if d else "?"


def listed_in(t0, secs=LIST_S):
    """seconds from t0 until the phone lists the board's device, None if not within secs of it"""
    while time.time() - t0 < secs:
        if phone_usb()[0]:
            return time.time() - t0
        time.sleep(0.1)
    return None


def usb_screen():
    """the app, opened by the plug, on its setup screen with the board answering on the cable: `screen setup` and
    `usb board <id> creds <0|1>` in its log (MainActivity); (id, creds) or None"""
    text = applog()
    m = re.search(r"usb board (\w+) creds (\d)", text)
    return m.groups() if m and "screen setup" in text else None


def usb_dialog():
    """Android's USB dialog for the app (open it for this device / allow access): 'always' ticked, OK; True if one
    was answered. By resource id and class only: the phone's UI is not English"""
    xml = screen_xml()
    if not re.search(r'resource-id="android:id/(sec_)?alwaysUse"', xml) \
            or 'resource-id="android:id/button1"' not in xml:
        return False
    ok = None
    for node in re.findall(r"<node [^>]*>", xml):
        if 'class="android.widget.CheckBox"' in node and 'checked="false"' in node:
            tap(node)
        if 'resource-id="android:id/button1"' in node:
            ok = node
    if ok:
        tap(ok)
    return ok is not None


def tap(node):
    x1, y1, x2, y2 = map(int, re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node).groups())
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2), secs=15)


def id_fields(line, image):
    """`ID <id> <stored 0|1> <battery mV, -1 none> <USB power 0|1> setup|main` (setup_port.c) of this board and
    image: (stored, mV, power) or None"""
    m = re.fullmatch(rf"ID {dev} ([01]) (-?\d+) ([01]) {image}", line or "")
    return tuple(int(x) for x in m.groups()) if m else None


def slept_at_last_pull():
    """the setup firmware's event log after its last `usb unplugged`: the sleep began before the plug that woke it
    (evlog.c: `usb unplugged`, `sleep begins`, `usb plugged`)"""
    text = plain(bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
    parts = re.split(r" usb +unplugged", text)
    return len(parts) > 1 and bool(re.search(r" sleep +begins[\s\S]* usb +plugged", parts[-1]))


def leak_window_end(what):
    """the harness's leak window (Run.leak_from) has a start and no end: the samples that follow are the main
    firmware's (another heap) and would be judged with these. The verdict is taken here, over the repeated phase
    alone (Run.derived keeps a leak for finish()), and the window closed"""
    d = r.derived()
    if len(r.samples) - r.leak_from >= 8 and d.get("memory"):
        r.set("memory", d["memory"] + f"; the heap and the verdict are the setup firmware's over {what}")
    r.leak_from = len(r.samples) + 10 ** 6


def restore():
    """the bench as the suite expects it: the bench network (set again from the app over Bluetooth, the board on the
    bench in its setup firmware), this phone a user, the main firmware; seconds, None when it did not get there"""
    t0 = time.time()
    if creds() != want(ssid, psk):
        hold_setup(dev)
        only_boards()
        res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=SETUP_S)
        r.user_step("restore: the setup from the app (open -> Done)", res.get("ms_end", 0) / 1000 or None)
    register(dev)
    t = to_firmware("main", "switch_to_main now", secs=CHECKIN_S)
    return None if t is None else time.time() - t0


if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup"):
    r.obstacle(f"the product pair is needed on the bench console (the board runs {firmware()})")
    r.finish("not run: not the product pair on the console.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
ssid, psk = wifi_credentials()
try:
    try:
        pin = board_pin()                   # the board's PIN as the app gets it: never logged
    except OSError:
        pin = ""
    wrong = "000000" if pin != "000000" else "000001"

    # the setup firmware held on USB power with no network stored, the phone's list empty: the plug opens the app
    # on Setup with this board new, and no plug starts a check-in
    t = hold_setup(dev)
    check("the setup firmware on the bench", t is not None, f"{t:.0f} s" if t is not None else str(firmware()),
          stop=True)
    only_boards()
    check("no network stored", erase() and creds() == (None, None) and firmware() == "setup", str(firmware()),
          stop=True)
    r.sample("setup firmware on the bench")

    # 1. from the bench PC: the device, its two ports, the shell on port 0, ID on port 1, nothing of port 1 on port 0
    serial, acm = pc_usb()
    check("PC: USB ffff:fee0 with the device ID as its serial, two ACM ports", serial == dev and acm == 2,
          f"serial {serial}, {acm} ACM ports")
    v = version()
    check("PC: port 0 answers the shell (`version`)", v is not None and v[0] == "setup", str(v))
    check("PC: /dev/feeder-setup is there (udev, port 1)", os.path.exists(SETUP_PORT), SETUP_PORT, stop=True)
    line = port1(["ID"])[0]
    got = id_fields(line, "setup")
    check("PC: port 1 answers `ID <id> 0 <mV> 1 setup`",
          got is not None and got[0] == 0 and got[2] == 1 and (got[1] == -1 or 2500 <= got[1] <= 4500), repr(line))
    con = Console(BL_PORT)                  # port 0 kept while port 1 gets a setup line and a wrong PIN
    con.start()
    ans = port1([f"SSID {MARKER}", f"PIN {wrong}"])
    seen = con.wait(r"usb_setup: wrong PIN", 3)     # the firmware's own note of it: the listener was reading
    con.stop = True
    con.join(2)
    check("PC: a setup line before PIN is refused, a wrong PIN too", ans == ["ERR AUTH", "ERR PIN"], str(ans))
    check("PC: port 0 names the wrong PIN's try, carries neither the line nor the PIN",
          seen is not None and MARKER not in con.text and wrong not in con.text,
          "no `usb_setup: wrong PIN` line on port 0" if seen is None else f"{len(con.text)} B read on port 0")

    # 2. the plug from the phone: the relay box moves USB-C 1, the phone lists the device
    adb("shell", "am", "force-stop", PKG, secs=15)
    adb("logcat", "-c", secs=15)
    t_plug = hand("USB-C 1 from the bench PC to the phone", "phone")
    check("the relay box moved USB-C 1 to the phone", t_plug is not None, stop=True)
    t_list = listed_in(t_plug)
    check(f"the phone lists ffff:fee0 within {LIST_S} s of the relay switch", t_list is not None,
          f"{t_list:.2f} s" if t_list is not None else "not listed", stop=True)
    lists = [t_list]
    _, power, data = phone_usb()
    check("the phone is the USB host and powers the board", data == "host" and power == "source",
          f"power_role {power}, data_role {data}")

    # 3. the app opens by itself and reads the ID over port 1; at most one Android dialog
    shown, dialogs, screen = None, 0, None
    while time.time() - t_plug < APP_S:
        if shown is None:
            screen = usb_screen()
            if screen:
                shown = time.time() - t_plug
        if usb_dialog():
            dialogs += 1
            log("phone: the USB dialog answered 'always'")
        if shown is not None and time.time() - t_plug > shown + 1:   # a dialog comes with the screen, not later
            break
        time.sleep(0.3)
    check("the plug opens the app's Setup, the ID read over port 1", screen == (dev, "0"),
          f"{screen} {shown:.2f} s after the plug" if shown is not None else f"not within {APP_S} s")
    r.user_step("the plug -> the app open with the board's ID", shown)
    check("at most one Android dialog on the plug", dialogs <= 1, f"{dialogs}")
    if dialogs:
        r.notes.append(f"Android's USB dialog answered {dialogs} time(s) ('always' ticked: not again on this phone)")
    times["app"] = shown

    # 4. 200 ID round trips from the app's driver over port 1 (am instrument restarts the app: the port is free)
    res = op("usb", count=ROUND_TRIPS, secs=10)
    got = id_fields(res.get("id_line"), "setup")
    check(f"{ROUND_TRIPS} ID round trips: every one answered", res.get("up") and res.get("answered") == ROUND_TRIPS
          and res.get("lost") == 0, f"answered {res.get('answered')}, lost {res.get('lost')}, "
          f"{res.get('error') or 'link up ' + str(res.get('ms_up')) + ' ms'}")
    check("the driver's ID answer: this board, the setup firmware, no network, on USB power",
          got is not None and got[0] == 0 and got[2] == 1, repr(res.get("id_line")))
    if res.get("ms_median") is not None:
        times["rtt"] = (res["ms_median"], res["ms_max"])

    # 5. pull and replug REPLUGS times. Each pull: USB-C 1 out for PULL_MS (the wait is the relay box's own, between
    #    its two switches: on the cell the board has no console and nothing tells its sleep at that moment), then on
    #    the bench, where the event log shows the sleep and the heap is sampled; then to the phone again
    r.leak_from = len(r.samples)
    slept = relisted = answered = 0
    answers = []
    for i in range(REPLUGS):
        if not relay([{1, 2, 4}, set()], [PULL_MS]):
            check(f"replug {i + 1}: the relay box pulled USB-C 1", False, "no answer from the relay box")
            break
        gone = not phone_usb()[0]
        t = usb_seen(True, CONSOLE_S)
        ok = t is not None and slept_at_last_pull()
        slept += ok
        r.sample(f"replug {i + 1} (on the bench)")
        t_plug = hand(f"replug {i + 1}: USB-C 1 to the phone", "phone")
        t_list = listed_in(t_plug) if t_plug else None
        relisted += gone and t_list is not None
        res = op("usb", count=1, secs=5) if t_list is not None else {}
        ms = res.get("ms_up", 0) + res.get("ms_max", 0) if res.get("answered") == 1 else None
        answered += ms is not None and ms <= ANSWER_MS
        if t_list is not None:
            lists.append(t_list)
        if ms is not None:
            answers.append(ms)
        log(f"replug {i + 1}: gone from the phone {gone}, console {t if t is None else round(t, 1)} s, slept {ok}, "
            f"listed {t_list if t_list is None else round(t_list, 2)} s, port 1 {ms} ms")
    check(f"{REPLUGS} pulls: the device leaves the phone's list and is listed again every time", relisted == REPLUGS,
          f"{relisted}/{REPLUGS}")
    check(f"{REPLUGS} replugs: port 1 answers within {ANSWER_MS} ms of the driver opening the link",
          answered == REPLUGS, f"{answered}/{REPLUGS}" + (f", {min(answers)}-{max(answers)} ms" if answers else ""))
    check(f"{REPLUGS} pulls: asleep after each (evlog: sleep begins before the plug)", slept == REPLUGS,
          f"{slept}/{REPLUGS}")
    leak_window_end(f"the {REPLUGS} replugs")
    times["list"] = lists

    # 7. back to the bench PC (before step 6: the main firmware's port is read from the PC)
    back = hand("USB-C 1 from the phone back to the bench PC", "bench")
    t = usb_seen(True, CONSOLE_S) if back else None
    check("USB-C 1 back on the bench: the console's plug edge", t is not None, f"{t:.1f} s" if t is not None else "",
          stop=True)
    check("after the replugs: still the setup firmware, nothing stored", firmware() == "setup" and
          creds() == (None, None), str(firmware()))

    # 6. the main firmware's device: the same ID, `ID ... main`, nothing but ID and SETUP. The bench network first
    #    (the setup from the app over Bluetooth: the board is on the bench again)
    t = restore()
    check("the bench network set again, the main firmware", t is not None and creds() == want(ssid, psk),
          f"{t:.0f} s" if t is not None else str(firmware()), stop=True)
    serial, acm = pc_usb()
    line = port1(["ID"])[0]
    got = id_fields(line, "main")
    check("main: the same USB serial, port 1 answers `ID <id> 1 <mV> 1 main`", serial == dev and acm == 2 and
          got is not None and got[0] == 1 and got[2] == 1, f"serial {serial}, {acm} ACM ports, {line!r}")
    ans = port1([f"SSID {MARKER}"])
    check("main: a setup line before PIN is refused", ans == ["ERR AUTH"], str(ans))
    if pin:
        ans = port1([f"PIN {pin}", f"SSID {MARKER}", "STATUS", "COMMIT 2 1"])
        check("main: after PIN nothing but ID and SETUP (the setup's lines get ERR CMD)",
              ans == ["OK", "ERR CMD", "ERR CMD", "ERR CMD"], str(ans))
    else:
        check("main: after PIN nothing but ID and SETUP", False, "no PIN from the server for this board")
    # a reset ends the PC's authenticated session on port 1 (a session is one USB configuration) and times the boot
    t = r.reboot()
    check("main: back after the reset", t is not None and firmware() == "main", str(firmware()))
    out = bl("presence now", CHECKIN_S / 2, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("main: a check-in now ends", "[WIFI_CHK]" in out, plain(out).strip()[-80:])
    r.tcp_check("the main firmware's check-in")
except Stop as e:
    log("stopped at:", e)
except Exception as e:                      # noqa: BLE001 - the run's verdict and the restore still happen
    traceback.print_exc()
    check("the run ended early on an error", False, repr(e)[:200])
finally:
    # the bench as found: USB-C 1 on the bench, this phone a user, the main firmware with the bench network
    adb("shell", "am", "force-stop", PKG, secs=15)
    if cable.relay_left[0]:
        hand("USB-C 1 back to the bench PC", "bench")
        usb_seen(True, CONSOLE_S)
    t = restore()
    check("end: USB-C 1 on the bench, the bench network, the main firmware", t is not None and firmware() == "main"
          and creds() == want(ssid, psk), str(firmware()))

if times.get("list"):
    ls = times["list"]
    r.set("^Relay switch -> phone lists", f"{statistics.median(ls):.2f} / {max(ls):.2f} s (median / max of {len(ls)} "
                                          f"plugs; wake from PDS, attach) ({r.date})")
if times.get("app") is not None:
    r.set("^Plug -> app opened", f"{times['app']:.2f} s (relay switch -> `usb board <id>` in the app's log) ({r.date})")
    r.set("speed", f"plug -> the app open with the ID {times['app']:.1f} s against the 15 s a person waits (target "
                   f"10 s) = {100 * times['app'] / 15:.0f} % of the budget")
if times.get("rtt"):
    r.set("^ID round trip", f"{times['rtt'][0]} / {times['rtt'][1]} ms over {ROUND_TRIPS} (BleOp op usb) ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

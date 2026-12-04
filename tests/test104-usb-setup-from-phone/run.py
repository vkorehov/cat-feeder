#!/usr/bin/env python3
"""test104: the full setup of a Feeder with no network stored, by the app on the bench phone over a USB-C cable into
USB-C 1 (phone = USB host; DESIGN.md 3.4a). The relay box moves USB-C 1 between the bench PC and the phone (no hands).
USB-C 1 is the board's only console: on the phone its state is read from the app, the phone and the server; what the
board stored and its heap are read at the bench visits in between. The app's own screens do the setup (BleOp `app`:
the cable's board picked first, the Wi-Fi fields, Send); Android's one-time "open the app for this USB device" dialog
is answered "always" from a screen dump. Setup lists new boards only: the board comes off the phone's list before each
setup, and once set up from this phone the cable no longer lists it. Bluetooth stays on (the relay box is switched
over it, and the app's Setup asks to switch it on when it is off): that the cable did the setup is read from the
app's own texts (the cable's help, no pairing). Never prints the network or the PIN.
    tests/test104-usb-setup-from-phone/run.py [--stress]   --stress: 8 failed setups, the heap sampled on the bench
                                                             after each (the leak verdict)
"""
import fcntl
import os
import re
import sys
import threading
import time
import traceback
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, SETUP_PORT, cmd, log, openp, wifi_credentials   # noqa: E402
import cable   # noqa: E402
from cable import hand   # noqa: E402
from appui import http   # noqa: E402
from phone import (PKG, adb, applog, board_id, board_pin, creds, device, erase, firmware, history,   # noqa: E402
                   hold_setup, only_boards, op, phone_boards, ready, register, screen_xml, to_firmware, unregister,
                   utc, want)

STRESS = "--stress" in sys.argv
FAILS = 8 if STRESS else 2          # failed setups (8 = the leak verdict's minimum, mem_leak.py)
APP_S = 15                          # the plug -> the app's Setup with the board: user-facing
SETUP_S = 30                        # one setup through the app: 2-3x its 10 s target (the user-facing limit is 15 s)
AGAIN_S = 45                        # a set-up board set up again: the switch to the setup firmware (~6 s) + a setup
CHECKIN_S = 30                      # Done -> the main firmware's first check-in: the switch + a check-in, ~12-15 s
ALONE_S = 45                        # the pull -> the board ends its check alone, stores, switches, checks in: ~20 s
CONSOLE_S = 20                      # USB-C 1 back on the bench -> a shell that answers: ~3-6 s through the VM
QUIET_S = 15                        # step 10 needs this long without a check-in of the main firmware
GONE = "t104-not-here"              # a network that is not in the air

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test104: another run.py is running")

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


def port1(lines, secs=2):
    """lines sent one by one on the setup port from the bench PC (/dev/feeder-setup, opened raw), each one's answer
    line ("" when none in secs). A line with a PIN is never logged by the callers: only the answers are"""
    fd = openp(SETUP_PORT)
    try:
        return [next((a.strip() for a in cmd(fd, ln, secs, r"\n").splitlines() if a.strip()), "") for ln in lines]
    finally:
        os.close(fd)


def usb_screen():
    """the app on its setup screen with the board answering on the cable: `screen setup` and `usb board <id> creds
    <0|1>` in its log (MainActivity); (id, creds) or None"""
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


def rows(xml):
    """the setup list's rows for the board in a screen dump (a row's text is the serial alone)"""
    return re.findall(rf'<node [^>]*text="{dev}"[^>]*>', xml)


def plug(what, word="phone"):
    """USB-C 1 to the phone by the relay box (already there: out for 2 s and in again, a replug), then the app's log
    polled for its setup screen with the board on the cable, a USB dialog answered; ((id, creds) or None, seconds
    from the plug or None). The app's log is cleared first: the caller leaves the app as the step needs it"""
    adb("logcat", "-c", secs=15)
    t_plug = hand(what, word)
    check(f"{what}: the relay box moved USB-C 1", t_plug is not None, stop=True)
    shown, screen, dialogs = None, None, 0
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
    if dialogs:
        r.notes.append(f"{what}: Android's USB dialog answered {dialogs} time(s) ('always' ticked)")
    return screen, shown


pin_wrong = [False]                     # the board holds the wrong-PIN step's PIN: `finally` puts its own back


def pin_set(value):
    """the board's pairing PIN stored from the console (never logged); the setup port reads it at every PIN line"""
    pin_wrong[0] = True
    out = ""
    for _ in range(3):                      # once more when the Wi-Fi logs drowned the answer
        out = bl(f"provision pin {value}", 3, r"provision: [^\n]*\n|not found") or ""
        if "pairing PIN stored" in out:
            break
    check("the PIN stored on the board", "pairing PIN stored" in out, stop=True)
    pin_wrong[0] = value != board_pin()


def to_bench(what):
    """USB-C 1 back on the bench PC by the relay box, then a shell that answers; the firmware's name"""
    check(f"{what}: the relay box moved USB-C 1 to the bench", hand(what, "bench") is not None, stop=True)
    t0, fw = time.time(), None
    while time.time() - t0 < CONSOLE_S and fw is None:
        fw = firmware() if os.path.exists(BL_PORT) else None
        time.sleep(0.2)
    check(f"{what}: the console answers", fw is not None, f"{fw} after {time.time() - t0:.1f} s", stop=True)
    return fw


def setup(net, key, name, secs=SETUP_S, hold=0, during=None):
    """one setup through the app with the board on the cable: (result, help texts, the app's log, seconds from the
    app opened to its result). during: (text, action): action() once the app's log has text (the pull)"""
    adb("logcat", "-c", secs=15)
    stop, fired = [], []
    if during:
        def watch():
            while not stop:
                if during[0] in applog():
                    fired.append(time.time())
                    during[1]()
                    return
                time.sleep(0.2)
        th = threading.Thread(target=watch, daemon=True)
        th.start()
    res = op("app", ssid=net.encode().hex(), psk=key.encode().hex(), anyway="", secs=secs + hold, hold=hold)
    res["t_end"] = time.time()
    stop.append(1)
    if during:
        th.join(20)
        res["fired"] = bool(fired)
    helps = res.get("help", [])
    texts = [h["help"] for h in helps]
    # the result: Done, else the last text shown (after Done the Feeders screen's note follows)
    at = next((h["ms"] for h in helps if h["help"].startswith("Done.")), helps[-1]["ms"] if helps else None)
    took = at / 1000 if at is not None else None
    r.user_step(f"{name}: app opened -> result", took)
    log("setup", name, f"{took if took is None else round(took, 1)} s", res.get("error", ""),
        " | ".join(t[:70].replace("\n", " ").replace(ssid, "<network>") for t in texts[-4:]))
    return res, texts, applog(), took


def by_cable(texts, app):
    """the cable did it: the cable row's help shown, no pairing asked or done (help_usb_wifi, help_pairing)"""
    return (any("should use (2.4 GHz;" in t for t in texts) and not any("pair with" in t for t in texts)
            and "pairing PIN entered by the app" not in app)


def main_checkin(since, secs=CHECKIN_S):
    """the main firmware's first check-in in the server's history after since (UTC ISO), polled; (the history line,
    seconds waited) or (None, None)"""
    t0 = time.time()
    while time.time() - t0 < secs:
        for s in history(dev, since):
            if s.get("image") == "main":
                return s, time.time() - t0
        time.sleep(0.5)
    return None, None


def quiet_window():
    """step 10 removes this phone as the board's user while the main firmware runs: a check-in in the next seconds
    would get 410 and switch the board by itself (`unused`), not by the app's SETUP. When the server expects one
    within QUIET_S, that check-in is waited for (its `last_seen_s` falling), bounded"""
    d = device(dev)
    due = d.get("next_checkin", 0) - time.time()
    if not 0 < due < QUIET_S:
        return
    t0, last = time.time(), d.get("last_seen_s", -1)
    while time.time() - t0 < due + 10:
        now = device(dev).get("last_seen_s", -1)
        if 0 <= now < last:
            return
        last = max(last, now)
        time.sleep(0.5)


def leak_window_end(what):
    """the harness's leak window (Run.leak_from) has a start and no end: the samples that follow are the main
    firmware's (another heap) and would be judged with these. The verdict is taken here, over the repeated phase
    alone (Run.derived keeps a leak for finish()), and the window closed"""
    d = r.derived()
    if len(r.samples) - r.leak_from >= 8 and d.get("memory"):
        r.set("memory", d["memory"] + f"; the heap and the verdict are the setup firmware's over {what}")
    r.leak_from = len(r.samples) + 10 ** 6


def new_board():
    """on the bench: the setup firmware held (this phone no user), nothing stored, the phone's list empty"""
    t = hold_setup(dev)
    check("a new board: the setup firmware", t is not None, f"{t:.0f} s" if t is not None else str(firmware()),
          stop=True)
    check("a new board: no network stored", erase() and creds() == (None, None) and firmware() == "setup",
          str(firmware()), stop=True)
    only_boards()


ssid, psk = wifi_credentials()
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
try:
    # 1. a board with no network, new to this phone, in its setup firmware
    new_board()
    r.sample("setup firmware, no network (bench)")

    # 4. a wrong PIN: the board's half from the bench PC on the same port, then the app's half: the app has only
    #    the server's PIN, so the BOARD gets a wrong one for this step (`provision pin`, read by the setup port at
    #    every PIN line) and its own back on the bench right after (and in `finally`)
    try:
        pin = board_pin()                   # never logged
    except OSError:
        pin = ""
    check("the server gives the board's PIN", len(pin) == 6, stop=True)
    wrong = "000000" if pin != "000000" else "000001"
    ans = port1([f"PIN {wrong}"])
    check("a wrong PIN on the setup port is refused by the board", ans == ["ERR PIN"], str(ans))
    pin_set(wrong)
    adb("shell", "am", "force-stop", PKG, secs=15)
    screen, shown = plug("a wrong PIN: USB-C 1 from the bench PC to the phone")
    check("a wrong PIN: the plug opens the app's Setup with the board", screen == (dev, "0"), stop=True)
    res, texts, app, took = setup(ssid, psk, "a wrong PIN")
    check("a wrong PIN over the cable is named by the app", any("did not accept its setup code" in t for t in texts),
          (texts[-1] if texts else res.get("error", "no help text"))[:70].replace(ssid, "<network>"))
    r.user_step("a wrong PIN: open -> named", took)
    t0 = time.time()                        # the app's DELETE runs beside the error: polled
    while time.time() - t0 < 5 and dev in phone_boards():
        time.sleep(0.2)
    check("a wrong PIN: the registration taken back", dev not in phone_boards())
    fw = to_bench("after a wrong PIN: USB-C 1 to the bench")
    check("after a wrong PIN: no network stored, the setup firmware", fw == "setup" and creds() == (None, None), fw)
    pin_set(pin)
    ans = port1([f"PIN {pin}"])
    check("the board's own PIN back: accepted on the setup port", ans == ["OK"], str(ans))

    # 2. the plug: the app opens on Setup with the cable's board
    adb("shell", "am", "force-stop", PKG, secs=15)
    screen, shown = plug("USB-C 1 from the bench PC to the phone")
    check("the plug opens the app's Setup with the board, no network", screen == (dev, "0"),
          f"{shown:.2f} s after the plug" if shown is not None else f"not within {APP_S} s", stop=True)
    r.user_step("the plug -> Setup open with the board", shown)
    times["plug"] = shown

    # 3. the row: the serial, once (the cable's row, not a second one from its advertising), picked
    got = rows(screen_xml())
    check("the row: the board's serial once, picked", len(got) == 1 and 'checked="true"' in got[0],
          f"{len(got)} row(s)" + ("" if not got or 'checked="true"' in got[0] else ", not picked"))
    res = op("usb", count=1, secs=5)        # the row's power and battery come from this answer
    m = re.fullmatch(rf"ID {dev} 0 (-?\d+) 1 setup", res.get("id_line") or "")
    check("the row's data: ID says no network, the battery, USB power, setup",
          m is not None and (int(m.group(1)) == -1 or 2500 <= int(m.group(1)) <= 4500), repr(res.get("id_line")))

    # 7. failures as over BLE: named, nothing stored, the registration taken back, the row there for the retry
    cases = [("a wrong password", ssid, psk + "x", "refused the password"),
             ("a network not seen", GONE, "password1", "cannot see")]
    cases += [(f"a wrong password ({i + 2})", ssid, psk + "x", "refused the password") for i in range(FAILS - 2)]
    r.leak_from = len(r.samples)
    for i, (name, net, key, said) in enumerate(cases):
        res, texts, app, took = setup(net, key, name)
        check(f"{name}: named over the cable", any(said in t for t in texts) and by_cable(texts, app),
              (texts[-1] if texts else res.get("error", "no help text"))[:60].replace(ssid, "<network>"))
        check(f"{name}: the board was on the list for it", res.get("found", 0) >= 1, f"{res.get('found')} listed")
        t0 = time.time()                    # the app's DELETE runs beside the error: polled
        while time.time() - t0 < 5 and dev in phone_boards():
            time.sleep(0.2)
        check(f"{name}: the registration taken back", dev not in phone_boards())
        if not STRESS and i < len(cases) - 1:
            continue
        # on the bench: nothing stored, still the setup firmware, its heap and no TCP left after the failed joins
        fw = to_bench(f"after {name}: USB-C 1 to the bench")
        check(f"after {name}: no network stored, the setup firmware", fw == "setup" and creds() == (None, None), fw)
        r.tcp_check(f"the failed checks up to {name}")
        adb("shell", "am", "force-stop", PKG, secs=15)
        screen, shown = plug(f"after {name}: USB-C 1 to the phone")
        check(f"after {name}: the row is back for the retry", screen == (dev, "0"),
              f"{shown:.2f} s" if shown is not None else f"not within {APP_S} s", stop=True)
        r.user_step(f"after {name}: the plug -> Setup open with the board", shown)
    leak_window_end(f"the {len(cases)} failed setups")

    # 5. the setup over the cable: Done, Feeders with the board, the default schedule
    t_setup = utc()
    res, texts, app, took = setup(ssid, psk, "the setup over the cable", hold=3)   # hold: Done's own requests end
    done = any(t.startswith("Done.") for t in texts)
    check("the setup over the cable: Done", done, (texts[-1] if texts else res.get("error", "no help text"))[:60]
          .replace(ssid, "<network>"), stop=True)
    check("the setup used the cable, no Bluetooth pairing", by_cable(texts, app), f"{len(texts)} texts")
    t_done = res["t_end"] - (res.get("ms_total", 0) - next(h["ms"] for h in res["help"]
                                                          if h["help"].startswith("Done."))) / 1000
    times["done"] = took
    times["commit"] = took - res.get("ms_found", 0) / 1000
    check("Done -> the Feeders screen", 0 <= app.find("Done.") < app.rfind("screen status"), "the app's log")
    st, sched = http("GET", f"/v1/devices/{dev}/schedule")
    check("the default schedule is written", st == 200 and isinstance(sched, dict) and len(sched.get("times", [])) == 4
          and re.search(rf"default schedule {dev}: (200|one stored already)", app) is not None,
          f"GET schedule {st}")
    check("the phone is the board's user", dev in phone_boards())

    # 6. the switch: the main firmware checks in; the app lists the board online
    first, waited = main_checkin(t_setup)
    online = None if first is None else max(0.0, time.time() - t_done)
    check("the main firmware checks in after Done", first is not None,
          f"{online:.1f} s after Done" if online is not None else f"not within {CHECKIN_S} s")
    r.user_step("Done -> the board online at the server", online)
    times["online"] = online
    adb("logcat", "-c", secs=15)
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity", secs=15)
    t0, listed = time.time(), None
    while time.time() - t0 < APP_S and listed is None:
        if re.search(rf"row {dev} wifi 1 red 0", applog()):
            listed = time.time() - t0
        time.sleep(0.3)
    check("the app lists the board online", listed is not None, f"{listed:.1f} s" if listed is not None else "")
    r.user_step("the app opened -> the board listed online", listed)

    # 11. the setup in the metrics: the setup firmware's check-in on USB power after a plug's wake; the main
    #     firmware's first after one switch, no plug's wake of its own
    hist = history(dev, t_setup)
    s_setup = next((s for s in hist if s.get("image") == "setup"), None)
    m_setup = (s_setup or {}).get("metrics", {})
    check("metrics: the setup firmware's check-in says chg=1, usbw>=1", s_setup is not None and s_setup.get("chg")
          is True and m_setup.get("usbw", 0) >= 1, f"chg {(s_setup or {}).get('chg')}, usbw {m_setup.get('usbw')}"
          if s_setup else "no check-in of the setup firmware in the server's history")
    m_main = (first or {}).get("metrics", {})
    check("metrics: the main firmware's first check-in says sw=1, usbw=0", first is not None and
          m_main.get("sw") == 1 and m_main.get("usbw") == 0, f"sw {m_main.get('sw')}, usbw {m_main.get('usbw')}")

    # on the bench: what the board stored, its heap on the main firmware, no TCP left after a check-in
    fw = to_bench("after the setup: USB-C 1 to the bench")
    check("the board: the network stored, the main firmware", fw == "main" and creds() == want(ssid, psk), fw)
    out = bl("presence now", CHECKIN_S / 2, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("the main firmware: a check-in now ends", "[WIFI_CHK]" in out, plain(out).strip()[-80:])
    r.tcp_check("the main firmware's check-in after the cable setup")

    # 8. the cable pulled during the check: the app claims nothing, the board finishes the check alone
    new_board()
    adb("shell", "am", "force-stop", PKG, secs=15)
    screen, shown = plug("a new board again: USB-C 1 to the phone")
    check("a new board again: Setup with the board", screen == (dev, "0"),
          f"{shown:.2f} s" if shown is not None else f"not within {APP_S} s", stop=True)

    def pull():
        hand("the cable pulled during the check", "unplugged")
        hand("the cable plugged back into the phone", "phone")

    t_pull = utc()
    res, texts, app, took = setup(ssid, psk, "the cable pulled during the check", during=("now joining", pull))
    check("the pull: it came during the check (the app logged 'now joining')", res.get("fired"))
    check("the pull: the app says so and does not claim Done", "unplugged before it confirmed" in app
          and "Done." not in app, (texts[-1] if texts else res.get("error", "no help text"))[:60]
          .replace(ssid, "<network>"))
    first, waited = main_checkin(t_pull, ALONE_S)
    check("the pull: the board finished the check alone, the main firmware checks in", first is not None,
          f"{waited:.0f} s after the app's result" if waited is not None else f"not within {ALONE_S} s")
    check("the pull: this phone stays the board's user", dev in phone_boards())

    # 9. a set-up board on the cable is not listed: the app on Feeders, a replug opens Setup, the board answers
    adb("shell", "am", "force-stop", PKG, secs=15)
    adb("logcat", "-c", secs=15)
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity", secs=15)
    t0 = time.time()
    while time.time() - t0 < 10 and "screen status" not in applog():
        time.sleep(0.2)
    screen, shown = plug("a set-up board: USB-C 1 out and into the phone again")
    check("a set-up board on the cable: the plug opens Setup, the board answers with its network stored",
          screen == (dev, "1"), f"{shown:.2f} s" if shown is not None else f"no `usb board` line within {APP_S} s")
    r.user_step("a set-up board: the plug -> Setup open", shown)
    check("a set-up board on the cable: no Setup row for it", screen is not None and not rows(screen_xml()))
    res = op("usb", count=1, secs=5)
    check("a set-up board on the cable answers `ID ... main`",
          re.fullmatch(rf"ID {dev} 1 -?\d+ 1 main", res.get("id_line") or "") is not None, repr(res.get("id_line")))

    # 10. another phone's board set up again over the cable: this phone no longer its user, the app sends PIN and
    #     SETUP to the main firmware, the board comes back in its setup firmware and the setup completes
    quiet_window()
    check("set up again: this phone removed as the board's user", unregister(dev))
    t_again = utc()
    res, texts, app, took = setup(ssid, psk, "a set-up board set up again", secs=AGAIN_S, hold=3)
    check("set up again: the app sent the main firmware to its setup firmware over the cable",
          f"usb board {dev} switching to its setup firmware" in app and f"usb board {dev} on its setup firmware" in app,
          "the app's log")
    check("set up again: Done over the cable", any(t.startswith("Done.") for t in texts) and by_cable(texts, app),
          (texts[-1] if texts else res.get("error", "no help text"))[:60].replace(ssid, "<network>"))
    if not any(t.startswith("Done.") for t in texts):   # the app's own account of the step, for the cause
        log("set up again: the app's log:\n" + "\n".join(ln[:200].replace(ssid, "<network>") for ln in app.splitlines()[-60:]))
    first, waited = main_checkin(t_again)
    check("set up again: the main firmware checks in", first is not None,
          f"{waited:.0f} s after the app's result" if waited is not None else f"not within {CHECKIN_S} s")
    check("set up again: the phone is the board's user", dev in phone_boards())
except Stop as e:
    log("stopped at:", e)
except Exception as e:                      # noqa: BLE001 - the run's verdict and the restore still happen
    traceback.print_exc()
    check("the run ended early on an error", False, repr(e)[:200])
finally:
    # 12. the bench as found: USB-C 1 on the bench PC, this phone a user, the main firmware with the bench network
    adb("shell", "am", "force-stop", PKG, secs=15)
    if cable.relay_left[0]:
        hand("USB-C 1 back to the bench PC", "bench")
    t0 = time.time()
    while time.time() - t0 < CONSOLE_S and not (os.path.exists(BL_PORT) and firmware()):
        time.sleep(0.2)
    if pin_wrong[0]:                        # a run stopped inside the wrong-PIN step
        bl(f"provision pin {board_pin()}", 3, r"provision: [^\n]*\n|not found")
        pin_wrong[0] = False
    if creds() != want(ssid, psk):          # set again from the app over Bluetooth: the board is on the bench
        hold_setup(dev)
        only_boards()
        res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=SETUP_S)
        r.user_step("restore: the setup from the app (open -> Done)", res.get("ms_end", 0) / 1000 or None)
    register(dev)
    t = to_firmware("main", "switch_to_main now", secs=CHECKIN_S)
    check("end: USB-C 1 on the bench, the bench network, the main firmware", t is not None and
          creds() == want(ssid, psk), str(firmware()))
    r.sample("end, main firmware (bench)")

if times.get("plug") is not None:
    r.set("^Plug -> Setup open",
          f"{times['plug']:.2f} s (relay switch -> `usb board <id>` in the app's log) ({r.date})")
if times.get("done") is not None:
    r.set("^Commit -> Done", f"{times['commit']:.1f} s (the board picked, the fields, Send -> Done; app opened -> Done "
                             f"{times['done']:.1f} s) ({r.date})")
if times.get("online") is not None:
    r.set("^Done -> online", f"{times['online']:.1f} s (Done -> the main firmware's first check-in in the server's "
                             f"history) ({r.date})")
user = [c for c in r.checks if c[0].endswith("under 15 s")]
over = [f"{n[:-len(' under 15 s')]} ({d})" for n, ok_, d in user if not ok_]
if user:
    r.set("^Steps over 15 s", ("none of " + str(len(user)) if not over else "; ".join(over)) + f" ({r.date})")
    took = [float(d.split()[0]) for _, _, d in user if d != "none"]
    if took:
        r.set("speed", f"slowest user-facing step {max(took):.1f} s against the 15 s a person waits (target 10 s) = "
                       f"{100 * max(took) / 15:.0f} % of the budget")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""test102: the Feeder app itself driven on the bench phone (BleOp op app: the board found, the
network, Pair, check and save, the pairing PIN entered by the app) against the product pair (firmware/bl616_main in
slot 0, bl616_setup in slot 1: all setup in the setup firmware, every stored network switches the board to the main
firmware); what the board stored checked on its console (`provision`: length + CRC-32, never the passphrase). USB-C 1
on the bench, the phone on adb, unlocked, Bluetooth on.
--battery: REPEATS setups with USB-C 1 out (the relay box): each from the main firmware sent back to setup by the
server (this phone removed as the board's user: 410 at its next check-in; on battery the console is gone, USB-C 1
carries it), the setup firmware found asleep by the phone, Done, the main firmware again (online at the server, no
advertising).
    tests/test102-wifi-setup-from-phone/run.py [--battery] [--stress]
"""
import fcntl
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from cable import hand, usb_seen   # noqa: E402
from phone import (board_id, creds, firmware, hold_setup, intervals, online, only_boards, op, ready, register,   # noqa: E402
                   seen, to_firmware, unregister, want)

STRESS = "--stress" in sys.argv
REPEATS = 8 if STRESS else 1          # 8 = the leak verdict's minimum (mem_leak.py); a regular run does one
BATTERY = "--battery" in sys.argv
CHECKIN_S = 5                         # the board's check-in for the run (the firmware's minimum)
SETUP_S = 30                          # one setup's bound: 2-3x the 10 s target (the user-facing limit is 15 s)

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test102: another run.py is running")

r = Run(__file__)
checks, times = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def setup(ssid, psk, anyway=False, console=True, name="setup"):
    """one setup through the app; (last help text, seconds from opening the app to it, the op's result). Setup lists
    new boards only: the phone starts each setup with no boards. App opened -> its result is user-facing: under 15 s
    (r.user_step), the setup on the cell is the user's one exception"""
    only_boards()
    res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="1" if anyway else "", secs=SETUP_S)
    helps = res.get("help", [])
    last = helps[-1]["help"] if helps else res.get("error", "no help text")
    exc = "the setup on the cell (user)" if BATTERY else None
    if res.get("ms_anyway") and res.get("ms_end"):
        # two results the user waits for, each with its own tap: "cannot see the network", then Save without checking
        r.user_step(f"{name}: app opened -> the network not seen", res["ms_anyway"] / 1000, exception=exc)
        r.user_step(f"{name}: Save without checking -> result", (res["ms_end"] - res["ms_anyway"]) / 1000, exception=exc)
    else:
        r.user_step(f"{name}: app opened -> result", res.get("ms_end", 0) / 1000 if res.get("ms_end") else None,
                    exception=exc)
    log("setup", ssid if ssid != wifi_ssid else "<network>", f"{res.get('ms_end', 0) / 1000:.1f} s",
        {k: res[k] for k in ("error", "pairing", "save_anyway", "ms_anyway", "ms_found") if k in res},
        " | ".join(h["help"][:70].replace("\n", " ").replace(wifi_ssid, "<network>") for h in helps[-3:]))
    if console and last.startswith("Done."):
        back = to_firmware("main", secs=20)     # the switch + the main firmware's start: ~5-6 s
        check("stored: the main firmware", back is not None, f"{back:.1f} s" if back else "")
        times.setdefault("back", []).append(back or 0)
    return last, res.get("ms_end", 0) / 1000, res


def checkin_tcp(what):
    """the main firmware's check-in asked now, read to its end ([WIFI_CHK] line, as test113), then no TCP left on the
    BL616 (r.tcp_check, skill feeder-test-metrics 5b)"""
    out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check(f"{what}: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
    r.tcp_check(f"the check-in {what}")


def restore():
    """the bench as the suite expects it (skill feeder-test-speed 4): this phone a user, USB-C 1 on the bench, the
    main firmware with the bench network; set up again from the app when it is not"""
    register(dev)
    if firmware() == "main" and creds() == want(ssid, psk):
        return
    hold_setup(dev)
    setup(ssid, psk, name="restore")
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))


def to_setup():
    """the setup firmware, held there (phone.hold_setup: no user, so its own check-ins get 410); True when it
    answers"""
    return hold_setup(dev) is not None


ssid, psk = wifi_credentials()
wifi_ssid = ssid
if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup"):
    r.obstacle("no feeder firmware answering on the BL616 console (flash the pair: firmware/bl616_setup make flash)")
    r.finish("not run: no feeder firmware on the console.", False)
    sys.exit(1)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()

if BATTERY:
    if firmware() != "main" or creds() != want(ssid, psk):
        r.obstacle("--battery needs the main firmware with the bench network stored")
        r.finish("not run: not the main firmware with the network.", False)
        sys.exit(1)
    intervals(dev, checkin=CHECKIN_S)
    check("USB-C 1 out (relay box)", hand("unplug USB-C 1 (the cell stays in)", "unplugged") is not None)
    found, done = [], 0
    try:
        for i in range(REPEATS):
            unregister(dev)             # no user left: the server answers 410, the main firmware goes to setup
            t = seen(dev, 3 * CHECKIN_S + 15)    # the 410 at the next check-in, the switch, 2 s advertising
            found.append(t)
            if t is None:
                check(f"battery setup {i + 1}: found", False, "not advertising within the bound")
                break
            last, secs, res = setup(ssid, psk, console=False)
            done += last.startswith("Done.")
            times.setdefault("repeat", []).append(secs)
            t0 = time.time()
            while time.time() - t0 < 30 and not online(dev):   # the phone leaves, the switch, the first check-in
                time.sleep(0.3)
            check(f"battery setup {i + 1}: the main firmware online at the server", online(dev),
                  f"{time.time() - t0:.0f} s after Done")
            res = op("scan", secs=8)        # the main firmware has no BLE: silent
            check(f"battery setup {i + 1}: no advertising (the main firmware)", not res.get("found"),
                  str(res.get("name")))
        check(f"{REPEATS} setups on battery: every one found and Done", done == REPEATS,
              f"{done}/{REPEATS}, found after " + ", ".join(f"{t:.0f}" if t is not None else "-" for t in found) + " s")
    finally:
        check("USB-C 1 back in (relay box)", hand("plug USB-C 1 back in", "plugged") is not None)
        check("USB-C 1 back in: the board's own plug edge", usb_seen(True, 15) is not None)
        intervals(dev)
        restore()
    check("on battery: the network stored", creds() == want(ssid, psk))
    rep_ = times.get("repeat", [])
    hits = [t for t in found if t is not None]
    r.sample("after the battery setups")
    if rep_ and hits:
        r.set(r"^Setup time", f"on battery: found {min(hits):.0f}-{max(hits):.0f} s after the user left, app opened "
                              f"-> Done {min(rep_):.1f}-{max(rep_):.1f} s ({len(rep_)} in a row) ({r.date})")
        r.set("speed", f"app opened -> Done on the cell {max(rep_):.1f} s = {100 * max(rep_) / 15:.0f} % of the 15 s "
                       f"user limit (the setup on the cell is its one exception; target 10 s) ({r.date})")
    summary, ok = checks_summary(checks)
    r.finish(summary + " (on battery)", ok)
    sys.exit(0 if ok else 1)

def steps():
    # 1. first setup: nothing stored, the app from opening to Done
    bl("provision erase", 2, r"erased|erase failed")   # in the setup firmware: it stays there
    check("nothing stored before the first setup", creds() == (None, None))
    last, secs, res = setup(ssid, psk, name="first setup")
    times["first"] = secs
    check("first setup: Done", last.startswith("Done."), f"{secs:.1f} s, pairing {res.get('pairing')}")
    check("first setup: the network stored", creds() == want(ssid, psk))
    r.sample("after the first setup")
    checkin_tcp("after the first setup")

    # 2. failures are named and store nothing: the stored network stays
    to_setup()
    last, secs, res = setup(ssid, psk + "x", name="wrong password")
    check("wrong password named", "refused the password" in last, f"{secs:.1f} s")
    check("wrong password: no Save without checking", not res.get("save_anyway"))
    check("wrong password: the old network kept", creds() == want(ssid, psk))
    r.tcp_check("the setup firmware's failed join")
    gone = "t106-not-here"
    last, secs, res = setup(gone, "password1", name="network not seen")
    check("network not seen named", "cannot see" in last, f"{secs:.1f} s")
    check("network not seen: Save without checking offered", res.get("save_anyway"))
    check("network not seen: the old network kept", creds() == want(ssid, psk))

    # 3. save without checking replaces the stored network; a checked setup replaces it again
    last, secs, res = setup(gone, "password1", anyway=True, name="save without checking")
    check("save without checking: said so", last.startswith("Saved without checking."), f"{secs:.1f} s")
    check("save without checking: the new network stored", creds() == want(gone, "password1"))
    # the setup firmware's own check-in on it fails (not in the air): it stays in setup.
    # Asked at once (`switch_to_main now`), then its state polled: a scan for a missing network
    # ends in ~5-10 s, bound 30 s
    bl("switch_to_main now", 1, r"check-in now|not found")
    t0, st = time.time(), ""
    while time.time() - t0 < 30 and "check-in failed" not in st:
        st = bl("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found")
        time.sleep(0.3)
    check("save without checking: its check-in fails, the setup firmware stays", "check-in failed" in st
          and firmware() == "setup", st.strip()[-90:])
    r.tcp_check("the setup firmware's check-in on a missing network")
    last, secs, res = setup(ssid, psk, name="change back")
    check("change back: Done", last.startswith("Done."), f"{secs:.1f} s")
    check("change back: the first network stored again", creds() == want(ssid, psk))

    # 4. repeats: every setup Done (each ends in a switch: a fresh heap, so the leak verdict is n/a; the heap at each
    #    main start is sampled all the same)
    done = 0
    for i in range(REPEATS):
        to_setup()
        last, secs, res = setup(ssid, psk, name=f"repeat {i + 1}")
        done += last.startswith("Done.")
        times.setdefault("repeat", []).append(secs)
        r.sample(f"after repeat {i + 1}")
    check(f"{REPEATS} setups in a row: every one Done", done == REPEATS, f"{done}/{REPEATS}")

    # 5. the board reset in the setup firmware: it keeps no bond, the app pairs anew by itself
    to_setup()
    r.reboot()
    check("the setup firmware back after a reset", firmware() == "setup", str(firmware()))
    last, secs, res = setup(ssid, psk, name="after a reset")
    check("after the reset: Done with no Forget by hand", last.startswith("Done."),
          f"{secs:.1f} s, pairing {res.get('pairing')}")


try:
    check("the setup firmware advertising on USB power", to_setup())
    steps()
finally:
    restore()
rep = times.get("repeat", [])
back = times.get("back", [])
if rep:
    first = times.get("first", 0)
    r.set(r"^Setup time", f"app opened -> Done: first {first:.1f} s, repeats {min(rep):.1f}-{max(rep):.1f} s "
                          f"({len(rep)} in a row)" + (f"; Done -> main firmware {min(back):.1f}-{max(back):.1f} s"
                                                       if back else "") + f" ({r.date})")
    r.set("speed", f"app opened -> Done {max([first] + rep):.1f} s (slowest) = {100 * max([first] + rep) / 15:.0f} % "
                   f"of the 15 s user limit (target 10 s) ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

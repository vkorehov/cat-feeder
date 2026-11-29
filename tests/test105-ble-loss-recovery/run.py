#!/usr/bin/env python3
"""test105: losses during a Bluetooth setup on the product pair and the real app. The faults
come from outside, as they do for a person: the phone's Bluetooth off for 4 s before the save and during the Wi-Fi
check, the board reset during the check. Each case: a named result under 15 s, the app and the board agree (Done
only with the network stored, a failure only without it), and a case that did not end in Done is followed by a clean
setup, Done (recovery). The board's network is erased before each case (in the setup firmware it stays there), so
"stored" can be read. Test-bed hooks (lost notifications, the link dropped at a chosen step) have no
product equivalent and are not here. No hands.
    tests/test105-ble-loss-recovery/run.py      (the product pair, USB-C 1 on the bench, the phone on adb)
"""
import fcntl
import os
import re
import sys
import threading
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import log, wifi_credentials   # noqa: E402
from phone import (adb, applog, board_id, creds, erase, firmware, hold_setup, only_boards, op, ready,   # noqa: E402
                   register, to_firmware, want)

SETUP_S = 30               # a clean setup's bound: 2-3x the 10 s target
FAULT_S = 45               # a fault case's bound: 3x the 15 s user limit, so a slow result is still seen and timed
checks, times, fired = [], {}, []

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test105: another run.py is running")


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def bt(on):
    adb("shell", "cmd", "bluetooth_manager", "enable" if on else "disable", secs=15)


def fresh():
    """a new board: the setup firmware, nothing stored, off the phone's list"""
    only_boards()                   # no user: the setup firmware's check-ins get 410, it stays (phone.hold_setup)
    if firmware() != "setup":
        hold_setup(board_id())
    erase()


RESTART_S = 23           # the excepted wait's own bound: 17-19.4 s measured, ~1.2x

def setup(fault=None, when=None, exception=None):
    """one setup through the app; fault() runs once the app logged `when`. (last help text, seconds, stored). App
    opened -> its result is user-facing: under 15 s or a failed check (r.user_step), faults included; exception: the user's own, for the board's restart"""
    fresh()
    adb("logcat", "-c")
    stop = []

    def watch():
        while not stop:
            if when in applog():
                log(f"fault at '{when}'")
                fired.append(when)
                fault()
                return
            time.sleep(0.2)
        log(f"fault: '{when}' never logged by the app")
    th = threading.Thread(target=watch, daemon=True) if fault else None
    if th:
        th.start()
    res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=FAULT_S if fault else SETUP_S)
    stop.append(1)
    if th:
        th.join(20)
    bt(True)
    helps = res.get("help", [])
    last = helps[-1]["help"] if helps else res.get("error", "no help text")
    secs = res.get("ms_end", 0) / 1000
    # the user's exception (2026-11-27: "19s is good enough make exception"): the board restarting inside the setup.
    # The phone holds the dead link for its 5 s, the first reconnect drops on the old bond, the second pairs again
    # (HISTORY.md): 17-19 s, not ours to shorten. Bounded all the same at RESTART_S
    tag = f" ({when})" if fault else ""
    r.user_step(f"setup{tag}: app opened -> result", secs if secs else None, exception=exception)
    if exception and secs:
        check(f"setup{tag}: the excepted wait within {RESTART_S} s", secs <= RESTART_S, f"{secs:.1f} s")
    if fault:                               # where the time went: every text the app showed, and the board's states
        log("timeline:", "; ".join(f"{h['ms'] / 1000:.1f} s {h['help'][:45]!r}" for h in helps),
            "| states", [(x.get("state"), round(x.get("ms", 0) / 1000, 1)) for x in res.get("states", [])][-6:])
        for l in applog().splitlines():     # the app's own log with its times
            m = re.search(r"(\d\d:\d\d:\d\d\.\d+) .*?FeederSetup: (.*)", l)
            if m:
                print("   app", m.group(1), m.group(2)[:110], flush=True)
    if last.startswith("Done."):            # the stored network switches it: read it in the main firmware
        to_firmware("main", secs=20)
    stored = creds() == want(ssid, psk)
    return last.replace(ssid, "<network>"), secs, stored


def case(name, fault, when, exception=None):
    last, secs, stored = setup(fault, when, exception)
    check(f"{name}: the fault happened (the app logged '{when}')", when in fired)
    done = last.startswith("Done.")
    # "cannot tell whether the network was stored" (err_unconfirmed: the link lost after the commit, the board then
    # in the main firmware with no BLE to read STATUS from) is honest either way; Done must mean stored, a failure
    # must mean nothing stored
    unsure = "cannot tell whether" in last
    claim = "Done" if done else "cannot tell" if unsure else "failed"
    check(f"{name}: a result named", bool(last) and last != "no help text", f"{secs:.1f} s: {last[:70]}")
    check(f"{name}: the app and the board agree", unsure or done == stored,
          f"app {claim}, board {'stored' if stored else 'nothing stored'}")
    times[name] = secs
    r.sample(f"after {name}")
    if firmware() == "setup":               # the failed check stayed in the setup firmware: no TCP left (5b)
        r.tcp_check(f"the setup firmware after {name}")
    if not done:
        last, secs, stored = setup()
        check(f"{name}: then a clean setup, Done", last.startswith("Done.") and stored, f"{secs:.1f} s")


def bt_off_4s():
    bt(False)
    time.sleep(4)               # the fault itself: Bluetooth off for 4 s (a person's phone losing it), not a wait
    bt(True)


r = Run(__file__)
why = ready(r.notes)
if why:
    r.finish(f"not run: {why}", False)
    sys.exit(1)
ssid, psk = wifi_credentials()
try:
    last, secs, stored = setup()
    check("baseline: Done, the network stored", last.startswith("Done.") and stored, f"{secs:.1f} s")
    times["baseline"] = secs
    case("phone Bluetooth off 4 s before the save", bt_off_4s, "Paired. Sending the Wi-Fi settings")
    case("phone Bluetooth off 4 s during the check", bt_off_4s, "now joining")
    case("the board reset during the check", lambda: bl("reboot", 0.5), "now joining",
         exception="the board restarting inside the setup (user 2026-11-27)")
    r.sample("after the cases")
finally:
    bt(True)
    register(board_id())                     # the bench as found: this phone a user, the bench network, the main
    if firmware() != "main" or creds() != want(ssid, psk):   # firmware
        last, secs, stored = setup()
        to_firmware("main", secs=20)
    check("restored: the main firmware with the bench network", firmware() == "main" and creds() == want(ssid, psk),
          str(firmware()))
if times:
    r.set(r"^Recovery", "app opened -> result: " + ", ".join(f"{k} {v:.1f} s" for k, v in times.items())
          + f" ({r.date})")
    worst = max(times.values())
    r.set("speed", f"slowest named result {worst:.1f} s = {100 * worst / 15:.0f} % of the 15 s user limit; baseline "
                   f"setup {times.get('baseline', 0):.1f} s (target 10 s) ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

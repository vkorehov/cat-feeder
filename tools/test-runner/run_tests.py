#!/usr/bin/env python3
"""Run the automated feeder tests one after another and fill their MISSING metrics (harness.py).

  run_tests.py                 every tests/test*/run.py, in number order
  run_tests.py test102 test119 only these (prefix match), in this order; an entry may carry arguments
                               ("test102 --battery")
  run_tests.py --list          which tests have a run.py, and what each still misses
  run_tests.py --stress [...]  the stress runs: each run.py that takes --stress gets it (its repeats)
  run_tests.py --essential     the essential suite (tests/README.md "Essential suite"): the server's Go tests, then
                               ESSENTIAL in its order; run after every firmware, app or server change

Regular runs are one pass each (a repeat loop belongs to --stress): the whole set has to stay short enough to rerun
after every change. Each run.py runs alone (a fresh process), its output goes to the terminal and to
tests/<test>/run.log. A run that exceeds TIMEOUT_S is killed. Between tests the BL616 is rebooted after its heap is
logged, and the suite's start state set (start_state()); the BL616's crash record and the BLE core wedge checked before
the batch and after every test: either stops the batch.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.abspath(os.path.join(HERE, "..", "..", "tests"))
sys.path.insert(0, HERE)
TIMEOUT_S = 1800
# the essential suite: automatic only, the board on the main firmware with the bench network, USB-C 1 through the
# relay box, the phone on adb; one pass each (repeats are --stress). Why each one: tests/README.md
ESSENTIAL = ["test106", "test118", "test114", "test117", "test111", "test116", "test102", "test110", "test119",
             "test108", "test102 --battery", "test119 --battery", "test108 --battery", "test103", "test112", "test121",
             "test113"]


def reset_bl616():
    """the BL616's heap logged (the evidence of a state a test left), then a reboot and its shell's answer: every test
    starts on a fresh BL616"""
    from bench import bl, bl_back
    try:
        m = re.search(r"mem: free[^\n]*", bl("mem", 2, r"mem: free[^\n]*\n"))
        print("BL616 before reset: " + (m.group(0) if m else "no mem line"), flush=True)
        bl("reboot", 0.2)
    except Exception as e:                  # the port vanished: say so, the next test's start waits for it
        print(f"BL616 reset: {e!r}", flush=True)
    if bl_back(60) is None:
        print("BL616 reset: the shell did not answer in 60 s", flush=True)


def start_state():
    """the suite's starting state before every test: USB-C 1 on the bench, the bench phone a user of the board, the
    main firmware with the bench network stored. A test that stopped halfway left the setup firmware or another
    network. From the setup firmware with the bench network: a check-in now
    (`switch_to_main now`) switches to the main firmware; with another network or none it is set from the app"""
    from bench import BL_PORT, bl, wifi_credentials
    from cable import relay
    from phone import board_id, creds, firmware, hold_setup, op, register, to_firmware, want
    if not os.path.exists(BL_PORT) or "chg=1" not in bl("metrics", 3, r"metrics: [^\n]*\n|not found"):
        relay([set()])                      # VBUS too, not only the data lines
        t0 = time.time()
        while time.time() - t0 < 20 and not os.path.exists(BL_PORT):
            time.sleep(0.2)
        print("suite start state: USB-C 1 plugged back by the relay box", flush=True)
    dev = board_id()
    register(dev)        # a delete test (test110, test119) left the board with no user: 410 at every check-in
    fw = firmware()
    ssid, psk = wifi_credentials()
    real = creds() == want(ssid, psk)
    if fw == "main" and real:
        return
    if real:
        t = to_firmware("main", "switch_to_main now", secs=60)   # the setup firmware's check-in now: the switch
        print(f"suite start state: {fw} -> main {'in %.0f s' % t if t else 'FAILED'}", flush=True)
        return
    hold_setup(dev)                         # no user: the setup firmware stays for the app's setup
    res = op("app", ssid=ssid.encode().hex(), psk=psk.encode().hex(), anyway="", secs=45)
    t = to_firmware("main", secs=60)
    print(f"suite start state: not the bench network on {fw}: set up from the app ({res.get('ms_end', 0) / 1000:.1f} "
          f"s), main {'in %.0f s' % t if t else 'FAILED'}", flush=True)


def wedge_check(when):
    """no BLE core wedge (skill bl616-ble-low-power 5) after each test: a wedge stops the batch and names the test
    just run"""
    from phone import wedge
    try:
        why = wedge()
    except Exception as e:                  # no console: the next check sees it
        print(f"wedge check {when}: {e!r}", flush=True)
        return True
    print(f"wedge check {when}: {why or 'none'}", flush=True)
    return why is None


def crash_check(when):
    """the BL616's crash record (firmware/bl616_common/crash_rec.c) before the batch and after every test: a record is
    decoded, logged and cleared, and stops the batch (stop on any issue); a firmware without the recorder stops it
    too (bench.crash_state, the same check harness.Run makes at a test's start and end)"""
    from bench import bl, crash_decoded, crash_state
    state = crash_state()
    if state == "none":
        print(f"crash record {when}: none", flush=True)
        return True
    if state == "missing":
        print(f"CRASH RECORDER MISSING in the BL616 firmware ({when}): no answer to `crash`", flush=True)
        return False
    print(f"CRASH RECORD {when}:\n{crash_decoded(state)}", flush=True)
    bl("crash clear", 1)
    return False


def main():
    args = sys.argv[1:]
    essential = False
    runs = sorted(glob.glob(os.path.join(TESTS, "test*", "run.py")))
    stress = "--stress" in args
    args = [a for a in args if a != "--stress"]
    takes_stress = {r: "--stress" in open(r).read() for r in runs}
    if args[:1] == ["--list"]:
        for r in runs:
            d = os.path.dirname(r)
            out = subprocess.run([sys.executable, os.path.join(HERE, "check_tests.py"), os.path.basename(d)[:7]],
                                 capture_output=True, text=True).stdout
            print(f"{os.path.basename(d):40s} {len(re.findall(r'^  - ', out, re.M))} MISSING")
        return
    if args[:1] == ["--essential"]:
        gobin = shutil.which("go") or "/usr/local/go/bin/go"   # a background shell has no /usr/local/go/bin on PATH
        go = subprocess.run([gobin, "test", "./..."], cwd=os.path.join(os.path.dirname(TESTS), "server"),
                            capture_output=True, text=True)
        print("server Go tests:", (go.stdout + go.stderr).strip().splitlines()[-1:], flush=True)
        if go.returncode:
            print(go.stdout + go.stderr)
            print("suite not started: the server's tests fail")
            return
        args, essential = ESSENTIAL, True
    if args:
        picked = [(r, a.split()[1:]) for a in args for r in runs
                  if os.path.basename(os.path.dirname(r)).startswith(a.split()[0])]
        jobs = picked
    else:
        jobs = [(r, []) for r in runs]
    if stress:
        jobs = [(r, x) for r, x in jobs if takes_stress[r]]
    print("tests:", " ".join(os.path.basename(os.path.dirname(r))[:7] + "".join(" " + a for a in x) for r, x in jobs)
          or "none", flush=True)
    summary = []
    from bench import BL_PORT
    from cable import relay
    from phone import session_start
    session_start()
    if not os.path.exists(BL_PORT):        # a test stopped after its unplug left the console gone
        relay([set()])
        t0 = time.time()
        while time.time() - t0 < 20 and not os.path.exists(BL_PORT):
            time.sleep(0.2)
        print(f"USB-C 1 plugged back by the relay box: console {'back' if os.path.exists(BL_PORT) else 'STILL MISSING'}",
              flush=True)
    if not wedge_check("before the batch"):
        print("batch not started: the BLE core is wedged (power-cycle the board)")
        return
    if not crash_check("before the batch"):
        print("batch not started: see the crash record above")
        return
    for i, (r, x) in enumerate(jobs):
        d = os.path.dirname(r)
        name = os.path.basename(d)
        if i:
            reset_bl616()
        if essential:
            start_state()
        print(f"\n===== {name}{''.join(' ' + a for a in x)} =====", flush=True)
        t0 = time.time()
        with open(os.path.join(d, "run.log"), "w") as logf:
            p = subprocess.Popen([sys.executable, "-u", r] + x + (["--stress"] if stress else []), cwd=d,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            try:
                for line in p.stdout:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                    logf.write(line)
                    logf.flush()
                    if time.time() - t0 > TIMEOUT_S:
                        raise subprocess.TimeoutExpired(r, TIMEOUT_S)
                rc = p.wait()
            except subprocess.TimeoutExpired:
                p.kill()            # this run's own child, by its handle (never by a name pattern)
                rc = "timeout"
        chk = subprocess.run([sys.executable, os.path.join(HERE, "check_tests.py"), name[:7]],
                             capture_output=True, text=True).stdout.strip()
        summary.append(f"{(name + ''.join(' ' + a for a in x)):40s} rc={rc} {time.time() - t0:5.0f} s  "
                       f"{chk.splitlines()[0] if chk else ''}")
        if not crash_check(f"after {name}"):
            summary.append(f"{name:40s} BL616 CRASH RECORD: batch stopped (see above)")
            break
        if not wedge_check(f"after {name}"):
            summary.append(f"{name:40s} BLE CORE WEDGE after this test: batch stopped (see above)")
            break
    print("\n===== summary =====")
    print("\n".join(summary))


if __name__ == "__main__":
    main()

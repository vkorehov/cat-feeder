#!/usr/bin/env python3
"""Run the automated feeder tests one after another and fill their MISSING metrics (harness.py).

  run_tests.py                 every tests/test*/run.py, in number order
  run_tests.py test102 test119 only these (prefix match), in this order; an entry may carry arguments
                               ("test102 --battery")
  run_tests.py --list          which tests have a run.py, and what each still misses
  run_tests.py --stress [...]  the stress runs: each run.py that takes --stress gets it (its repeats)
  run_tests.py --keep-going .. run on past a failed test (default: the batch stops at the first failure, to be
                               investigated before anything else runs)
  run_tests.py --essential     the essential suite (tests/README.md "Essential suite"): the server's Go tests, then
                               ESSENTIAL in its order: the short runs, after every firmware, app or server change
  run_tests.py --full          the server's Go tests, then FULL: every automatic whole-flow run once (before a release)

A batch (no test named) skips a test with hand steps (harness.Run.hand) whose README Status says pass: verified once,
not asked again; named on the command line it runs.
Regular runs are one pass each (a repeat loop belongs to --stress): the whole set has to stay short enough to rerun
after every change. Each run.py runs alone (a fresh process), its output goes to the terminal and to
tests/<test>/run.log. A run that exceeds TIMEOUT_S is killed. Between tests the BL616 is rebooted after its heap is
logged, and the suite's start state set (start_state()); the BL616's crash record and the BLE core wedge checked before
the batch and after every test: either stops the batch, and so does a failed test (unless --keep-going).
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
# the essential suite (user 2026-11-27: "create essential suite", "dont run long tests anymore", "stability runs should
# be separate"): the short runs only, one of each layer, a few minutes in all, after every change; automatic, the board
# on the main firmware with the bench network on USB-C 1, the phone on adb; the motor does not move. Why each one:
# tests/README.md
ESSENTIAL = ["test118", "test114", "test111", "test116", "test113", "test108", "test135"]
# the full suite: every automatic whole-flow run, one pass each (about half an hour; before a release, not after every
# change). Repeats are --stress, apart from both
FULL = ["test106", "test118", "test114", "test117", "test111", "test116", "test102", "test110", "test119",
        "test108", "test102 --battery", "test119 --battery", "test108 --battery", "test103", "test112", "test121",
        "test113", "test130", "test131", "test132", "test133", "test134", "test135"]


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
    keep_going = "--keep-going" in args
    args = [a for a in args if a not in ("--stress", "--keep-going")]
    takes_stress = {r: "--stress" in open(r).read() for r in runs}
    if args[:1] == ["--list"]:
        for r in runs:
            d = os.path.dirname(r)
            out = subprocess.run([sys.executable, os.path.join(HERE, "check_tests.py"), os.path.basename(d)[:7]],
                                 capture_output=True, text=True).stdout
            print(f"{os.path.basename(d):40s} {len(re.findall(r'^  - ', out, re.M))} MISSING")
        return
    if args[:1] in (["--essential"], ["--full"]):
        gobin = shutil.which("go") or "/usr/local/go/bin/go"   # a background shell has no /usr/local/go/bin on PATH
        go = subprocess.run([gobin, "test", "./..."], cwd=os.path.join(os.path.dirname(TESTS), "server"),
                            capture_output=True, text=True)
        print("server Go tests:", (go.stdout + go.stderr).strip().splitlines()[-1:], flush=True)
        if go.returncode:
            print(go.stdout + go.stderr)
            print("suite not started: the server's tests fail")
            return
        args, essential = (ESSENTIAL if args[0] == "--essential" else FULL), True
    named = bool(args) and not essential     # tests asked for by name run whatever their state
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
        if not os.path.exists(BL_PORT):
            # the relays were already "plugged" and the VM does not have the device (2026-12-03: after a VM restart
            # VMware attached nothing until a real replug): cut all four wires, then plug
            relay([{1, 2, 3, 4}, set()], [3000])
            t0 = time.time()
            while time.time() - t0 < 20 and not os.path.exists(BL_PORT):
                time.sleep(0.2)
        print(f"USB-C 1 plugged back by the relay box: console {'back' if os.path.exists(BL_PORT) else 'STILL MISSING'}",
              flush=True)
    if not wedge_check("before the batch"):
        print("batch not started: the BLE core is wedged (power-cycle the board)")
        sys.exit(1)
    if not crash_check("before the batch"):
        print("batch not started: see the crash record above")
        sys.exit(1)
    for i, (r, x) in enumerate(jobs):
        d = os.path.dirname(r)
        name = os.path.basename(d)
        # a hand step verified once is not asked again (user 2026-11-27: "dont run hand steps which already verified
        # once, mark test as skipped"): a test that needs a hand (harness.Run.hand) and whose README says pass is
        # skipped in a batch; named on the command line it runs
        st = re.search(r"^Status: \*\*([^*]*)", open(os.path.join(d, "README.md")).read(), re.M)
        if not named and ".hand(" in open(r).read() and st and st.group(1).startswith("pass"):
            print(f"\n===== {name} =====\nSKIPPED: hand steps, verified ({st.group(1)[:90]})", flush=True)
            summary.append(f"{name:40s} SKIPPED: hand steps, verified once")
            continue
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
        if rc != 0 and not keep_going:
            # stop on any issue (user 2026-10-30, again 2026-12-03 "always stop and investigate all issues"): a failed
            # test is investigated before the next one runs; later runs on a faulty state are void
            summary.append(f"{name:40s} FAILED: batch stopped here, investigate before the next test (--keep-going to run on)")
            crash_check(f"after {name}")
            break
        if not crash_check(f"after {name}"):
            summary.append(f"{name:40s} BL616 CRASH RECORD: batch stopped (see above)")
            break
        if not wedge_check(f"after {name}"):
            summary.append(f"{name:40s} BLE CORE WEDGE after this test: batch stopped (see above)")
            break
    print("\n===== summary =====")
    print("\n".join(summary))
    if any(" rc=0 " not in l and "SKIPPED" not in l for l in summary):
        sys.exit(1)        # a failed test, a crash record or a wedge: the caller's exit code says so


if __name__ == "__main__":
    main()

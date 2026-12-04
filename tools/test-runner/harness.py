"""Unattended test runs that fill the standard metrics (check_tests.py, skill feeder-test-metrics) of a test README -
only cells that still say **MISSING**; readings already recorded are never overwritten.

A test's run.py:

    from harness import Run
    r = Run(__file__)                   # reads the README; the BLE core wedge and the crash record checked first
    r.sample("idle")                    # BL616 `mem` (+ lwIP), `metrics` (tdie, bat, vdd, chg)
    ... the test's own steps; r.sample() after each repeated one, r.leak_from = len(r.samples) where the repeats
        start (mem_leak.py's verdict over >= 8); r.tcp_check("check-in") after each network operation ...
    r.user_step("Setup Done", secs)     # a user-facing wait: over 15 s is a failed check (skill feeder-test-speed)
    r.set("speed", "...")               # Speed against the top, and the test's own rows (a regex of the row name)
    r.finish("result text", ok=True)    # fills MISSING cells, the run + obstacles into HISTORY.md

Keys (REQUIRED of check_tests.py, in order): boot share runtime speed current voltage energy perday temp memory
image flags features optimised; or a regex of a row name.
Filled by the harness while still MISSING: boot (r.reboot(); finish() times one itself when the test did not),
runtime, voltage (bat / vdd of the samples), temp, memory (+ leak and TCP verdicts), image, flags; share and features
as n/a while no floor image exists; current, energy, perday as n/a "not metered" unless the run set them (r.energy()).
The crash record is checked at the start (a record there: not run) and at the end (a record left: FAIL), as
run_tests.py does around every test (skill firmware-crash-recorder 3).
"""
import datetime
import glob
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from bench import BL_PORT, bl, bl_back, crash_decoded, crash_state, log, xhci_reset   # noqa: E402
from check_tests import FLOOR_NA, MISSING, REQUIRED, metric_rows, metrics_block   # noqa: E402
from mem_leak import leak_verdict   # noqa: E402

IMAGES = {"main": "firmware/bl616_main/build/build_out/*_bl616.bin",
          "setup": "firmware/bl616_setup/build/build_out/*_bl616.bin"}
# the flags of the builds (firmware/bl616_*/defconfig: no CONFIG_GCC_OPTIMISE_LEVEL, the SDK's default)
FLAGS = "BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO"
KEYS = {k: i for i, k in enumerate(["boot", "share", "runtime", "speed", "current", "voltage", "energy", "perday",
                                    "temp", "memory", "image", "flags", "features", "optimised"])}
USER_WAIT_S = 15            # every user-facing wait (user rule): above it the step fails
NOT_METERED = ("n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill "
               "feeder-test-metrics 4)")
MEM_RE = r"free (\d+) largest (\d+) min (\d+) blocks (\d+) used (\d+) tasks (\d+) deleted (\d+)"
LWIP_RE = r"lwip: heap used (\d+) max (\d+) avail (\d+) err (\d+), tcp seg used (\d+) max (\d+) err (\d+)"


class Run:
    def __init__(self, run_py):
        self.dir = os.path.dirname(os.path.abspath(run_py))
        self.name = os.path.basename(self.dir)
        self.readme = os.path.join(self.dir, "README.md")
        self.date = datetime.datetime.utcnow().strftime("%Y-%m-%d")
        self.t0 = time.time()
        self.values, self.samples, self.boots, self.notes, self.obstacles = {}, [], [], [], []
        self.checks = []                        # (name, ok, detail) the harness adds itself (user_step, tcp_check)
        self.leak_from = 0                      # first sample of the repeated phase (the leak verdict's window)
        self.leak = False
        self.tcp_ops, self.tcp_left = 0, []     # network operations checked, connections left after one
        text = open(self.readme).read()
        self.rows = metric_rows(metrics_block(text).group(1))
        self.missing = [c[0] for _, c in self.rows if MISSING in c[1]]
        log(f"{self.name}: {len(self.missing)} metric rows MISSING: {', '.join(self.missing) or 'none'}")
        # every test, alone or in run_tests.py: no run on a wedged BLE core (skill bl616-ble-low-power 5); finish()
        # checks again, a run that leaves it wedged fails. The phone's adb first, in every session: under
        # run_tests.py it is done once per batch (FEEDER_PHONE_SESSION inherited)
        from phone import session_start, wedge
        if not os.environ.get("FEEDER_PHONE_SESSION"):
            session_start()
        why = wedge()
        if why:
            self.obstacle(why)
            self.finish(f"not run: {why.split(' (')[0]}.", False)
            sys.exit(1)
        # the crash record before the run (skill firmware-crash-recorder 3): an earlier crash is not this test's;
        # it is decoded into HISTORY.md and the run stops (stop on any issue)
        if os.path.exists(BL_PORT):
            state = crash_state()
            if state != "none":
                why = ("no answer to `crash`: the firmware has no crash recorder" if state == "missing" else
                       "a crash record before the run (decoded below; `crash clear` once understood):\n\n```\n"
                       + crash_decoded(state).strip() + "\n```")
                self.obstacle(why)
                self.finish(f"not run: {why.splitlines()[0]}", False)
                sys.exit(1)

    # --- which row a key means ---------------------------------------------------------------------------------
    def row(self, key):
        names = [c[0] for _, c in self.rows]
        pat = REQUIRED[KEYS[key]][1] if key in KEYS else key
        hit = [n for n in names if re.search(pat, n)]
        return hit[0] if hit else None

    def need(self, key):
        return self.row(key) in self.missing

    def set(self, key, value):
        self.values[key] = value

    # --- board ---------------------------------------------------------------------------------------------------
    def reboot(self, secs=20):
        """`reboot`, timed in its steps (the Boot row): the port gone, the port back (the ROM, boot2, the firmware's
        start and the USB enumeration through the VM), the shell answering. Seconds to the shell, None if not in
        secs (an obstacle)"""
        t0 = time.time()
        bl("reboot", 0.2)
        gone = back = None
        while time.time() - t0 < secs:
            if gone is None and not os.path.exists(BL_PORT):
                gone = time.time() - t0
            if gone is not None and os.path.exists(BL_PORT):
                back = time.time() - t0
                break
            time.sleep(0.02)
        t = bl_back(max(1, secs - (time.time() - t0)))
        if t is None:
            # the bench first: this VM's USB controller at times misses the board's re-enumeration (2026-11-27: twice
            # in one afternoon, tests 102 and 116); one reset of it, then the board is judged. Not a boot time
            xhci_reset()
            if bl_back(secs) is None:
                self.obstacle(f"the BL616 shell did not answer within {secs} s of `reboot`, nor after a reset of the "
                              "VM's USB controller")
                return None
            log("reboot: the board answered only after the VM's USB controller was reset (the bench, not the board)")
            return time.time() - t0
        total = time.time() - t0
        self.boots.append((total, gone, back))
        log(f"reboot: port gone {gone if gone is None else round(gone, 2)} s, back "
            f"{back if back is None else round(back, 2)} s, shell {total:.2f} s")
        return total

    def home(self):
        """`motor home` before a test moves the motor (user 2026-11-26: "before each test you need to rehome"): never
        start from a position carried over. The home's offset from the old position in steps (after a short homing: the rest
        position's count); an obstacle and None when not found. Start it only where the search cannot reach an end rib (motor.h, tests/test015)."""
        out = bl("motor home", 45, r"motor: home .*\n")
        # from the rest position the homing is the short one: it finds the magnet's edge and ends on the rest position
        # again, off the magnet by design (motor.c motor_home(); seen again since the rest-position fix of 2026-12-02)
        m = re.search(r"motor: home( \(short\))? at (-?\d+)", out)
        if not m or (not m.group(1) and "hall: on" not in bl("hall", 2)):
            self.obstacle("`motor home` before the test did not find home: " + out.strip()[-120:])
            return None
        log(f"home{m.group(1) or ''}: at {m.group(2)} steps " + ("(the rest position)" if m.group(1) else "from the old position"))
        return int(m.group(2))

    def sample(self, label):
        """the BL616's heap and lwIP (`mem`) and `metrics` (die temperature, battery, VDD, USB power); nothing without
        a console"""
        s = {"label": label, "t": time.time() - self.t0}
        out = bl("mem", 1.5, r"deleted \d+[^\n]*\n(?:lwip[^\n]*\n)*[\s\S]*?/>|not found")
        m = re.search(MEM_RE, out)
        s["bl_mem"] = tuple(int(x) for x in m.groups()) if m else None
        m = re.search(LWIP_RE, out)
        s["lwip"] = tuple(int(x) for x in m.groups()) if m else None
        s["tcp"] = re.findall(r"lwip: tcp (?!seg)([^\n]*)", out)
        met = bl("metrics", 3, r"metrics: [^\n]*\n|not found")
        for key in ("tdie", "bat", "vdd", "chg"):
            m = re.search(rf"\b{key}=(-?\d+)", met)
            s[key] = int(m.group(1)) if m else None
        s["die"] = s["tdie"] / 10 if s["tdie"] is not None else None
        self.samples.append(s)
        log("sample", label, {k: v for k, v in s.items() if k not in ("label", "t") and v})
        return s

    def tcp_check(self, op):
        """after a network operation (check-in, download, crash upload): no TCP connection left open on the BL616
        (only TIME_WAIT, lwIP's own close, is let through) and the lwIP error counters not rising (skill
        feeder-test-metrics 5b; check-ins left in LAST_ACK once filled the lwIP heap). A failed check"""
        t0 = time.time()
        while True:             # a connection still closing right after the operation's last line: polled up to
            s = self.sample(f"after {op}")      # 2 s (2-3x a FIN exchange on the bench), then judged
            if not [t for t in s["tcp"] if not t.startswith("TIME_WAIT")] or time.time() - t0 > 2:
                break
            time.sleep(0.2)
        self.tcp_ops += 1
        if s["lwip"] is None:
            # the setup firmware switches its radio and network stack off after its exchange (a low-power firmware):
            # by then `mem` has no lwip line (tests/test117 step 7, 2026-11-27: there in one run, gone in the next).
            # No stack, no connection left: passes when no connection is listed either
            ok = not s["tcp"]
            self.checks.append((f"no TCP left after {op}", ok, "the network stack already down" if ok else
                                "no lwip line in `mem` but connections listed: " + "; ".join(s["tcp"])))
            return ok
        open_ = [t for t in s["tcp"] if not t.startswith("TIME_WAIT")]
        first = next((x["lwip"] for x in self.samples if x.get("lwip")), s["lwip"])
        err_up = s["lwip"][3] > first[3] or s["lwip"][6] > first[6]
        ok = not open_ and not err_up
        if open_:
            self.tcp_left += open_
        self.checks.append((f"no TCP left after {op}", ok,
                            "" if ok else ("; ".join(open_) + (" lwIP err rose" if err_up else ""))))
        return ok

    def user_step(self, name, secs, exception=None):
        """a user-facing wait (a person watching the app): it ends under USER_WAIT_S or the step fails (skill
        feeder-test-speed 6). exception: the reason a step may take longer, only the user's own exception (the setup
        on the cell): then it is only logged"""
        ok = secs is not None and (secs <= USER_WAIT_S or exception is not None)
        detail = f"{secs:.1f} s" if secs is not None else "none"
        if exception and secs is not None and secs > USER_WAIT_S:
            detail += f" (allowed: {exception})"
            self.notes.append(f"{name}: {detail}")
        self.checks.append((f"{name} under {USER_WAIT_S} s", ok, detail))
        return ok

    def hand(self, what, detect, secs):
        """a hand step that no relay can do (a magnet taped over, a disc looked at, a meter read): the user told
        exactly what to do in one line, then detect() polled every 0.2 s until it returns a value; None at the bound
        (the step fails, never a fallback wait)"""
        log(f"HAND STEP, now: {what} (waiting {secs:.0f} s)")
        t0 = time.time()
        while time.time() - t0 < secs:
            v = detect()
            if v:
                log(f"hand step done in {time.time() - t0:.1f} s")
                return v
            time.sleep(0.2)
        self.obstacle(f"hand step not done in {secs:.0f} s: {what}")
        return None

    def energy(self, ma, s, v, per_day=None, idle_ma=0.0, what="operation"):
        """current -> power -> energy (skill feeder-test-metrics 4): P = I x V (the cell's voltage, never 5 V USB),
        E = P x t, Q = I x t; the activity's cost over idle; per day with n per day. Sets the energy (and per day)
        rows; returns the text"""
        rise = ma - idle_ma
        p = rise * v                            # mW
        e = p * s                               # mJ
        q = rise * s / 3.6                      # uAh
        txt = f"{p:.0f} mW over {idle_ma:g} mA idle, {e:.0f} mJ ({q:.1f} uAh) per {what} ({s:.2f} s at {v:.2f} V)"
        self.set("energy", txt + f" ({self.date})")
        if per_day:
            self.set("perday", f"{q * per_day / 1000:.3f} mAh/day at {per_day} {what}s a day ({self.date})")
        return txt

    def obstacle(self, text):
        self.obstacles.append(text)
        log("OBSTACLE", text)

    # --- the standard values from the samples ------------------------------------------------------------------
    def derived(self):
        d = {}
        if self.boots:
            tot = sorted(b[0] for b in self.boots)
            longest = max(self.boots, key=lambda b: b[0])
            g, bk, t = longest[1] or 0, longest[2] or 0, longest[0]
            d["boot"] = (f"`reboot` -> shell {tot[len(tot) // 2]:.2f} / {tot[-1]:.2f} s (median / max of {len(tot)}); "
                         f"slowest: port gone {g:.2f} s, enumerated +{bk - g:.2f} s, shell +{t - bk:.2f} s "
                         f"({self.date}, run.py)")
        d["share"] = FLOOR_NA
        d["features"] = FLOOR_NA
        d["runtime"] = f"{time.time() - self.t0:.0f} s automated (run.py, {self.date}), no setup"
        for key in ("current", "energy", "perday"):
            d[key] = NOT_METERED
        bat = [s["bat"] for s in self.samples if s.get("bat")]
        vdd = [s["vdd"] for s in self.samples if s.get("vdd")]
        if bat or vdd:
            usb = any(s.get("chg") for s in self.samples)
            d["voltage"] = (f"VBAT min {min(bat) if bat else '-'} mV (`bat`), VDD min {min(vdd) if vdd else '-'} mV "
                            f"over {len(self.samples)} samples" +
                            (", on USB power (the charger's voltage, not the cell under load)" if usb else "") +
                            f" ({self.date})")
        die = [s["die"] for s in self.samples if s.get("die") is not None]
        if die:
            d["temp"] = f"BL616 die {die[0]:.1f} / {max(die):.1f} / {die[-1]:.1f} C (`metrics` tdie) ({self.date})"
        bm = [s["bl_mem"] for s in self.samples if s.get("bl_mem")]
        lbm = [s["bl_mem"] for s in self.samples[self.leak_from:] if s.get("bl_mem")]
        if bm:
            parts = [f"BL616 free {bm[0][0]} / min {min(b[2] for b in bm)} / {bm[-1][0]} B, blocks "
                     f"{bm[0][3]} -> {bm[-1][3]}, deleted {max(b[6] for b in bm)}"]
            if len(lbm) < 8:
                parts.append(f"leak: n/a, {len(lbm)} snapshots of a repeated operation (mem_leak.py needs >= 8)")
            else:
                leak, why = leak_verdict([{"free": b[0], "blocks": b[3], "deleted": b[6]} for b in lbm])
                parts.append(f"{why.split(':')[0]} (mem_leak.py, {len(lbm)} snapshots)")
                self.leak = self.leak or leak
            lw = [s["lwip"] for s in self.samples if s.get("lwip")]
            if lw:
                parts.append(f"lwIP heap used {lw[0][0]} -> {lw[-1][0]} B (max {max(x[1] for x in lw)}), err "
                             f"{lw[-1][3]}, tcp seg err {lw[-1][6]}; TCP left after {self.tcp_ops} network ops: "
                             f"{'; '.join(self.tcp_left) or 'none'}")
            d["memory"] = "; ".join(parts) + f" ({self.date})"
        img = [f"{k} {os.path.getsize(f[0])} B" for k, p in IMAGES.items() if (f := glob.glob(os.path.join(REPO, p)))]
        if img:
            d["image"] = ", ".join(img) + f" (the builds in firmware/, {self.date})"
        d["flags"] = FLAGS + f" ({self.date})"
        return d

    # --- write back ----------------------------------------------------------------------------------------------
    def history(self, run, obstacles):
        """the run and its obstacles into HISTORY.md, newest first; the README keeps only what is current (its
        Result and Status are written by hand from the run)"""
        p = os.path.join(self.dir, "HISTORY.md")
        h = open(p).read() if os.path.exists(p) else (f"# {self.name}: history\n\nEarlier runs, superseded findings "
                                                      "and obstacles, newest first. Current state: README.md.\n\n"
                                                      "## Runs\n\n## Obstacles\n")
        h = h.replace("## Runs\n\nNone yet.\n", "## Runs\n", 1)
        h = h.replace("## Runs\n", "## Runs\n" + run + "\n", 1)
        if obstacles:
            h = h.replace("## Obstacles\n\nNone yet.\n", "## Obstacles\n", 1)
            h = h.replace("## Obstacles\n", "## Obstacles\n\n" + "\n".join(obstacles) + "\n", 1)
        open(p, "w").write(h)

    def finish(self, result, ok=True):
        try:
            from cable import plug_back
            plug_back()                 # USB-C 1 back on the bench if the test left it out (the next test's start)
        except Exception as e:          # noqa: BLE001 - the run's verdict still gets written
            log(f"plug back: {e!r}")
        if not result.startswith("not run"):
            from phone import wedge
            why = wedge()
            if why:
                ok = False
                result = result.rstrip() + f" BLE core WEDGED after this run: {why}"
                self.obstacle(why)
            if os.path.exists(BL_PORT):
                if not self.boots and self.need("boot"):
                    self.reboot()       # the Boot row in every run (run_tests.py reboots between tests anyway)
                if not self.samples or self.samples[-1]["t"] < time.time() - self.t0 - 5:
                    self.sample("end")
                state = crash_state()   # left for run_tests.py's check to decode and clear
                if state != "none":
                    ok = False
                    why = ("no answer to `crash` at the end" if state == "missing" else
                           "a crash record after the run:\n\n```\n" + crash_decoded(state).strip() + "\n```")
                    result = result.rstrip() + f" Crash record at the end: {why.splitlines()[0]}"
                    self.obstacle(why)
        failed = [c for c in self.checks if not c[1]]
        if failed:
            ok = False
            result = result.rstrip() + " Harness checks failed: " + "; ".join(
                f"{n} ({d})" if d else n for n, _, d in failed) + "."
        vals = self.derived()
        vals.update(self.values)
        if self.leak:
            ok = False
            self.obstacle("memory leak (mem_leak.py verdict in the Memory row): a leak fails the test")
        text = open(self.readme).read()
        filled = []
        for key, v in vals.items():
            if v is None:
                continue
            name = self.row(key)
            if name is None or name not in self.missing:
                continue
            for line, cells in self.rows:
                if cells[0] == name and MISSING in cells[1]:
                    parts = line.split("|")
                    parts[2] = f" {v} "
                    text = text.replace(line, "|".join(parts), 1)
                    filled.append(name)
        run = (f"\n### Automated run {self.date} (run.py, {time.time() - self.t0:.0f} s): "
               f"{'pass' if ok else '**FAIL**'}\n\n{result.strip()}\n")
        if self.notes:
            run += "\n" + "\n".join(f"- {n}" for n in self.notes) + "\n"
        open(self.readme, "w").write(text.rstrip("\n") + "\n")
        self.history(run, [f"- {o} ({self.date}, automated run)" for o in self.obstacles])
        left = [n for n in self.missing if n not in filled]
        log(f"{self.name}: {'PASS' if ok else 'FAIL'}; filled {len(filled)}: {', '.join(filled) or '-'}; "
            f"still MISSING {len(left)}: {', '.join(left) or '-'}; run in HISTORY.md - README Status/Result by hand")
        return ok


def checks_summary(checks):
    """'n/m checks pass.' + the failed ones: every run.py's result line"""
    failed = [c for c in checks if not c[1]]
    s = f"{len(checks) - len(failed)}/{len(checks)} checks pass."
    if failed:
        s += " Failed: " + "; ".join(f"{n} ({d})" if d else n for n, _, d in failed) + "."
    return s, not failed

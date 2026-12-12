#!/usr/bin/env python3
"""test120: the fallback feeding switch from the setup firmware (DESIGN.md 3.3, 11; fallback.c, switch_to_main.c,
presence.c). With the server lost the setup firmware switches to the main firmware FALLBACK_FEED_S (7 h) after the
last feeding (reason `fallback`); the main firmware gives one serving, keeps its record in the feeding log and tries
the server: not answered -> straight back to setup (`lost`); answered -> it stays and the records reach the server.
Only the switch cycle and its timing here (the feeding until out of granules is test128).

THE MOTOR MOVES: one serving per cycle, on the simulated chamber (`feed mode sim 50`: the beams faked, the discs
really turn), re-homed first (`motor home`). USB-C 1 stays on the bench (the console in both firmwares); the server is
stopped and started over ssh.

No 7 h wait: `fallback period <s>` (the setup firmware's RAM override, gone with every reset, so set again in every
cycle). The check-in task takes a new period only at its next wake, so `switch_to_main now` follows it (a check-in
that fails with the server stopped). The board's check-in interval is held at 3600 s for the run: on USB power the
setup firmware checks in at that interval by itself, which would end setup before the fallback once the server is
back.
    tests/test120-presence-retry/run.py [--stress]      (2 cycles; --stress 8, the leak test)
"""
import fcntl
import json
import os
import re
import sys
import time
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, wifi_credentials   # noqa: E402
from mem_leak import leak_verdict   # noqa: E402
from phone import (SERVER, board_checkin, board_id, creds, device, firmware, intervals, online, register,   # noqa: E402
                   server_start, server_stop, to_firmware, want)

CYCLES = 8 if "--stress" in sys.argv else 2
FALLBACK_FEED_S = 25200     # the product period (fallback.h)
FEEDLOG_N = 4               # the feeding log keeps the last four records (feedlog.h): what can reach the server
HOLD_S = 3600               # the check-in interval for the run (the firmware's maximum): only the fallback ends setup
GAP_S = 35                  # the next fallback after the setup firmware's console: two failed check-ins (~10 s each:
#                             its start's and the asked one that takes the period) + a countdown to read
SERVER_S = 20               # more room in the cycle the server comes back in: its start (ssh, ~3 s; bound 15 s)
SLACK_S = 15                # the switch after the period's end (the port gone): ~1 s expected
BOOT_S = 25                 # a slot switch -> the other firmware's console: ~5.5 s, 2-3x + one VM USB reset (test111)
FEED_S = 120                # one serving on the simulated chamber: ~45 s expected (tests/test136: order -> report
#                             57-59 s with its check-in), 2-3x
FAIL_S = 15                 # one failed contact with the server stopped (join, refused at once): ~7-10 s (test119)
ANSWER_S = 15               # one answered contact (join, mTLS, the report): ~7 s
TOP_S = 5.5                 # a slot switch -> the console on the same BL616 and bench VM
SIM = "feed mode sim 50"    # the simulated chamber as tools/test-runner/e2e.py sets it (in 50 %/s, out x 2)

_lock = open(__file__)
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("test120: another run.py is running")

r = Run(__file__)
checks, cycles, mems, bats = [], [], [], []


class Stop(Exception):
    """a step failed: the later steps depend on it"""


def check(name, ok, detail="", stop=False):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)
    if stop and not ok:
        raise Stop(name)


def ask(c, secs=2, until=None):
    return re.sub(r"\x1b\[[0-9;]*m", "", bl(c, secs, until))


def fallback(period=None):
    """`fallback` / `fallback period <s>` (fallback.c: "fallback: last feeding A s ago, next in L s (period P s[, test
    override until a reset])"): {ago, left, period, override, t: when read}, None without that line"""
    for _ in range(2):                          # a first command after the port opened can go unanswered
        m = re.search(r"fallback: last feeding (\d+) s ago, next in (\d+) s \(period (\d+) s(, test override until a "
                      r"reset)?\)", ask("fallback" if period is None else f"fallback period {period}", 2,
                                        r"fallback: [^\n]*\n|not found"))
        if m:
            return {"ago": int(m.group(1)), "left": int(m.group(2)), "period": int(m.group(3)),
                    "override": bool(m.group(4)), "t": time.time()}
    return None


def switches():
    """the slot switches the firmware counted since the last good check-in (`metrics` sw)"""
    m = re.search(r"\bsw=(\d+)", ask("metrics", 3, r"metrics: [^\n]*\n|not found"))
    return int(m.group(1)) if m else None


def feed_mode(c="feed mode"):
    """`feed mode` (feed.c): the command that sets the mode it answers, None without an answer"""
    m = re.search(r"feed: mode (?:sim, in (\d+) %/s, out x (\d+)|real)", ask(c, 3, r"feed: mode [^\n]*\n|not found"))
    if not m:
        return None
    return f"feed mode sim {m.group(1)} {m.group(2)}" if m.group(1) else "feed mode real"


def newest():
    m = re.search(r"feedlog: newest (\d+)", ask("feedlog", 3, r"feedlog: newest \d+, last order -?\d+|not found"))
    return int(m.group(1)) if m else None


def fed(seq, secs):
    """the main firmware's feeding `seq` ended (`feedlog`: "feedlog: <seq> <result>, order <n>, servings <n>, ...,
    bat min <mV> mV, at <unix>"; `started` while it runs): (result, order, servings, bat min mV), None if not in secs
    or the main firmware left first"""
    t0 = time.time()
    while time.time() - t0 < secs:
        out = ask("feedlog", 3, r"feedlog: newest \d+, last order -?\d+|not found")
        m = re.search(rf"feedlog: {seq} (\w+), order (-?\d+), servings (\d+),[^\n]*bat min (-?\d+) mV", out)
        if m and m.group(1) != "started":
            return m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        if "feedlog:" not in out and firmware() != "main":
            return None
        time.sleep(0.5)
    return None


def settled(secs):
    """the setup firmware's check-ins over (`switch_to_main`): "check-in failed" in three reads in a row (between
    its start's check-in and the asked one the state is "running" again at once); (True, the state line)"""
    t0, row, line = time.time(), 0, ""
    while time.time() - t0 < secs and row < 3:
        out = ask("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found")
        m = re.search(r"switch_to_main: [^\n]*", out)
        line = m.group(0).strip() if m else out.strip()[-90:]
        row = row + 1 if "check-in failed" in line else 0
        time.sleep(0.3)
    return row >= 3, line


def gone(secs):
    """when the console's port went (the switch's reset), None if not in secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if not os.path.exists(BL_PORT):
            return time.time()
        time.sleep(0.05)
    return None


def reports(dev):
    """the feeding reports the server holds for the board, by their number (GET /v1/devices/<id>/feeds)"""
    try:
        with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}/feeds?n=30", timeout=5) as f:
            return {x["seq"]: x for x in json.loads(f.read()) if x.get("seq")}
    except OSError as e:                        # one call lost: the poll asks again
        log(f"server: feeds: {e!r}")
        return {}


def until(pred, secs, step=0.3):
    """seconds until pred() holds, None if not in secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if pred():
            return time.time() - t0
        time.sleep(step)
    return None


def arm(tag, extra=0):
    """in the setup firmware, its console just up, the server stopped: the next fallback set GAP_S (+ extra) from now
    with the RAM override, taken by the check-in task at the check-in asked at once; both check-ins (the start's and
    this one) fail and it stays"""
    f = fallback()
    check(f"{tag}: `fallback` answers in the setup firmware", f is not None, stop=True)
    period = max(10, f["ago"] + GAP_S + extra)
    f = fallback(period)
    check(f"{tag}: `fallback period {period}` taken as a RAM override", f is not None and f["period"] == period
          and f["override"], str(f), stop=True)
    bl("switch_to_main now", 1, r"check-in now|not found")      # the task's next wake: it takes the new period
    ok, st = settled(2 * FAIL_S + 5)
    check(f"{tag}: the setup firmware's check-ins fail with the server stopped, it stays", ok, st, stop=True)
    r.tcp_check(f"{tag}: the setup firmware's failed check-ins")
    mems.append(r.samples[-1]["bl_mem"])


def switch(tag):
    """the fallback switch: the countdown read, the port gone at the period's end (not before), the main firmware's
    console; (when the port went, when the main firmware answered, seconds past the period's end)"""
    f = fallback()
    check(f"{tag}: no switch before the period: `fallback` counts down", f is not None and f["override"]
          and f["left"] > 0, str(f), stop=True)
    t_gone = gone(f["left"] + SLACK_S)
    waited = t_gone - f["t"] if t_gone else None
    check(f"{tag}: the switch at the period's end, not before, at most {SLACK_S} s after", t_gone is not None
          and waited >= f["left"] - 2, f"{waited:.1f} s after `fallback` said next in {f['left']} s" if t_gone else
          f"the console still there {f['left'] + SLACK_S} s later", stop=True)
    t = to_firmware("main", secs=BOOT_S)
    t_main = time.time()
    check(f"{tag}: the main firmware's console", t is not None, f"{t_main - t_gone:.1f} s after the port went",
          stop=True)
    return t_gone, t_main, waited - f["left"]


def serving(tag, seq, t_main):
    """the fallback run's serving: feeding `seq` in the log, ok, no order; when it was seen ended"""
    rec = fed(seq, FEED_S)
    t_fed = time.time()
    check(f"{tag}: one serving on the simulated chamber: feeding {seq} ok, 1 serving, no order (`feedlog`)",
          rec is not None and rec[:3] == ("ok", 0, 1), f"{rec}, {t_fed - t_main:.0f} s after the console", stop=True)
    if rec[3] > 0:
        bats.append(rec[3])
    return t_fed


def cycle(n):
    """one period with the server stopped: setup -> main (fallback), one serving, one failed try, back (lost)"""
    tag = f"cycle {n}"
    sw0 = switches()
    arm(tag)
    t_gone, t_main, late = switch(tag)
    t_fed = serving(tag, n0 + n, t_main)
    t = to_firmware("setup", secs=2 * FAIL_S + BOOT_S)      # the report's and the check-in's failed contact, the switch
    t_setup = time.time()
    check(f"{tag}: the server not answering: back in the setup firmware by itself (lost)", t is not None,
          f"{t_setup - t_fed:.1f} s after the serving, {t_setup - t_gone:.1f} s after the switch" if t is not None
          else str(firmware()), stop=True)
    f, sw1 = fallback(), switches()
    check(f"{tag}: the period counts from this serving, the override gone with the reset", f is not None
          and f["ago"] <= time.time() - t_main + 1 and f["period"] == FALLBACK_FEED_S and not f["override"], str(f))
    check(f"{tag}: exactly one cycle: two slot switches counted (`metrics` sw)", sw0 is not None and sw1 == sw0 + 2,
          f"sw {sw0} -> {sw1}")
    cycles.append({"late": late, "boot": t_main - t_gone, "feed": t_fed - t_main, "back": t_setup - t_fed,
                   "all": t_setup - t_gone})


def mid(v):
    return sorted(v)[len(v) // 2]


ssid, psk = wifi_credentials()
if not os.path.exists(BL_PORT) or firmware() not in ("main", "setup") or creds() != want(ssid, psk):
    r.obstacle("needs the pair with the bench network stored")
    r.finish("not run: not the pair with the bench network.", False)
    sys.exit(1)
dev = board_id()
stopped, mode0, answered = "", None, {}
try:
    # 0. the start: this phone a user (the answered try must get 200, not 410), the main firmware, the chamber
    #    simulated, the motor re-homed, the check-in interval held long
    register(dev)
    t = to_firmware("main", "switch_to_main now", secs=60)
    check("start: the main firmware", t is not None, str(firmware()), stop=True)
    mode0 = feed_mode()
    check("start: the feeding mode read (`feed mode`), restored at the end", mode0 is not None, str(mode0), stop=True)
    check(f"start: the chamber simulated (`{SIM}`): every serving of the run on fake beams", feed_mode(SIM)
          == f"{SIM} 2", stop=True)
    home = r.home()
    check("start: the motor re-homed (`motor home`, the Hall on)", home is not None,
          f"home {home} steps from the old position" if home is not None else "", stop=True)
    n0 = newest()
    check("start: the feeding log read (`feedlog`)", n0 is not None, f"newest {n0}", stop=True)
    intervals(dev, checkin=HOLD_S)
    t = until(lambda: board_checkin() == HOLD_S, 15)
    check(f"start: the board's check-in interval held at {HOLD_S} s", t is not None, f"every {board_checkin()} s",
          stop=True)
    r.tcp_check("the main firmware's check-in")

    # 1 / 2. the cycles with the server stopped (the trigger to setup: `switch_to_setup lost`; the three failed
    #        contacts themselves are test119)
    server_stop()
    t = to_firmware("setup", "switch_to_setup lost", secs=BOOT_S)
    check("the server stopped, the setup firmware (lost)", t is not None, str(firmware()), stop=True)
    for n in range(1, CYCLES + 1):
        cycle(n)

    # 3. the real period: after a `reboot` (the override gone) the setup firmware's `fallback` says 7 h
    t = r.reboot()
    check("reboot in setup: the console back, still the setup firmware", t is not None and firmware() == "setup",
          f"{t:.1f} s" if t is not None else "", stop=True)
    f = fallback()
    check(f"after a reboot the period is the product's {FALLBACK_FEED_S} s (7 h), no override", f is not None
          and f["period"] == FALLBACK_FEED_S and not f["override"] and abs(f["ago"] + f["left"] - FALLBACK_FEED_S) <= 1,
          str(f))

    # 4. the server back between two periods: the next fallback's try is answered, the board stays, the records of
    #    the run still in the log reach the server
    arm("server back", SERVER_S)
    try:
        server_start()
        register(dev)
        up = ""
    except OSError as e:
        up = repr(e)
    check("server back: the server started and answers", not up, up, stop=True)
    t_gone, t_main, late = switch("server back")
    last = n0 + CYCLES + 1
    t_fed = serving("server back", last, t_main)
    kept = list(range(max(n0 + 1, last - FEEDLOG_N + 1), last + 1))
    t1 = until(lambda: max(reports(dev) or [0]) >= kept[0], ANSWER_S)
    check(f"server back: the try answered: the first report (feeding {kept[0]}) at the server within {ANSWER_S} s",
          t1 is not None, f"{t1:.1f} s after the serving" if t1 is not None else "")
    t2 = until(lambda: max(reports(dev) or [0]) >= last, len(kept) * ANSWER_S)
    got = reports(dev)
    check(f"server back: every record still in the log at the server (feedings {kept[0]}..{last}, the log keeps "
          f"{FEEDLOG_N}), each ok", t2 is not None and all(got.get(s, {}).get("result") == "ok" for s in kept),
          f"{(t1 or 0) + (t2 or 0):.1f} s after the serving; " + ", ".join(
              f"{s} {got.get(s, {}).get('result', 'not there')}" for s in kept))
    t = until(lambda: re.search(r"last check-in state 0x03 [^\n]*missed 0 \(",
                                ask("presence", 2, r"missed \d+ \(lost at[^)]*\)|not found")), FAIL_S)
    check("server back: the check-in answered, the board stays in the main firmware", t is not None
          and firmware() == "main", str(firmware()))
    every = device(dev).get("intervals", {}).get("checkin")
    check("server back: it checks in at the server's interval, present", board_checkin() == every and online(dev),
          f"board every {board_checkin()} s, server {every} s")
    out = bl("presence now", 10, r"\[WIFI_CHK\] check of [^\n]*state 0x[0-9a-f]+|not found")
    check("server back: a check-in now ends", "[WIFI_CHK]" in out, out.strip()[-80:])
    r.tcp_check("the answered check-in")
    answered = {"late": late, "first": t1, "all": (t1 or 0) + (t2 or 0) if t2 is not None else None, "n": len(kept)}
except Stop as e:
    stopped = str(e)
    log("stopped at:", e)
finally:
    # the samples from here on are the restore's, on another heap than the cycles': the harness's own verdict window
    # runs to the last sample, so it starts here; the cycles' verdict is made below
    r.leak_from = len(r.samples)
    # the bench as found: the server running, this phone a user, the main firmware with the bench network (a reset
    # cleared the override), the feeding mode as it was, the server's normal check-in interval
    try:
        server_start()
        register(dev)
    except OSError as e:
        log(f"restore: the server: {e!r}")
    if firmware() != "main":
        to_firmware("main", "switch_to_main now", secs=60)
    back, every = None, None
    if firmware() == "main":
        if mode0:
            back = feed_mode(mode0)
        try:
            intervals(dev)                      # 0: the server's default, taken at the check-in it asks at once
            every = device(dev).get("intervals", {}).get("checkin")
            until(lambda: board_checkin() == every, 15)
        except OSError as e:
            log(f"restore: the interval: {e!r}")
        r.tcp_check("the check-in after the restore")
    check("restored: the server up, the main firmware with the bench network, its normal check-in interval, the "
          "feeding mode as found", firmware() == "main" and creds() == want(ssid, psk) and every is not None
          and board_checkin() == every and back == mode0,
          f"{firmware()}, every {board_checkin()} s (server {every} s), {back} (was {mode0})")

if cycles:
    boots = [c["boot"] for c in cycles]
    row = (f"{len(cycles)} cycles, min / median / max: the switch {min(c['late'] for c in cycles):+.1f} / "
           f"{mid([c['late'] for c in cycles]):+.1f} / {max(c['late'] for c in cycles):+.1f} s from the period's end; "
           f"setup -> main -> setup {min(c['all'] for c in cycles):.0f} / {mid([c['all'] for c in cycles]):.0f} / "
           f"{max(c['all'] for c in cycles):.0f} s (median: console {mid(boots):.1f} s, the serving "
           f"{mid([c['feed'] for c in cycles]):.0f} s, the failed try and the switch back "
           f"{mid([c['back'] for c in cycles]):.0f} s)")
    if answered.get("first") is not None:
        row += (f"; the server back: the first report {answered['first']:.1f} s after the serving"
                + (f", all {answered['n']} in {answered['all']:.1f} s" if answered.get("all") is not None else ""))
    r.set(r"^Fallback cycle", row + f" ({r.date})")
    r.set("speed", f"fallback switch -> the main firmware's console median {mid(boots):.1f} s against {TOP_S} s (a "
                   f"slot switch on the same BL616 and VM) = {100 * TOP_S / mid(boots):.0f} % of the top speed "
                   f"({r.date})")
live = [b for b in mems if b]
if live:
    series = [{"free": b[0], "blocks": b[3], "deleted": b[6]} for b in live]
    if len(series) >= 8:
        leak, verdict = leak_verdict(series)
        check(f"no leak over the {len(series)} cycles (mem_leak.py)", not leak, verdict)
        verdict += f" (mem_leak.py, {len(series)} snapshots)"
    else:
        verdict = f"leak: n/a, {len(series)} snapshots (mem_leak.py needs >= 8: --stress runs 8 cycles)"
    r.set("memory", f"BL616 setup firmware after its failed check-ins, one snapshot per cycle: free {live[0][0]} / min "
                    f"{min(b[2] for b in live)} / {live[-1][0]} B, blocks {live[0][3]} -> {live[-1][3]}, deleted "
                    f"{max(b[6] for b in live)}; {verdict}; every cycle starts on a fresh heap (each switch is a "
                    f"reset); TCP left after {r.tcp_ops} network ops: {'; '.join(r.tcp_left) or 'none'} ({r.date})")
if bats:
    r.set("voltage", f"VBAT min {min(bats)} mV during the moves of {len(bats)} servings (`feedlog` bat min), on USB "
                     f"power with the cell fitted ({r.date})")
summary, ok = checks_summary(checks)
if stopped:   # the later steps never ran: not a pass
    summary += f" Stopped at: {stopped}."
    ok = False
r.finish(summary, ok)
sys.exit(0 if ok else 1)

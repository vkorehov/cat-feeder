#!/usr/bin/env python3
"""test126 (README.md): a failed feeding or an empty hopper beeps and blinks at the feeder, each its own rhythm, every
period, until the alarm is closed or a feeding succeeds. No ears and no eyes: the firmware prints every beep
(`buzz: <n> x <ms> ms at 4000 Hz (<alarm>)`, beep.c) and every change of the LED's rhythm (`led: fast|slow|off`), and
`beep` / `led` tell the state; the console's lines are read with the host time each arrived, so the rhythm, the delay
after the failure and the period are measured. The period is shortened by the console's `beep period 5` (RAM only; a
reset gives the real 300 s back, checked in step 7). The feedings run on the simulated chamber (`feed sim` / `feed mode
sim`: `empty` = nothing comes, `nofood` = nothing leaves, the failed rhythm as a stall has it), re-homed first.

Part A, the board alone (console feedings, the check-in interval long so no answer's "alarm":0 closes its alarm):
steps 9, 8, 8a, 2, 10, 6. Part B, with the server and the app (the alarm known to the server): steps 1, 4, 3, 7, 5.
USB-C 1 on the bench relay box, the cells fitted (step 3 runs on them). The motor runs six feedings.
    tests/test126-failed-feed-buzzer/run.py
"""
import os
import re
import select
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log, openp   # noqa: E402
from cable import hand   # noqa: E402
from phone import PKG, adb, board_checkin, board_id, device, firmware, intervals, ready, server_start, server_stop   # noqa: E402
import appui as ui   # noqa: E402
import e2e   # noqa: E402
import supply   # noqa: E402
from supply import con   # noqa: E402

P = 5                   # the test's beep period, s: the lowest `beep period` takes (beep.c)
CELL_P = 30             # on the cell: longer than the LED's 10 s burst + HBN_SLEEP_MIN_S, so the board sleeps before it
REAL_P = 300            # BEEP_PERIOD_S
LONG_S = 600            # part A's check-in interval: no check-in of its own inside the part
IV = 20                 # part B's check-in interval (README Setup)
TOL_S = 2               # README: the first beep within 2 s of the failure, the period +- 2 s
CYCLES = 8              # beep periods watched: step 2's and the leak test's (mem_leak.py's minimum)
FEED_S = {"ok": 150, "nofood": 150, "empty": 200}      # one simulated feeding on the console or ordered (e2e.py's bounds)
BUZZ = r"buzz: (\d+) x (\d+) ms at (\d+) Hz \(([^)]*)\)"
FAILED, EMPTY = "a failed feeding", "out of granules"
checks, steps = [], {}
beeps = []              # every beep line of the run: (host s, n, ms, alarm)


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def listen(secs, until=None, send=None):
    """the console's lines, each with the host time it arrived: [(t, line)]. Ends after secs, or as soon as
    until(lines) holds. `send`: a command written first (its own output is in the lines). No other console read may
    run meanwhile: both would read the same port"""
    t0, fd = time.time(), None
    while fd is None and time.time() - t0 < 10:
        try:
            fd = openp(BL_PORT)
        except OSError:
            time.sleep(0.1)
    lines, buf = [], ""
    if fd is None:
        return lines
    try:
        if send:
            os.write(fd, (send + "\r\n").encode())
        while time.time() - t0 < secs:
            if not select.select([fd], [], [], 0.05)[0]:
                if until and lines and until(lines):    # an `until` that also ends on time passed
                    break
                continue
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                continue
            except OSError:
                break
            now = time.time()
            *done, buf = (buf + chunk.decode(errors="replace").replace("\r", "")).split("\n")
            new = [(now, x) for x in (re.sub(r"\x1b\[[0-9;]*m", "", ln).strip() for ln in done) if x]
            lines += new
            for t, ln in new:
                m = re.search(BUZZ, ln)
                if m:
                    beeps.append((t, int(m.group(1)), int(m.group(2)), m.group(4)))
                    log(f"beep: {ln}")
            if until and until(lines):
                break
    finally:
        os.close(fd)
    return lines


def at(lines, pat):
    """(time, match) of the first line matching pat, (None, None) when none"""
    for t, ln in lines:
        m = re.search(pat, ln)
        if m:
            return t, m
    return None, None


def buzzes(lines):
    return [(t, re.search(BUZZ, ln)) for t, ln in lines if re.search(BUZZ, ln)]


def beep():
    """`beep`: {"open": alarm or None, "next": s, "period": s, "override": bool}; {} without an answer"""
    out = con("beep", r"beep: (?:open \([^)]*\), next in \d+ s|closed) \(period \d+ s[^)]*\)")
    m = re.search(r"beep: (?:open \(([^)]*)\), next in (\d+) s|closed) \(period (\d+) s(, test override)?", out)
    return {"open": m.group(1), "next": int(m.group(2) or 0), "period": int(m.group(3)), "override": bool(m.group(4))} if m else {}


def led():
    """`led`: (rhythm, auto | held by a command, alarm)"""
    m = re.search(r"led: (\w+) \((auto|held by a command), alarm ([^)]*)\)", con("led", r"led: \w+ \([^)]*\)"))
    return m.groups() if m else ()


def ended(pat, beeps_at_once):
    """an `until` for listen(): the feeding's result line pat seen and, for a failed one, its beep line too (the two
    come from two tasks, in either order) or TOL_S passed without one"""
    def f(ls):
        t, _ = at(ls, pat)
        if t is None:
            return False
        return not beeps_at_once or any(abs(tb - t) <= TOL_S for tb, _ in buzzes(ls)) or time.time() - t > TOL_S + 0.5
    return f


def feed(cmd, kind):
    """one feeding on the console, listened to until its result line; (lines, result or None)"""
    res = r"feed: (\w+), servings (\d+), .*?(\d+) ms, home err (-?\d+), bat min (-?\d+) mV"
    lines = listen(FEED_S[kind], ended(res, kind != "ok"), cmd)
    return lines, (at(lines, res)[1] or [None, None])[1]


def first_beep(lines, done_pat, alarm, n, ms):
    """the beep that follows a failed feeding: the last beep line at or before the feeding's own result line (the beep
    task runs before the feeding's task prints its result) or the first after it; (seconds from the result line to the
    beep, ok)"""
    t_done, _ = at(lines, done_pat)
    near = [(abs(t - t_done), t - t_done, m) for t, m in buzzes(lines)] if t_done else []
    if not near:
        return None, False
    _, dt, m = min(near, key=lambda x: x[0])
    return dt, abs(dt) <= TOL_S and (int(m.group(1)), int(m.group(2)), m.group(4)) == (n, ms, alarm)


def order(tap, kind):
    """a feeding ordered from the app (Feed now, or the card's button), told to the board by a check-in asked now and
    listened to until the board printed its result; (lines, the server's report or None)"""
    after = int(time.time()) - 1
    ok = ui.tap_on(res=tap)
    ui.tap_on(res="button1", secs=2)
    e2e.wait(lambda: "feed" in [p.get("kind") for p in device(dev).get("pending", [])], 10)
    done = r"presence: feeding (\w+), servings (\d+)"
    lines = listen(FEED_S[kind], ended(done, kind != "ok"), "presence now") if ok else []
    f, _ = e2e.report(dev, after, 20) if lines else (None, None)
    return lines, f


def checkin(secs=15):
    """a check-in now, listened to its end; (lines, seconds or None)"""
    t0 = time.time()
    lines = listen(secs, lambda ls: at(ls, r"\[WIFI_CHK\] check of .*state 0x[0-9a-f]+")[0] is not None, "presence now")
    return lines, (time.time() - t0 if at(lines, r"\[WIFI_CHK\] check of .*state 0x")[0] else None)


def quiet(secs):
    """no beep line for secs; (True when none, the lines)"""
    lines = listen(secs)
    return not buzzes(lines), lines


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
fw = firmware()
if fw != "main" or not dev:
    r.finish(f"not run: the board runs {fw or 'nothing'}, not the main firmware", False)
    sys.exit(1)
mode0 = con("feed mode", r"feed: mode[^\n]*")
stopped = False
gaps, first, t_clear = [], {}, None
try:
    ui.http("POST", f"/v1/devices/{dev}/clear")
    con("bat fake off", r"bat: \d+ mV[^\n]*")
    check("the motor homed before the test (`motor home`)", r.home() is not None)
    con("feed mode sim 50", r"feed: mode[^\n]*")
    intervals(dev, checkin=LONG_S)
    t = e2e.wait(lambda: board_checkin() == LONG_S, 15)
    check(f"part A: the check-in interval {LONG_S} s (no answer closes the board's own alarm meanwhile)", t is not None,
          f"check-in every {board_checkin()} s")
    r.sample("start")

    # 9. a healthy board: closed, the LED off, two check-ins without a beep
    b = beep()
    check("9: no alarm at the start: `beep` closed, the LED off", b and b["open"] is None and led()[:1] == ("off",), (b, led()))
    n0 = len(beeps)
    for i in range(2):
        _, d = checkin()
        check(f"9: check-in {i + 1} of a healthy board ends", d is not None, f"{d:.1f} s" if d is not None else "no [WIFI_CHK] line")
        r.tcp_check(f"healthy check-in {i + 1}")
    check("9: no beep for a healthy board", len(beeps) == n0, beeps[n0:])
    b = beep() if "period" in con(f"beep period {P}", r"beep: [^\n]*") else {}
    check(f"the beep period shortened to {P} s (RAM only)", b.get("period") == P and b.get("override"), b)

    # 8, 8a. out of granules: one long beep at once, the LED slow
    lines, res = feed("feed sim 0", "empty")
    dt, ok = first_beep(lines, r"feed: empty, servings", EMPTY, 1, 800)
    check("8: an `empty` feeding beeps at once: 1 x 800 ms (out of granules)", res == "empty" and ok,
          f"result {res}, the beep {dt:+.2f} s from the result line" if dt is not None else f"result {res}, no beep line")
    check("8a: the LED slow (200 / 1800 ms), by the alarm", led() == ("slow", "auto", EMPTY), led())
    b = beep()
    check("8: `beep` open for out of granules", b.get("open") == EMPTY, b)
    listen(3 * (P + 1), lambda ls: len(buzzes(ls)) >= 2)
    g = [y[0] - x[0] for x, y in zip(beeps[-3:], beeps[-2:])]
    check(f"8: it beeps again every period ({P} s + the 0.8 s beep)", len(g) == 2 and all(abs(x - P - 0.8) <= TOL_S for x in g) and
          all(x[1:] == (1, 800, EMPTY) for x in beeps[-2:]), [round(x, 1) for x in g])

    # 8a. a failure on top: the failed rhythm wins
    lines, res = feed("feed sim 50 0", "nofood")
    dt, ok = first_beep(lines, r"feed: nofood, servings", FAILED, 3, 200)
    first["console"] = dt
    check("8a: a failed feeding on top beeps at once: 3 x 200 ms (a failed feeding)", res == "nofood" and ok,
          f"result {res}, the beep {dt:+.2f} s from the result line" if dt is not None else f"result {res}, no beep line")
    check("8a: the LED fast (100 / 150 ms): the failure wins over empty", led() == ("fast", "auto", FAILED) and
          beep().get("open") == FAILED, (led(), beep()))

    # 2, 10. every period, nothing between; the beeps are the repeated operation: the leak test
    r.leak_from = len(r.samples)
    r.sample("before the beep periods")
    for i in range(CYCLES):
        last = beeps[-1][0]
        got = buzzes(listen(3 * (P + 1), lambda ls: bool(buzzes(ls))))
        if not got:
            break
        gaps.append(got[0][0] - last)
        r.sample(f"beep {i + 1}")
    # the next beep is due a period after the last one ended: the 3 x 200 ms beep with its two pauses takes 1 s
    err = [x - P - 1 for x in gaps]
    check(f"2: {CYCLES} more beeps a period apart ({P} s + the 1 s beep, +- {TOL_S} s), nothing between",
          len(gaps) == CYCLES and all(abs(x) <= TOL_S for x in err) and all(x[1:] == (3, 200, FAILED) for x in beeps[-CYCLES:]),
          [round(x, 1) for x in gaps])

    # 6. the server unreachable: a failed contact does not close it; the board's own OK feeding does
    server_stop()
    stopped = True
    bl("presence now", 1, r"check-in now|not found")
    t = e2e.wait(lambda: "missed 1 of 3" in con("presence", r"presence: (?:last check-in|no check-in)[^\n]*"), 20)
    b = beep()
    check("6: the server stopped: the contact fails, the alarm stays open", t is not None and b.get("open") == FAILED,
          (con("presence", r"presence: (?:last check-in|no check-in)[^\n]*"), b))
    check("6: and it goes on beeping", bool(buzzes(listen(3 * (P + 1), lambda ls: bool(buzzes(ls))))))
    lines, res = feed("feed sim 50", "ok")
    t_ok, _ = at(lines, r"beep: closed \(an OK feeding\)")
    check("6: its own next OK feeding closes it at once", res == "ok" and t_ok is not None and
          not [1 for t, _ in buzzes(lines) if t > t_ok], f"result {res}, `beep: closed (an OK feeding)` "
          f"{'seen' if t_ok else 'not seen'}")
    still, lines = quiet(2 * (P + 1) + 2)
    b = beep()
    check("6: no beep in the two periods after it, `beep` closed, the LED off", still and b and b["open"] is None and
          led()[:1] == ("off",), (len(buzzes(lines)), b, led()))
    server_start()
    stopped = False
    intervals(dev, checkin=IV)
    t = e2e.wait(lambda: "missed 0 of 3" in con("presence", r"presence: (?:last check-in|no check-in)[^\n]*") and
                 board_checkin() == IV, 20)
    check(f"6: the server back: the board checks in again, every {IV} s", t is not None, f"check-in every {board_checkin()} s")
    r.tcp_check("the check-in after the server came back")

    # 1. with the server and the app: a failed feeding ordered from the app beeps at once, the alarm reaches the phone
    con("feed mode sim 50 0", r"feed: mode[^\n]*")
    e2e.app()
    ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    n0 = len(beeps)
    lines, f = order("feed_now", "nofood")
    dt, ok = first_beep(lines, r"presence: feeding nofood", FAILED, 3, 200)
    first["ordered"] = dt
    check("1: a failed feeding beeps within 2 s: 3 x 200 ms", ok and len(beeps) - n0 >= 1 and beeps[n0][1:] == (3, 200, FAILED),
          f"the beep {dt:+.2f} s from the feeding's result line" if dt is not None else "no beep line")
    d = device(dev)
    check("1: reported `nofood`, the server's alarm open", f and f["result"] == "nofood" and d["alarm"].get("open") and
          d["alarm"].get("reason") == "nofood", (f and f["result"], d["alarm"]))
    c = e2e.card(lambda c: c.get("title", "").startswith("Feeder stuck"))
    check("1: the phone shows it: the card Feeder stuck with Dismiss", "Dismiss" in c.get("buttons", {}), c)
    _, d = checkin()
    check("1: a check-in answer with the alarm open (\"alarm\":1) keeps it beeping", d is not None and beep().get("open") == FAILED, beep())
    r.tcp_check("the check-in with the alarm open")

    # 4. All clear (the card's Dismiss) stops it at the next check-in answer
    t0 = time.time()
    ui.tap_on(res="all_clear")
    t = e2e.wait(lambda: not device(dev)["alarm"].get("open"), 10)
    steps["Dismiss -> the server's alarm closed"] = t
    # the answer's "alarm":0 is taken after the check-in's own last line: listened for by its line, judged by `beep`
    lines = listen(15, lambda ls: at(ls, r"beep: closed \(")[0] is not None, "presence now")
    b = beep()
    t_clear = time.time() - t0 if b and b["open"] is None else None
    check("4: All clear -> the next check-in answer closes the board's alarm", t is not None and t_clear is not None,
          (b, f"{t_clear:.1f} s" if t_clear else "", (at(lines, r"beep: closed \([^)]*\)")[1] or [""])[0] or
           "closed by a check-in of its own before the one asked"))
    still, lines = quiet(2 * (P + 1) + 2)
    check("4: two periods of silence after it, the LED off", still and led()[:1] == ("off",), (len(buzzes(lines)), led()))

    # 3. on the cell: a second failure, then USB-C 1 out; the next beep comes while the board is on its cell
    lines, f = order("feed_now", "nofood")
    c = e2e.card(lambda c: c.get("title", "").startswith("Feeder stuck"))
    check("3, 5: a second failed feeding: beeping again, the card with Retry", bool(buzzes(lines)) and "Retry" in c.get("buttons", {}),
          (len(buzzes(lines)), c))
    con(f"beep period {CELL_P}", r"beep: [^\n]*")
    got = buzzes(listen(3 * (P + 1), lambda ls: bool(buzzes(ls))))     # the last beep on the short period
    due = got[0][0] + 1 + CELL_P if got else None                      # the next: its end + the period now set
    t_out = hand("unplug USB-C 1 (the cell stays in)", "unplugged") if got else None
    check("3: USB-C 1 out (relay box) right after a beep", t_out is not None, "" if got else "no beep to start from")
    if t_out is not None:
        cell = []
        while time.time() < due + 13:       # the beep due on the cell and the LED's 10 s burst after it: no console
            s = supply.snap(dev)            # can end this wait sooner; the check-ins on the cell are read meanwhile
            if s and not s["chg"] and (not cell or s["at"] > cell[-1]["at"] + 3):
                cell.append(s)
            time.sleep(0.5)
        t_in = hand("plug USB-C 1 back in", "plugged")
        t = e2e.wait(lambda: os.path.exists(BL_PORT) and firmware() == "main", 40)
        check("3: USB-C 1 back in (relay box), the console answers", t_in is not None and t is not None)
        t_read, b = time.time(), beep()
        # `beep`'s next = the last beep's end + the period it was made under: the real one after a wake from HBN (a
        # reset: the override is RAM only), the test's when the board had not slept before it
        used = REAL_P if b.get("next", 0) > CELL_P + 1 else CELL_P
        t_beep = t_read + b["next"] - used - 1 if b.get("open") else None
        check("3: the alarm stayed open on the cell and the beep due there was made (its time from `beep`'s next)",
              t_beep is not None and t_out < t_beep < t_in and abs(t_beep - due) <= TOL_S + 2,
              f"{b}; the beep {t_beep - t_out:.0f} s after the unplug, {t_beep - due:+.1f} s from its due time, made "
              f"under the {used} s period" if t_beep else b)
        check("3: asleep between the beeps: check-ins from the cell after HBN wakes (hbnw >= 1)",
              any((s["hbnw"] or 0) >= 1 for s in cell), [(s["bat"], s["hbnw"]) for s in cell])

    # 7. the real period: a reset ends the override; the open alarm and its next beep are kept
    boot = r.reboot()
    b1, t1 = beep(), time.time()
    b2, t2 = {}, t1
    while time.time() - t1 < 8:         # a second read once the count-down moved by 2 s or more (the RTC's seconds)
        b2, t2 = beep(), time.time()
        if b1.get("next", 0) - b2.get("next", 0) >= 2:
            break
        time.sleep(0.3)
    check(f"7: after a reset the period is the real {REAL_P} s, the alarm still open", boot is not None and
          b1.get("period") == REAL_P and not b1.get("override") and b1.get("open") == FAILED, b1)
    check(f"7: the next beep is counted down within {REAL_P} s of the last (+- 1 s between two reads)",
          b2.get("open") == FAILED and 0 < b2["next"] <= REAL_P and abs((b1["next"] - b2["next"]) - (t2 - t1)) <= 1.5,
          (b1, b2, round(t2 - t1, 1)))

    # 5. Retry (Feed again) with the chamber working: the server closes the alarm as it takes the order, the answer
    #    that tells the feeding stops the beeps; the feeding is OK and nothing beeps after it
    con("feed mode sim 50", r"feed: mode[^\n]*")
    n0 = len(beeps)
    lines, f = order("feed_again", "ok")
    t_closed, m = at(lines, r"beep: closed \(([^)]*)\)")
    check("5: Retry: the beeps stop with the check-in answer that tells the feeding, none after it",
          not [1 for t, _ in buzzes(lines) if t > (t_closed or 0)], m.group(0) if m else
          "no `beep: closed` line in the listening (closed by a check-in of its own before it)")
    d = device(dev)
    check("5: the feeding OK, the server's alarm closed", f and f["result"] == "ok" and not d["alarm"].get("open"),
          (f and f["result"], d["alarm"]))
    b = beep()
    check("5: `beep` closed, the LED off after it", b and b["open"] is None and led()[:1] == ("off",), (b, led()))
    check("5: the card gone in the app", not e2e.card(lambda c: not c), ui.card(ui.dump()))
    r.tcp_check("the check-in and the report of the OK feeding")
    r.sample("end")
finally:
    if stopped:
        server_start()
    if os.path.exists(BL_PORT):
        con(f"beep period {REAL_P}", r"beep: [^\n]*")
        m = re.search(r"mode sim, in (\d+) %/s, out x (\d+)", mode0)
        if mode0:                       # the chamber mode as it was found (read at the start)
            con(f"feed mode sim {m.group(1)} {m.group(2)}" if m else "feed mode real", r"feed: mode[^\n]*")
    ui.http("POST", f"/v1/devices/{dev}/clear")
    intervals(dev, checkin=0)           # with its `presence now`: the answer's "alarm":0 closes a beep left open
    ui.ack_all()
    adb("shell", "am", "force-stop", PKG)
for k, v in steps.items():
    r.user_step(k, v)
got = {k: v for k, v in first.items() if v is not None}
if got:
    r.set(r"^Failure -> first beep", "; ".join(f"{k} feeding: the beep line {v:+.2f} s from the result line" for k, v in got.items()) +
          f" ({r.date}, run.py)")
    worst = max(abs(v) for v in got.values())
    r.set("speed", f"failure -> the beep's line {worst:.2f} s = {worst / TOL_S * 100:.0f} % of the {TOL_S} s budget ({r.date})")
if gaps:
    r.set(r"^Beep period error", f"max {max(abs(x - P - 1) for x in gaps):.2f} s over {len(gaps)} periods of {P} s (`beep "
          f"period {P}`): beep to beep {min(gaps):.2f}-{max(gaps):.2f} s = the period + the 1 s beep ({r.date}, run.py)")
if t_clear is not None:
    r.set(r"^All clear -> beeps stop", f"{t_clear:.1f} s from the tap on Dismiss, the check-in asked at once (`presence "
          f"now`); else at its next check-in ({r.date}, run.py)")
r.set(r"^LED period fast / slow", "n/a: the console names the rhythm (`led: fast`, `led: slow`: both seen where the checks "
      "say so) but has no read-back of the LED's on / off times (led_task: 100 / 250 ms and 200 / 2000 ms); by camera: "
      "tests/test004")
r.set(r"^Beep charge per beep wake", "n/a: not metered on this run (no meter on the hands-free bench)")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

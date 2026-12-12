#!/usr/bin/env python3
"""test127 (README.md): the server tells the phone when a feeder goes silent - a missed check-in (`offline`, then
`online`), a feeding told and never reported (`noreport`, the alarm), with the real board, the Pi's server and the
bench phone. The board is silenced by `wifi off` on its console (RAM only: every contact fails as out of range).

Failed contacts for an hour (three at least) send the main firmware to the setup firmware, whose own check-in works
again (presence.c MISSED_MAX, LOST_AFTER_S since 2026-12-12; tests/test132): a silence made this way lasts under that. So the check-in interval
is chosen from the server's watch times (the rule's time must fit in two intervals), every silent wait is bounded by
that limit, and the rule's times themselves have to be the server's test timing: the server takes them only at its
start (FEEDER_WATCH_S, FEEDER_OFFLINE_AFTER_S, FEEDER_OFFLINE_SILENCE_S, FEEDER_NOREPORT_AFTER_S; read here from its
start log). With the product's times (30 s, 2 min, 1 h, 10 min) the steps that wait for the rule are not run and fail with that reason: no
10-minute wait in a test.

The pushes: each is counted by the server's own log line (journalctl on the Pi) and, with the server's Firebase key
(.secrets/fcm.json, there since 2026-12-02), seen in the app's log within 15 s; the app's card is read too.
Feedings on the simulated chamber, ordered by POST .../feed-again (planned "now": the same watch as a scheduled one);
the motor runs three, re-homed first. USB-C 1 on the bench.
    tests/test127-server-silence-alerts/run.py
"""
import math
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import REPO, Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log   # noqa: E402
from phone import (PKG, adb, applog, board_checkin, board_id, device, firmware, intervals, phone_id, pi, ready,   # noqa: E402
                   register, server_start, server_stop, to_firmware, unregister)
import appui as ui   # noqa: E402
import e2e   # noqa: E402
from supply import checkin_now, con   # noqa: E402

FEED_S = 45             # a simulated serving, told -> ended (e2e.py: ~35 s; `nofood` waits its 20 s more)
FEED_BOUND_S = 100      # ... its bound with the radio off (the report waits)
RULE_MAX_S = 60         # a rule's time the test waits for: above it the step is not run (no long waits in a test)
HOW = ("give the Pi's feeder-server its test timing: FEEDER_WATCH_S=2, FEEDER_OFFLINE_AFTER_S=10, "
       "FEEDER_OFFLINE_SILENCE_S=10 and "
       "FEEDER_NOREPORT_AFTER_S=75 in /home/pi/feeder-server/env, then a restart")
EVENTS = {"offline": "offline: no check-in since", "online": "back online", "noreport": "alarm: no report for the feeding",
          "failed": "alarm: feeding failed", "kept": "alarm noreport ->", "closed": "closed by an OK feeding"}
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def watch_times():
    """the server's watch times (WatchEvery, OfflineAfter, OfflineSilence, NoReportAfter; s) as its last start logged
    them (main.go: "FEEDER_X=n: the watch's test timing"), the product's where it logged none"""
    t = {"FEEDER_WATCH_S": 30, "FEEDER_OFFLINE_AFTER_S": 120, "FEEDER_OFFLINE_SILENCE_S": 3600,
         "FEEDER_NOREPORT_AFTER_S": 600}
    out = pi('sudo journalctl -u feeder-server --no-pager -o cat _SYSTEMD_INVOCATION_ID="$(systemctl show -p InvocationID '
             '--value feeder-server)" | grep "test timing"')
    for k, v in re.findall(r"(FEEDER_\w+)=(\d+): the watch's test timing", out):
        t[k] = int(v)
    return t["FEEDER_WATCH_S"], t["FEEDER_OFFLINE_AFTER_S"], t["FEEDER_OFFLINE_SILENCE_S"], t["FEEDER_NOREPORT_AFTER_S"]


def events(mark=0, restarted=False):
    """what the server logged for this board since the run began, from the mark-th event on: the kinds of EVENTS in
    order (a step takes `len(events())` at its start as its mark: the two machines' clocks cannot cut the log to a
    second). Every push the server sends has its log line (watch.go, feed.go). restarted: only what the server's last
    start logged (after state.go's "boards seen from" line)"""
    out = pi(f"sudo journalctl -u feeder-server --no-pager -o cat --since @{int(T0) - 3}")
    if restarted:
        out, mark = out[out.rfind("boards seen from"):], 0
    return [k for ln in out.splitlines() if f"{dev}: " in ln for k, text in EVENTS.items() if text in ln][mark:]


def until(pred, deadline, step=0.5):
    """pred polled until it holds or the deadline (host s) passed; seconds waited, None when it never held"""
    t0 = time.time()
    while time.time() < deadline:
        if pred():
            return time.time() - t0
        time.sleep(step)
    return None


def nothing(pred, deadline):
    """a negative check: pred must stay false until the deadline; True when it did"""
    return until(pred, deadline, 1) is None


def missed():
    m = re.search(r"missed (\d+)", con("presence", r"presence: (?:last check-in|no check-in)[^\n]*"))
    return int(m.group(1)) if m else -1


def radio(on):
    out = con(f"wifi {'on' if on else 'off'}", r"wifi: [^\n]*")
    return out.startswith("wifi: on" if on else "wifi: off")


def pushes(kind):
    """the pushes of a kind the app's push service logged (its own tag, FeederPush: PushService.kt; the app's log
    read by applog() has another tag and never held them: three false FAILs on 2026-12-03)"""
    return len(re.findall(rf"push {kind} {dev}", adb("logcat", "-d", "-s", "FeederPush:I", secs=30)))


def pushed(name, kind, before):
    """with a Firebase key at the server: the push seen in the app's log within the user's 15 s"""
    if fcm:
        t = until(lambda: pushes(kind) > before, time.time() + 15)
        steps[f"{name}: the push on the phone"] = t
        check(f"{name}: the `{kind}` push reached the phone, once", t is not None and pushes(kind) == before + 1, pushes(kind) - before)


def silence():
    """a check-in now (the last one before the silence), then the radio off; (the check-in's time, the time by which
    the radio must be back on: before the third failed contact, 8 s to spare)"""
    d = checkin_now()
    t_last = time.time()
    # the limit below holds only at the run's own interval: an open alarm makes the server tell 15 s, the third
    # failed contact then comes at 45 s and the board leaves for its setup firmware inside the step (2026-12-03)
    def told_now():
        every = re.search(r"check-in every (\d+) s", con("presence", r"presence: id[^\n]*"))
        return int(every.group(1)) if every else -1
    told = told_now()
    if told != IV:                          # the answer that closed an alarm still carried the alarm's 15 s: the
        d = checkin_now()                   # next answer has the run's interval again
        t_last = time.time()
        told = told_now()
    if told != IV:
        check(f"the silence starts at the run's {IV} s check-in interval", False, f"the board has {told} s")
        return None, None
    ok = d is not None and radio(False)
    return (t_last, t_last + 3 * IV - 8) if ok else (None, None)


def back():
    """the radio on and a check-in now; its seconds"""
    radio(True)
    return checkin_now()


r = Run(__file__)
T0 = time.time()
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
W, OFF, SIL, NOREP = watch_times()
# the check-in interval: the offline rule's time (interval + OFF, at least SIL, + a watch tick) and the unreported
# feeding's (NOREP + a tick, from the order) must both pass well inside the board's own lost limit (an hour and three
# failed contacts); the interval is made at least SIL - OFF, so the rule's time is the interval + OFF throughout
fast_off = OFF + W <= RULE_MAX_S and SIL <= RULE_MAX_S
fast_rep = fast_off and FEED_S + 15 <= NOREP <= 2 * RULE_MAX_S
IV = max(30, OFF + W + 18, math.ceil((NOREP + W + 33) / 3)) if fast_rep else max(30, OFF + W + 18) if fast_off else 30
IV = max(IV, SIL - OFF)
fcm = os.path.exists(os.path.join(REPO, ".secrets", "fcm.json"))
log(f"the server's watch: every {W} s, offline after {OFF} s (silent {SIL} s at least), no report after {NOREP} s; "
    f"check-in interval {IV} s; "
    f"Firebase key {'there' if fcm else 'none'}")
mode0 = con("feed mode", r"feed: mode[^\n]*")
phone_id()                              # read once now (it restarts the app): unregister() needs it inside a silence
stopped = False
m_off = m_on = m_rep = m_closed = quiet_s = None
try:
    ui.http("POST", f"/v1/devices/{dev}/clear")
    con("bat fake off", r"bat: \d+ mV[^\n]*")
    check("the motor homed before the test (`motor home`)", r.home() is not None)
    con("feed mode sim 50", r"feed: mode[^\n]*")
    intervals(dev, checkin=IV)
    t = until(lambda: board_checkin() == IV, time.time() + 15)
    check(f"the check-in interval {IV} s taken by the board", t is not None, f"check-in every {board_checkin()} s")
    e2e.app()
    ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    r.sample("start")
    check("the server's pushes can reach the phone (a Firebase key at the server)", fcm, "" if fcm else
          "no .secrets/fcm.json: the server only logs its pushes; they are counted in its log and the phone's side is "
          "the app's card")

    # 1. the quiet case: a feeding told, fed and reported in time: nothing for the phone
    t1, n, mark = time.time(), {k: pushes(k) for k in ("offline", "online", "feed_failed")}, len(events())
    ui.http("POST", f"/v1/devices/{dev}/feed-again")
    bl("presence now", 1, r"check-in now|not found")
    f, t = e2e.report(dev, int(t1) - 1, 150)
    check("1: the feeding told, fed and reported ok", f and f["result"] == "ok" and f["servings"] == 1,
          f"{t:.0f} s" if f else "no report")

    def trouble():
        d = device(dev)
        return d["alarm"].get("open") or d["offline_since"] or d["unconfirmed_feed"]
    ok = nothing(trouble, time.time() + W + 5)          # one tick of the server's watch after the report, and a margin
    quiet_s = time.time() - t1
    ev = [k for k in events(mark) if k in ("offline", "noreport", "failed")]
    check("1: nothing for the phone: no alarm, no offline, no unconfirmed feeding at the server, no push in its log",
          ok and not ev, (device(dev)["alarm"], ev))
    check("1: no card in the app, no push in its log", not ui.card(ui.dump()) and
          n == {k: pushes(k) for k in n}, ui.card(ui.dump()))
    r.tcp_check("the check-in and the report of the quiet feeding")

    # 2. a check-in missed: one `offline` notice at the rule's time, not the alarm; 3. back: one `online`
    if fast_off:
        n_off, n_on, mark = pushes("offline"), pushes("online"), len(events())
        t_last, limit = silence()
        check("2: a check-in, then the radio off (`wifi off`)", t_last is not None)
        if t_last is not None:
            due = t_last + IV + OFF
            t = until(lambda: device(dev)["offline_since"] > 0, min(due + W + 15, limit))
            m_off = time.time() - due
            d = device(dev)
            check(f"2: offline at the server the interval + {OFF} s after the last check-in, within one watch tick ({W} s)",
                  t is not None and -3 <= m_off <= W + 4, f"{m_off:+.1f} s from the rule's time" if t is not None else
                  f"not offline {time.time() - t_last:.0f} s after the last check-in")
            check("2: a notice, not the alarm: state offline, no alarm open", d["state"] == "offline" and
                  not d["alarm"].get("open"), (d["state"], d["alarm"]))
            pushed("2", "offline", n_off)
            t0 = time.time()
            c = e2e.card(lambda c: c.get("title", "").startswith("Feeder offline"), 15)
            steps["offline at the server -> the app's card"] = time.time() - t0 if c else None
            check("2: the app's card Feeder offline, no alarm screen", c.get("title") == f"Feeder offline — {dev}" and
                  not ui.find(ui.dump(), res="alert_ack"), c)
            nothing(lambda: False, min(time.time() + 2 * W + 2, limit))     # two more ticks of the watch, still silent
            ev = events(mark)
            check("2: once per silence: one `offline` in the server's log after two more watch ticks", ev.count("offline") == 1, ev)
            # 3
            t0 = time.time()
            d = back()
            t = until(lambda: device(dev)["offline_since"] == 0, time.time() + 10)
            m_on = time.time() - t0
            ev = events(mark)
            check("3: `wifi on`: the next check-in ends it: one `online` in the server's log, offline_since cleared",
                  d is not None and t is not None and ev.count("online") == 1, ev)
            pushed("3", "online", n_on)
            check("3: the card gone in the app, the board's missed count back to 0", not e2e.card(lambda c: not c, 15) and
                  missed() == 0, missed())
            r.tcp_check("the check-in that ends the silence")
    else:
        check("2-3: a missed check-in -> `offline`, back -> `online`", False,
              f"not run: the server's watch takes {OFF} s + a {W} s tick for it; {HOW}")

    # 4. a feeding told and not reported: the alarm `noreport`; 5. the late OK report closes it;
    # 6. the same with a failed feeding (`nofood` on the simulated chamber): the late report keeps the alarm, its reason
    if fast_rep:
        for kind, step in (("ok", "4-5"), ("nofood", "6")):
            con(f"feed mode sim 50{' 0' if kind == 'nofood' else ''}", r"feed: mode[^\n]*")
            n0, n_fail, mark = e2e.nfeeds(dev), pushes("feed_failed"), len(events())
            ok = checkin_now() is not None
            t_step = time.time()
            ui.http("POST", f"/v1/devices/{dev}/feed-again")
            bl("presence now", 1, r"check-in now|not found")
            told = e2e.sent(dev, 20)
            t_told = time.time()
            limit = t_told + 3 * IV - 8
            check(f"{step}: a feeding told to the board, then the radio off", ok and told and radio(False))
            t = until(lambda: "a report waits" in con("presence", r"presence: (?:next feeding|no feeding told)[^\n]*"),
                      min(t_told + FEED_BOUND_S, limit), 2)
            check(f"{step}: the board fed, its report waits in it", t is not None, f"{t:.0f} s" if t is not None else
                  con("presence", r"presence: (?:next feeding|no feeding told)[^\n]*"))
            t = until(lambda: device(dev)["alarm"].get("reason") == "noreport", min(t_told + NOREP + W + 15, limit))
            late = time.time() - (t_told + NOREP)
            d = device(dev)
            check(f"{step}: the alarm `noreport` {NOREP} s after the feeding's time, within one watch tick ({W} s)",
                  t is not None and -3 <= late <= W + 4 and d["unconfirmed_feed"] > 0,
                  f"{late:+.1f} s from the rule's time, alarm {d['alarm']}")
            check(f"{step}: the check-in is overdue too: offline as well", d["offline_since"] > 0, d["offline_since"])
            if kind == "ok":
                m_rep = late if t is not None else None
                pushed("4", "feed_failed", n_fail)
                c = e2e.card(bool, 15)
                check("4: the app shows the problem card", bool(c), c)
                t0 = time.time()
                d = back()
                t = until(lambda: e2e.nfeeds(dev) > n0 and not device(dev)["alarm"].get("open"), time.time() + 20)
                f = device(dev).get("last_feed") or {}
                check("5: `wifi on`: the late report (ok) arrives and closes the alarm", d is not None and t is not None
                      and f.get("result") == "ok" and f.get("received", 0) > t_step, (f.get("result"), device(dev)["alarm"]))
                c = e2e.card(lambda c: not c, 15)
                m_closed = time.time() - t0 if not c else None
                steps["the late OK report -> the card gone"] = m_closed
                check("5: the card gone in the app", not c, c)
            else:
                d = back()
                t = until(lambda: (device(dev).get("last_feed") or {}).get("received", 0) > t_step, time.time() + 20)
                d, ev = device(dev), events(mark)
                check("6: the late report (nofood) keeps the alarm open, its reason now `nofood`", t is not None and
                      d["alarm"].get("open") and d["alarm"].get("reason") == "nofood", d["alarm"])
                check("6: no second alarm for the same feeding in the server's log", ev.count("noreport") == 1 and
                      "failed" not in ev, ev)
            r.tcp_check(f"the check-in and the late report ({kind})")
        con("feed mode sim 50", r"feed: mode[^\n]*")
        ui.http("POST", f"/v1/devices/{dev}/clear")
        checkin_now()                       # the answer's "alarm":0: the board's beeps of the failed feeding end
    else:
        check("4-6: a feeding not confirmed -> the alarm `noreport`, the late report settles it", False,
              f"not run: the server waits {NOREP} s for a report (a simulated serving takes ~{FEED_S} s, the test waits at "
              f"most {2 * RULE_MAX_S} s for the rule); {HOW}")

    if fast_off:
        # 7. no user, no push: the phone removed as the board's user inside a silence (the board itself is not told:
        #    its 410 and the switch to the setup firmware are tests/test110's)
        mark = len(events())
        t_last, limit = silence()
        gone = t_last is not None and unregister(dev)
        check("7: silent, and its last phone removed at the server", gone)
        if t_last is not None:
            ok = nothing(lambda: device(dev)["offline_since"] > 0, min(t_last + IV + OFF + 2 * W + 3, limit))
            ev = events(mark)
            check("7: no `offline` for a board with no user, two watch ticks past the rule's time", ok and "offline" not in ev, ev)
        register(dev)
        d = back()
        check("7: a user again, the radio on: it checks in, still the main firmware", d is not None and firmware() == "main"
              and missed() == 0, (firmware(), missed()))

        # 8. the server restarted inside a silence: it keeps its watch (state.go), so no second `offline` and no old
        #    alarm for the same silence; the next check-in ends it with one `online`
        t_last, limit = silence()
        check("8: a check-in, then the radio off again", t_last is not None)
        if t_last is not None:
            t = until(lambda: device(dev)["offline_since"] > 0, min(t_last + IV + OFF + W + 15, limit))
            since = device(dev)["offline_since"]
            check("8: silent again: offline at the server", t is not None, since)
            server_stop()
            stopped = True
            server_start()
            stopped = False
            nothing(lambda: False, min(time.time() + W + 3, limit))     # the restarted server's first watch tick
            ev, d = events(restarted=True), device(dev)
            check("8: after the restart the same silence is kept, nothing pushed again", d["offline_since"] == since and
                  not [k for k in ev if k in ("offline", "noreport", "failed")], (d["offline_since"], ev))
            d = back()
            t = until(lambda: device(dev)["offline_since"] == 0, time.time() + 10)
            ev = events(restarted=True)
            check("8: the next check-in ends it: one `online`, the board online again", d is not None and t is not None and
                  ev.count("online") == 1 and device(dev)["online"], ev)
        r.tcp_check("the check-in after the server's restart")
    else:
        check("7-8: no push for a board with no user; a server restart inside a silence", False,
              f"not run: they wait for the offline rule ({OFF} s + a {W} s tick); {HOW}")
    r.sample("end")
finally:
    if stopped:
        server_start()
    if os.path.exists(BL_PORT):
        radio(True)
        m = re.search(r"mode sim, in (\d+) %/s, out x (\d+)", mode0)
        if mode0:                       # the chamber mode as it was found (read at the start)
            con(f"feed mode sim {m.group(1)} {m.group(2)}" if m else "feed mode real", r"feed: mode[^\n]*")
    register(dev)                       # this phone a user again, whatever stopped the run
    if firmware() == "setup":           # a silence that ran into the third failed contact: back to the main firmware
        to_firmware("main", "switch_to_main now", 60)
    ui.http("POST", f"/v1/devices/{dev}/clear")
    intervals(dev, checkin=0)
    ui.ack_all()
    adb("shell", "am", "force-stop", PKG)
for k, v in steps.items():
    r.user_step(k, v)
if quiet_s is not None:
    r.set(r"^Pushes for a healthy board", f"0 over {quiet_s:.0f} s: one feeding told, fed and reported, then one tick of the "
          f"server's watch ({W} s) ({r.date}, run.py)" if not [c for c in checks if c[0].startswith("1:") and not c[1]] else
          f"NOT 0: see the run of {r.date} in HISTORY.md")
if m_off is not None:
    r.set(r"^Check-in due", f"{m_off:+.1f} s from the rule's time (the last check-in + the {IV} s interval + the server's "
          f"{OFF} s), watch tick {W} s; in the server's log{' and the app' if fcm else ', no push without a Firebase key'} "
          f"({r.date}, run.py)")
if m_on is not None:
    r.set(r"^Back online", f"{m_on:.1f} s from `wifi on` (the check-in asked at once) to offline_since cleared and the "
          f"`online` log line ({r.date}, run.py)")
if m_rep is not None:
    r.set(r"^Feeding \+ 10 min", f"{m_rep:+.1f} s from the rule's time (the feeding told + the server's {NOREP} s), watch "
          f"tick {W} s: the server's alarm `noreport` ({r.date}, run.py)")
if m_closed is not None:
    r.set(r"^Late OK report", f"{m_closed:.1f} s from `wifi on` to the card gone in the app ({r.date}, run.py)")
    r.set("speed", f"the late report -> the card gone {m_closed:.1f} s = {m_closed / 15 * 100:.0f} % of the 15 s budget ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

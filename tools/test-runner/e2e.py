#!/usr/bin/env python3
"""The failure cases end to end on the real feeder (tests/test130, 131, 133, 134; DESIGN.md 9.3): the board feeds on the
server's order, on the SIMULATED chamber (`feed mode sim`: user 2026-11-27, the real granules "at very end"), reports,
the server opens the alarm, the app's card shows it, the app's button orders the next feeding, an OK one closes it.
The low-battery cases with the faked battery reading (`bat fake`) and the moved switch-off voltage (`presence batoff`)
on the cell (the relay box unplugs USB-C 1). The push itself is not judged here (the server's log line says it was sent), the card is
read from the app as the phone's own user (the alarm screen is the UI part's, run.py).
    tools/test-runner/e2e.py 130|131|133|134|136 ...
The feeder beeps at a failed feeding (3 x 200 ms, or 1 x 800 ms for out of food): that is part of the case.
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appui as ui   # noqa: E402
import phone   # noqa: E402
from bench import bl, bl_back, log   # noqa: E402
from cable import hand   # noqa: E402
from phone import PKG, adb, board_id, device, intervals   # noqa: E402

TESTS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
checks = []
gone = [False]                  # order(): the card was gone and the alarm closed right after the tap


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def con(cmd, pat, secs=4):
    for _ in range(3):
        m = re.search(pat, re.sub(r"\x1b\[[0-9;]*m", "", bl(cmd, secs, pat)))
        if m:
            return m.group(0)
    return ""


def app():
    """the app opened as the phone's own user (no throwaway phone id), quiet"""
    adb("shell", "settings", "delete", "global", "feeder_phone_id")
    adb("shell", "settings", "put", "global", "feeder_quiet", "1")
    adb("shell", "am", "force-stop", PKG)
    adb("logcat", "-c")
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")


def card(pred, secs=20):
    """the problem card once pred(card) holds, re-reading the screen; the last card read"""
    t0, c = time.time(), {}
    while time.time() - t0 < secs:
        c = ui.card(ui.dump())
        if pred(c):
            break
        time.sleep(0.5)
    return c


def report(dev, after, secs):
    """the board's next feeding report at the server (received after `after`), None if not within secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        f = device(dev).get("last_feed")
        if f and f["received"] > after:
            return f, time.time() - t0
        time.sleep(1)
    return None, None


def order(dev, tap, secs, console=True):
    """a feeding ordered from the app (tap: the button's res id; the confirm dialog's right-hand button when one shows: Feed now's Big), taken by the
    board at its next check-in (`presence now` on the console when it has one); the report"""
    after = int(time.time()) - 1
    ui.tap_on(res=tap)
    ui.tap_on(res="button1", secs=2)
    t0 = time.time()
    while time.time() - t0 < 10 and "feed" not in [p.get("kind") for p in device(dev).get("pending", [])]:
        time.sleep(0.3)
    queued = "feed" in [p.get("kind") for p in device(dev).get("pending", [])]
    # the command accepted: the card and the notification go at once (user 2026-11-27), before the board has fed
    gone[0] = not card(lambda c: not c, 6) and not device(dev)["alarm"].get("open")
    if console:
        bl("presence now", 1, r"check-in now")
    f, t = report(dev, after, secs)
    return queued or f is not None, f, t      # taken by a check-in before the first look: the report shows it


def stuck(dev):
    """test130: nothing leaves the chamber (`nofood`) -> the card Feeder stuck -> Retry -> an OK feeding closes it"""
    check("130: the chamber simulated with nothing leaving it", "out x 0" in con("feed mode sim 50 0", r"feed: mode.*"))
    app()
    ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    queued, f, t = order(dev, "feed_now", 150)
    check("130: Feed now in the app queued at the server", queued)
    check("130: the board fed and reported `nofood`", f and f["result"] == "nofood" and f["servings"] == 0,
          f"{t:.0f} s, {({k: f[k] for k in ('result', 'servings', 'steps', 'fill_before', 'fill_after', 'bat_min')})}" if f else "no report")
    d = device(dev)
    check("130: the server's alarm is open, reason nofood", d["alarm"].get("open") and d["alarm"].get("reason") == "nofood", d["alarm"])
    c = card(lambda c: c.get("title", "").startswith("Feeder stuck"))
    check("130: the app's card Feeder stuck with Retry", c.get("title") == f"Feeder stuck — {dev}" and "Retry" in c.get("buttons", {}), c)
    check("130: back to the normal simulated chamber", "out x 2" in con("feed mode sim 50", r"feed: mode.*"))
    queued, f, t = order(dev, "feed_again", 150)
    check("130: Retry on the card queued at the server", queued)
    check("130: the card went and the alarm closed as soon as the server took Retry", gone[0])
    check("130: the board fed one serving and reported ok", f and f["result"] == "ok" and f["servings"] == 1,
          f"{t:.0f} s, home_err {f.get('home_err')}, bat_min {f.get('bat_min')}" if f else "no report")
    check("130: the alarm closed at the server", not device(dev)["alarm"].get("open"), device(dev)["alarm"])
    check("130: the card gone in the app", not card(lambda c: not c), ui.card(ui.dump()))


def out_of_food(dev):
    """test131: nothing comes (`empty`) twice -> the card counts -> Feed now after the "refill" -> closed"""
    check("131: the chamber simulated with nothing coming", "in 0 %/s" in con("feed mode sim 0", r"feed: mode.*"))
    app()
    ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    queued, f, t = order(dev, "feed_now", 200)
    check("131: the board opened fully, timed out and reported `empty`", f and f["result"] == "empty",
          f"{t:.0f} s, steps {f.get('steps')}" if f else "no report")
    d = device(dev)
    check("131: the alarm open, reason empty, one feeding missed", d["alarm"].get("open") and d["alarm"].get("reason") == "empty"
          and d["missed_feeds"] == 1, (d["alarm"], d["missed_feeds"]))
    c = card(lambda c: c.get("title", "").startswith("Out of food"))
    check("131: the app's card Out of food, Feed now only", c.get("title") == f"Out of food — {dev}" and
          list(c.get("buttons", {})) == ["Feed now"], c)
    queued, f, t = order(dev, "feed_again", 200)
    check("131: the card went as soon as the server took Feed now", gone[0])
    check("131: the next try empty again: the alarm and the card are back", f and f["result"] == "empty" and
          device(dev)["alarm"].get("open"), f"{t:.0f} s" if f else "no report")
    check("131: the server counts two", device(dev)["missed_feeds"] == 2, device(dev)["missed_feeds"])
    c = card(lambda c: "2 feedings in a row" in c.get("text", ""))
    check("131: the card counts two", "2 feedings in a row" in c.get("text", ""), c.get("text"))
    check("131: refilled: the normal simulated chamber", "in 50 %/s" in con("feed mode sim 50", r"feed: mode.*"))
    queued, f, t = order(dev, "feed_again", 150)
    check("131: Feed now after the refill: ok", f and f["result"] == "ok" and f["servings"] == 1, f"{t:.0f} s" if f else "no report")
    d = device(dev)
    check("131: the alarm closed, the count back to 0", not d["alarm"].get("open") and d["missed_feeds"] == 0, (d["alarm"], d["missed_feeds"]))
    check("131: the card gone in the app", not card(lambda c: not c), ui.card(ui.dump()))


def on_cell():
    t = hand("unplug USB-C 1 (the cell stays in)", "unplugged")
    return t


def on_usb(dev):
    hand("plug USB-C 1 back in", "plugged")
    t0 = time.time()
    while time.time() - t0 < 40 and not os.path.exists("/dev/feeder-bl616"):
        time.sleep(0.3)
    time.sleep(3)
    return con("version", r"feeder-build \S+ \S+", 6)


def wait(pred, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        if pred():
            return time.time() - t0
        time.sleep(1)
    return None


def battery_low(dev):
    """test133: the check-in's battery under the server's notice level on the cell -> battery_low, the card; a serving on
    it reports its lowest voltage; back on USB power it clears"""
    con("feed mode sim 50", r"feed: mode.*")
    check("133: the battery reading faked at 3450 mV", "FAKED 3450" in con("bat fake 3450", r"bat: FAKED.*"))
    intervals(dev, checkin=10)
    bl("presence now", 1, r"check-in now")
    time.sleep(6)
    app()
    try:
        check("133: USB-C 1 out (relay box)", on_cell() is not None)
        t = wait(lambda: device(dev).get("battery_low"), 90)
        d = device(dev)
        check("133: the server says battery low after a check-in on the cell", t is not None,
              f"{t:.0f} s, bat {d.get('battery_mv')} mV, charging {d.get('charging')}" if t is not None else (d.get("battery_mv"), d.get("charging")))
        c = card(lambda c: c.get("title", "").startswith("Battery low"), 30)
        check("133: the app's card Battery low, nothing to tap", c.get("title") == f"Battery low — {dev}" and not c.get("buttons"), c)
        after = int(time.time()) - 1
        ui.http("POST", f"/v1/devices/{dev}/feed-again")
        f, t = report(dev, after, 180)
        check("133: a serving on the low battery: fed, the report carries bat_min", f and f["result"] == "ok" and f.get("bat_min") == 3450,
              f"{t:.0f} s, bat_min {f.get('bat_min')}" if f else "no report")
        check("133: still battery low after it", device(dev).get("battery_low"), device(dev).get("battery_low"))
    finally:
        v = on_usb(dev)
        check("133: USB-C 1 back in, the console answers", bool(v), v)
        con("bat fake off", r"bat: \d+ mV.*")
        intervals(dev, checkin=10)
        bl("presence now", 1, r"check-in now")
    t = wait(lambda: not device(dev).get("battery_low"), 40)
    check("133: on USB power with the real reading: no longer low", t is not None, device(dev).get("battery_mv"))
    check("133: the card gone in the app", not card(lambda c: not c, 25), ui.card(ui.dump()))


def shutdown(dev):
    """test134: on the cell under the switch-off voltage -> one last check-in with alert=battery, then silent; the alarm,
    the card; the USB plug starts it again and closes everything"""
    intervals(dev, checkin=10)
    bl("presence now", 1, r"check-in now")
    time.sleep(6)
    check("134: the switch-off voltage moved above the cell (4400 mV)", "4400" in con("presence batoff 4400", r"battery off at \d+ mV"))
    app()
    try:
        check("134: USB-C 1 out (relay box)", on_cell() is not None)
        t = wait(lambda: device(dev)["alarm"].get("reason") == "shutdown", 90)
        check("134: the last check-in carried the alert: the server's alarm `shutdown`", t is not None,
              f"{t:.0f} s" if t is not None else device(dev)["alarm"])
        c = card(lambda c: c.get("title", "").startswith("Feeder switched off"), 30)
        check("134: the app's card Feeder switched off: battery empty", c.get("title") == f"Feeder switched off: battery empty — {dev}", c)
        s0 = device(dev)["last_seen_s"]
        time.sleep(35)
        s1 = device(dev)["last_seen_s"]
        check("134: the board is silent afterwards (no check-in for 35 s at a 10 s interval)", s1 >= s0 + 30, f"last seen {s0} -> {s1} s ago")
    finally:
        v = on_usb(dev)
        check("134: the USB plug starts it again, the console answers", bool(v), v)
        con("presence batoff off", r"presence: id.*")
    t = wait(lambda: not device(dev)["alarm"].get("open"), 60)
    check("134: its first check-in on USB power closes the alarm", t is not None, f"{t:.0f} s" if t is not None else device(dev)["alarm"])
    check("134: the card gone in the app", not card(lambda c: not c, 25), ui.card(ui.dump()))


def feeds(dev):
    """the feeder's reports the server holds (the answer is its newest ones only: count by number, never by length)"""
    return ui.http("GET", f"/v1/devices/{dev}/feeds")[1]


def nfeeds(dev):
    """the highest feeding number at the server"""
    return max([f.get("seq") or 0 for f in feeds(dev)] or [0])


def sent(dev, secs=30):
    """the order told to the board (the pending list's state "sent"): the feeding starts now"""
    return wait(lambda: any(p.get("kind") == "feed" and p.get("state") == "sent" for p in device(dev).get("pending", [])), secs) is not None


def sync(dev):
    """test136 (DESIGN.md 11.1): a report that cannot be sent arrives later, once; the order is closed by it and not
    fed again; a feeding cut by a restart is reported as `reset` and not repeated by the board itself"""
    con("feed mode sim 50", r"feed: mode.*")
    app()
    ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    n0 = nfeeds(dev)

    # 1. the report lost: the radio off while it feeds
    ui.tap_on(res="feed_now")
    ui.tap_on(res="button1", secs=2)
    wait(lambda: device(dev).get("pending"), 10)
    bl("presence now", 1, r"check-in now")
    check("136: the order told to the board", sent(dev))
    check("136: the radio off during the feeding", "off" in con("wifi off", r"wifi: .*"))
    log_line = ""
    t0 = time.time()
    while time.time() - t0 < 150 and "a report waits" not in log_line:
        time.sleep(3)
        log_line = con("presence", r"presence: (next feeding|no feeding told).*")
    check("136: the feeding ran, its report waits in the board", "a report waits" in log_line, log_line)
    fl = con("feedlog", r"feedlog: newest \d+, last order -?\d+")
    d = device(dev)
    check("136: the server holds no report yet, the order still open", nfeeds(dev) == n0 and
          [p.get("state") for p in d.get("pending", []) if p.get("kind") == "feed"] == ["sent"], (nfeeds(dev) - n0, d.get("pending")))
    check("136: the app keeps Feed now off: a feeding is in progress", "feed" not in d.get("actions", []) and
          not (ui.find(ui.dump(), res="feed_now") or {}).get("enabled"), d.get("actions"))
    con("wifi on", r"wifi: .*")
    bl("presence now", 1, r"check-in now")
    check("136: the radio back: the report arrives", wait(lambda: nfeeds(dev) > n0, 40) is not None, nfeeds(dev) - n0)
    new = [f for f in feeds(dev) if f.get("received", 0) > t0]
    check("136: one report, ok, with its number", len(new) == 1 and new[0]["result"] == "ok" and new[0].get("seq"), new)
    check("136: the order closed by it, Feed now back", wait(lambda: not device(dev).get("pending") and
          "feed" in device(dev).get("actions", []), 10) is not None, (device(dev).get("pending"), device(dev).get("actions")))
    n1 = nfeeds(dev)
    for _ in range(2):          # further check-ins: acknowledged, nothing sent or fed again
        bl("presence now", 1, r"check-in now")
        time.sleep(6)
    check("136: two more check-ins: no second report, no second feeding", nfeeds(dev) == n1,
          (nfeeds(dev) - n1, con("presence", r"presence: (next feeding|no feeding told).*"), fl))

    # 2. a restart in the feeding
    ui.tap_on(res="feed_now")
    ui.tap_on(res="button1", secs=2)
    wait(lambda: device(dev).get("pending"), 10)
    bl("presence now", 1, r"check-in now")
    check("136: the next order told to the board", sent(dev))
    time.sleep(5)               # the home move runs
    t0 = time.time()
    bl("reboot", 1)
    check("136: the board restarted in the feeding", bl_back(60) is not None)
    f, t = report(dev, int(t0) - 1, 90)
    check("136: the feeding reported as reset after the restart", f and f["result"] == "reset" and f["servings"] == 0,
          f"{t:.0f} s, {f}" if f else "no report")
    d = device(dev)
    check("136: the alarm open, the order closed", d["alarm"].get("open") and d["alarm"].get("reason") == "reset" and
          not d.get("pending"), (d["alarm"], d.get("pending")))
    c = card(lambda c: "restarted during the feeding" in c.get("text", ""))
    check("136: the app's card says the feeder restarted, with Retry", "restarted during the feeding" in c.get("text", "") and
          "Retry" in c.get("buttons", {}), c)
    n2 = nfeeds(dev)
    bl("presence now", 1, r"check-in now")
    time.sleep(8)
    check("136: the board does not feed again by itself", nfeeds(dev) == n2, nfeeds(dev) - n2)
    queued, f, t = order(dev, "feed_again", 150)
    check("136: Retry: the card goes at once, an OK feeding (homed again) closes it", gone[0] and f and f["result"] == "ok" and
          not device(dev)["alarm"].get("open"), f"{t:.0f} s, home_err {f.get('home_err')}" if f else "no report")


CASES = {"130": ("test130-stuck-feeder", stuck), "131": ("test131-out-of-food", out_of_food),
         "133": ("test133-battery-low-notice", battery_low), "134": ("test134-battery-shutdown-alarm", shutdown), "136": ("test136-sync-faults", sync)}

if __name__ == "__main__":
    phone.session_start()
    why = phone.ready([])
    if why:
        sys.exit(f"not run: {why}")
    dev = board_id()
    rc = 0
    for t in sys.argv[1:]:
        name, run = CASES[t]
        del checks[:]
        t0 = time.time()
        crash0 = con("crash", r"crash: .*")
        ui.http("POST", f"/v1/devices/{dev}/clear")   # an alarm left from before (a feeding missed while the bench was off)
        try:
            run(dev)
        except Exception as e:   # a step that could not go on: recorded, the board put back below
            check(f"{t}: ran to its end", False, repr(e))
        if not os.path.exists("/dev/feeder-bl616"):
            on_usb(dev)
        con("feed mode sim 50", r"feed: mode.*")
        con("bat fake off", r"bat: \d+ mV.*")
        con("presence batoff off", r"presence: id.*")
        intervals(dev, checkin=0)
        crash1 = con("crash", r"crash: .*")
        check(f"{t}: no crash record before or after", "no record" in crash0 and "no record" in crash1, (crash0, crash1))
        bad = [c for c in checks if not c[1]]
        verdict = "pass" if not bad else "**FAIL**"
        log(f"{name} end to end: {verdict}, {len(checks) - len(bad)} of {len(checks)} checks, {time.time() - t0:.0f} s")
        with open(os.path.join(TESTS, name, "HISTORY.md"), "a") as h:
            h.write(f"\n### End to end {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC (tools/test-runner/e2e.py {t}, the simulated "
                    f"chamber, {time.time() - t0:.0f} s): {verdict}, {len(checks) - len(bad)} of {len(checks)} checks\n\n")
            for n, ok, d in checks:
                h.write(f"- {'pass' if ok else 'FAIL'}: {n}" + (f" ({d[:200]})" if d else "") + "\n")
        rc |= bool(bad)
    ui.ack_all()
    adb("shell", "am", "force-stop", PKG)
    sys.exit(rc)

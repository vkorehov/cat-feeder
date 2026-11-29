#!/usr/bin/env python3
"""test135: the feeder's state machine drives the app (DESIGN.md 9.4; README.md). A fake board is taken through the
server's states; in each the device answer's "state" and "actions" are read, and the app must show exactly that: the
card, which buttons are there and enabled, the notifications that stay.
    tests/test135-state-machine-buttons/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import ready   # noqa: E402
import appui as ui   # noqa: E402

PHONE = "7e57135a00000135"   # not test106's 7e57135000000135
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
b = ui.FakeBoard(PHONE)


def srv():
    d = ui.device(b.id)
    return d["state"], sorted(d["actions"])


def screen(pred, secs=15):
    """(the card, Feed now enabled) once pred(card, enabled) holds"""
    t0 = time.time()
    while True:
        n = ui.dump()
        c, f = ui.card(n), (ui.find(n, res="feed_now") or {}).get("enabled")
        if pred(c, f) or time.time() - t0 > secs:
            return c, f, time.time() - t0
        time.sleep(0.4)


try:
    b.register()
    check("new: never checked in: state new, no action", srv() == ("new", []), srv())
    b.checkin()
    ui.http("PUT", f"/v1/devices/{b.id}/intervals", {"checkin": 10})
    b.checkin()
    ui.start(PHONE)
    steps["app -> Feeders"] = ui.wait_log(rf"row {b.id}")

    # ok: Feed now on, no card
    c, f, _ = screen(lambda c, f: f)
    check("ok: the server: ok, feed", srv() == ("ok", ["feed"]), srv())
    check("ok: no card, Feed now enabled", not c and f is True, (c, f))

    # a feeding ordered: no second one until the board's report
    ui.tap_on(res="feed_now")
    ui.tap_on(res="button1", secs=3)
    c, f, t = screen(lambda c, f: f is False)
    steps["Feed now -> greyed"] = t
    check("ordered: the server offers no feed while one waits", srv() == ("ok", []), srv())
    check("ordered: Feed now greyed", f is False, f)
    b.checkin()                                 # the answer hands it over: still in progress until the report
    check("in progress (told, not reported): still no feed", srv() == ("ok", []), srv())
    b.feed("ok")
    c, f, t = screen(lambda c, f: f)
    steps["report -> Feed now back"] = t
    check("reported ok: feed offered again, Feed now enabled", srv() == ("ok", ["feed"]) and f is True, (srv(), f))

    # stuck: Retry + Dismiss; Dismiss takes the card and the notification at once
    at = int(time.time())
    b.feed("stall", at)
    ui.trigger("feed_failed", b.id, reason="stall", at=at)
    c, f, t = screen(lambda c, f: c.get("title", "").startswith("Feeder stuck"))
    steps["stall -> card"] = t
    check("stuck: the server: stuck, dismiss + feed", srv() == ("stuck", ["dismiss", "feed"]), srv())
    check("stuck: the card with Retry and Dismiss, both enabled", c.get("buttons") == {"Retry": True, "Dismiss": True}, c.get("buttons"))
    check("stuck: its notification is posted", b.id in ui.notifications())
    ui.tap_on(res="all_clear")
    c, f, t = screen(lambda c, f: not c, 6)
    steps["Dismiss -> card gone"] = t
    check("Dismiss accepted: the card gone within 6 s", not c, c)
    check("Dismiss accepted: the server back to ok", srv()[0] == "ok", srv())
    check("Dismiss accepted: the notification gone", "Feeder stuck" not in ui.notifications())

    # empty: Feed now only, no Dismiss; Feed now takes the card at once, the next failure brings it back
    at = int(time.time())
    b.feed("empty", at)
    c, f, t = screen(lambda c, f: c.get("title", "").startswith("Out of food"))
    check("empty: the server: empty, feed only", srv() == ("empty", ["feed"]), srv())
    check("empty: the card with Feed now only", c.get("buttons") == {"Feed now": True}, c.get("buttons"))
    ui.tap_on(res="feed_again")
    c, f, t = screen(lambda c, f: not c, 6)
    steps["Feed now on the card -> card gone"] = t
    check("Feed now accepted: the card gone within 6 s", not c, c)
    check("Feed now accepted: the alarm closed, no second feed offered", srv() == ("ok", []), srv())
    b.feed("empty", int(time.time()) + 1)
    c, f, t = screen(lambda c, f: c.get("title", "").startswith("Out of food"))
    check("failed again: the card is back", c.get("title", "").startswith("Out of food") and srv()[0] == "empty", (c.get("title"), srv()))
    b.feed("ok", int(time.time()) + 2)
    screen(lambda c, f: not c)

    # shutdown: nothing to tap, Feed now greyed
    b.checkin(bat="3200", chg="0", alert="battery")
    c, f, t = screen(lambda c, f: c.get("title", "").startswith("Feeder switched off"))
    steps["shutdown -> card"] = t
    check("shutdown: the server: shutdown, no action", srv() == ("shutdown", []), srv())
    check("shutdown: the card without buttons, Feed now greyed", c.get("title", "").startswith("Feeder switched off") and
          c.get("buttons") == {} and f is False, (c.get("title"), c.get("buttons"), f))
    b.checkin(bat="3900", chg="1")
    c, f, t = screen(lambda c, f: not c and f)
    steps["charger -> ok"] = t
    check("charged: ok again, Feed now enabled", srv() == ("ok", ["feed"]) and not c and f is True, (srv(), c, f))

    # not present: three check-ins missed (10 s interval): no feed
    time.sleep(32)
    c, f, t = screen(lambda c, f: f is False, 20)
    check("not present (3 check-ins missed): the server offers no feed", "feed" not in srv()[1], srv())
    check("not present: Feed now greyed", f is False, f)
    b.checkin()
    c, f, t = screen(lambda c, f: f, 20)
    steps["check-in -> Feed now back"] = t
    check("present again: Feed now enabled", f is True and "feed" in srv()[1], (f, srv()))
finally:
    b.unregister()
    ui.leave()
for k, v in steps.items():
    r.user_step(k, v)
done = {k: v for k, v in steps.items() if v is not None}
if done:
    worst = max(done, key=done.get)
    r.set("^Slowest user-facing step", f"{worst} {done[worst]:.1f} s; " + ", ".join(f"{k} {v:.1f} s" for k, v in done.items()) +
          f" ({r.date})")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

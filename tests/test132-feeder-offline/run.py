#!/usr/bin/env python3
"""test132, the UI part: a feeder that stopped checking in (DESIGN.md 9.3 case 3; README.md). A fake board goes silent:
the offline notice, the card "Feeder offline" with the way back, Set up again -> the setup screen; a check-in ends it.
Needs a server with short watch times (FEEDER_OFFLINE_AFTER_S, FEEDER_OFFLINE_SILENCE_S, FEEDER_WATCH_S) or patience:
the Pi's take an hour.
    tests/test132-feeder-offline/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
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

PHONE = "7e57132000000132"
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
try:
    b.register()
    b.checkin()
    ui.start(PHONE)
    steps["app -> Feeders"] = ui.wait_log(rf"row {b.id}")
    ui.http("PUT", f"/v1/devices/{b.id}/intervals", {"checkin": 10})
    b.checkin()
    n, _ = ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    check("1: online: no card", not ui.card(n))

    # 2. silent: the server's offline_since, the card
    t0 = time.time()
    while time.time() - t0 < 200 and not ui.device(b.id)["offline_since"]:
        time.sleep(1)
    since = ui.device(b.id)["offline_since"]
    check("2: the server has it offline", since > 0, f"after {time.time() - t0:.0f} s")
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["offline -> card"] = t
    c = ui.card(n)
    check("2: the card's title", c.get("title") == f"Feeder offline — {b.id}", c.get("title"))
    check("2: since when, and that it may feed by itself", re.match(r"No check-in since \S+\. It may still feed by itself", c.get("text", ""))
          and "every 7 hours" in c.get("text", ""), c.get("text"))
    check("2: the steps: router, set up again, charge", "1. Check that the Wi-Fi router" in c.get("steps", "") and
          "tap Set up again" in c.get("steps", "") and "3. No light" in c.get("steps", ""), c.get("steps"))
    check("2: Set up again only", c.get("buttons") == {"Set up again": True}, c.get("buttons"))
    check("2: the alert icon on the row", ui.find(n, desc="needs attention"))

    # 3. the notice: a notification, no alarm screen
    ui.trigger("offline", b.id, since=since)
    time.sleep(1)
    notes = ui.notifications()
    check("3: the offline notification is posted", f"Feeder {b.id} is offline" in notes)
    check("3: no alarm screen", not ui.find(ui.dump(), res="alert_ack"))

    # 4. Set up again: the setup screen, this board allowed in its list
    ui.adb("logcat", "-c")
    t0 = time.time()
    ui.tap_on(res="feed_again")
    t = ui.wait_log(r"screen setup")
    steps["Set up again"] = time.time() - t0 if t is not None else None
    check("4: Set up again opens the setup screen", t is not None)
    check("4: for this board", re.search(rf"set up again {b.id}", ui.applog()))
    n, _ = ui.dump_until(lambda n: ui.find(n, res="screen_title", text="Feeder setup"))
    check("4: title Feeder setup", ui.find(n, res="screen_title", text="Feeder setup"))
    ui.adb("shell", "input", "keyevent", "KEYCODE_BACK")

    # 5. back: one check-in ends it
    ui.start(PHONE)
    ui.dump_until(lambda n: ui.card(n))
    b.checkin()
    n, t = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    steps["check-in -> card gone"] = t
    check("5: a check-in closes the card", t is not None and ui.device(b.id)["offline_since"] == 0)
    ui.trigger("online", b.id, since=since)
    time.sleep(1)
    notes = ui.notifications()
    check("5: the online push takes the offline notice away, nothing shown", f"Feeder {b.id} is back online" not in notes
          and f"Feeder {b.id} is offline" not in notes)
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

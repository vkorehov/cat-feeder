#!/usr/bin/env python3
"""test131, the UI part: out of granules on the phone (DESIGN.md 9.3 case 2; README.md). A fake board reports `empty`
again and again: the alarm each time, the card "Out of food" with the count and no Dismiss, Feed now after the refill.
    tests/test131-out-of-food/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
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

PHONE = "7e57131000000131"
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
    # 1. the first empty feeding
    at = int(time.time()) - 120
    b.feed("empty", at)
    n, t = ui.alarm_screen(b.id, "empty", at)
    steps["alarm screen"] = t
    check("1: the full-screen alarm from a dark screen: Out of food", t is not None and ui.find(n, text=f"Out of food — {b.id}"),
          [x["text"] for x in n if x["text"]][:6])
    ui.see_it()
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["I see it -> card"] = t
    c = ui.card(n)
    check("1: the card's title", c.get("title") == f"Out of food — {b.id}", c.get("title"))
    check("1: which feeding was not given", re.fullmatch(r"The feeding at \S+ was not given\.", c.get("text", "")), c.get("text"))
    check("1: the refill steps", c.get("steps", "").startswith("1. Fill the food container.") and "2. Tap Feed now." in
          c.get("steps", "") and "tries again at every feeding time" in c.get("steps", ""), c.get("steps"))
    check("1: Feed now only, no Dismiss", c.get("buttons") == {"Feed now": True}, c.get("buttons"))
    check("1: the alert icon on the row", ui.find(n, desc="needs attention"))

    # 2. the next feeding time: empty again, told again, counted
    at2 = int(time.time()) - 30
    b.feed("empty", at2)
    d = ui.device(b.id)
    check("2: the server counts two and shows the newest", d["missed_feeds"] == 2 and d["alarm"]["since"] == at2,
          (d["missed_feeds"], d["alarm"]))
    n, t = ui.alarm_screen(b.id, "empty", at2)
    steps["the alarm again"] = t
    check("2: the full-screen alarm again for the second one", t is not None and ui.find(n, text=f"Out of food — {b.id}"))
    ui.see_it()
    n, t = ui.dump_until(lambda n: "2 feedings in a row" in ui.card(n).get("text", ""))
    check("2: the card counts the feedings not given", re.fullmatch(r"2 feedings in a row were not given, the last at \S+\.",
                                                                    ui.card(n).get("text", "")), ui.card(n).get("text"))

    # 3. it cannot be dismissed: still there after a restart
    ui.start(PHONE)
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["restart -> card"] = t
    check("3: the card is back after a restart of the app", ui.card(n).get("title") == f"Out of food — {b.id}", ui.card(n))
    check("3: still no Dismiss", "Dismiss" not in ui.card(n).get("buttons", {}), ui.card(n).get("buttons"))

    # 4. refilled: Feed now, the board feeds, everything closes
    ui.adb("logcat", "-c")
    t0 = time.time()
    ui.tap_on(res="feed_again")
    t = ui.wait_log(rf"feed again {b.id}: 200")
    steps["Feed now"] = time.time() - t0 if t is not None else None
    check("4: Feed now reaches the server", t is not None)
    a = b.checkin()
    check("4: the board's next check-in is told to feed now", a.get("feed") == 0, a)
    b.feed("ok", order=a.get("order", 0))
    n, t = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    steps["OK feeding -> card gone"] = t
    check("4: the OK feeding closes the card and the icon", t is not None and not ui.find(n, desc="needs attention"))
    # the note "Feeds at the next check-in" stays until the app's next read of the server shows the order done
    n, _ = ui.dump_until(lambda n: re.search(r"Last feed: \S+\n", ui.text_of(n, "status_text")))
    check("4: the status shows the feeding", re.search(r"Last feed: \S+\n", ui.text_of(n, "status_text")), ui.text_of(n, "status_text"))
    check("4: the server counts none", ui.device(b.id)["missed_feeds"] == 0)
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

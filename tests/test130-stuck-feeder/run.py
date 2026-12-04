#!/usr/bin/env python3
"""test130, the UI part: a stuck feeder on the phone (DESIGN.md 9.3 case 1; README.md). A fake board reports a failed
feeding (`stall`); the alarm screen, the Feeders problem card "Feeder stuck" with its cleaning steps, Retry (one
serving at the next check-in) and Dismiss. The server's push is the bench's broadcast (TEST_ALERT, not Firebase).
    tests/test130-stuck-feeder/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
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

PHONE = "7e57130000000130"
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
    n, _ = ui.dump_until(lambda n: ui.find(n, res="feed_now"))
    check("1: a healthy feeder shows no card and no alert icon", not ui.card(n) and not ui.find(n, desc="needs attention"))

    # 2. the failed feeding: the alarm full screen, named for the case
    at = int(time.time())
    b.feed("stall", at)
    check("2: the server opened the alarm", ui.device(b.id)["alarm"] == {"open": True, "reason": "stall", "since": at},
          ui.device(b.id)["alarm"])
    n, t = ui.alarm_screen(b.id, "stall", at)
    steps["alarm screen"] = t
    check("2: the full-screen alarm from a dark screen names the case and the feeder", t is not None and
          ui.find(n, text=f"Feeder stuck — {b.id}"), [x["text"] for x in n if x["text"]][:6])
    check("2: and what failed", t is not None and any("The motor stalled." in x["text"] for x in n))
    ui.see_it()

    # 3. I see it -> Feeders with the feeder picked and its card
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["I see it -> card"] = t
    c = ui.card(n)
    check("3: the card's title", c.get("title") == f"Feeder stuck — {b.id}", c.get("title"))
    check("3: what happened and which feeding", re.fullmatch(r"The motor stalled\. The feeding at \S+ was not given\.",
                                                              c.get("text", "")), c.get("text"))
    check("3: how to clean it, three steps", c.get("steps", "").startswith("1. Take the food container off") and
          "2. Clear granules" in c.get("steps", "") and "3. Put the container back and tap Retry" in c.get("steps", ""),
          c.get("steps"))
    check("3: Retry and Dismiss, both on", c.get("buttons") == {"Retry": True, "Dismiss": True}, c.get("buttons"))
    check("3: the row carries the alert icon", ui.find(n, desc="needs attention"))
    check("3: the status says the last feed failed", "failed. The motor stalled." in ui.text_of(n, "status_text"),
          ui.text_of(n, "status_text"))

    # 4. Retry: one serving at the next check-in; the button off while it waits; an OK feeding closes the card
    ui.adb("logcat", "-c")
    t0 = time.time()
    ui.tap_on(res="feed_again")
    t = ui.wait_log(rf"feed again {b.id}: 200")
    steps["Retry"] = time.time() - t0 if t is not None else None
    check("4: Retry reaches the server", t is not None)
    n, t = ui.dump_until(lambda n: not ui.card(n) and "Feed one serving" in ui.text_of(n, "pending_list"))
    steps["Retry -> card gone"] = t
    check("4: the card goes as soon as the server took Retry", t is not None, ui.card(n))
    check("4: Feed now is off while the feeding waits", not (ui.find(n, res="feed_now") or {}).get("enabled"))
    check("4: the pending list names it", "Feed one serving" in ui.text_of(n, "pending_list"), ui.text_of(n, "pending_list"))
    a = b.checkin()
    check("4: the board's next check-in is told to feed now", a.get("feed") == 0, a)
    b.feed("ok", order=a.get("order", 0))
    n, t = ui.dump_until(lambda n: not ui.card(n) and (ui.find(n, res="feed_now") or {}).get("enabled"))
    steps["OK feeding -> Feed now on"] = t
    check("4: the OK feeding, naming the order: no card, Feed now on again", t is not None)
    check("4: the alert icon is gone", not ui.find(n, desc="needs attention"))

    # 5. Dismiss: a second failure, the card again, Dismiss closes the server's alarm
    b.feed("nofood", int(time.time()) + 1)
    n, t = ui.dump_until(lambda n: ui.card(n))
    check("5: another failure brings the card back", "Nothing dropped" in ui.card(n).get("text", ""), ui.card(n).get("text"))
    ui.tap_on(res="all_clear")
    n, t = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    steps["Dismiss"] = t
    check("5: Dismiss closes the card", t is not None)
    check("5: and the server's alarm", ui.device(b.id)["alarm"] == {"open": False}, ui.device(b.id)["alarm"])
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

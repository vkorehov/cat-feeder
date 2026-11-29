#!/usr/bin/env python3
"""test134, the UI part: the feeder switched itself off for its battery (DESIGN.md 9.3 case 5; README.md). A fake
board's last check-in with alert=battery: the alarm, the card with how to charge, no offline notice, a missed feeding
counted; its next check-in ends it. Needs short watch times on the server for steps 3-4 (FEEDER_NOREPORT_AFTER_S,
FEEDER_OFFLINE_AFTER_S, FEEDER_WATCH_S).
    tests/test134-battery-shutdown-alarm/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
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

PHONE = "7e57134000000134"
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
    ui.http("POST", f"/v1/devices/{b.id}/feed-again")           # a feeding the board is told and will never report
    b.checkin()
    # 1. the last word
    at = int(time.time())
    b.checkin(bat="3300", chg="0", alert="battery")
    a = ui.device(b.id)["alarm"]
    check("1: the server's alarm: shutdown", a.get("open") and a.get("reason") == "shutdown", a)
    n, t = ui.alarm_screen(b.id, "shutdown", at)
    steps["alarm screen"] = t
    check("1: the full-screen alarm from a dark screen names the case", t is not None and
          ui.find(n, text=f"Feeder switched off: battery empty — {b.id}"), [x["text"] for x in n if x["text"]][:6])
    ui.see_it()

    # 2. the card
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["I see it -> card"] = t
    c = ui.card(n)
    check("2: the card's title", c.get("title") == f"Feeder switched off: battery empty — {b.id}", c.get("title"))
    check("2: when, and that it does not feed", re.match(r"It switched itself off at \S+ to protect the battery\. It does not feed "
                                                         r"until it is charged\.", c.get("text", "")), c.get("text"))
    check("2: how to charge, and what happens then", "1. Plug a USB-C charger" in c.get("steps", "") and
          "2. It starts by itself" in c.get("steps", "") and "3. Tap Feed now" in c.get("steps", ""), c.get("steps"))
    check("2: nothing to tap", c.get("buttons") == {}, c.get("buttons"))
    check("2: the alert icon on the row", ui.find(n, desc="needs attention"))

    # 3-4. silent from here: no offline notice; the feeding it was told is missed and counted. The server counts a
    #      missed feeding after FEEDER_NOREPORT_AFTER_S: 10 min on the Pi, 6 s on the test server of this machine;
    #      judged only there (no 10-minute wait in a test)
    if os.environ.get("FEEDER_LOCAL_SERVER"):
        t0 = time.time()
        while time.time() - t0 < 60 and ui.device(b.id)["missed_feeds"] == 0:
            time.sleep(1)
        d = ui.device(b.id)
        check("3: no offline state on top of the shutdown", d["offline_since"] == 0, d["offline_since"])
        check("4: the feeding it missed is counted, the alarm still shutdown", d["missed_feeds"] == 1 and
              d["alarm"].get("reason") == "shutdown", (d["missed_feeds"], d["alarm"]))
        n, t = ui.dump_until(lambda n: "was not given" in ui.card(n).get("text", ""))
        check("4: the card names the feeding not given", t is not None, ui.card(n).get("text"))

    else:
        log("steps 3-4 not judged: they need the test server's short watch times (FEEDER_LOCAL_SERVER)")
    # 5. charged: its next check-in
    b.checkin(bat="3700", chg="1")
    n, t = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    steps["check-in -> card gone"] = t
    check("5: its next check-in closes the card and the alarm", t is not None and ui.device(b.id)["alarm"] == {"open": False},
          ui.device(b.id)["alarm"])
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

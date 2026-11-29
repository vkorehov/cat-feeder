#!/usr/bin/env python3
"""test133, the UI part: battery low on the phone (DESIGN.md 9.3 case 4; README.md). A fake board's check-in under the
server's BatLowMV on the cell: the notice, the card "Battery low" with how to charge; gone on USB power.
    tests/test133-battery-low-notice/run.py          [FEEDER_LOCAL_SERVER=8093,8444 for a server on this machine]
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

PHONE = "7e57133000000133"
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
    check("1: a good battery: no card", not ui.card(n) and not ui.device(b.id)["battery_low"])

    # 2. low on the cell
    b.checkin(bat="3450", chg="0")
    check("2: the server has the battery low", ui.device(b.id)["battery_low"] is True)
    n, t = ui.dump_until(lambda n: ui.card(n))
    steps["low -> card"] = t
    c = ui.card(n)
    check("2: the card's title", c.get("title") == f"Battery low — {b.id}", c.get("title"))
    check("2: the level, and that every serving tells again", re.match(r"\d+ % left \(3\.45 V\)\. It switches itself off", c.get("text", ""))
          and "told again with every serving" in c.get("text", ""), c.get("text"))
    check("2: how to charge", c.get("steps", "").startswith("Plug a USB-C charger") and "about 1.5 hours" in c.get("steps", ""),
          c.get("steps"))
    check("2: nothing to tap", c.get("buttons") == {}, c.get("buttons"))
    check("2: the alert icon on the row", ui.find(n, desc="needs attention"))

    # 3. the notice
    ui.trigger("battery_low", b.id, mv=3450)
    time.sleep(1)
    notes = ui.notifications()
    check("3: the battery notification is posted", f"Feeder {b.id}: battery low" in notes and "% left" in notes)
    check("3: no alarm screen", not ui.find(ui.dump(), res="alert_ack"))

    # 4. a serving on the low battery: fed, the card stays
    b.feed("ok", bat_min=3390)
    n, t = ui.dump_until(lambda n: re.search(r"Last feed: \S+\n", ui.text_of(n, "status_text")))
    check("4: the serving shows, the card stays", t is not None and ui.card(n).get("title") == f"Battery low — {b.id}",
          (ui.text_of(n, "status_text"), ui.card(n).get("title")))

    # 5. on the charger
    b.checkin(bat="3460", chg="1")
    n, t = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    steps["charging -> card gone"] = t
    check("5: on USB power the card and the icon go", t is not None and not ui.find(n, desc="needs attention") and
          ui.device(b.id)["battery_low"] is False)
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

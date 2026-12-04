#!/usr/bin/env python3
"""test125 (README.md): the app's failed-feeding alarm: from a dark, locked screen the full-screen alarm names the
feeder and the reason in words, for every reason the server can send; its channel is important and passes Do Not
Disturb; I see it leads to the feeder's card; nothing is left after it. App only, a fake board; the push itself is the
bench's broadcast (TEST_ALERT, not Firebase). Run quiet (`feeder_quiet`): the sound itself is not played or judged here.
    tests/test125-app-feeding-alarm/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import adb, ready   # noqa: E402
import appui as ui   # noqa: E402

PHONE = "7e57125a00000125"
# reason -> the alarm's title (the feeder's ID follows the dash) and its words (strings.xml)
CASES = {
    "stall": ("Feeder stuck — {}", "The motor stalled."),
    "home": ("Feeder stuck — {}", "The disc did not get back to its home position."),
    "nofood": ("Feeder stuck — {}", "Nothing dropped: the chamber did not empty."),
    "empty": ("Out of food — {}", "Out of food."),
    "battery": ("Feeder switched off: battery empty — {}", "The battery is too low to run the motor."),
    "shutdown": ("Feeder switched off: battery empty — {}", "It switched itself off: the battery is empty."),
    "noreport": ("Feeder offline — {}", "The feeder did not report the feeding."),
    "reset": ("Feeding failed — Feeder {}", "The feeder restarted during the feeding."),
}
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
b = ui.FakeBoard(PHONE)
try:
    ui.ack_all()        # an alarm left on the phone by a test before would be the one the first case reads
    b.register()
    b.checkin()
    ui.start(PHONE)
    ui.wait_log(rf"row {b.id}")

    # 2. the channels: important, and the one used with Do Not Disturb access passes it; the alarm's own sound set
    ch = adb("shell", "dumpsys", "notification", secs=30)
    for cid, dnd in (("feed_alarm", False), ("feed_alarm_dnd", True)):
        m = re.search(rf"NotificationChannel\{{mId='{cid}',[^\n]*", ch)
        line = m.group(0) if m else ""
        check(f"2: the channel {cid}: importance high, {'passes' if dnd else 'without'} Do Not Disturb, the app's own sound",
              "mImportance=4" in line and f"mBypassDnd={'true' if dnd else 'false'}" in line
              and "mSound=android.resource://com.feeder.setup" in line, line[:160] or "no such channel")

    # 1, 4. every reason: from a dark screen the full-screen alarm within the user's 15 s, the feeder and the words
    for reason, (title, words) in CASES.items():
        ui.adb("logcat", "-c")
        # the server holds the alarm too, as in the product: the app takes a notification away whose cause the
        # server does not have (DESIGN.md 9.4; a bare broadcast for `shutdown` was cleared before it was read)
        at = int(time.time())
        if reason == "shutdown":
            b.checkin(alert="battery", bat="3200", chg="0")
        elif reason == "noreport":           # the watchdog's own reason: no report can make it; the app closed, so
            ui.adb("shell", "input", "keyevent", "KEYCODE_HOME")   # nothing reconciles it away before it is read
        else:
            b.feed(reason, at)
        n, t = ui.alarm_screen(b.id, reason, at)
        if t is None:
            # the phone did not lock on KEYCODE_SLEEP (it came back unlocked on the app, the alarm then a heads-up
            # notification by Android's rule, not the full screen): once more from a dark screen
            log(f"{reason}: the phone was not locked, the alarm not full screen: once more")
            ui.ack_all()
            ui.adb("shell", "input", "keyevent", "KEYCODE_HOME")
            time.sleep(1)
            n, t = ui.alarm_screen(b.id, reason, at)
        steps[f"alarm screen ({reason})"] = t
        texts = [x["text"] for x in n if x["text"]]
        check(f"1/4: {reason}: the full-screen alarm from a dark screen within 15 s", t is not None and t <= 15,
              f"{t:.1f} s" if t else "not shown")
        check(f"1/4: {reason}: it names the feeder and the case", any(title.format(b.id) == x for x in texts), texts[:5])
        check(f"1/4: {reason}: and the reason in words", any(words in x for x in texts), texts[:5])
        ui.ack_all()
        ui.http("POST", f"/v1/devices/{b.id}/clear")
        if reason == "shutdown":
            b.checkin(bat="4000", chg="1")   # charged: its next check-in ends the shutdown
        left = ui.notifications()
        check(f"1/4: {reason}: nothing left after the acknowledgement", b.id not in left, left[:120])

    # 6-7. I see it: the app on that feeder with the reason on its card (the buttons' own flows: tests 130, 131, 135)
    at = int(time.time())
    b.feed("stall", at)
    n, t = ui.alarm_screen(b.id, "stall", at)
    ui.see_it()
    n, t2 = ui.dump_until(lambda n: ui.card(n))
    steps["I see it -> card"] = t2
    c = ui.card(n)
    check("6: I see it opens the app on that feeder with the reason on its card", c.get("title") == f"Feeder stuck — {b.id}"
          and "The motor stalled." in c.get("text", ""), c)
    check("6: the card offers Retry and Dismiss", set(c.get("buttons", {})) == {"Retry", "Dismiss"}, c.get("buttons"))
    ui.http("POST", f"/v1/devices/{b.id}/clear")
    n, t3 = ui.dump_until(lambda n: not ui.card(n) and ui.find(n, res="feed_now"))
    check("7: the alarm cleared at the server: the card and its notification go by themselves", t3 is not None
          and b.id not in ui.notifications())
    alarms = [v for k, v in steps.items() if k.startswith("alarm screen") and v is not None]
    worst = max((v for v in steps.values() if v is not None), default=None)
    r.set("speed", f"slowest user step {worst:.1f} s = {100 * worst / 15:.0f} % of the 15 s budget" if worst else "n/a: no step timed")
    r.set(r"^Trigger -> full screen", f"{min(alarms):.1f} to {max(alarms):.1f} over {len(alarms)} reasons" if alarms else "n/a: no alarm screen seen")
    r.set(r"^Server report -> full screen", "n/a: the alarm is raised by the bench's broadcast here; the server's push is tests/test127's")
    r.set(r"^Feed again -> server has it", "n/a: not a step of run.py (tests/test130 presses Retry)")
    r.set(r"^App memory \(PSS\)", "n/a: not read by run.py")
finally:
    b.unregister()
    ui.leave()
for k, v in steps.items():
    r.user_step(k, v)
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""test106: the app's screens and UX rules (android/APP.txt): Feeders / Feeder setup / Change
Wi-Fi, the three-lines menu, the status block, the next check-in in every status, the server's pending list, Setup
for new devices only, the Schedule screen (its default four times; test123 in depth), the last board deleted -> Setup.
No photo, video, leak alert, leak panel or media links (the feeder has none). The phone on adb, the server on the
Pi; the app as a throwaway phone (debug
`feeder_phone_id`) with a fake board, so the person's list is never touched; the real board only for the "Setup skips
a known board" case. Every user-facing step is bounded at 15 s.
    tests/test106-app-screens/run.py
"""
import html
import json
import re
import sys
import os
import time
import urllib.error
import urllib.parse
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, checks_summary   # noqa: E402
from bench import log   # noqa: E402
from phone import PKG, SERVER, adb, applog, as_board, board_id, firmware, ready, screen_xml   # noqa: E402

USER_S = 15                     # the most a person waits
SEEN_S = 8                      # an advertising board seen by the phone's scan: ~2.1 s, 3-4x
# the test's own phone ID, the same every run: each run removes its own leftover first (a killed run once left the
# bench board registered to a random one, 2026-11-19)
PHONE = "7e57135000000135"
FAKE = "02" + os.urandom(5).hex().upper()    # a board that only checks in from here
REAL = board_id()                            # the bench board, for the Setup-skips-known case
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


# --- the server --------------------------------------------------------------------------------------------------
def http(method, path):
    req = urllib.request.Request(SERVER + path, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as f:
            data = f.read()
            return f.status, json.loads(data) if data[:1] in (b"{", b"[") else data
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def checkin(dev, **form):
    """a check-in as the board makes it (POST /v1/poll over mTLS); the answer"""
    form.setdefault("ssid", "TESTNET")
    form.setdefault("main", "none")
    st, body = as_board(dev, f"/v1/poll?id={dev}", urllib.parse.urlencode(form).encode())
    return json.loads(body) if body[:1] in (b"{", b"[") else body


def register(dev):
    http("GET", f"/v1/devices/{dev}/pin?phone={PHONE}")


def unregister(dev):
    http("DELETE", f"/v1/devices/{dev}")


def device(dev):
    return http("GET", f"/v1/devices/{dev}")[1]


# --- the phone ---------------------------------------------------------------------------------------------------
def dump():
    """the screen's views: text, desc, res (id), hint, enabled, bounds (x1, y1, x2, y2)"""
    xml = screen_xml()
    nodes = []
    for m in re.finditer(r"<node ([^>]*?)/?>", xml):
        a = {k: html.unescape(v1 or v2) for k, v1, v2 in re.findall(r"""([\w-]+)=(?:"([^"]*)"|'([^']*)')""", m.group(1))}
        b = list(map(int, re.findall(r"\d+", a.get("bounds", "[0,0][0,0]"))))
        nodes.append({"text": a.get("text", ""), "desc": a.get("content-desc", ""), "hint": a.get("hint", ""),
                      "res": a.get("resource-id", "").split("/")[-1], "enabled": a.get("enabled") == "true",
                      "bounds": b})
    return nodes


def dump_until(pred, secs=5):
    """the screen read again until pred(nodes) holds, at most secs; the last nodes either way"""
    t0 = time.time()
    while True:
        n = dump()
        if pred(n) or time.time() - t0 > secs:
            return n
        time.sleep(0.1)


def find(nodes, **kw):
    for n in nodes:
        # texts without their case: buttons are drawn in capitals on some themes
        if all((n[k].lower().startswith(v[:-1].lower()) if v.endswith("*") else n[k].lower() == v.lower()) for k, v in kw.items()):
            return n
    return None


def tap(n):
    x1, y1, x2, y2 = n["bounds"]
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def tap_on(secs=5, **kw):
    t0 = time.time()
    while time.time() - t0 < secs:
        n = find(dump(), **kw)
        if n:
            tap(n)
            return n
        time.sleep(0.3)
    return None


def wait_log(pattern, secs=USER_S):
    """seconds until the app logged pattern (since the last logcat -c), None if not within secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if re.search(pattern, applog()):
            return time.time() - t0
        time.sleep(0.3)
    return None


def start():
    adb("shell", "am", "force-stop", PKG)
    adb("logcat", "-c")
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")


def status_text(nodes):
    return (find(nodes, res="status_text") or {}).get("text", "")


def menu_items():
    """the three-lines menu's items (opened, read, closed)"""
    tap_on(desc="Menu")
    menu = lambda n: [x["text"] for x in n if x["text"] in ("Feeders", "Setup") and x["res"] != "screen_title"]  # noqa
    items = menu(dump_until(lambda n: len(menu(n)) >= 1, 3))
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    dump_until(lambda n: not menu(n), 3)
    return items


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
adb("shell", "settings", "put", "global", "feeder_phone_id", PHONE)
log(f"phone {PHONE}, fake board {FAKE}, real board {REAL}")
if REAL:
    unregister(REAL)            # a killed run's leftover
for d in http("GET", "/v1/devices")[1] or []:   # any test board a killed run left (the bench server's list only)
    if isinstance(d, dict) and d.get("id", "").startswith("02") and d["id"] != REAL:
        unregister(d["id"])
try:
    # 1. no boards -> Setup at once
    start()
    t = wait_log(r"screen setup")
    check("1: no boards -> the setup screen at once", t is not None and t < USER_S, f"{t:.1f} s" if t else "not shown")
    steps["empty -> setup"] = t or USER_S
    n = dump_until(lambda n: find(n, res="screen_title", text="Feeder setup"))
    check("1: title Feeder setup", find(n, res="screen_title", text="Feeder setup"))
    check("1: the status block's spinner line says it looks", find(n, res="busy_text", text="Looking for Feeders nearby…"),
          (find(n, res="busy_text") or {}).get("text", "no spinner line"))
    ssid = find(n, res="ssid") or {}
    check("1: the Wi-Fi fields blank", ssid.get("text") in ("", "Wi-Fi name (SSID)"), ssid.get("text"))
    check("1: the Bluetooth scan on", "scan on" in applog())
    # the real board advertising makes step 3 conclusive; only the setup firmware advertises
    t_seen = wait_log(rf"found \S+ id {REAL}", SEEN_S) if REAL and firmware() == "setup" else None
    real_seen = t_seen is not None
    items = menu_items()
    check("1: the menu holds only Setup", items == ["Setup"], str(items))

    # 2. a board -> Feeders
    register(FAKE)
    checkin(FAKE, chg="1", bat="4100")
    start()
    t = wait_log(r"screen status")
    check("2: with a board -> Feeders", t is not None, f"{t:.1f} s" if t else "not shown")
    steps["board -> Feeders"] = t if t is not None else USER_S
    steps["status list"] = wait_log(rf"row {FAKE}") or USER_S
    n = dump()
    check("2: title Feeders", find(n, res="screen_title", text="Feeders"))
    check("2: the row shows serial · SSID", find(n, text=f"{FAKE} · TESTNET"))
    check("2: the status: last check-in, last feed, next feed", re.fullmatch(r"Last check-in: \S+\nLast feed: none yet\nNext feed: .+", status_text(n)), status_text(n))
    row_change = (find(n, res="feed_now") or {}).get("bounds")
    check("2: the action row: Feed now, Schedule, the three dots", find(n, res="feed_now", text="Feed now") and
          find(n, res="schedule") and find(n, desc="more actions*") and not find(n, res="change_wifi"))
    adb("logcat", "-c")
    wait_log(r"mine [0-9A-F]{12}")   # the next presence refresh: a scan would have started by now
    check("2: no Bluetooth scan on Feeders", "scan on" not in applog())
    items = menu_items()
    check("2: the menu holds Feeders and Setup", items == ["Feeders", "Setup"], str(items))

    # 3. Setup skips a known board
    if REAL:
        register(REAL)
    start()
    wait_log(r"screen status")
    tap_on(desc="Menu")
    tap_on(text="Setup")
    wait_log(r"screen setup")
    adb("logcat", "-c")
    # a negative check: 3x the time step 1 took to see it (never a round 12 s, skill feeder-test-speed 3)
    seen_known = wait_log(rf"found \S+ id {REAL}", max(3.0, 3 * t_seen)) if real_seen else None
    check("3: Setup skips a board set up from this phone" + ("" if real_seen else " (not conclusive: the board did not "
          "advertise in step 1)"), seen_known is None and not find(dump(), text=REAL))
    if REAL:
        unregister(REAL)

    # 4. Change Wi-Fi: its own screen, through the server
    tap_on(desc="Menu")
    tap_on(text="Feeders")
    wait_log(r"screen status")
    adb("logcat", "-c")
    tap_on(desc="more actions*")
    n = dump_until(lambda n: find(n, text="Delete"), 3)
    check("4: the three dots hold History, Change Wi-Fi, Delete",
          [x["text"] for x in n if x["text"] in ("History", "Change Wi-Fi", "Delete")] == ["History", "Change Wi-Fi", "Delete"],
          [x["text"] for x in n if x["text"]])
    tap_on(text="Change Wi-Fi")
    t = wait_log(rf"screen change {FAKE}")
    check("4: Change Wi-Fi opens its own screen", t is not None)
    steps["open Change Wi-Fi"] = t if t is not None else USER_S
    n = dump_until(lambda n: find(n, res="screen_title", text="Change Wi-Fi") and find(n, res="ssid", text="TESTNET"))
    check("4: title Change Wi-Fi", find(n, res="screen_title", text="Change Wi-Fi"))
    check("4: the SSID filled in", (find(n, res="ssid") or {}).get("text") == "TESTNET",
          (find(n, res="ssid") or {}).get("text"))
    pw = find(n, res="password") or {}
    check("4: the password as dots", "••••••••" in (pw.get("hint", "") + pw.get("text", "")), pw.get("hint") or pw.get("text"))
    check("4: no search on Change Wi-Fi", "scan on" not in applog() and not find(n, res="busy_text", text="Looking*"))
    tap_on(res="send")
    st = status_text(dump_until(lambda n: "password hidden" in status_text(n)))
    check("4: the same network without its password refused", "password hidden" in st, st)
    tap_on(res="ssid")
    adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
    for _ in range(8):
        adb("shell", "input", "keyevent", "KEYCODE_DEL")
    adb("shell", "input", "text", "TESTNET2")
    tap_on(res="password")
    adb("shell", "input", "text", "testpass123")        # a made-up passphrase: nothing real on the command line
    t0 = time.time()
    tap_on(res="send")
    t = wait_log(r"screen status")
    steps["change Wi-Fi"] = time.time() - t0
    check("4: sent through the server, back on Feeders", t is not None and steps["change Wi-Fi"] < USER_S,
          f"{steps['change Wi-Fi']:.1f} s")
    st = status_text(dump_until(lambda n: "next check-in" in status_text(n)))
    check("4: the note names the next check-in", re.search(r'Takes "TESTNET2" at the next check-in \(', st) and FAKE not in st, st or [x["text"] for x in dump() if x["text"]])

    # 5. the pending list: the change waits, the check-in delivers it
    n = dump_until(lambda n: "Change Wi-Fi to" in (find(n, res="pending_list") or {}).get("text", ""))
    plist = (find(n, res="pending_list") or {}).get("text", "")
    check("5: the pending list names the Wi-Fi change", re.search(r'1\. Change Wi-Fi to "TESTNET2"', plist), plist or [x["text"] for x in n if x["text"]])
    check("5: the action row did not move with the longer status",
          (find(n, res="feed_now") or {}).get("bounds") == row_change,
          f"{row_change} -> {(find(n, res='feed_now') or {}).get('bounds')}")
    pend = [p["kind"] for p in device(FAKE).get("pending", [])]
    check("5: the server queued it", pend == ["wifi"], pend)
    a1 = checkin(FAKE)
    check("5: the next check-in delivers it", "wifi" in a1, str(list(a1)))
    checkin(FAKE, wchg="4")

    # 6. the Schedule screen (DESIGN.md 9.1, tests/test123 in depth): from Feeders, the four times of a board with
    #    no schedule stored (the default 07:00 / 12:00 / 17:00 / 22:00); the app logs "screen schedule <id>"
    #    (MainActivity.kt), the button's text "Schedule" (strings.xml)
    start()
    wait_log(r"screen status")
    adb("logcat", "-c")
    t0 = time.time()
    if not tap_on(text="Schedule", secs=3):
        tap_on(desc="more actions*")
        tap_on(text="Schedule", secs=3)
    t = wait_log(rf"screen schedule {FAKE}")
    steps["open Schedule"] = time.time() - t0
    check("6: Schedule opens its own screen", t is not None and steps["open Schedule"] < USER_S,
          f"{steps['open Schedule']:.1f} s" if t is not None else "not shown")
    n = dump_until(lambda n: find(n, text="22:00"), 3)
    check("6: title Feeding schedule", find(n, res="screen_title", text="Feeding schedule"), [x["text"] for x in n if x["res"] == "screen_title"])
    check("6: the four default times", all(find(n, text=x) for x in ("07:00", "12:00", "17:00", "22:00")),
          [x["text"] for x in n if re.fullmatch(r"\d\d:\d\d", x["text"])])

    check("6: Back returns to Feeders", (adb("shell", "input", "keyevent", "KEYCODE_BACK"), wait_log(r"screen status"))[1]
          is not None)

    # 7. Feed now: asked first, then in the pending list until the board's check-in takes it (DESIGN.md 9.1)
    adb("logcat", "-c")
    tap_on(res="feed_now")
    n = dump_until(lambda n: find(n, res="message"), 3)
    ask = (find(n, res="message") or {}).get("text", "")
    check("7: Feed now asks first, naming the next check-in", re.search(rf"Feed from {FAKE} now: a small or a big portion\? It feeds at its "
          r"next check-in \(", ask), ask)
    tap_on(res="button3")                                   # Cancel (neutral; button1 Big, button2 Small): nothing asked
    time.sleep(1)
    check("7: Cancel asks the server nothing", "feed again" not in applog() and
          [p["kind"] for p in device(FAKE).get("pending", [])] == [])
    tap_on(res="feed_now")
    t0 = time.time()
    tap_on(res="button1")                                   # Big
    t = wait_log(rf"feed again {FAKE}: 200")
    steps["Feed now"] = time.time() - t0
    check("7: Feed now reaches the server", t is not None and steps["Feed now"] < USER_S, f"{steps['Feed now']:.1f} s")
    n = dump_until(lambda n: "Feed now" in (find(n, res="pending_list") or {}).get("text", ""))
    plist = (find(n, res="pending_list") or {}).get("text", "")
    check("7: the pending list names the feeding", re.search(r"1\. Feed now, asked ", plist), plist)
    check("7: the status says when it feeds, without the feeder's ID", re.search(r"^Feeds at the next check-in", status_text(n)) and FAKE not in status_text(n), status_text(n))
    check("7: Feed now is off while one waits", not (find(n, res="feed_now") or {}).get("enabled"))
    a1 = checkin(FAKE)
    check("7: the next check-in is told to feed now", a1.get("feed") == 0 and a1.get("servings") == 1 and a1.get("portion") == 2, str(a1))
    n = dump()
    check("7: told to the board: Feed now stays off until the board says it fed", not (find(n, res="feed_now") or {}).get("enabled"))
    # the board's acknowledgement: its report names the order it fed for (DESIGN.md 11.1); step 8's first History line
    as_board(FAKE, f"/v1/devices/{FAKE}/feed", urllib.parse.urlencode(
        {"result": "ok", "servings": 2, "steps": 1440, "fill_before": 3, "fill_after": 0, "at": int(time.time()),
         "order": a1.get("order", 0)}).encode())
    n = dump_until(lambda n: (find(n, res="feed_now") or {}).get("enabled"), USER_S)
    check("7: acknowledged by the board: off the pending list, Feed now on again", (find(n, res="feed_now") or {}).get("enabled")
          and "Feed now" not in (find(n, res="pending_list") or {}).get("text", ""))

    # 8. the last feeding in the status, and the History screen: the board's reports, the newest first
    as_board(FAKE, f"/v1/devices/{FAKE}/feed", urllib.parse.urlencode(
        {"result": "empty", "servings": 0, "steps": 1440, "fill_before": 3, "fill_after": 0, "at": int(time.time()) + 1}).encode())
    st = status_text(dump_until(lambda n: "failed" in status_text(n), USER_S))
    check("8: the status names the last feeding and what failed", re.search(r"Last check-in: \S+\nLast feed: \S+ failed\. Out of food\.\nNext feed: ", st), st)
    n = dump_until(lambda n: find(n, res="alarm_title"), 3)
    check("8: the problem card says Out of food", find(n, res="alarm_title", text=f"Out of food — {FAKE}"),
          [x["text"] for x in n if x["text"]])
    adb("logcat", "-c")
    tap_on(desc="more actions*")
    t0 = time.time()
    tap_on(text="History")
    t = wait_log(rf"history {FAKE} read: 2")
    steps["open History"] = time.time() - t0
    check("8: History opens and reads the feedings", t is not None and steps["open History"] < USER_S,
          f"{steps['open History']:.1f} s" if t is not None else "not read")
    n = dump_until(lambda n: any(x["text"].endswith("· Fed") for x in n), 3)
    lines = [x["text"] for x in n if " · " in x["text"] and x["res"] == ""]
    check("8: title names the feeder", find(n, res="screen_title", text=f"Feedings of {FAKE}"))
    check("8: two lines, the newest first", len(lines) == 2 and lines[0].endswith("· Out of food.") and
          lines[1].endswith("· Fed"), lines)
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    check("8: Back returns to Feeders", wait_log(r"screen status") is not None)
    http("POST", f"/v1/devices/{FAKE}/clear")

    # 9. the last board deleted -> Setup
    start()
    wait_log(r"screen status")
    adb("logcat", "-c")
    tap_on(desc="more actions*")
    tap_on(text="Delete")
    tap_on(res="button1")
    t = wait_log(r"screen setup")
    check("9: the last board deleted -> the setup screen", t is not None, f"{t:.1f} s" if t else "not shown")
    steps["delete -> setup"] = t if t is not None else USER_S
finally:
    adb("shell", "settings", "delete", "global", "feeder_phone_id")
    if REAL:
        unregister(REAL)
    unregister(FAKE)
    adb("shell", "am", "force-stop", PKG)
for k, v in steps.items():
    r.user_step(k, v)           # every user-facing step under 15 s (a failed check otherwise)
if steps:
    worst = max(steps, key=steps.get)
    r.set("^Slowest user-facing step", f"{worst} {steps[worst]:.1f} s; " +
          ", ".join(f"{k} {v:.1f} s" for k, v in steps.items()) + f" ({r.date})")
    r.set("speed", f"slowest user-facing step {steps[worst]:.1f} s against the {USER_S} s a person waits (target 10 s) "
                   f"= {100 * steps[worst] / USER_S:.0f} % of the budget")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

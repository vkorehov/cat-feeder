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
    http("DELETE", f"/v1/devices/{dev}/phones/{PHONE}")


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
        if all((n[k].startswith(v[:-1]) if v.endswith("*") else n[k] == v) for k, v in kw.items()):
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
    check("2: the status text says the next check-in", "next check-in" in status_text(n), status_text(n))
    row_change = (find(n, res="change_wifi") or {}).get("bounds")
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
    tap_on(res="change_wifi")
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
    check("4: the note names the next check-in", re.search(r'takes "TESTNET2" at its next check-in \(', st), st)

    # 5. the pending list: the change waits, the check-in delivers it
    n = dump_until(lambda n: "Change Wi-Fi to" in (find(n, res="pending_list") or {}).get("text", ""))
    plist = (find(n, res="pending_list") or {}).get("text", "")
    check("5: the pending list names the Wi-Fi change", re.search(r'1\. Change Wi-Fi to "TESTNET2"', plist), plist)
    check("5: the action row did not move with the longer status",
          (find(n, res="change_wifi") or {}).get("bounds") == row_change,
          f"{row_change} -> {(find(n, res='change_wifi') or {}).get('bounds')}")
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
    check("6: title Schedule", find(n, res="screen_title", text="Schedule"))
    check("6: the four default times", all(find(n, text=x) for x in ("07:00", "12:00", "17:00", "22:00")),
          [x["text"] for x in n if re.fullmatch(r"\d\d:\d\d", x["text"])])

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

"""The app on the bench phone as a person sees it, for the UI tests with a fake board (tests/test130-133, test135): the screen's
views (dump / find / tap), the app's log, the bench's alert trigger, and the fake board's calls to the server (a
check-in, a feeding report) with its own test certificate. The phone is another, throwaway user (debug
`feeder_phone_id`), so the person's own list is never touched.
"""
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from bench import log
from phone import PKG, SERVER, adb, applog, as_board, screen_xml

USER_S = 15                       # the most a person waits for anything


def http(method, path, body=None):
    """one call of the app's routes; (status, JSON or bytes)"""
    req = urllib.request.Request(SERVER + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=10) as f:
            data = f.read()
            return f.status, json.loads(data) if data[:1] in (b"{", b"[") else data
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def device(dev):
    return http("GET", f"/v1/devices/{dev}")[1]


class FakeBoard:
    """a board that exists only as its calls to the server"""

    def __init__(self, phone, dev=None):
        self.phone, self.id = phone, dev or "02" + os.urandom(5).hex().upper()

    def register(self, schedule=True):
        http("GET", f"/v1/devices/{self.id}/pin?phone={self.phone}")
        if schedule:
            http("PUT", f"/v1/devices/{self.id}/schedule", {"zone": "Europe/Riga", "times": [
                {"at": t, "on": True} for t in ("07:00", "12:00", "17:00", "22:00")]})

    def unregister(self):
        http("POST", f"/v1/devices/{self.id}/clear")
        http("DELETE", f"/v1/devices/{self.id}")

    def checkin(self, **form):
        """a check-in as the board makes it (POST /v1/poll over mTLS); the answer"""
        form.setdefault("ssid", "TESTNET")
        form.setdefault("main", "none")
        form.setdefault("bat", "3950")
        form.setdefault("chg", "0")
        st, body = as_board(self.id, f"/v1/poll?id={self.id}", urllib.parse.urlencode(form).encode())
        return json.loads(body) if body[:1] == b"{" else {}

    def feed(self, result, at=None, **form):
        """a feeding report (POST .../feed); the answer"""
        form.update(result=result, servings=1 if result == "ok" else 0, steps=1440, fill_before=3, fill_after=0,
                    at=int(at or time.time()))
        st, body = as_board(self.id, f"/v1/devices/{self.id}/feed", urllib.parse.urlencode(form).encode())
        return json.loads(body) if body[:1] == b"{" else {}


# --- the phone -----------------------------------------------------------------------------------------------------
def dump():
    """the screen's views: text, desc, res (id), enabled, checked (a switch's state), bounds (x1, y1, x2, y2)"""
    nodes = []
    for m in re.finditer(r"<node ([^>]*?)/?>", screen_xml()):
        a = {k: html.unescape(v1 or v2) for k, v1, v2 in re.findall(r"""([\w-]+)=(?:"([^"]*)"|'([^']*)')""", m.group(1))}
        nodes.append({"text": a.get("text", ""), "desc": a.get("content-desc", ""), "hint": a.get("hint", ""),
                      "res": a.get("resource-id", "").split("/")[-1], "enabled": a.get("enabled") == "true",
                      "checked": a.get("checked") == "true",
                      "bounds": list(map(int, re.findall(r"\d+", a.get("bounds", "[0,0][0,0]"))))})
    return nodes


def find(nodes, **kw):
    """the first view whose fields equal the given ones (a value ending in * : starts with)"""
    for n in nodes:
        if all((n[k].startswith(v[:-1]) if v.endswith("*") else n[k] == v) for k, v in kw.items()):
            return n
    return None


def dump_until(pred, secs=USER_S):
    """the screen read again until pred(nodes) holds, at most secs; (the last nodes, seconds or None)"""
    t0 = time.time()
    while True:
        n = dump()
        if pred(n):
            return n, time.time() - t0
        if time.time() - t0 > secs:
            return n, None


def text_of(nodes, res):
    return (find(nodes, res=res) or {}).get("text", "")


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
    return None


def wait_log(pattern, secs=USER_S, tag=None):
    """seconds until the app logged pattern (since the last logcat -c), None if not within secs"""
    t0 = time.time()
    while time.time() - t0 < secs:
        text = adb("logcat", "-d", "-s", f"{tag}:I", secs=30) if tag else applog()
        if re.search(pattern, text):
            return time.time() - t0
        time.sleep(0.3)
    return None


def start(phone, board=None):
    """the app started fresh as the throwaway phone, the alarm quiet (debug `feeder_quiet`: no vibration on the bench);
    with `board`: opened with that board picked, as a tap on its notification opens it"""
    adb("shell", "settings", "put", "global", "feeder_phone_id", phone)
    adb("shell", "settings", "put", "global", "feeder_quiet", "1")
    adb("shell", "am", "force-stop", PKG)
    adb("logcat", "-c")
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity", *(["--es", "board", board] if board else []))


def trigger(kind, dev, **extra):
    """the server's push as the bench's broadcast (no Firebase needed: the app's TEST_ALERT receiver): feed_failed + reason, battery_low + mv,
    offline / online + since"""
    args = ["shell", "am", "broadcast", "-a", f"{PKG}.TEST_ALERT", "-p", PKG, "--es", "type", kind, "--es", "id", dev]
    for k, v in extra.items():
        args += ["--es", k, str(v)]
    adb(*args)


def alarm_screen(dev, reason, at):
    """the alarm as it meets a person: the phone's screen off, the push (the bench's broadcast), then the screen woken:
    the full-screen alarm must be there (with the phone unlocked and in use Android shows a heads-up notification
    instead of the full screen, found 2026-11-26: so the alarm is always tested from a dark screen). (nodes, seconds
    from the push to the alarm screen read, or None)"""
    adb("shell", "input", "keyevent", "KEYCODE_SLEEP")
    time.sleep(1.5)
    trigger("feed_failed", dev, reason=reason, at=at)
    t0 = time.time()
    time.sleep(1)
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    n, t = dump_until(lambda n: find(n, res="alert_ack"))
    return n, (time.time() - t0 if t is not None else None)


def see_it():
    """I see it tapped, then the phone unlocked (the app's Feeders screen is behind the lock screen)"""
    import phone
    tap_on(res="alert_ack")
    phone._awake[0] = 0.0
    phone.awake()


def ack_all():
    """every notification of the app gone, the alarm screen closed"""
    adb("shell", "am", "broadcast", "-a", f"{PKG}.TEST_ACK", "-p", PKG)


def notifications():
    """the app's posted notifications as dumpsys prints them (titles and texts)"""
    out = adb("shell", "dumpsys", "notification", "--noredact", secs=30)
    return "\n".join(b for b in out.split("NotificationRecord(") if f"pkg={PKG} " in b[:300])


def leave(phone_setting=True):
    ack_all()
    if phone_setting:
        adb("shell", "settings", "delete", "global", "feeder_phone_id")
    adb("shell", "settings", "delete", "global", "feeder_quiet")
    adb("shell", "am", "force-stop", PKG)


def card(nodes):
    """the problem card on Feeders: title, text, steps, the buttons shown (text -> enabled; the first is
    res feed_again, Dismiss is res all_clear); {} when none"""
    if not find(nodes, res="alarm_title"):
        return {}
    return {"title": text_of(nodes, "alarm_title"), "text": text_of(nodes, "alarm_text"),
            "steps": text_of(nodes, "alarm_steps"),
            # the phone's theme shows button texts in capitals: compared as written in strings.xml
            "buttons": {n["text"].capitalize(): n["enabled"] for n in nodes if n["res"] in ("feed_again", "all_clear")}}


def note(*a):
    log(*a)

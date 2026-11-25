"""The bench relay box on the feeder's USB-C 1 (skill leakcam-bench-relays): USB-C 1 out, in, or moved to the phone,
with no hand. The box is the shared bench's (an HM-10 "LCRELAY" driving four relays on the cable's D+, D-, CC and VBUS),
switched through the bench phone's relay app com.relay; the feeder's USB-C 1 is wired the same way to its BL616 (D+/D-
to the module's USB, CC, VBUS to the charger), so the sequences serve both boards unchanged.

The
feeder's USB cable setup (DESIGN.md 3.4a) runs on the BL616's second console port, /dev/feeder-setup (bench.SETUP_PORT);
a bench driver for it comes with tests/test104's run.py.

  hand(action, word)       the relay box does word ("unplugged", "plugged", "battery", "usb", "phone", "bench");
                           the time it was done, None when the box did not answer (no hand fallback: a hands-free run)
  relay(phases)            the raw switch (sets of relays on, K1 D+, K2 D-, K3 CC, K4 VBUS)
  plug_back()              USB-C 1 back on the bench if this process left it anything else (harness finish())
  usb_seen(plugged)        seconds until the board's evlog shows that USB edge as its latest one
"""
import hashlib
import json
import os
import re
import time
import urllib.request

from bench import bench_file, bl, log

RELAY = "A4:06:E9:9D:30:7E"     # the bench relay box: HM-10 LCRELAY (skill leakcam-bench-relays)
# PIO LOW = relay on = phone side. K1 PIO2 D+ (green), K2 PIO3 D- (white), K3 PIO4 CC (yellow), K4 PIO5 VBUS (red).
# Unplug = K4 + K1 + K2 at once (VBUS, D+, D- onto the phone side, where nothing answers while CC stays on the bench):
# the bench port gives 5 V always (a CC-only unplug left the board powered), and with D+/D- still on the PC a
# VBUS-only unplug kept the board a live USB device on its cell - console up, the setup firmware never took its
# unplug path. HMSoft sets the pins back to its power-on state (BEFC) when the phone
# disconnects, so every step first stores its end state as BEFC.
RELAY_STEPS = {                 # phases of relays to switch on (K1 D+, K2 D-, K3 CC, K4 VBUS); 1 s between phases
    "unplugged": [{1, 2, 4}], "battery": [{1, 2, 4}],
    "plugged": [set()], "usb": [set()],
    "phone": [{1, 2, 4}, {1, 2, 3, 4}],     # unplug, then CC to the phone: it sees the board, powers and enumerates it
    "bench": [{1, 2, 4}, set()],            # CC off the phone first (its 5 V stops), then every relay off = the bench
}
# ms between the phases where 1 s is not enough: VBUS off 1 s before the move to the phone was missed by the board
# now and then (1 of 3); 2 s: 6 of 6
RELAY_GAPS = {"phone": [2000]}

RELAY_APP = "com.relay"
# the relay app is LEAKCAM's bench tool (read here only to keep the phone's copy current, never built from here)
RELAY_APK = os.path.expanduser("~/k230d-hw/LEAKCAM/tests/firmware/bench_relays/relay-app/app/build/outputs/apk/debug/"
                               "app-debug.apk")
RELAY_PORT = 8765                                   # the relay app's remote port (RelayService.listen)
_relay_n = [0]
relay_left = [None]                     # the relays left on by the last relay() of this process (None: not used)


def bits(on):
    """HMSoft's PIO2..PIOB word (10 bits, leftmost PIO2; 1 = HIGH = relay off) with relays on (K1..K4 = PIO2..5)"""
    return "%03X" % sum(0x200 >> (k - 1) for k in (1, 2, 3, 4) if k not in on)


def plug_back():
    """USB-C 1 back on the bench if this process left it anything else: a test stopped between its unplug and its
    plug left the board half-plugged and the next test found it on its cell; Run.finish()
    calls it"""
    if relay_left[0]:
        relay([set()])


def relay(phases, gaps=None, times=None):
    """the relay box over BLE through the bench phone's relay app (com.relay): it keeps one connection open, so a
    switch is ~0.5 s from here. BEFC = the end state (kept after a disconnect), then one AT+MPIO per phase - every
    relay of a phase switches at once - gaps[i] ms after phase i's reply (default 1000 each); times: a list that gets
    each phase's reply time (phone ms); True when every command was answered as asked"""
    from phone import adb, install
    gaps = gaps or [1000] * (len(phases) - 1)
    cmds = ["AT+BEFC" + bits(phases[-1])]
    for i, on in enumerate(phases):
        cmds += ([f"wait:{gaps[i - 1]}"] if i else []) + ["AT+MPIO" + bits(on)]
    want = ["OK+Set:" + c[-3:] for c in cmds if c.startswith("AT+")]
    relay_left[0] = phases[-1]              # what the box holds after this op (BEFC), for the end of the test
    # the relay app current on the phone, once per process - only with adb up (the HTTP path needs no adb)
    if _relay_n[0] == 0 and os.path.exists(RELAY_APK) and "device" in adb("get-state", secs=10):
        on_phone = adb("shell", "pm", "path", RELAY_APP).strip().replace("package:", "")
        if not on_phone or adb("shell", "sha256sum", on_phone).split()[:1] != \
                [hashlib.sha256(open(RELAY_APK, "rb").read()).hexdigest()]:
            install(RELAY_APK, [])
    for attempt in (1, 2):    # a broken link ("write failed") is dropped by the app: the second request connects
        res = _relay_once(cmds, gaps)     # anew; the end state is absolute (BEFC, MPIO), so the whole sequence
        if not res.get("error"):          # again is safe
            break
    replies = res.get("replies", [])
    if times is not None:
        times += [r.get("ms", 0) for r in replies if r.get("cmd", "").startswith("AT+MPIO")]
    return [r.get("reply", "") for r in replies] == want


def _relay_http(cmds, gaps):
    """the request over the relay app's HTTP port on the phone's LAN address (no adb); its result (dict), None when
    the port or the token is not there (adb then)"""
    token, phone = bench_file("relay_token"), bench_file("phone")
    if not os.path.exists(token) or not os.path.exists(phone):
        return None
    ip = open(phone).read().strip().rpartition(":")[0]
    req = urllib.request.Request(f"http://{ip}:{RELAY_PORT}/run?address={RELAY}", data=",".join(cmds).encode(),
                                 headers={"X-Token": open(token).read().strip()}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20 + sum(gaps) / 1000) as f:
            return json.loads(f.read())
    except (OSError, ValueError):
        return None


def _relay_once(cmds, gaps):
    """one request to the relay app, over its HTTP port first, adb's intent + logcat when that is not reachable: its
    result (dict)"""
    from phone import adb
    t0 = time.time()
    res = _relay_http(cmds, gaps)
    if res is not None:
        log(f"phone: relay {time.time() - t0:.1f} s (http)" + (f", error {res['error']}" if res.get("error") else ""))
        return res
    _relay_n[0] += 1
    rid = f"{os.getpid()}-{_relay_n[0]}"
    t0 = time.time()
    adb("shell", "am", "start-foreground-service", "-n", f"{RELAY_APP}/.RelayService", "--es", "id", rid,
        "--es", "address", RELAY, "--es", "cmds", ",".join(cmds), secs=15)
    res, limit = None, 20 + sum(gaps) / 1000
    while time.time() - t0 < limit:
        # the relay app's own log tag (LEAKCAM's app, unchanged)
        m = re.search(rf"RESULT {re.escape(rid)} (\{{.*\}})", adb("logcat", "-d", "-s", "LeakcamRelay:I", secs=15))
        if m:
            res = json.loads(m.group(1))
            break
        time.sleep(0.05)
    res = res or {"error": "no answer from the relay app"}
    log(f"phone: relay {time.time() - t0:.1f} s" + (f", error {res['error']}" if res.get("error") else ""))
    return res


def hand(action, word):
    """a hand step (USB-C 1 out / in, bench <-> phone) done by the relay box; the time it was done, None when the
    word is not the box's or the box does not answer: no hand fallback, nobody watches a hands-free run (a fallback
    once sat 15 min)"""
    if word in RELAY_STEPS and relay(RELAY_STEPS[word], RELAY_GAPS.get(word)):
        log(f"relay box: {word} ({action})")
        return time.time()
    log(f"relay box: no answer for {word} ({action}): the step failed")
    return None


def usb_seen(plugged, secs=5):
    """seconds until the board's evlog shows USB-C 1 plugged / unplugged as its latest USB event (the relay switched:
    the firmware's own edge, in place of a fixed sleep), None if not in secs or no console"""
    t0 = time.time()
    want = "plugged" if plugged else "unplugged"
    while time.time() - t0 < secs:
        text = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 2, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
        usb = re.findall(r" usb +(plugged|unplugged)", text)
        if usb and usb[-1] == want:
            return time.time() - t0
        time.sleep(0.1)
    return None

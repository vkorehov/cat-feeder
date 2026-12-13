"""The Android bench phone and the feeder server for the tests (skill
android-bench-phone): adb over Wi-Fi (or USB), the instrumented BleOp (android/app/src/androidTest),
installs that answer Play Protect, the phone made ready for a run, the server's routes (SOFTWARE.md "Server"), and
the board's firmware as its console names it. The relay box (USB-C 1 out / in) is cable.py.

No media cleanup: the feeder server runs on the Pi and keeps no media. No `hbn off` on battery: the main firmware
sleeps in HBN on the cell only (hbn_sleep.c), and there its console is gone anyway (USB-C 1 carries it).
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from harness import REPO, bl   # harness first: it puts tools/test-runner on the path
from bench import bench_file, log

PKG = "com.feeder.setup"
TAG = "FeederSetup"                     # the app's log tag (MainActivity.TAG)
APK = os.path.join(REPO, "android/app/build/outputs/apk/debug/app-debug.apk")
TEST_APK = os.path.join(REPO, "android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
ARGS_FILE = "/data/local/tmp/feeder_bleop.json"
RUNNER = f"{PKG}.test/androidx.test.runner.AndroidJUnitRunner"
SCREEN_RUNNER = f"{PKG}.test/{PKG}.SelfRunner"
PI = "pi@192.168.1.159"                 # the feeder server's machine (vhome), systemd unit feeder-server
SERVER = "http://192.168.1.159:8094"    # the app's routes, plain HTTP on the LAN: the server's test port (FEEDER_TEST_ADDR;
                                        # 8093 until the public name took the app to TLS 8445 with phone keys)
BOARD_SERVER = ("192.168.1.159", 8444)  # the boards' routes: mTLS only (server/mtls.go)
# FEEDER_LOCAL_SERVER=<app port>,<board port>: a server started on this machine instead of the Pi's (app-only tests
# with a fake board, e.g. with the Pi out of reach): the phone reaches it through `adb reverse` (local_server()),
# with the app built for it (-PfeederServer=http://127.0.0.1:<app port>)
if os.environ.get("FEEDER_LOCAL_SERVER"):
    _app_port, _board_port = map(int, os.environ["FEEDER_LOCAL_SERVER"].split(","))
    SERVER, BOARD_SERVER = f"http://127.0.0.1:{_app_port}", ("127.0.0.1", _board_port)
SERVER_DATA = "/home/pi/feeder-server"  # FEEDER_IMAGES, FEEDER_METRICS, FEEDER_CRASHES ... (server/README.md)
PKI = os.path.join(REPO, ".secrets", "pki")


# --- the server ----------------------------------------------------------------------------------------------------
def as_board(dev, path, form=b"", method="POST"):
    """a request as the board `dev` makes it: over mTLS with that ID's own certificate (tools/pki/feeder_pki.py
    issues one for a test ID once), the server checked against the feeder's CA; (status, body bytes)"""
    import http.client
    import ssl
    crt, key = (os.path.join(PKI, "devices", f"{dev}{s}") for s in (".crt", ".key"))
    if not os.path.exists(crt):
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "pki", "feeder_pki.py"), "device", dev],
                       check=True, capture_output=True)
    ctx = ssl.create_default_context(cafile=os.path.join(PKI, "ca.crt"))
    ctx.check_hostname = False              # the server certificate's name is feeder-server, reached by its address
    ctx.load_cert_chain(crt, key)
    c = http.client.HTTPSConnection(*BOARD_SERVER, context=ctx, timeout=10)
    try:
        c.request(method, path, body=form if method == "POST" else None,
                  headers={"Content-Type": "application/x-www-form-urlencoded"} if method == "POST" else {})
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def local_server():
    """with FEEDER_LOCAL_SERVER: the phone's 127.0.0.1:<app port> forwarded to this machine's (adb reverse); else
    nothing"""
    if os.environ.get("FEEDER_LOCAL_SERVER"):
        port = SERVER.rsplit(":", 1)[1]
        adb("reverse", f"tcp:{port}", f"tcp:{port}")


def pi(command, secs=30):
    """one command on the Pi over ssh (BatchMode: never a prompt); its stdout"""
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", PI, command], capture_output=True,
                       text=True, timeout=secs)
    return r.stdout


def server_stop():
    """the server down (`systemctl stop feeder-server` on the Pi), for a test's step without it"""
    pi("sudo systemctl stop feeder-server")


def server_start():
    """the server started again and answering (its intervals, alarms and orders come back from its state file)"""
    pi("sudo systemctl start feeder-server")
    if server_up() is None:
        raise OSError("feeder-server did not answer within 15 s of its start")


def server_up(secs=15):
    """seconds until the server answers again, None if not in secs; in place of a fixed sleep"""
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            with urllib.request.urlopen(SERVER + "/", timeout=2):
                return time.time() - t0
        except OSError:
            time.sleep(0.1)
    return None


def device(dev):
    """GET /v1/devices/<id>: the server's view of the board"""
    with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}", timeout=5) as f:
        return json.loads(f.read())


def online(dev):
    try:
        return device(dev).get("online", False)
    except OSError:
        return False


def history(dev, since="", lines=400):
    """the server's check-in history of dev (FEEDER_METRICS, one JSON line per check-in: device, at, image, version,
    main, bat, chg, metrics) after since (UTC ISO), oldest first"""
    got = []
    for ln in pi(f"tail -n {lines} {SERVER_DATA}/metrics.jsonl").splitlines():
        try:
            s = json.loads(ln)
        except ValueError:
            continue
        if s.get("device") == dev and s.get("at", "") > since:
            got.append(s)
    return got


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def intervals(dev, checkin=0):
    """the board's check-in interval at the server (PUT /v1/devices/<id>/intervals), seconds, 0 = the server's
    default (FEEDER_CHECKIN_S: the bench deploy's 60); the board takes it with its next check-in, asked for at once
    on the bench board's main firmware. The server's answer: the intervals now"""
    if not dev:
        raise ValueError("intervals: no device ID (the board's port gone?)")
    req = urllib.request.Request(f"{SERVER}/v1/devices/{dev}/intervals", method="PUT",
                                 data=json.dumps({"checkin": checkin}).encode())
    with urllib.request.urlopen(req, timeout=10) as f:
        ans = json.loads(f.read())
    if dev == board_id() and os.path.exists(_port()):
        bl("presence now", 1, r"check-in now|not found")   # the main firmware takes it at once
    return ans


def board_checkin():
    """the board's check-in interval as it took it from the server's last answer (`presence`), 0 = no answer"""
    m = re.search(r"check-in every (\d+) s", bl("presence", 2, r"check-in every \d+ s|not found"))
    return int(m.group(1)) if m else 0


def _port():
    from bench import BL_PORT
    return BL_PORT


_board_id = ""


def board_id():
    """the board's serial (device ID) from its USB serial number; the last one seen while the console is away (a
    firmware switch, USB-C 1 out: it never changes); FEEDER_DEV when never seen; "" when none"""
    global _board_id
    usb = subprocess.run(["udevadm", "info", "-q", "property", _port()], capture_output=True, text=True).stdout
    m = re.search(r"ID_SERIAL_SHORT=([0-9A-F]{12})\b", usb)
    if m:
        _board_id = m.group(1)
    return _board_id or os.environ.get("FEEDER_DEV", "")


def board_pin():
    """the board's pairing PIN as the app gets it (GET /v1/devices/<id>/pin), for BleOp's raw sessions. Never logged"""
    dev = board_id()
    if not dev:
        return ""
    with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}/pin", timeout=5) as f:
        return json.loads(f.read())["pin"]


# --- the board's firmware ----------------------------------------------------------------------------------------
def firmware():
    """'main' or 'setup' from the build `slot` names (feeder-build <image> <version>), None when it does not answer
    (no console: USB-C 1 out, or a switch under way); asked again when Wi-Fi logs drown the answer"""
    for _ in range(5):
        try:
            m = re.search(r"feeder-build (\S+)", bl("slot", 3, r"feeder-build \S+"))
        except OSError:                         # the port went with a slot switch mid-write
            time.sleep(0.5)
            continue
        if m:
            return m.group(1)
        if not os.path.exists(_port()):
            return None
    return None


def version():
    """(image, version) of the running firmware (`version`: feeder-build <image> <version>), None without an answer"""
    m = re.search(r"feeder-build (\S+) (\S+)", bl("version", 2, r"feeder-build \S+ \S+"))
    return (m.group(1), m.group(2)) if m else None


def to_firmware(want, cmd=None, secs=60):
    """seconds until the want firmware answers (switched by cmd when another one runs, or by the board itself), None
    if not in secs"""
    t0, sent, at = time.time(), 0, 0.0
    while time.time() - t0 < secs:
        fw = firmware()                         # bl() waits up to 30 s for a port gone in a switch
        if fw == want:
            return time.time() - t0
        # sent again while the old firmware still answers 5 s later (a command sent once was lost now and then);
        # never during the switch (the port gone: firmware() None)
        if fw and cmd and sent < 3 and time.time() - at > 5:
            bl(cmd, 1)
            sent, at = sent + 1, time.time()
        time.sleep(0.3)
    return None


def hold_setup(dev, secs=90):
    """the setup firmware, held there: the board off the server's list first (the bench server, only the bench phone
    on it), so the setup firmware's own check-ins get 410 and it stays (with a user and a network stored it checks in at its
    start and goes straight back to the main firmware); the main firmware is sent by `switch_to_setup unused`, or
    by its next check-in's 410. Seconds, None if not in secs"""
    unregister(dev)
    return to_firmware("setup", "switch_to_setup unused", secs)


def release_setup(dev, secs=60):
    """this phone a user again and the setup firmware's check-in now (`switch_to_main now`): the main firmware;
    seconds, None if not in secs"""
    register(dev)
    return to_firmware("main", "switch_to_main now", secs)


def creds():
    """(ssid len, crc), (psk len, crc) as stored on the BL616 (`provision`, never the passphrase); None for a missing
    key"""
    out = ""
    for _ in range(3):                          # a first command after the port opened can go unanswered
        out = bl("provision", 2, r"wifi_psk[^\n]*\n")
        if "wifi_psk" in out:
            break
    got = []
    for key in ("wifi_ssid", "wifi_psk"):
        m = re.search(key + r" len (\d+) crc ([0-9a-f]{8})", out)
        got.append((int(m.group(1)), int(m.group(2), 16)) if m else None)
    return tuple(got)


def want(ssid, psk):
    return tuple((len(v.encode()), zlib.crc32(v.encode())) if v is not None else None for v in (ssid, psk))


def erase(tries=3):
    """`provision erase`, checked by its answer; each retry logged. The main firmware sees it at the check-in asked
    at once (`presence now`), the setup firmware has no `presence` (not found, at once). True when erased"""
    for i in range(tries):
        if "erased" in bl("provision erase", 2, r"erased|erase failed"):
            bl("presence now", 1, r"check-in now|not found")
            return True
        log(f"board: provision erase not answered (try {i + 1} of {tries})")
    return False


def wedge():
    """None, or why the board's BLE core is wedged (skill bl616-ble-low-power 5): a WEDGE in the retained evlog (the
    setup firmware's detector), or the setup firmware's live core dead (`blecore`: 0x28000100 reads 0 or keeps bit 31
    for 2 s). Only EN or a power loss clears it, so a test on a wedged board fails for nothing"""
    if not os.path.exists(_port()):             # on the cell: no console; the next plugged start checks it
        return None
    clean = lambda t: re.sub(r"\x1b\[[0-9;]*m", "", t)  # noqa: E731
    text = clean(bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
    hits = [ln.strip() for ln in text.splitlines() if " WEDGE " in ln]
    if hits:
        return ("BLE core wedged (evlog: " + hits[-1] + "): power-cycle the board (cell out and USB-C off ~10 s, which "
                "also clears the evlog), or tap EN and then `evlog clear`")
    t0, vals = time.time(), []
    while True:
        m = re.search(r"BLE_0x100 +([0-9a-f]{8})", clean(bl("blecore", 3, r"BLE_0x100 +[0-9a-f]{8}|not found")))
        if not m:
            return None                         # the main firmware (no BLE): no live check
        v = int(m.group(1), 16)
        if v and not v >> 31:
            return None
        vals.append(v)
        if time.time() - t0 > 2:
            break
        time.sleep(0.1)
    return f"BLE core wedged (0x28000100 read {len(vals)} times in 2 s: {', '.join('%08x' % v for v in vals[-3:])}): " \
           "power-cycle the board, or tap EN"


# --- the phone -----------------------------------------------------------------------------------------------------
_reconnecting = []


def adb(*a, secs=180):
    """one adb call; a short one (<= 30 s) that times out with the phone gone from adb is asked again once after
    adb_up() found it"""
    try:
        return subprocess.run(["adb", *a], capture_output=True, text=True, timeout=secs).stdout
    except subprocess.TimeoutExpired:
        if secs > 30:
            raise
        if _reconnecting:
            return ""
        _reconnecting.append(1)
        try:
            log(f"phone: adb {a[0]} timed out: reconnecting")
            if not adb_up():
                return ""
        finally:
            _reconnecting.clear()
        return subprocess.run(["adb", *a], capture_output=True, text=True, timeout=secs).stdout


def wifi_scan(ssid, secs=8):
    """[(rssi dBm, frequency MHz)] of every BSSID named ssid in one phone scan, [] when not seen in secs (tests/test018:
    the phone measures the board's SoftAP and the home router). `cmd wifi start-scan` (adb shell, no root; 10 scans
    6 s apart ran without throttling), then `list-scan-results` polled until the ssid's
    entry is from this scan (Age(sec) below the time since the start) instead of a fixed 6 s. Line format:
    BSSID, Frequency, RSSI, Age(sec), SSID, [flags]"""
    t0 = time.time()
    adb("shell", "cmd", "wifi", "start-scan", secs=30)
    while time.time() - t0 < secs:
        got = []
        for line in adb("shell", "cmd", "wifi", "list-scan-results", secs=30).splitlines():
            m = re.match(r"\s*([0-9a-f:]{17})\s+(\d+)\s+(-?\d+)\s+([\d.]+)\s+(.*?)\s+\[", line)
            if m and m.group(5).strip() == ssid and float(m.group(4)) <= time.time() - t0:
                got.append((int(m.group(3)), int(m.group(2))))
        if got:
            return got
        time.sleep(0.5)
    return []


def applog():
    """the app's log since the last `logcat -c`"""
    return adb("logcat", "-d", "-s", f"{TAG}:I", secs=30)


_dim = []
_awake = [0.0]
AWAKE_S = 30


def awake():
    """the screen on and the lock screen gone; the PIN typed from the bench file phone_pin (600, not in git) as key
    events, never printed; True once unlocked"""
    def locked():
        return "mIsShowing=true" in adb("shell", "dumpsys", "window", secs=15)   # Samsung: no isKeyguardShowing

    def unlocked():
        adb("shell", "cmd", "statusbar", "collapse", secs=10)
        if not _dim:                   # the screen at minimum brightness while testing: less power
            adb("shell", "settings", "put", "system", "screen_brightness_mode", "0", secs=10)
            adb("shell", "settings", "put", "system", "screen_brightness", "1", secs=10)
            _dim.append(1)
        _awake[0] = time.time()
        return True

    if time.time() - _awake[0] < AWAKE_S:
        return True
    try:
        adb("shell", "input", "keyevent", "KEYCODE_WAKEUP", secs=10)
        adb("shell", "wm", "dismiss-keyguard", secs=10)
        pin = open(bench_file("phone_pin")).read().strip()
        for _ in range(3):
            if not locked():
                return unlocked()
            adb("shell", "input", "swipe", "540", "1800", "540", "600", "300", secs=10)
            time.sleep(0.3)
            adb("shell", "input", "keyevent", *[f"KEYCODE_{d}" for d in pin], "KEYCODE_ENTER", secs=15)
            for _ in range(25):                 # right after the PIN it still reads locked for a moment
                time.sleep(0.2)
                if not locked():
                    return unlocked()
        return False
    except subprocess.TimeoutExpired:
        return False


def keep_awake():
    """for the whole run: every 20 s the phone's wakefulness read; not Awake -> logged and woken"""
    def loop():
        while True:
            try:
                w = re.search(r"mWakefulness=(\w+)", adb("shell", "dumpsys", "power", secs=15))
                if not w or w.group(1) != "Awake":
                    log(f"phone: {w.group(1) if w else 'no answer'}: woken")
                    awake()
            except subprocess.TimeoutExpired:
                log("phone: no answer (wakefulness)")
            time.sleep(20)

    threading.Thread(target=loop, daemon=True).start()


def op(name, **kw):
    """one BleOp call; its JSON result. The arguments go in a file pushed to the phone and removed after the call: on
    the command line adbd logged them, the Wi-Fi passphrase in hex included"""
    if name == "session" and "pin" not in kw:               # pin="": a phone without the app (no PIN)
        kw["pin"] = board_pin()
    # the op's own bound plus the instrumentation's start (~2-3 s) and margin: 2-3x, never a
    # minute on top (skill feeder-test-speed 6)
    limit = int(kw.get("secs", 10)) + 15
    t0 = time.time()
    res = _op_once(name, kw, limit)
    if res.get("error") == "no result from the phone" and "device" not in adb("get-state", secs=10):
        log(f"phone: adb lost during {name}: reconnecting, {name} again")
        if adb_up():
            res = _op_once(name, kw, limit)
    log(f"phone: {name} {time.time() - t0:.1f} s" + (f", error {res['error']}" if res.get("error") else ""))
    return res


def _op_once(name, kw, limit):
    awake()
    fd, local = tempfile.mkstemp(suffix=".json")          # mode 600
    try:
        with os.fdopen(fd, "w") as f:
            json.dump({"op": name, **{k: str(v) for k, v in kw.items()}}, f)
        adb("push", local, ARGS_FILE, secs=30)
        adb("shell", "chmod", "644", ARGS_FILE, secs=30)    # the test app reads it (another uid)
        out = adb("shell", "am", "instrument", "-w", "-r", "-e", "argsfile", ARGS_FILE, "-e", "op", name, RUNNER,
                  secs=limit)
    except subprocess.TimeoutExpired as e:
        out = ""
        log(f"phone: {name} no answer in {e.timeout:.0f} s")
    finally:
        os.unlink(local)
        try:
            adb("shell", "rm", "-f", ARGS_FILE, secs=30)
        except subprocess.TimeoutExpired:
            log("phone: args file not removed (no answer)")
    m = re.search(r"INSTRUMENTATION_STATUS: result=(.*)", out)
    return json.loads(m.group(1)) if m else {"error": "no result from the phone"}


def screen_xml():
    """the screen's view tree (UI Automator XML) from the test APK's Screen dump: at most 300 ms of idle wait (never
    `uiautomator dump`: 10 s per dump on a screen with a spinner, skill leakcam-test-speed 2); `uiautomator dump`
    only if that fails"""
    out = adb("shell", "am", "instrument", "-w", "-r", "-e", "class", f"{PKG}.Screen", SCREEN_RUNNER, secs=30)
    m = re.search(r"INSTRUMENTATION_STATUS: xml=(\S+)", out)
    if m:
        return base64.b64decode(m.group(1)).decode("utf-8", "replace")
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml", secs=30)
    return adb("shell", "cat", "/sdcard/ui.xml", secs=30)


def seen(dev, secs=60):
    """seconds until the phone's scan finds dev, None if not in secs: on battery the setup firmware sleeps with no
    console (USB-C 1 carries it), so the radio is the only sign of it"""
    t0 = time.time()
    while time.time() - t0 < secs:
        res = op("scan", secs=20)
        if res.get("found") and res.get("name") == dev:
            return time.time() - t0
    return None


_phone = []


def phone_id():
    """the app's phone id (its Android ID, one per app signing key), as the app logs it at its start ("phone <id>");
    the server knows the phone's users by it"""
    if not _phone:
        awake()
        adb("shell", "am", "force-stop", PKG)
        adb("logcat", "-c")
        adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")
        t0 = time.time()
        while time.time() - t0 < 15 and not _phone:
            m = re.search(r"phone ([0-9a-f]{16})", applog())
            if m:
                _phone.append(m.group(1))
            time.sleep(0.5)
        adb("shell", "am", "force-stop", PKG)
    if not _phone:
        raise RuntimeError("the app did not log its phone id")
    return _phone[0]


def phone_boards():
    """the boards the server lists (GET /v1/devices: every phone sees them all, user 2026-12-04): the app's list"""
    with urllib.request.urlopen(f"{SERVER}/v1/devices", timeout=5) as f:
        return [d["id"] for d in json.loads(f.read())]


def register(dev):
    """this phone a user of dev at the server, as a setup does (the server registers it when it issues the PIN; the PIN
    itself is dropped, never logged)"""
    q = urllib.parse.urlencode({"phone": phone_id()})
    with urllib.request.urlopen(f"{SERVER}/v1/devices/{dev}/pin?{q}", timeout=5) as f:
        f.read()


def unregister(dev):
    """dev off the server's list for every phone (the app's delete, DELETE /v1/devices/<id>): its check-ins get 410;
    True when the server confirmed (404: not on the list)"""
    req = urllib.request.Request(f"{SERVER}/v1/devices/{dev}", method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=5) as f:
            return f.status == 200
    except urllib.error.HTTPError as e:
        return e.code == 404


def only_boards(*devs):
    """the app's list (the server's, every phone's) holds just these: the run's starting state. It deletes every other
    board on SERVER, so it runs only against the bench's own server: never the family's public one"""
    if not SERVER.startswith("http://"):
        raise RuntimeError(f"only_boards would delete every feeder on {SERVER}: bench tests need the bench server")
    for d in phone_boards():
        if d not in devs:
            unregister(d)
    for d in devs:
        register(d)


GRACE_S = 10                                    # Play Protect's dialog after an install over Wi-Fi adb: up to this late


def install(apk, notes):
    """adb install, answering Play Protect's "verify this app" dialog on the phone (tapped from a UI dump: no hand on
    the phone). Over Wi-Fi adb the install returns first and the dialog comes after it: watched GRACE_S more"""
    done = threading.Event()
    answered = threading.Event()

    def press():
        while not done.wait(1):
            xml = adb("exec-out", "uiautomator", "dump", "/dev/tty", secs=20)
            if "com.android.vending" not in xml:
                continue
            m = re.search(r'text="[^"]*(?:без проверки|Не проверять|without (?:checking|scanning)|anyway|Не отправлять|Don.t send)[^"]*"'
                          r'[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml, re.I)
            if m:
                x1, y1, x2, y2 = map(int, m.groups())
                adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
                notes.append("Play Protect dialog answered at install")
                answered.set()

    t = threading.Thread(target=press, daemon=True)
    t.start()
    adb("install", "-r", "-g", "-t", apk)       # -g: the Bluetooth permissions granted at install
    answered.wait(GRACE_S)
    done.set()
    t.join()


def _wait(fn, secs, step=0.5):
    t0 = time.time()
    while time.time() - t0 < secs:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


def connect():
    """adb to the bench phone, USB first: with the phone on USB the run uses that connection (ANDROID_SERIAL),
    Wireless debugging enabled and its <ip>:<port> recorded in the bench file `phone`, so the cable can go at any
    time. The serial in use, or None"""
    usb = [ln.split()[0] for ln in adb("devices", secs=10).splitlines()[1:]
           if ln.strip().endswith("device") and ":" not in ln.split()[0]]
    if not usb:
        os.environ.pop("ANDROID_SERIAL", None)
        return None
    s = usb[0]
    sh = lambda *a, secs=15: adb("-s", s, "shell", *a, secs=secs)   # noqa: E731
    ip = _wait(lambda: (re.search(r"inet (\d+\.\d+\.\d+\.\d+)/", sh("ip", "-f", "inet", "addr", "show", "wlan0"))
                        or [None, None])[1], 30)
    sh("settings", "put", "global", "adb_wifi_enabled", "1")
    port = _wait(lambda: sh("getprop", "service.adb.tls.port").strip() or None, 15)
    if ip and port:
        open(os.path.expanduser("~/.feeder_phone"), "w").write(f"{ip}:{port}\n")
        adb("connect", f"{ip}:{port}", secs=10)
    else:
        log(f"phone on USB: Wi-Fi {'up ' + ip if ip else 'no address in 30 s'}, Wireless debugging port "
            f"{port or 'not shown in 15 s'}: the phone file not updated")
    os.environ["ANDROID_SERIAL"] = s
    return s


def _only(fixed):
    """the phone's other adb entries dropped, and every adb call of this process and its tests on `fixed`"""
    for line in adb("devices", secs=10).splitlines()[1:]:
        serial = line.split()[0] if line.strip() else ""
        if ":" in serial and serial != fixed:
            adb("disconnect", serial, secs=10)
    os.environ["ANDROID_SERIAL"] = fixed


def _relay_adb(ip):
    """(ip, Wireless debugging port) from the relay app's GET /adb, None when it does not answer"""
    from cable import RELAY_PORT
    token = bench_file("relay_token")
    if not os.path.exists(token):
        return None
    req = urllib.request.Request(f"http://{ip}:{RELAY_PORT}/adb", headers={"X-Token": open(token).read().strip()})
    try:
        with urllib.request.urlopen(req, timeout=20) as f:
            d = json.loads(f.read())
        return (d["ip"], d["port"]) if d.get("port", -1) > 0 else None
    except (OSError, ValueError, KeyError):
        return None


def _relay_found(ip):
    """the phone under a new address (its DHCP lease moved, 2026-11-25: .142 -> .143): the first host of the recorded
    address's /24 with the relay app's port open that answers GET /adb; None when there is none"""
    import socket
    from concurrent.futures import ThreadPoolExecutor
    from cable import RELAY_PORT
    net = ip.rsplit(".", 1)[0]

    def is_open(host):
        try:
            socket.create_connection((host, RELAY_PORT), 1).close()
            return host
        except OSError:
            return None

    with ThreadPoolExecutor(64) as ex:
        hosts = [h for h in ex.map(is_open, [f"{net}.{i}" for i in range(2, 255)]) if h]
    for h in hosts:
        w = _relay_adb(h)
        if w:
            log(f"phone: the relay app answers at {h} (recorded address {ip})")
            return w
    return None


def adb_up():
    """adb to the phone over Wireless debugging: the recorded <ip>:<port> while it answers; else the relay app's
    GET /adb (asked at the recorded address, else found on its /24) switches Wireless debugging on and tells the
    current port - connected and recorded. True when adb answers"""
    def state(serial):
        try:
            return "device" in adb("-s", serial, "get-state", secs=10)
        except subprocess.TimeoutExpired:
            return False

    def connect_to(serial):
        try:
            adb("connect", serial, secs=10)
        except subprocess.TimeoutExpired:
            pass
        return state(serial)

    pf = bench_file("phone")
    if not os.path.exists(pf):
        return False
    ip, _, port = open(pf).read().strip().rpartition(":")
    serial = f"{ip}:{port}"
    if not state(serial) and not connect_to(serial):
        w = _relay_adb(ip) or _relay_found(ip)
        if w and connect_to(f"{w[0]}:{w[1]}"):
            adb("disconnect", serial, secs=10)
            serial = f"{w[0]}:{w[1]}"
            open(os.path.expanduser("~/.feeder_phone"), "w").write(serial + "\n")
            log(f"phone: Wireless debugging moved to {serial} (from the relay app), recorded")
    up = state(serial)
    if up:
        _only(serial)
    return up


def session_start():
    """the start of a session: adb to the phone (USB, else Wi-Fi from the bench file `phone`), then the phone's
    Bluetooth restarted once (overnight its stack once stopped delivering scan results for a board's
    2 s battery adverts). True when adb answers"""
    usb = connect()
    pf = bench_file("phone")
    wifi = open(pf).read().strip() if os.path.exists(pf) else "?"
    if not usb and "device" not in adb("get-state", secs=10):
        adb("connect", wifi, secs=10)
    if not usb:
        adb_up()
    up = "device" in adb("get-state", secs=10)
    if up:
        adb("shell", "cmd", "bluetooth_manager", "disable", secs=15)
        t0 = time.time()                        # the stack off: polled, not a fixed 3 s (skill feeder-test-speed 3)
        while time.time() - t0 < 6 and adb("shell", "settings", "get", "global", "bluetooth_on", secs=10).strip() != "0":
            time.sleep(0.3)
        adb("shell", "cmd", "bluetooth_manager", "enable", secs=15)
        t0 = time.time()
        while time.time() - t0 < 15 and adb("shell", "settings", "get", "global", "bluetooth_on", secs=10).strip() != "1":
            time.sleep(0.3)
    os.environ["FEEDER_PHONE_SESSION"] = "1"     # done for this process and the tests it starts (harness.Run)
    log(f"session start: phone on {'USB ' + usb if usb else 'Wi-Fi ' + wifi}, adb {'up' if up else 'DOWN'}")
    return up


def ready(notes):
    """the phone made ready for a run, and the board's BLE core not wedged (wedge()); None, or why it cannot run"""
    why = wedge()
    if why:
        return why
    connect()
    if "device" not in adb("get-state", secs=10):
        adb_up()
    if "device" not in adb("get-state", secs=10):
        return "no Android phone on adb: neither the phone file nor the relay app's /adb answered (phone off Wi-Fi?)"
    # portrait: in landscape the dialogs' buttons sit below the screen and are not in the UI dump
    adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
    adb("shell", "settings", "put", "system", "user_rotation", "0")
    for pkg, apk in ((PKG, APK), (f"{PKG}.test", TEST_APK)):
        if not os.path.exists(apk):
            return f"no {os.path.relpath(apk, REPO)}: build the app (android/README.md, Building)"
        # only a changed APK is installed: every install brings up Play Protect's "verify this app"
        on_phone = adb("shell", "pm", "path", pkg).strip().replace("package:", "")
        if not on_phone or adb("shell", "sha256sum", on_phone).split()[:1] != \
                [hashlib.sha256(open(apk, "rb").read()).hexdigest()]:
            install(apk, notes)
    local_server()
    adb("shell", "svc", "power", "stayon", "true")  # the screen stays on: the pairing dialog shows
    adb("shell", "settings", "put", "global", "feeder_fast_timing", "1")   # the app's periods 3x faster (debug build)
    # the feeding alarm's permissions granted here: the app asks for them once a board is set up, and its settings
    # screen (Do Not Disturb access) covered the app after every Done: the setup tests then waited out their 45 s
    # (2026-11-27; LEAKCAM's ready() had these lines, the copy did not)
    adb("shell", "pm", "grant", PKG, "android.permission.POST_NOTIFICATIONS")
    adb("shell", "appops", "set", PKG, "USE_FULL_SCREEN_INTENT", "allow")
    adb("shell", "cmd", "notification", "allow_dnd", PKG)
    # a test alert posts without sound or vibration (debug build; user 2026-11-27: "no loud, keep quiet runs")
    adb("shell", "settings", "put", "global", "feeder_quiet", "1")
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    adb("shell", "cmd", "bluetooth_manager", "enable")
    if not awake():
        return "the phone is locked and the PIN in the bench file phone_pin did not open it"
    keep_awake()
    return None

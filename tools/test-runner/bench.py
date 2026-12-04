"""The bench helpers of the unattended feeder test runners, on top of tools/board.py (the console: BL_PORT, openp,
cmd).

  bl(command, secs=1.5, until=None)   tools/board.py's bl() for a test: it also resets the VM's USB controller when
                                      the port stays gone after a reset, and asks once more when the port goes away
                                      under the command (a firmware switch right then)
  bl_back(secs)                       after a reboot or a slot switch: the port gone, then a shell that answers
  Console(port)                       a thread that keeps everything a port prints (a switch, a download: lines
                                      printed while no command runs)
  wifi_credentials()                  (ssid, psk) from ~/.feeder_wifi (else the bench's ~/.leakcam_wifi), never from
                                      the repo
  bench_file(name)                    ~/.feeder_<name>, or the LEAKCAM bench's ~/.leakcam_<name> while the feeder one
                                      does not exist (the same phone, relay box and network serve both projects)
  log(*parts)                         time-stamped line to stdout
"""
import os
import re
import select
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from board import BL_PORT, cmd, openp   # noqa: E402,F401  tools/board.py: /dev/feeder-bl616 (tools/99-feeder.rules)
# the console's second CDC port (DESIGN.md 3.4a, the USB cable setup): the setup lines, USB ffff:fee0 interface 2
# (the udev link: tools/99-feeder.rules, interface 02)
SETUP_PORT = "/dev/feeder-setup"


def bench_file(name):
    """~/.feeder_<name>, or the LEAKCAM bench's ~/.leakcam_<name> while the feeder's does not exist"""
    own = os.path.expanduser(f"~/.feeder_{name}")
    old = os.path.expanduser(f"~/.leakcam_{name}")
    return own if os.path.exists(own) or not os.path.exists(old) else old


def log(*parts):
    print(time.strftime("%H:%M:%S ") + " ".join(str(p) for p in parts), flush=True)


XHCI = "0000:0a:00.0"   # this VM's USB controller (VMware passthrough)


def xhci_reset():
    """the VM's USB controller stops (`hub_ext_port_status failed`, err -32), mostly when the BL616 re-enumerates at
    a firmware switch: unbind + bind brings every device back"""
    log("BL616 port missing: the VM's USB controller reset (xhci unbind/bind)")
    for op in ("unbind", "bind"):
        subprocess.run(["sudo", "-n", "tee", f"/sys/bus/pci/drivers/xhci_hcd/{op}"], input=XHCI, text=True,
                       capture_output=True)
        time.sleep(2)


def _xhci_watch():
    """the controller's jam caught when it happens, not at the next console command: while the BL616's port is missing
    and the kernel logs `hub_ext_port_status failed` right now (3-5 lines a second for as long as it is jammed; a
    board asleep on the cell or moved to the phone has no port either, but logs nothing), the controller is reset at
    once. Found 2026-12-03: the jam followed relay moves (993 error lines in 9 h) and the port stayed away past the
    tests' own waits (test104 20 s, test101 15 s, test128 and test019 at their start); bl() reset it only after 10 s
    of a console command, which those waits never sent."""
    last = 0.0
    while True:
        time.sleep(1)
        if os.path.exists(BL_PORT) or time.time() - last < 15:
            continue
        try:
            out = subprocess.run(["sudo", "-n", "journalctl", "-k", "-q", "--since", "-3s", "--no-pager"],
                                 capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        if "hub_ext_port_status failed" in out and not os.path.exists(BL_PORT):
            last = time.time()
            xhci_reset()


threading.Thread(target=_xhci_watch, daemon=True).start()

_bl_seen = [0.0]                         # when this process last opened the BL616's port


def bl(c, secs=1.5, until=None, _retry=True):
    for i in range(150):                # 30 s, polled every 0.2 s (no fixed waits)
        try:
            fd = openp(BL_PORT)
            _bl_seen[0] = time.time()
            break
        except OSError:
            # the controller's fault, not a sleeping BL616 (which has no port either): its hub error in the log, or a
            # port this process had less than a minute ago still gone after 10 s - the VM missed the re-enumeration
            if i == 50 and ("hub_ext_port_status failed" in subprocess.run(
                    ["sudo", "-n", "dmesg"], capture_output=True, text=True).stdout[-2000:]
                    or time.time() - _bl_seen[0] < 60 + 10):
                xhci_reset()
            time.sleep(0.2)
    else:
        log("BL616 port missing")
        return ""
    try:
        if i >= 50:
            cmd(fd, "", 1)      # the first command after a reconnect got lost once (during an erase)
        r = cmd(fd, c, secs, until)
    except OSError:
        if not _retry:
            raise
        # the port went away under the command (a firmware switch right then: ENODEV): asked again once it is back
        try:
            os.close(fd)
        except OSError:
            pass
        return bl(c, secs, until, False)
    os.close(fd)
    return r


def bl_back(secs=60):
    """after a BL616 reboot or switch: its port gone (up to 3 s), then back with a shell that answers; seconds, None if
    not in secs. In place of fixed sleeps after `reboot`"""
    t0 = time.time()
    while time.time() - t0 < 3 and os.path.exists(BL_PORT):
        time.sleep(0.05)
    while time.time() - t0 < secs:
        if os.path.exists(BL_PORT):
            try:
                if re.search(r"feeder-build|/>", bl("slot", 1, r"feeder-build \S+")):
                    return time.time() - t0
            except OSError:
                pass
        time.sleep(0.1)
    return None


class Console(threading.Thread):
    """everything the BL616's port prints while the thread runs (no commands of its own): lines printed during a
    switch, a download or a reset, when no bl() call is reading. The port is opened again after
    each re-enumeration; `text` grows, `stop = True` ends it. Never run bl() and a Console's read in the same
    moment for one answer: both read the same port"""
    def __init__(self, port=BL_PORT):
        super().__init__(daemon=True)
        self.port, self.text, self.stop = port, "", False

    def run(self):
        fd = None
        while not self.stop:
            if fd is None:
                try:
                    fd = openp(self.port)
                except OSError:
                    time.sleep(0.2)
                    continue
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    self.text += os.read(fd, 65536).decode(errors="replace").replace("\r", "")
                except OSError:
                    os.close(fd)
                    fd = None
        if fd is not None:
            os.close(fd)

    def wait(self, pattern, secs):
        """the first match of pattern in what the port printed, waited for up to secs; None if not"""
        t0 = time.time()
        while time.time() - t0 < secs:
            m = re.search(pattern, re.sub(r"\x1b\[[0-9;]*m", "", self.text))
            if m:
                return m
            time.sleep(0.1)
        return None


def wifi_credentials():
    ssid = psk = None
    for line in open(bench_file("wifi")):
        k, _, v = line.strip().partition("=")
        if k == "ssid":
            ssid = v
        elif k == "psk":
            psk = v
    return ssid, psk


def crash_state():
    """the BL616's crash record (firmware/bl616_common/crash_rec.c): "none", "missing" (no answer to `crash`: a
    firmware without the recorder, or no console), or the record's text. Asked up to three times: check-in logs can
    drown one read. Every test checks it before and after (skill firmware-crash-recorder 3): run_tests.py and
    harness.Run both call this"""
    out = ""
    for _ in range(3):
        out = re.sub(r"\x1b\[[0-9;]*m", "", bl("crash", 3, r"crash: no record|crash #[^\n]*\n[\s\S]*?/>"))
        if "crash: no record" in out:
            return "none"
        if "crash #" in out:
            return out
    return "missing"


def crash_decoded(text):
    """the record decoded against its own ELF (tools/crash_decode.py)"""
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                     "crash_decode.py")], input=text, capture_output=True, text=True)
    return r.stdout + r.stderr

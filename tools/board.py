"""The feeder's BL616 console for the host tools (provision_pin.py, provision_tls.py, crash_decode.py).

  bl(command, secs=1.5, until=None)   one BL616 shell command on BL_PORT (opened per call), its output
  cmd(fd, command, secs, until=None)  send a line (or None: only read) and read until `until` (regex) or `secs`; drains
                                      what is already waiting first, so a leftover prompt cannot end the read early
"""
import os
import re
import select
import termios
import time

# the console by its udev link (99-feeder.rules: USB ffff:fee0, interface 00), not ttyACMn: a phone on adb or a port held
# open across a reset shifts the numbers
BL_PORT = "/dev/feeder-bl616"


def openp(path):
    """the console port, raw; OSError also when its device is going (a firmware switch: the node is still there but
    tcgetattr fails with EIO), so callers retry it like a missing port"""
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except termios.error as e:
        os.close(fd)
        raise OSError(*e.args) from e
    return fd


def cmd(fd, c, secs, until=None):
    if c is not None:
        t1 = time.time()
        while time.time() - t1 < 0.3 and select.select([fd], [], [], 0.05)[0]:
            try:
                os.read(fd, 65536)
            except OSError:
                break
        data, t1 = c.encode() + b"\r\n", time.time()
        while data:                                  # non-blocking port: a full buffer says EAGAIN, wait for room
            try:
                data = data[os.write(fd, data):]
            except BlockingIOError:
                if time.time() - t1 > 5:
                    raise
                select.select([], [fd], [], 0.1)
    out = b""
    t0 = time.time()
    while time.time() - t0 < secs:
        if select.select([fd], [], [], 0.05)[0]:
            try:
                out += os.read(fd, 65536)
            except BlockingIOError:              # readable by select, nothing there yet: not the end of the answer
                continue                         # (it ended a 90 s wait for `feed` at once, 2026-11-26)
            except OSError:
                break
        if until and re.search(until.encode(), out):
            break
    return out.decode(errors="replace").replace("\r", "")


def bl(c, secs=1.5, until=None):
    for _ in range(150):                         # 30 s for the port (a reset, a firmware switch), polled every 0.2 s
        try:
            fd = openp(BL_PORT)
            break
        except OSError:
            time.sleep(0.2)
    else:
        print("board: BL616 port missing")
        return ""
    try:
        return cmd(fd, c, secs, until)
    finally:
        os.close(fd)

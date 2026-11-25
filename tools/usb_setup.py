#!/usr/bin/env python3
"""Give the board its Wi-Fi network over the USB cable, as the app does (firmware/bl616_setup/usb_setup.c, DESIGN.md
3.4a): ID, PIN, SSID, PSK, COMMIT 1 on the setup port (/dev/feeder-setup), then the STATUS lines until the board
answers no more of them. The credentials come from ~/.feeder_wifi (else the bench's ~/.leakcam_wifi; lines ssid=, psk=),
the PIN is derived from the board's ID with .secrets/feeder_pairing_secret; none of them is printed.
    tools/usb_setup.py [seconds to follow STATUS, default 40]
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from board import cmd, openp          # noqa: E402
from provision_pin import KEY, pin_for   # noqa: E402

PORT = "/dev/feeder-setup"


def wifi():
    got = {}
    for name in ("~/.feeder_wifi", "~/.leakcam_wifi"):
        path = os.path.expanduser(name)
        if os.path.exists(path):
            for line in open(path):
                k, _, v = line.rstrip("\n").partition("=")
                got[k] = v
            return got["ssid"], got.get("psk", "")
    sys.exit("no ~/.feeder_wifi")


def main():
    follow = float(sys.argv[1]) if len(sys.argv) > 1 else 40
    ssid, psk = wifi()
    key = bytes.fromhex(open(KEY).read().strip())
    fd = openp(PORT)
    m = re.search(r"ID ([0-9A-F]{12})", cmd(fd, "ID", 2, r"ID [0-9A-F]{12}"))
    if not m:
        sys.exit("no answer to ID on " + PORT)
    print("board", m.group(1))
    steps = (("PIN", "PIN " + pin_for(m.group(1), key)), ("SSID", "SSID " + ssid.encode().hex()),
             ("PSK", "PSK " + psk.encode().hex()), ("COMMIT", "COMMIT 1 %d" % (time.time() % 100000)))
    for name, line in steps:
        out = cmd(fd, line, 5, r"(?m)^(OK|ERR \w+)$")
        ans = re.findall(r"(?m)^(OK|ERR \w+|STATUS [\d ]+)$", out)
        print(name, "->", ", ".join(ans) or "no answer")
        if "OK" not in ans:
            sys.exit(1)
    t0 = time.time()
    while time.time() - t0 < follow:
        for s in re.findall(r"(?m)^(STATUS [\d ]+)$", cmd(fd, None, 1)):
            print("%5.1f s %s" % (time.time() - t0, s))
    os.close(fd)


if __name__ == "__main__":
    main()

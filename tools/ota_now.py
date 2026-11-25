#!/usr/bin/env python3
"""The published main firmware onto the board on the bench now, without waiting for its next check-in (`make push` in
firmware/bl616_main): `presence now` on the console makes the main firmware check in at once, take the offer and
switch to setup; the setup firmware downloads it into slot 0 and switches back. Waits until the board runs the image
given and prints the time each stage took. The same path as a board in the field (`make usb` writes slot 0 directly instead).
    tools/ota_now.py <bl616_main.bin>
"""
import re
import sys
import time

from board import bl


def running():
    """(image, version) of the firmware that answers `slot`, or None while the port is away"""
    m = re.search(r"feeder-build (\S+) (\S+)", bl("slot", 1.5, r"feeder-build \S+ \S+"))
    return m.groups() if m else None


def main():
    tag = re.search(rb"feeder-build main (\S+?)\x00", open(sys.argv[1], "rb").read())
    if not tag:
        sys.exit("ota_now: no feeder-build main tag in " + sys.argv[1])
    want = tag.group(1).decode()
    now = running()
    if now == ("main", want):
        print("ota_now: the board runs", want, "already")
        return
    t0 = time.time()
    bl("presence now" if now and now[0] == "main" else "switch_to_main now", 1)
    seen, kicked = now and now[0], t0
    while time.time() - t0 < 180:
        now = running()
        if now and now[0] != seen:
            print("ota_now: %s firmware after %.0f s" % (now[0], time.time() - t0))
            seen = now[0]
        if now == ("main", want):
            print("ota_now: %s runs after %.0f s" % (want, time.time() - t0))
            return
        if now and time.time() - kicked > 30:      # an old main again, or setup idle: ask once more
            bl("presence now" if now[0] == "main" else "switch_to_main now", 1)
            kicked = time.time()
        time.sleep(1)
    sys.exit("ota_now: the board does not run %s after 180 s (now: %s)" % (want, now))


if __name__ == "__main__":
    main()

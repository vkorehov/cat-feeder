#!/usr/bin/env python3
"""After the main firmware was written into slot 0 over USB (`make usb` in firmware/bl616_main): tell the board what
slot 0 holds, as the setup firmware's OTA would have (the flash keys main_ver and main_sha set, main_broken cleared),
through `provision main ver|sha` on the console. Without it the setup firmware would report the old main= at its next
check-in and download the same image again.
    tools/main_keys.py <bl616_main.bin>
"""
import hashlib
import re
import sys

from board import bl

data = open(sys.argv[1], "rb").read()
tag = re.search(rb"feeder-build main (\S+?)\x00", data)
if not tag:
    sys.exit("main_keys: no feeder-build main tag in " + sys.argv[1])
ver, sha = tag.group(1).decode(), hashlib.sha256(data).hexdigest()
for what, value in (("ver", ver), ("sha", sha)):
    for _ in range(3):
        if "provision: main %s stored" % what in bl("provision main %s %s" % (what, value), 3, r"provision: main \w+ .*\n"):
            break
    else:
        sys.exit("main_keys: `provision main %s` not answered" % what)
run = re.search(r"feeder-build (\S+) (\S+)", bl("slot", 2, r"feeder-build \S+ \S+"))
print("main_keys: slot 0 = %s (sha %s...), running: %s" % (ver, sha[:12], " ".join(run.groups()) if run else "?"))
if not run or run.groups() != ("main", ver):
    sys.exit("main_keys: the board does not run it")

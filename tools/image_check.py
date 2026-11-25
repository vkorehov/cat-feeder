#!/usr/bin/env python3
"""A built BL616 image against its flash slot (SOFTWARE.md "Flash layout", the SDK's partition_cfg_4M.toml): the setup
firmware in slot 1 (0x168000 bytes), the main firmware in slot 0 (0x200000). Prints the size and the room left, stops
`make` when it does not fit or carries no feeder-build tag (crash_rec.c).

    image_check.py <slot bytes> <image.bin>
"""
import re
import sys

cap, path = int(sys.argv[1], 0), sys.argv[2]
data = open(path, "rb").read()
tag = re.search(rb"feeder-build [a-z_]+ [0-9A-Za-z.+-]+", data)
if not tag:
    sys.exit(f"image_check.py: {path}: no feeder-build tag")
print(f"image_check.py: {tag.group().decode()}: {len(data)} B of {cap} ({cap - len(data)} B left)")
if len(data) > cap:
    sys.exit(f"image_check.py: {path} is {len(data) - cap} B over its slot")

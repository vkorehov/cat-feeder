#!/usr/bin/env python3
"""The SDK's partition table (build/build_out/partition.bin, from bsp/board/bl616dk/config/partition_cfg_4M.toml) with
the FW entry's active index set to 1: boot2 then starts slot 1 (the setup firmware at 0x210000), whatever slot 0 holds
(SOFTWARE.md "Flash layout"; firmware/bl616_common/host.mk `make flash`).

Layout (bouffalo_sdk components/utils/partition/partition.h): a 16-byte header "BFPT", version u16, entry count u16,
age u32, CRC-32 of the first 12 bytes; then the entries, 36 bytes each (type u8, device u8, active_index u8, name[9],
start_address[2], max_len[2], len, age: u32 each), then the CRC-32 of all entries. Both CRCs are zlib's.

    partition_slot1.py <partition.bin> <out.bin>
"""
import struct
import sys
import zlib

ENTRY = 36
FW = 0                                       # pt_entry type 0 = "FW"

src, out = sys.argv[1], sys.argv[2]
d = bytearray(open(src, "rb").read())
magic, _ver, count, _age, crc = struct.unpack_from("<4sHHII", d, 0)
if magic != b"BFPT" or zlib.crc32(d[0:12]) != crc:
    sys.exit(f"partition_slot1.py: {src} is not a valid partition table")
end = 16 + ENTRY * count
if struct.unpack_from("<I", d, end)[0] != zlib.crc32(d[16:end]):
    sys.exit(f"partition_slot1.py: {src}: the entries' CRC does not match")
fw = [16 + ENTRY * i for i in range(count) if d[16 + ENTRY * i] == FW]
if len(fw) != 1:
    sys.exit(f"partition_slot1.py: {src}: {len(fw)} FW entries")
e = fw[0]
a0, a1 = struct.unpack_from("<II", d, e + 12)
if (a0, a1) != (0x10000, 0x210000):
    sys.exit(f"partition_slot1.py: FW slots 0x{a0:x} / 0x{a1:x}, not 0x10000 / 0x210000 (SOFTWARE.md)")
d[e + 2] = 1                                 # active_index
struct.pack_into("<I", d, end, zlib.crc32(d[16:end]))
open(out, "wb").write(d)
print(f"partition_slot1.py: {out}: FW active slot 1 (0x{a1:x})")

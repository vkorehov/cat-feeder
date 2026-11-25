#!/usr/bin/env python3
"""Checks that the shared bouffalo_sdk (k230d-hw/bouffalo_sdk, used read-only) carries the changes the feeder
firmwares need, before every build (host.mk). LEAKCAM's firmware/bl616_common/sdk_patch.py applies them (idempotent);
the feeder never writes into k230d-hw, so a missing change stops the build here instead: run a LEAKCAM BL616 build
once. The changes (sdk_patch.py's docstring has the why):

  LE Secure Connections on (ble_common_readonly.cmake): Android pairs with SC, the PIN pairing failed without it
  no BLE link key on the console (conn.c, hci_core.c), no Wi-Fi passphrase or session keys (libfhost, macsw_plat.c)
  TLSF on the leftover Wi-Fi RAM only when its control block fits (board.c)
  mbedTLS's PSA options sourced (crypto/Kconfig): the check-in's TLS 1.3
  (sdk_patch.py's NetHub SDIO buffer changes: not needed here, not checked)

    sdk_check.py <bouffalo_sdk dir>
"""
import os
import sys

HOST = "components/wireless/bluetooth/blestack/src/host/"
TEXT = [
    ("bsp/board/bl616dk/board.c", "LEAKCAM: TLSF needs ~3.2 KB of it"),
    ("components/wireless/bluetooth/ble_common_readonly.cmake", "_check_conflict(CONFIG_DISABLE_BT_ECC n)   # LEAKCAM"),
    (HOST + "conn.c", "LEAKCAM: no LTK on the console"),
    (HOST + "hci_core.c", "LEAKCAM: no LTK on the console"),
    ("components/wireless/macsw_plat.c", "LEAKCAM: no session keys on the console"),
    ("components/crypto/Kconfig", "LEAKCAM: the PSA options"),
]
BINARY = [("components/wireless/wifi6/fhost/lib/libfhost_bl616_default.a", b"\0\0\0xec %s\r\n\0")]

sdk = sys.argv[1]
missing = [rel for rel, mark in TEXT if mark not in open(os.path.join(sdk, rel)).read()]
missing += [rel for rel, mark in BINARY if mark not in open(os.path.join(sdk, rel), "rb").read()]
if missing:
    sys.exit("sdk_check.py: the SDK lacks LEAKCAM's changes in " + ", ".join(missing) +
             ": build a LEAKCAM BL616 firmware once (its sdk_patch.py applies them)")

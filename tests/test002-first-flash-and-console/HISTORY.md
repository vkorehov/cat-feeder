# test002-first-flash-and-console: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

### Automated run 2026-11-27 (run.py, 99 s): pass

31/31 checks pass. Each reboot starts a fresh heap: no leak verdict.


### Automated run 2026-11-27 (run.py, 98 s): pass

31/31 checks pass. Each reboot starts a fresh heap: no leak verdict.


### Automated run 2026-11-27 (run.py, 100 s): pass

31/31 checks pass. Each reboot starts a fresh heap: no leak verdict.


### Automated run 2026-11-27 (run.py, 96 s): pass

31/31 checks pass. Each reboot starts a fresh heap: no leak verdict.


- 2026-11-25 20:50 EET, board 7C3E8262BA4F (V1, first board), first flash by `make flash` over USB-C 1 from the ROM
  (no BOOT: empty module flash): 37 s, every region's SHA read back = host, "All programming completed successfully";
  provision_pin + provision_tls stored (CA 439 B, certificate 455 B, key 121 B). The console after it: ffff:fee0
  "Feeder BL616", /dev/feeder-bl616 + /dev/feeder-setup; `version` = `slot` = feeder-build setup
  0.1+gc3c9dd2-dirty-202611251036 (uncommitted tree), slot 1 active (0x210000), `crash: no record`, `provision`: PIN
  stored, no Wi-Fi, TLS lengths as stored; `bat` 4128 mV (spread 4 mV), PGOOD low (USB). Slot 0 empty (main comes by
  OTA, server not deployed yet). run.py not run yet (needs the main firmware).
  - Odd: the very first command after the provisioning reboots answered `rc32k_coarse_trim:: command not found`
    (a boot log line read back as a command?); the retry was clean. To watch in run.py's first command.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **`make flash` ended with exit 2 once** ("the firmware console not back in 20 s") though the flash had
  verified. Cause: the VM's xHCI root hub hung again after the board re-enumerated. Fix: xhci_hcd unbind / bind; the
  board was there. It hung several times that evening, mostly right after a flash.
- 2026-11-25, board 7C3E8262BA4F (V1): **firmware/README.md said a blank board needs the BOOT strap and PR1.** Wrong: an empty module enters the ROM's
  download mode by itself on USB-C 1. Fix: the first-flash section rewritten.
- 2026-11-25, board 7C3E8262BA4F (V1): **a wait of up to a check-in (about 115 s measured) for every new main firmware** (`make publish` only).
  Fix (user: "we need faster flashing", "write image over usb"): `make push` (the OTA started at once from the console,
  45 s) and `make usb` (slot 0 written over USB-C 1, the OTA keys set by tools/main_keys.py and `provision main`, 28 s).
- 2026-11-25, board 7C3E8262BA4F (V1): **tools/provision_pin.py ran its whole job when imported** (no main guard): tools/usb_setup.py importing its
  `pin_for` printed "holds a pairing PIN already" and exited. Fix: its body in `main()`.
- 2026-11-25, board 7C3E8262BA4F (V1): **a long shell command with two here-documents was refused by the shell tool's safety check** (it could not
  parse it for a removal); nothing ran. Fix: the files written one by one, the edit as a script file.
- 2026-11-25 ~19:55-20:50 EET, first V1 board: the ROM stayed invisible for about an hour.
  - First the VM's xHCI root hub hung (`hub_ext_port_status failed (err = -32)`, hundreds per minute): reset by
    xhci_hcd unbind/bind (memory vmware-usb-connect-prompt).
  - Then nothing enumerated through the PR1 wires (PR1.1/1.2/1.3 to the Mac). Measured: 3V3, EN, BOOT, VDD11 1.1 V
    all right; D+ 3.3 V on U11.27 with no host (the ROM's pull-up), both lines ~33-50 mV with the Mac attached; the
    Mac's System Report listed no device. Not a short (a continuity beep on the powered board was a false reading;
    unpowered D+/D- are apart), not U11 pad 45 (PR1.4 to GND 17 kOhm = R35 100k with the module's pull-down).
  - USB-C 1 straight into the Mac with a C-to-C data cable: `349b:6160` "Bouffalo CDC DEMO" at once, both plug
    orientations at both cable ends, without the BOOT strap (the module's flash was empty: the ROM's own download mode).
  - Most likely cause: the PR1 path has no CC, so the Mac kept its USB-C port off and clamped D+/D-. Not proven: the
    exact Mac-side wiring of the PR1 wires was not recorded. firmware/README.md first flash: USB-C 1, no PR1.

# Feeder BL616 firmware

The BL616 (U11, Ai-M62-CBS) is the feeder's only processor. It runs one of two firmwares, the two images of boot2's
FW partition (SOFTWARE.md "Flash layout"):

| Slot | Address | Firmware | Folder |
|---|---|---|---|
| 1 | 0x210000 (0x168000 long) | **setup**: BLE provisioning in PDS low power, the check-in, the main firmware's download into slot 0, the switch to it | `bl616_setup` |
| 0 | 0x10000 (0x200000 long) | **main**: the feeding firmware: check-ins, the server's feedings and their reports, the fallback feeding, OTA offer -> back to setup, boot guard, HBN sleep on the cell, the low-level commands (`motor`, `level`, `feed`, `vmot`, `buzz`), the alarm's beeps and LED | `bl616_main` |

High-level diagrams (the two firmwares' hand-over, the main firmware's tasks and modules, one serving, the motor's
positions, the day on the cell, the setup firmware): [docs/firmware-design.pdf](../docs/firmware-design.pdf), drawn
from `docs/firmware-design/*.dot` by `docs/firmware-design/build.sh`; change the `.dot` with the code.

Shared modules (only those both firmwares build): `bl616_common`. Both are copies of LEAKCAM's BL616 firmwares
(k230d-hw `LEAKCAM/firmware/bl616_setup`, `bl616_full`, `bl616_common`) with everything K230-, AHT20-, leak-probe-
and NetHub-related left out (the USB cable setup, left out at first, came back: `setup_port.c`, `usb_setup.c`). Comments name LEAKCAM's tests and bugs where the reasoning was found
(k230d-hw `LEAKCAM/tests`, `LEAKCAM/bugs`); rules and obstacles are in the skills bl616-ble-low-power,
bl616-wifi-firmware and firmware-crash-recorder.

Version: `VERSION` (0.1) + the git commit (+ `-dirty-<UTC time>` for a tree with changes), built into each image as
`feeder-build <image> <version>` (`bl616_common/version_gen.cmake`, `crash_rec.c`); `version` and `slot` print it.

## How the two hand over (SOFTWARE.md "Check-in and OTA")

```
setup (slot 1)                                              main (slot 0)
  start / new credentials / USB plug / every "checkin" s    every "checkin" s (60 s until the server says)
  check-in, form setup=..&main=..                           check-in, form main=<its version>
    offer -> download into slot 0, SHA-256 read back  --->    offer -> setup_why=ota, switch to setup
    main_sha stored, main_broken absent -> switch     --->    410 -> setup_why=unused, switch
    410 / failed -> stays in setup                    <---    1 h of failed contacts (3 at least) -> setup_why=lost
    7 h after the last feeding (fallback)             <---    3 starts without a check-in -> setup_why=guard
      -> main_why=fallback (feed, one check-in)       --->    cable SETUP -> setup_why=cable
```

After a `cable` start the setup firmware holds its own check-ins (the old network is still stored) until the phone's
credentials are checked, the cable leaves, `switch_to_main now`, or 120 s (`CABLE_SETUP_S`, switch_to_main.c).

Flash keys (easyflash): `wifi_ssid`, `wifi_psk`, `api_addr` (the server's address, set with the network: `bl616_common/api.h`),
`wifi_ap` (the last AP's channel and BSSID: the join without a scan, `wifi_check.c`), `pair_pin`, `tls_ca`, `tls_crt`, `tls_key`,
`setup_why`, `main_ver`, `main_sha`, `main_broken` (setup's `ota.c`), `main_starts` (main's boot guard), `main_why`
(setup's `fallback` for the main firmware), `feed_log`, `motor_side`, `bat_trace` (main's feeding log, the shaft's side of
home, the last move's battery), `bat_fake` (test only). HBN RAM (survives resets and the
switch, `bl616_common/bl616_feeder.ld.in`): the crash record, the fallback clock, the metrics, the wall clock, the event
log; in the main firmware also the open alarm (`beep.c`) and the sleep's state: the next check-in and feeding, the
motor's position (`hbn_sleep.c`).

## Build

```
cd firmware/bl616_setup && make      # build/build_out/feeder_setup_bl616.bin
cd firmware/bl616_main && make       # build/build_out/feeder_main_bl616.bin
```

The SDK and the T-Head toolchain are LEAKCAM's, in `~/k230d-hw` (`bouffalo_sdk`, `toolchain_gcc_t-head_linux`), used
read-only. On this arm64 host `make` runs the build in LEAKCAM's container `k230-rtos-sdk-build:arm64-x86tc` with
`~/k230d-hw` mounted read-only and `~/cat-feeder` read-write (`bl616_common/host.mk`). The SDK must carry LEAKCAM's
`sdk_patch.py` changes; `bl616_common/sdk_check.py` checks them before every build (a LEAKCAM BL616 build applies
them). The first build compiles the whole SDK (~15-20 min); after it only changed files, unless `defconfig` or
`CMakeLists.txt` changed. Every build ends with `tools/image_check.py`: the image's size against its slot.

## Flash

`make flash` exists only in `bl616_setup`. **It does not build: `make` first** (2026-11-27: a fix "flashed" twice was
the binary of hours before). It writes boot2 (0x0: `firmware/boot2`, built by it: the SDK's boot2_isp with IO21 driven low instead of
UART0 TX, which lit the red LED D10 at every boot and so at every HBN wake; `make flash` in `firmware/boot2` writes only
it), the partition table into both copies (0xE000,
0xF000) with the FW entry's active index set to 1 (`tools/partition_slot1.py`), and the setup image into slot 1
(0x210000); `make flash` never writes slot 0 (the bench's `make usb` in `bl616_main` does, below). A blank board therefore starts the setup firmware; a board that holds a
main firmware starts setup too, checks in and switches to it by itself. Then `tools/provision_pin.py` (the pairing PIN
from `.secrets/feeder_pairing_secret`) and `tools/provision_tls.py` (the board's certificate from the feeder's CA in
`.secrets/pki`, made on the first flash of each board) store the board's identity, each once. The flashed ELF is kept
as `~/.cache/feeder-elf/<image>-<version>.elf` for `tools/crash_decode.py`. The flasher runs from a private copy in
`~/.cache/feeder-flash-cube` (it writes logs into its own folder).

The board's USB (U11.27/28) is on USB-C 1 and on PR1.1/PR1.2. Both firmwares enumerate as `ffff:fee0` (LEAKCAM's is
`ffff:ffff`) with two CDC ports: port 0 the shell, port 1 the setup lines for the phone app (DESIGN.md 3.4a);
`tools/99-feeder.rules` (copy to `/etc/udev/rules.d/`) names them `/dev/feeder-bl616` and `/dev/feeder-setup`.

### First flash of a blank board (USB-C 1, no BOOT)

Measured 2026-11-25 on the first V1 board: a module with no image in its flash starts the ROM's download mode by
itself, without the BOOT strap. USB-C 1 into the PC with a C-to-C data cable (R4/R9, 5.1k on CC1/CC2, make the host
switch the port on), the board powered: the ROM enumerates as `349b:6160` "Bouffalo CDC DEMO". Then
`cd firmware/bl616_setup && make flash`: `tools/bl616_isp.py` finds the ROM, the flasher writes, `--boot` clears the
ROM's user-boot field and resets into the setup firmware, then the PIN and the TLS identity are stored.

PR1 (pads 1 AI_D_P, 2 AI_D_N, 3 GND, 4 AI_BOOT (IO2), 5 AI_EN, 6 3V3_SLEEP) is needed only when a firmware runs that
no longer answers `isp`: hold PR1.4 high (to PR1.6), tap PR1.5 to PR1.3, release PR1.4. Wires from a cut USB-C cable
to PR1.1/1.2 need 5.1k from that cable's CC wire to GND, or a USB-C host (a Mac) keeps the port off and clamps D+/D-
to ~0 V: the first board stayed invisible for an hour that way.

### Later flashes (USB-C 1)

`make flash` with a plain USB-C cable: `tools/bl616_isp.py` sends `isp` to the running firmware (watchdog off, USB
detach, the ROM's user-boot field, reset) and the ROM comes up on USB by itself. No PR1, no BOOT.

## Publish a main firmware (no header at all)

```
cd firmware/bl616_main && make && make publish
```

`make publish` copies `feeder_main_bl616.bin` to the server on the Raspberry Pi as
`pi@192.168.1.159:feeder-server/images/bl616_main.bin` (a temporary name first, then renamed). The server offers it at
each board's next check-in when its `feeder-build main <v>` differs from the board's `main=`; a board in the main
firmware switches to setup, which downloads it into slot 0 and switches to it.

On the bench, two faster ways (2026-11-25, measured on the first V1 board; a check-in's wait was ~115 s):

| Command (in `bl616_main`) | What | Time |
|---|---|---|
| `make push` | publish, then `presence now` on the console (`tools/ota_now.py`): the same OTA path, started at once | 45 s |
| `make usb` | publish, then the image written straight into slot 0 over USB-C 1 and the OTA's flash keys set to match (`tools/main_keys.py`, `provision main ver\|sha`): only slot 0 is written | 28 s |

The board must run the main firmware for `make usb` (slot 0 active). Both publish first, so the server offers nothing else afterwards.

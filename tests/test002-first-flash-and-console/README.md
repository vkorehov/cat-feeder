# test002: first flash through PR1 and the console, then flashes over USB-C, the device ID, the main firmware by OTA

Status: **pass 2026-11-27 (run.py, board 7C3E8262BA4F)** (written 2026-11-25). From LEAKCAM test002, which passed 2026-10-25 through the same PR1
pads. Low level: the first flash of a blank BL616 by hand (BOOT strap + EN tap), then the setup firmware's console;
run.py covers the repeatable part (steps 5-7 and 9: ID, version, slot, a flash over USB-C, reboots). Bring-up order 2.

The circuit (V1 schematic = git bad6f9c electronics/WIFI.SchDoc and POWER.SchDoc, netlist checked 2026-11-25):

| PR1 pad | Net | Also on |
|---|---|---|
| PR1.1 | AI_D_P | U11.27 DP, D4 (ESD, to GND), USBC1 A6 / B6 (D+) |
| PR1.2 | AI_D_N | U11.28 DM, D9 (ESD), USBC1 A7 / B7 (D-) |
| PR1.3 | GND | |
| PR1.4 | AI_BOOT | U11.45 IO2, R35 100 k to GND: low at every reset = boot from flash |
| PR1.5 | AI_EN | U11.12 EN, R38 100 k to 3V3_SLEEP (no capacitor on the board) |
| PR1.6 | 3V3_SLEEP | U11.9 VDD33, U11.22 VDDIO |

USB-C 1 carries D+/D- straight to the BL616 (DESIGN.md 2), so after the first flash no PR1 is needed: `make flash`
sends `isp` to the running firmware (tools/bl616_isp.py). PR1 is bare pads (not placed). The flash layout (SOFTWARE.md):
boot2 at 0, the partition table at 0xE000 and 0xF000, slot 0 = main at 0x10000, slot 1 = setup at 0x210000;
`make flash` (firmware/bl616_setup) writes boot2, both table copies with slot 1 active and the setup image, then the
pairing PIN and the mTLS identity (tools/provision_pin.py, provision_tls.py). **The main firmware has no wire flash**
(firmware/bl616_main/Makefile: "no flashing of slot 0 by hand"): it reaches slot 0 only by `make publish` and the
setup firmware's OTA download (DESIGN.md 4).

## Setup

- test001 passed (the rails). The board on the cell or on USB-C 1 (either powers it), USB-C 1 to the bench PC (D+/D-
  for the ROM and later the console). For the first flash: two short wires (or tweezers) for PR1.4 -> PR1.6 (BOOT
  high) and PR1.5 -> PR1.3 (EN to GND); no soldering (pads only).
- udev rules installed: `sudo cp tools/99-feeder.rules /etc/udev/rules.d/ && sudo udevadm control --reload`
  (the ROM 349b:6160 and the firmware ffff:fee0 open to the bench user; port 0 -> `/dev/feeder-bl616`, port 1 ->
  `/dev/feeder-setup`).
- The builds: `make` in firmware/bl616_setup and firmware/bl616_main (exit 0, the .bin newer than the sources); the
  server on the Pi running (`ssh pi@192.168.1.159 systemctl is-active feeder-server`); the bench network in
  `~/.feeder_wifi` (or `~/.leakcam_wifi`); the bench phone on adb for step 8's network (the app's setup) if the USB
  cable setup (test104) is not used.

## Needs

Both firmwares: the USB CDC console (usb_console2.c, two ports), the shell, `isp` (wdg_guard.c), `version`, `slot`,
`crash`, `mem`, `evlog`, `provision`, `reboot` (the SDK's); setup: the check-in, the OTA download into slot 0, the
switch (ota.c, switch_to_main.c); main: `presence`. Host: tools/bl616_isp.py, the SDK's BLFlashCommand (host.mk),
tools/partition_slot1.py, provision_pin.py, provision_tls.py, tools/99-feeder.rules; `make publish` (bl616_main).

## Steps

1. **PR1 continuity (unpowered):** PR1.1 - USBC1 D+ and PR1.2 - D- 0 Ohm (< 1 Ohm); PR1.4 - GND ~100 k (R35); PR1.5 -
   PR1.6 ~100 k (R38); PR1.6 - PR1.3 not shorted.
2. **The blank chip powered:** what `lsusb` shows within 20 s of power-on (nothing, or the ROM 349b:6160 if the ROM
   falls back to USB on an empty flash): recorded, the board's current (USB meter) recorded.
3. **The ROM by the strap:** hold PR1.4 to PR1.6, tap PR1.5 to PR1.3 and release it, then release PR1.4: `lsusb` shows
   **349b:6160 within 2 s** of the tap (bound 20 s, tools/bl616_isp.py DEVICE_WAIT_S); `tools/bl616_isp.py` prints its
   port.
4. **First flash:** `cd firmware/bl616_setup && make flash`: exit 0; the flasher's write rate (KB/s; LEAKCAM: 204 KB/s,
   the ROM's 2 Mbaud link); `--boot` resets into the setup firmware; **`/dev/feeder-bl616` and `/dev/feeder-setup`
   within 20 s**; provision_pin.py and provision_tls.py report stored. Total time recorded.
5. **The console:** `version` -> `feeder-build setup <v>` with v = firmware/VERSION + the git describe of the build
   flashed; `slot` -> the same tag and `active 1`; `crash` -> `crash: no record`; `mem` -> a `free ... deleted 0` line;
   `provision` -> the PIN and the TLS identity stored (lengths and CRCs, no secrets).
6. **The device ID:** the USB serial number (`udevadm info /dev/feeder-bl616`: ID_SERIAL_SHORT) is 12 upper-case hex
   digits = the BL616's MAC (SOFTWARE.md "Names"); the same ID on the setup port (`/dev/feeder-setup`, the ID line)
   and as the BLE advertisement's name seen by the bench phone (`phone.op("scan")`); the same after a `reboot`.
7. **Flash over USB-C, no PR1:** `make flash` again with only the USB-C cable: exit 0, the `isp` path (no BOOT, no EN);
   the console back within 20 s; `version` the same; the time (LEAKCAM: ~26 s, mostly the container). 3 times.
8. **The main firmware by OTA:** give the setup firmware the bench network (the USB cable setup, test104, or the app
   over BLE, test102), `cd firmware/bl616_main && make publish`; the setup firmware checks in, gets the offer,
   downloads into slot 0, checks the SHA-256 and switches: `version` -> `feeder-build main <v>` (the published one),
   `slot` -> `active 0`, within 60 s of the check-in (`ota` in the setup firmware before the switch: the state);
   `presence` shows the device ID of step 6.
9. **Reboots:** 8 x `reboot` on the main firmware: the shell back each time (`reboot` -> port gone -> enumerated ->
   `slot` answers), median / max under 10 s (LEAKCAM ~5.5 s through VMware), the same firmware after each, `crash`
   empty, `mem` per reboot (a fresh heap each time: no leak verdict, a sanity check of the start values).

## Pass

The ROM appears with the strap; the first `make flash` and every later USB-C `make flash` exit 0 and bring the console
back on both ports within 20 s; `version` / `slot` name the build flashed; one device ID everywhere (USB serial, setup
port, BLE name); the main firmware arrives in slot 0 by OTA and starts; 8 reboots all back, no crash record.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25. The blank module entered the ROM by itself over USB-C 1 (no BOOT link); `make flash` wrote the setup firmware, the pairing PIN and the TLS identity; the console answers; the main firmware arrived by OTA (test121) and later by `make push` (45 s) and `make usb` (28 s). The first attempts through PR1's wires failed: no CC resistor on that path, so the host port stayed off (HISTORY.md).

run.py: pass 2026-11-27, 31 of 31 checks, four runs (96-100 s; HISTORY.md): the repeated flashes and their timings
(Metrics). No leak verdict: every reboot starts a fresh heap.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.83 / 7.87 s (median / max of 8); slowest: port gone 0.36 s, enumerated +3.42 s, shell +4.10 s (2026-11-27, run.py) | ~5.5 s | step 9, `r.reboot()`: port gone / enumerated / shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | |
| Test run time | 96 s automated (run.py, 2026-11-27), no setup | - | first flash by hand apart |
| Speed against the top | n/a: the flasher printed no rate (flash.log) (2026-11-27) | 204 KB/s (LEAKCAM, the ROM's 2 Mbaud link) | the flasher's write rate |
| EN tap -> ROM 349b:6160 on USB (s) | n/a: by hand (step 3), not in run.py | 2 s (bound 20 s) | step 3 |
| `make flash`: total, flasher write (KB/s), flash -> console back (s); first and over USB-C | over USB-C 27.1 s total, console back 3.1 s after, main again 0.1 s (2026-11-27); first flash through PR1: by hand | console <= 20 s | steps 4, 7 |
| Device ID: USB serial = setup port = BLE name | USB serial 7C3E8262BA4F (2026-11-27); setup port and BLE name: by hand (step 6) | one ID | step 6 |
| `make publish` -> main firmware running from slot 0 (s) | n/a: by hand (step 8), not in run.py | - | step 8 |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB meter: blank chip, ROM, setup idle |
| Voltage under load (min) | VBAT min 4125 mV (`bat`), VDD min 3340 mV over 10 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: flashing runs on USB power | - | |
| Per day | n/a: flashing is not a daily operation | - | |
| Temperature BL616 die (start / peak / end) | BL616 die 38.1 / 38.1 / 34.8 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244032 / min 215080 / 244804 B, blocks 69 -> 66, deleted 0; no leak (mem_leak.py, 10 snapshots); lwIP heap used 60 -> 60 B (max 4384), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-27) | no leak, no TCP left | each reboot a fresh heap: no leak verdict |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | fastest that works (rule) | |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: the setup firmware's first start after `--boot` (flash end -> console) and the main firmware's
`reboot` -> shell (step 9, port gone / enumerated / shell); this part's share n/a while no floor image exists.

## Battery energy

n/a: flashing and the console run from USB power (the board's current on USB recorded in the Current row).

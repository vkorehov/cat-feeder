# Feeder BL616 setup firmware (slot 1)

LEAKCAM's setup firmware (k230d-hw `LEAKCAM/firmware/bl616_setup`) without the K230, the AHT20 climate, the leak
thresholds and the battery from the K230, plus the main firmware's OTA (SOFTWARE.md) and the 7 h fallback feeding.
The chip sleeps in PDS and advertises BLE every 2 s (every 100 ms while awake on USB power); a phone sets the Wi-Fi
over BLE or over the USB cable (port 1 of the USB device, DESIGN.md 3.4a); the phone also writes the server's address (BLE characteristic 6 or the cable's `SERVER`,
flash key `api_addr`, since 2026-12-15); with a network stored it checks in, downloads an offered main firmware into
slot 0 and switches to the main firmware. Rules and obstacles: skill bl616-ble-low-power (read it before touching the sleep or
BLE code).

**Every fix or change here is made in LEAKCAM's setup firmware too, in the same piece of work** (user, 2026-11-26:
"setup firmware always fix in two projects"): k230d-hw `LEAKCAM/firmware/bl616_setup` and `bl616_common`, both built.
Where the counterpart lives elsewhere it is changed there (this `ota.c` = LEAKCAM's `bl616_full/ota_fetch.c`).

| File | Does |
|---|---|
| main.c | the pins parked, the PDS block reset before USB, the start, then the sleep (no network) or the check-in |
| setup_boot.c | the start's steps: low-power framework, RC32K, easyflash, RF, Wi-Fi and BLE in LEAKCAM's proven order |
| setup_sleep.c | PDS between advertisements: the low-power callbacks, the clocks after a wake, the BLE-idle veto, the USB plug wake (PGOOD IO3), the unplug back to the sleep, a phone connection keeping it awake, the parked-controller detector |
| blecore.c | the BLE core wedge's registers into the evlog; `blecore` |
| ble_pairing.c | BLE provisioning: advertising as the device ID, PIN pairing, the credentials service (UUID base `4644a000-4645-4544-4552-`: 2 SSID, 3 PSK, 4 COMMIT, 5 STATUS, 6 the server's address) |
| provision.c | the provisioning without its transport (BLE and the cable): SSID, PSK, the server's address, COMMIT, STATUS; the check up to the API (at that address) before anything is stored, the address stored with the network |
| usb_setup.c | the cable's lines after `ID` / `PIN` (bl616_common/setup_port.c): `SSID`, `PSK`, `SERVER` (optional), `COMMIT`, `STATUS` (pushed on every change), `SETUP` |
| switch_to_main.c | the check-in task: at the start (network stored), after new credentials, on a USB plug, then every `checkin` s from the server's answer (60 s until it gives one), on USB power and on the cell alike; the offer to ota.c; the switch to slot 0; the 7 h fallback feeding's switch (`main_why=fallback`); `switch_to_main [now]` |
| ota.c | the main firmware into slot 0: `main_broken` set and `main_ver`/`main_sha` deleted before the first erase, each sector erased as the download reaches it, the SHA-256 read back, then `main_ver`/`main_sha` stored and `main_broken` cleared; `ota`; the form's `main=` |
| flash_sha.c | SHA-256 of flash (ota.c's read-back) |
| defconfig, FreeRTOSConfig.h, lwipopts_user.h | its build: CONFIG_LPAPP, accurate tickless, BLE, Wi-Fi, mTLS |

## The check-in and the switch (switch_to_main.c)

The form: `ssid=<ssid>&setup=<version>&main=<main_ver or none>` + the metrics. After a passing check-in:

- an offer (`main`, `main_sha`, `main_size`) for a version slot 0 does not hold: the download (ota.c); a failure leaves
  `main_broken` set and `main=none`, so the next check-in is offered it again;
- slot 0 recorded and intact (`main_sha` stored, `main_broken` absent): the switch (slot.c) once no phone is connected;
- no main firmware: setup stays.

A 410 (the board's last phone left) or a failed check-in: setup stays, checked in again at the server's interval, on
USB power and on the cell alike (since 2026-12-12, user: "always try to recover again, even in setup firmware"). The
task also wakes for the **fallback feeding** (DESIGN.md 3.3, `bl616_common/fallback.c`):
`FALLBACK_FEED_S` (7 h) after the last feeding it switches to the main firmware with `main_why=fallback` (no check-in
first), which feeds and tries the server once; due on USB power too. `fallback` shows the clock, `fallback period <s>`
shortens it for a test (RAM only).

The cable (DESIGN.md 3.4a, tests/test019, test104): the plug wakes the chip (PGOOD), the USB device attaches and the
chip stays awake on USB power; the app on port 1 sends `ID`, `PIN`, `SSID`, `PSK`, `SERVER`, `COMMIT`, reads `STATUS`; after
SAVED the check-in and the switch follow as after BLE. Port 0 (the shell) never carries a setup line. A plug while
awake counts as a plug too (fast advertising, a check-in); every edge prints `usb: plugged` / `usb: unplugged` and
`usb` shows the state. `setup_why=guard` (the main firmware started
three times without a check-in) sets `main_broken` and keeps `main_ver`: the server offers only a different version,
and that download clears it. The check-in ends a sleep window for its Wi-Fi run and begins it again after it when
the board stays on the cell.

## Build and flash

```
make          # build/build_out/feeder_setup_bl616.bin (on this arm64 host in LEAKCAM's build container)
make flash    # boot2, both partition-table copies with slot 1 active, this image into slot 1; PIN and TLS identity
```

firmware/README.md has the first flash of a blank board through PR1.

The battery (BAT_SENSE, IO12: VBAT / 2) is read at the start, at the unplug and before every check-in
(`bl616_common/metrics.c`): `bat=` in the form, the advertisement's battery byte (20 mV steps). No battery cutoff
(LEAKCAM had none either: the cell's protection board is the guard).

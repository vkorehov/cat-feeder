# cat-feeder software: setup firmware, main firmware, server, app

Design decisions and why: [DESIGN.md](DESIGN.md).

Started 2026-11-25 as a copy of the LEAKCAM setup use case (k230d-hw/LEAKCAM: firmware/bl616_setup, server/, android/,
tests/), "leakcam" renamed to "feeder" everywhere. The feeder has no K230: the BL616 (U11 Ai-M62-CBS) is the only
processor, so everything LEAKCAM ran on the K230 or through it (camera, leak check, USB cable setup relay, AHT20
climate, NetHub SDIO bridge) is left out.

| Part | Folder | From LEAKCAM |
|---|---|---|
| setup firmware (slot 1) | `firmware/bl616_setup` | firmware/bl616_setup: BLE provisioning in PDS low power, Wi-Fi check up to the API, the switch to the main firmware; **plus the main firmware's OTA download** |
| main firmware (slot 0) | `firmware/bl616_main` | check-ins, OTA offer -> back to setup, boot guard; plus the feeder's own: the stepper and homing (`motor.c`), the feeding (`feed.c`), the fill beams (`level.c`), the red LED and beeper alarm (`beep.c`), HBN sleep between events (`hbn_sleep.c`) |
| shared modules | `firmware/bl616_common` | firmware/bl616_common minus K230, AHT20 and the NetHub link |
| server | `server/` | server/ minus the leak check, pictures, video, focus; plus the feeding schedule, reports and the failed-feeding push |
| phone app | `android/` | android/ (package com.feeder.setup, app name "Feeder"): feeders list, Setup over BLE, change Wi-Fi via the server, delete |
| tests | `tests/` | the setup, presence, slot, OTA, crash and clock tests; plus the board's low-level tests (test001-021) and the feeding, alarm and battery tests (test122-136) |

## Contract (all parts must agree)

### Names
- leakcam -> feeder, LeakCam -> Feeder, LEAKCAM -> FEEDER in identifiers, strings, env vars, file names.
- Device ID: the BL616's factory MAC, 12 upper-case hex digits (as LEAKCAM).
- Build tag in every image: `feeder-build <image> <version>`, image `setup` or `main`; version = `firmware/VERSION`
  (starts at 0.1) + git describe, as LEAKCAM's version_gen.cmake.

### Flash layout (as LEAKCAM)
- boot2 (the feeder's own, firmware/boot2: the SDK's boot2_isp without the UART download on IO21/IO22, so the red
  LED stays dark at every boot and HBN wake, 2026-12-05) + partition table (both copies 0xE000, 0xF000), slot 0 = **main** at 0x10000 (0x200000 long), slot 1 =
  **setup** at 0x210000. `make flash` in bl616_setup writes the setup image into slot 1 and the partition table with
  slot 1 active when slot 0 holds no main firmware yet (first flash of a blank board through PR1).

### BLE (setup firmware <-> app)
- The LEAKCAM GATT protocol (ble_pairing.c: SSID, PSK, COMMIT, STATUS characteristics, PIN pairing,
  advertising fields), only the UUID base changed so the two apps never see each other's boards:
  `4644a000-4645-4544-4552-00000000000N` (N = 1 service, 2 SSID, 3 PSK, 4 COMMIT, 5 STATUS, and the feeder's own
  6 SERVER: the server's `host[:port]`, DESIGN.md 3.4b, since 2026-12-15);
  LEAKCAM's was 4c43a000-4c45-4b43-414d-.
- Pairing PIN: HMAC-SHA256 of "feeder-pin" + the device ID (the BL616 chip ID, also the USB serial) under the key in `.secrets/feeder_pairing_secret` (64 hex digits, not in git), stored
  in the board at flash time (`tools/provision_pin.py`), served by the server (`FEEDER_PIN_KEY`). Key and label both differ from LEAKCAM's.

### Server
- Runs on the Raspberry Pi 192.168.1.159 (vhome, systemd unit `feeder-server`, `server/deploy.sh`): **mTLS port 8444**
  (boards, LAN only). Without `FEEDER_DOMAIN`: the app on **plain HTTP 8093** (LAN). With it (as deployed,
  chaplin-feeder.duckdns.org): the app on **its own TLS port 8445** instead of 8093, as https://chaplin-feeder.duckdns.org/
  (the router forwards internet 443 to it, the only open port) with a Let's Encrypt certificate; the server keeps the
  DuckDNS name and the certificate itself (server/public.go, user 2026-12-04). There every app request needs the
  phone's key: each app makes its own key pair in the Android Keystore and shows its client certificate; only phone
  codes listed in `~/feeder-server/allowed_phones.txt` on the Pi pass (server/auth.go: 401 without a certificate,
  403 not listed; open without one: `GET /`, the app's download page and APK). Plus the bench's **test port 8094**
  (`FEEDER_TEST_ADDR`, plain HTTP, LAN, no phone key) for the test runner. Clear of the LEAKCAM server's 8443 / 8090
  and its leak judge and change service 8091 / 8092.
- The boards' server address: `192.168.1.159:8444` by default (firmware/bl616_common/api.h), a setup parameter since
  2026-12-15 (flash key `api_addr`, BLE characteristic 6, the cable's SERVER line; DESIGN.md 3.4b). The board checks
  the server certificate's name `feeder-server` and the feeder CA whatever the address.
- mTLS: the feeder's own CA (`tools/pki/feeder_pki.py`, files in `.secrets/pki/`), server certificate name
  `feeder-server`; each board's certificate CN = its device ID, stored at flash time (`tools/provision_tls.py`).
- Board routes (mTLS): `POST /v1/poll?id=<id>`, `POST /v1/devices/{id}/feed`, `POST /v1/devices/{id}/crash`,
  `GET /v1/images/bl616_main`.
- App routes: as LEAKCAM's presence routes (`GET /v1/devices/{id}`, `GET .../pin?phone=`,
  `PUT .../intervals`, `PUT .../wifi`, `GET .../crashes`, `DELETE /v1/devices/{id}`, `GET /v1/devices` (every feeder: each allowed phone sees them all),
  `PUT /v1/phones/{phone}/token`), plus the feeding's: `GET` / `PUT .../schedule`, `POST .../feed-again`,
  `GET .../feeds`, `POST .../clear`, and the app's own download: `GET /app`, `GET /app/feeder.apk`, `GET /v1/app`
  (server/README.md has the bodies).
- Every answer carries `X-Time: <unix s>` (the boards' wall clock, no NTP).

### Check-in and OTA of the main firmware
- Form: `ssid=<ssid>&<image>=<version>&main=<version in slot 0, or none>` + the metrics (as LEAKCAM's api.c/metrics.c,
  minus the K230's and the AHT20's).
- Answer: `{"checkin":<s>,"feed":<s from now, or -1>,"servings":<1, 0 with no feeding>,"portion":1|2,"alarm":1|0}` (`portion` the next feeding's size: 1 small = one fill to three beams (LEVEL2, since 2026-12-06), 2 big = two such cycles; Feed now: the size picked in the app, `feed-again?portion=small|big`; Feed again: big) (`alarm` 1 while
  the device's alarm is open: the board beeps, DESIGN.md 11) + `"ack":<the highest feeding number the server holds>`
  (the board resends its log's records above it, DESIGN.md 11.1), `"order":<unix s>` with a Feed now (the report
  carries it back) + LEAKCAM's Wi-Fi change fields (+ the test-only hold / homing orders, server/hold.go, home.go); and when `FEEDER_IMAGES/bl616_main.bin` holds a
  `feeder-build main <v>` image with v != the form's `main`: `"main":"<v>","main_sha":"<64 hex>","main_size":<bytes>`.
  410 Gone: the board's last phone left -> back to setup (as LEAKCAM).
- **Feeding** (DESIGN.md 11): the schedule is four times of the day, each on or off, in the phone's IANA zone
  (`PUT /v1/devices/{id}/schedule` `{"times":[{"at":"HH:MM","on":true|false,"portion":"small"|"big"} x 4],"zone":"Europe/Riga"}`, portion optional: big); the server
  works out `feed` in that zone, one serving per feeding; no schedule or all off: `"feed":-1`. Every feeding ends with
  `POST /v1/devices/{id}/feed` (mTLS, own ID), form `result=ok|short|stall|home|empty|nofood|reset&servings=&steps=&
  fill_before=&fill_after=&at=<unix s it ran>`; its answer is a check-in answer (`checkin`, `feed`, `servings`, `alarm`). A
  failure (the newest feeding by `at`) opens an alarm: an FCM data push, priority HIGH,
  `{"type":"feed_failed","id":<device>,"reason":<result>,"at":<unix s>}` to every phone of this server with a token (none for a board without a user, 2026-12-09)
  (`PUT /v1/phones/{phone}/token` `{"token":..}`), once; while open, `checkin` is 15 s the first day, 60 s the second,
  300 s the third (from the opening or the last Feed again), then normal. An `ok` feeding or `POST .../clear` closes it;
  `POST .../feed-again` makes the next answer `"feed":0` once. The server also watches for silence: no report 10 min
  after the feeding it told -> the same alarm and push with reason `noreport`; a check-in overdue by 2 min -> one push
  `{"type":"offline","id","since":<unix s>}`, and `{"type":"online","id","since"}` at the next contact (FCM data,
  priority HIGH, not the alarm screen). `GET /v1/devices/{id}` shows `offline_since` and `unconfirmed_feed`.
- Publishing an upgrade: `make publish` in `firmware/bl616_main` copies the built `bl616_main.bin` to
  `pi@192.168.1.159:feeder-server/images/bl616_main.bin`; the server rereads it when its time stamp or size changes.
  No server restart.
- **The setup firmware downloads** (not the main firmware, unlike LEAKCAM): it runs from slot 1, so it writes the
  image straight into slot 0 (no .xz, no unpack): `main_broken` stored before the first erase, each sector erased as
  the download reaches it, the SHA-256 read back must equal `main_sha`, then `main_ver` / `main_sha` stored,
  `main_broken` cleared and the switch to slot 0. A failed download leaves the board in setup and is retried at the
  next check-in. The setup firmware checks in (and so looks for an offer) at every start with a network stored,
  after new credentials and on a USB plug, before it switches to the main firmware. One exception: started by a
  phone on the cable for a new setup (`setup_why=cable`) it holds its own check-ins until the phone's credentials are
  checked, the cable leaves or 120 s pass (the old network is still stored: its check-in would switch back to the
  main firmware in the middle of the phone's setup; test104).
- **The main firmware**: an offer in its check-in answer -> `setup_why=ota` stored, switch to slot 1 (setup fetches).
  **Boot guard**: three starts in a row without a successful check-in -> back to setup. With these two, a new main
  firmware is developed with no programming header: build, `make publish`, the board switches by itself.

### Pins (V1 = V2, checked on the V1 schematic 2026-11-25)
Both firmwares park every output safe at the start: IO29 VMOT_EN low (boost off), IO30 VIBRATOR_ON low, IO28
LEVEL_ON low (emitters off), IO0 AIN1 / IO1 AIN2 / IO10 BIN1 / IO15 BIN2 low (motor coast), IO22 BUZZ low, IO21
RED_LED off (the main firmware's alarm signal: slow blink out of granules, fast blink a failed feeding, beep.c). Inputs: IO3 PGOOD (USB plug, as LEAKCAM: ACOMP0 wake), IO11 HALL_IN, IO12 BAT_SENSE (ADC), IO27 / IO20 /
IO14 / IO13 LEVEL0..3 (ADC). The module's USB (U11.27 DP / U11.28 DM, nets AI_D_P / AI_D_N) goes to USB-C 1 as well
as to PR1.1 / PR1.2: the console and `make flash` (the running firmware's `isp`) work over a plain USB-C cable; the
BOOT strap (AI_BOOT, PR1.4) and EN (PR1.5) are on PR1 only, needed for the first flash of a blank BL616.

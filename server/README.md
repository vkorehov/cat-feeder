# Feeder server

The cat-feeder's server (SOFTWARE.md "Server", "Check-in and OTA of the main firmware"), copied from the LEAKCAM
server's presence part on 2026-11-25 (k230d-hw/LEAKCAM/server) without the leak check, pictures, video, focus,
thresholds and change net, plus the feeding driven by the server (DESIGN.md 11, feed.go) with LEAKCAM's push alarm
(fcm.go). Go, standard library only (`go vet ./... && go test -race ./...`).

- **Boards** (mTLS, port 8444, mtls.go): the check-in, feeding reports, crash records, the main firmware's image. Only a certificate of
  the feeder's CA (tools/pki/feeder_pki.py); a board's certificate (CN = its device ID) speaks only for that ID (403
  otherwise); the image goes to any board's certificate.
- **App** (plain HTTP, port 8093, LAN only): presence, the pairing PIN, users, intervals, Wi-Fi change, crashes, the
  feeding schedule, Feed again, All clear, the phones' FCM tokens.
- Every answer carries `X-Time: <unix s>` (the boards' wall clock, no NTP).
- Device ID: the BL616's factory MAC, 12 upper-case hex digits; phone ID: its Android ID, 16 lower-case hex digits.
- In memory: presence, intervals, Wi-Fi changes, open alarms, a Feed again not yet handed over (a restart forgets
  them; the boards check in again). On disk: the users (`FEEDER_PHONES`), the crash records (`FEEDER_CRASHES`), every
  check-in's metrics (`FEEDER_METRICS`), the schedules (`FEEDER_SCHEDULE`), every feeding report (`FEEDER_FEEDS`), the
  FCM tokens (`FEEDER_TOKENS`).

## Routes

| Port | Request | Answer |
|---|---|---|
| 8093 | `GET /` | `"ok"` |
| 8444 | `POST /v1/poll?id=<id>`, form `ssid=<ssid>&<image>=<version>&main=<slot 0's version or none>&bat=<mV>&chg=0\|1` + the metrics (`tdie vdd up boots rst crash free minfree blocks rssi ch scan join dhcp fails sw usbw hbnw wchg`; others dropped); `<image>` is `setup` or `main` (for the main firmware both fields are `main=`, the same version) | `{"checkin":<s>,"feed":<s from now, -1 none>,"servings":<1, 0 with no feeding>,"alarm":1\|0}` (Feeding below; `alarm` 1 while the device's alarm is open: the board beeps); `"wifi":{"ssid":..,"psk":..}` once when a Wi-Fi change waits; `"main":"<v>","main_sha":"<64 hex>","main_size":<bytes>` when the published main firmware's version differs from the form's `main` (below). `410 Gone` when the board's last phone left: back to setup. After a failed Wi-Fi change (`wchg` not 0x04) `checkin` is at most 300 s for 24 h; while an alarm is open the alarm's back-off |
| 8444 | `POST /v1/devices/<id>/feed`, form `result=ok\|stall\|home\|empty\|battery\|nofood&servings=<n>&steps=<n>&fill_before=<n>&fill_after=<n>&at=<unix s>`, optional `home_err=<steps>` (the home found at the end against the step count) and `bat_min=<mV>` (the lowest battery reading during the moves), + the metrics and `bat` / `chg`, stored with the report and not part of its identity (a resend is kept once) (every feeding, success or failure; `at` when it ran: an offline record arrives late; integers -1 and up) | a check-in answer `{"checkin","feed","servings","alarm"}` (no Wi-Fi change or OTA offer) once stored (synced, `FEEDER_FEEDS`); 400 for an unknown result, a missing field or `at` over 5 min ahead; 410 no user; a resend of the same report is stored and pushed once |
| 8444 | `POST /v1/devices/<id>/crash`, form `image ver n k t m cup c pc v ra sp st bt` (LEAKCAM's api.c crash form; `cup` = the uptime at the crash in ms, `up` alone from a firmware before 2026-11-26) + the metrics and `bat` / `chg` of the moment it is sent, stored with the record | `{"kept":true}` once stored (synced); a resend of the same record is kept once |
| 8444 | `GET /v1/images/bl616_main` | the published `bl616_main.bin` (any board's certificate; Range requests work; sent in TLS records of 2048 B at most, `RecordMax`: the boards' receive buffer is 4096 B); 404 when there is none with a `feeder-build main` tag |
| 8093 | `GET /v1/devices/<id>` | `{"id","online","last_seen_s","next_checkin","ssid","phones","battery_mv","charging","metrics","intervals":{"checkin"},"wifi_change","pending","next_feed","last_feed","alarm","offline_since","unconfirmed_feed"}`: offline after three missed check-ins (by the interval its last answer gave it); `next_checkin` unix s, 0 never seen or sent back to setup; `wifi_change` `pending` / `delivered` / `saved` / `failed`; `pending` what waits for its check-ins: the Wi-Fi change not yet answered (`kind` `wifi`, `state` `waiting` / `sent`), a feeding asked from the app and not yet handed over (`kind` `feed`, `state` `waiting`); `next_feed` the next scheduled feeding (unix s, rounded up to the minute's start it is planned for, 0 none); `last_feed` the latest report by when it ran (`result servings steps fill_before fill_after at received`), null none; `alarm` `{"open":true,"reason":<result or noreport>,"since":<unix s it ran>}` or `{"open":false}`; `offline_since` its last contact once a check-in is overdue (unix s, 0 none); `unconfirmed_feed` the planned feeding whose report never came (unix s, 0 none); `missed_feeds` the feedings in a row not given (failed or never reported), 0 after an OK one; `battery_low` the battery at or under `BatLowMV` on the cell |
| 8093 | `GET /v1/devices/<id>/pin?phone=<phone>` | `{"pin":"<6 digits>"}`: HMAC-SHA256 of the 6 ID bytes under `FEEDER_PIN_KEY`, first 4 bytes big-endian mod 10^6 (ble_pairing.c); the phone becomes a user of the board. 503 without a key |
| 8093 | `PUT /v1/devices/<id>/intervals` `{"checkin":<s>}` (5-3600, 0 = the default `FEEDER_CHECKIN_S`) | the board's intervals now; its next check-in's answer carries them |
| 8093 | `PUT /v1/devices/<id>/wifi` `{"ssid":<1-32 bytes>,"psk":<none or 8-63 bytes>}` | `{"pending":true,"at":<next check-in, unix s>}`; handed over at the next check-in, the passphrase forgotten once delivered; the board reports the result as `wchg` |
| 8093 | `GET /v1/devices/<id>/crashes` | the board's crash records |
| 8093 | `DELETE /v1/devices/<id>/phones/<phone>` | `{"phones":<left>}`; 404 when not a user; no phone left: 410 at the board's next check-in |
| 8093 | `GET /v1/phones/<phone>/devices` | the phone's boards, each as `GET /v1/devices/<id>` |
| 8093 | `PUT /v1/devices/<id>/schedule` `{"times":[{"at":"HH:MM","on":true\|false} x 4],"zone":"<IANA zone>"}` (exactly four distinct times, an off one keeps its value; any order; the zone must load, e.g. `Europe/Riga`) | the schedule as stored, sorted by time; kept in `FEEDER_SCHEDULE`; the board's next answer carries the next "on" time. `GET` the same path: the schedule, 404 none (the app writes the default at the setup's Done) |
| 8093 | `POST /v1/devices/<id>/feed-again` | the app's Feed now and the alarm panel's Feed again. **Since 2026-11-27: the order is state, kept and told in every answer (`"feed":0`, `"order":<unix s of the order>`) until the board's feeding report carries `order=<n>` back (a board without it: a feeding made after the order); accepting it closes the open alarm at once (not a battery shutdown), the pending list shows it `waiting` then `sent`.** `{"within_s","at"}`; the next answer to the board (check-in or feeding report) says `"feed":0` once, until then it is in `pending` (`kind` `feed`); counts as a request: an open alarm's 15 s pace again |
| 8093 | `GET /v1/devices/<id>/feeds?n=<1-100, default 30>` | the device's latest feeding reports as the board sent them, the newest first by when the feeding ran (the app's History screen) |
| 8093 | `POST /v1/devices/<id>/clear` | `{"cleared":<an alarm was open>}`: All clear, the normal check-in again |
| 8093 | `PUT /v1/phones/<phone>/token` `{"token":<FCM token>}` | `{"kept":true}`; kept in `FEEDER_TOKENS` |

Not here (LEAKCAM's, removed): the leak check and its test answer, thresholds, ignored cameras, capture, photos,
media, video, live, focus, the change net and judge, models, the K230 image, the BLE wake (LEAKCAM dropped it
2026-11-07; `TestRemovedRoutes`).

## Feeding (DESIGN.md 11, feed.go)

- **The next feeding** in every answer to the board: the schedule's next "on" time after now, worked out in the
  schedule's zone (today's, else tomorrow's; a day across a summer-time change is 23 or 25 hours), in seconds from now,
  one serving; `"feed":-1`, `"servings":0` with no schedule or all four off. A Feed again waiting comes first, once:
  `"feed":0`. The zones are built into the binary (`time/tzdata`).
- **Every feeding ends with `POST .../feed`**, its answer a check-in answer. The newest feeding (by `at`) decides the
  alarm: a failure (`stall`, `home`, `empty`, `battery`, `nofood`) opens it, `ok` closes it; an older report arriving
  late is only stored. A failure while one is open pushes nothing more.
- **The alarm:** at its opening one push to every phone of the device with a token: FCM HTTP v1, Android priority
  HIGH, data `{"type":"feed_failed","id":<device>,"reason":<result>,"at":<unix s it ran>}` (fcm.go, the service
  account's key in `FEEDER_FCM_CREDENTIALS`; without one the push is only logged). While it is open the answers'
  `checkin` follows LEAKCAM's back-off from its opening or the app's last Feed again: 15 s the first day, 60 s the
  second, 300 s the third, then the normal interval (never longer than the board's own). It ends with an OK feeding or
  All clear. Open alarms are in memory: a restart forgets them (the reports stay on disk).
- **Silence** (watch.go, every 30 s): the feeding the server last told a board (as a time) with no report for it 10 min
  later opens the alarm with reason `noreport` (the same `feed_failed` push and back-off); its report arriving later
  **The failure cases (DESIGN.md 9.3):** every failed feeding is pushed, also with the alarm open (the alarm shows the
  newest); a silent board's feedings are watched by the schedule itself, each missed one pushed (`noreport`, or
  `shutdown` once the board said so). A check-in with `alert=battery` (the board's last before it shuts itself down)
  opens the alarm `shutdown` at once, with no `offline` push on top; its next check-in closes it. A check-in's battery
  at or under `BatLowMV` on the cell pushes `{"type":"battery_low","id","mv"}` once, and again with every feeding
  report until the board is on USB power or reads 100 mV more.
  (a report run no earlier than 5 min before it) closes the alarm if `ok`, else the alarm keeps that report's reason
  (no second push). A feeding already due stays watched when a check-in comes before its report. A check-in overdue
  (the last contact, check-in or report, + the interval its answer gave, back-off included, + 2 min) is one push
  `{"type":"offline","id","since":<unix s of the last contact>}`, once per silence; the next contact one
  `{"type":"online","id","since"}`. Not for a board sent back to setup (410) nor one never seen. In memory: a restart
  re-arms both from the boards' next contact.

## Main firmware OTA

The server offers what is in `FEEDER_IMAGES` (on the Pi `/home/pi/feeder-server/images`): `bl616_main.bin`, the
plain image (no .xz). Its version is read from the image's own build tag `feeder-build main <version>`; a file without
it (or with another image's tag) is neither offered nor served. The SHA-256 and size are those of the .bin. The file is
read again when its time stamp or size changes: publishing needs no restart.

- Offered in **every** check-in answer (setup or main firmware) whose form field `main` differs from that version
  (`none` too); not when equal. The offer is logged once per board and version.
- The setup firmware downloads it from `GET /v1/images/bl616_main` straight into slot 0 and checks the SHA-256; the
  main firmware, offered one, switches to setup for it (SOFTWARE.md).
- Publishing: `make publish` in `firmware/bl616_main` copies the built `bl616_main.bin` to
  `pi@192.168.1.159:feeder-server/images/bl616_main.bin`.
  A board that read the file while it was half copied fails its SHA-256 check and tries again at its next check-in
  (the server reads the whole file again once its time stamp changes).

## Environment

| Variable | Default | What |
|---|---|---|
| `FEEDER_ADDR` | `:8093` | the app's plain HTTP |
| `FEEDER_DEV_ADDR` | `:8444` | the boards' mTLS |
| `FEEDER_TLS` | `/home/pi/feeder-server/tls` | `ca.crt`, `server.crt`, `server.key` (missing: the server stops) |
| `FEEDER_IMAGES` | `/home/pi/feeder-server/images` | `bl616_main.bin` |
| `FEEDER_PHONES` | `/home/pi/feeder-server/phones.json` | the users |
| `FEEDER_CRASHES` | `/home/pi/feeder-server/crashes.jsonl` | the crash records |
| `FEEDER_METRICS` | `/home/pi/feeder-server/metrics.jsonl` | every check-in: device, time, image, version, main, battery, metrics |
| `FEEDER_CHECKIN_S` | 3600 | the default check-in interval (the bench deploy sets 60) |
| `FEEDER_BAT_LOW_MV` | 3500 | the battery at or under this on the cell is "low" (a placeholder until tests/test021 / test129) |
| `FEEDER_STATE` | `/home/pi/feeder-server/state.json` | what a restart must keep: alarms, open orders, intervals, last check-ins, the silence watch (state.go); rewritten within 1 s of a change |
| `FEEDER_WATCH_S`, `FEEDER_NOREPORT_AFTER_S`, `FEEDER_OFFLINE_AFTER_S` | 30, 600, 120 | the silence watch's times; shortened only for a test server (tests/test132, test134) |
| `FEEDER_SCHEDULE` | `/home/pi/feeder-server/schedule.json` | per device its feedings |
| `FEEDER_FEEDS` | `/home/pi/feeder-server/feeds.jsonl` | every feeding report |
| `FEEDER_TOKENS` | `/home/pi/feeder-server/tokens.json` | per phone its FCM token |
| `FEEDER_FCM_CREDENTIALS` | `/home/pi/feeder-server/fcm.json` | the Firebase service account's key (deploy.sh copies `.secrets/fcm.json` when there is one); none: pushes only logged |
| `FEEDER_PIN_KEY` | none | the pairing key, 64 hex digits (`.secrets/feeder_pairing_secret`); without it the PIN route answers 503 |

## Deploy

On the Raspberry Pi (vhome, pi@192.168.1.159, aarch64; it also runs the watermeter service) as the systemd unit
`feeder-server` (feeder-server.service, user pi), everything in `/home/pi/feeder-server`:

```
server/deploy.sh [check-in seconds]   # vet, test, build for linux/arm64, copy, (re)start; FEEDER_CHECKIN_S default 60
```

It needs `.secrets/pki/{ca.crt,server.crt,server.key}` (tools/pki/feeder_pki.py `ca`, `server`) and
`.secrets/feeder_pairing_secret` (64 hex digits). The env file and `tls/server.key` go over ssh's stdin into 600 files, never on
a command line. Before it changes anything it checks (`sudo ss -ltnp`) that 8444 and 8093 are free or held by
feeder-server itself, and stops with the holder's line otherwise; it ends with `OK: feeder-server listening on 8444 and
8093` (the `binary ..` line it printed first is the first 16 hex of the build's SHA-256). Not deployed yet
(2026-11-25: the home LAN was not reachable).

The app port 8093 is the next one after the LEAKCAM server's 8090-8092 (the server, its leak judge, its change
service), so the two servers can share a machine.

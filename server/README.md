# Feeder server

The cat-feeder's server (SOFTWARE.md "Server", "Check-in and OTA of the main firmware"), copied from the LEAKCAM
server's presence part on 2026-11-25 (k230d-hw/LEAKCAM/server) without the leak check, pictures, video, focus,
thresholds and change net, plus the feeding driven by the server (DESIGN.md 11, feed.go) with LEAKCAM's push alarm
(fcm.go). Go, standard library only (`go vet ./... && go test -race ./...`).

- **Boards** (mTLS, port 8444, LAN only, mtls.go): the check-in, feeding reports, crash records, the main firmware's image. Only a certificate of
  the feeder's CA (tools/pki/feeder_pki.py); a board's certificate (CN = its device ID) speaks only for that ID (403
  otherwise); the image goes to any board's certificate.
- **App**: with `FEEDER_DOMAIN` on its own TLS port 8445 as `https://<name>/` (the router forwards internet 443 to it;
  Public name below), else plain HTTP on 8093, LAN only: presence, the pairing PIN, users, intervals, Wi-Fi change, crashes, the
  feeding schedule, Feed again, All clear, the phones' FCM tokens.
- Every answer carries `X-Time: <unix s>` (the boards' wall clock, no NTP).
- Device ID: the BL616's factory MAC, 12 upper-case hex digits; phone ID: its Android ID, 16 lower-case hex digits.
- In memory only: a waiting Wi-Fi change (it holds the password). On disk, kept across a restart (`FEEDER_STATE`,
  state.go): open alarms, orders not yet handed over, intervals, last check-ins, the silence watch. Also on disk: the users (`FEEDER_PHONES`), the crash records (`FEEDER_CRASHES`), every
  check-in's metrics (`FEEDER_METRICS`), the schedules (`FEEDER_SCHEDULE`), every feeding report (`FEEDER_FEEDS`), the
  FCM tokens (`FEEDER_TOKENS`).

## Routes

Port 8093 below = the app's side: with `FEEDER_DOMAIN` the same routes on 8445 under the public name (Public name),
and in plain HTTP without a phone key on the bench's test port `FEEDER_TEST_ADDR` (deploy.sh: 8094, LAN only: the
router forwards only 443; the test runner and the tools use it, user 2026-12-13).

| Port | Request | Answer |
|---|---|---|
| 8093 | `GET /` | `"ok"` |
| 8444 | `POST /v1/poll?id=<id>`, form `ssid=<ssid>&<image>=<version>&main=<slot 0's version or none>&bat=<mV>&chg=0\|1` + the metrics (`tdie vdd up boots rst crash free minfree blocks rssi ch scan join dhcp fails sw usbw hbnw wchg`, and when found `fpoff fpoffpc fpofft`; others dropped); `<image>` is `setup` or `main` (for the main firmware both fields are `main=`, the same version) | `{"checkin":<s>,"feed":<s from now, -1 none>,"servings":<1, 0 with no feeding>,"portion":1\|2,"alarm":1\|0,"ack":<the newest feeding number stored>}` and `"order":<n>` while an app order waits (Feeding below; `alarm` 1 while the device's alarm is open: the board beeps); the test orders `"hold","holds","hseq"` (hold.go) and `"home","mseq","pass","rate"` (home.go) while one waits; `"wifi":{"ssid":..,"psk":..}` once when a Wi-Fi change waits; `"main":"<v>","main_sha":"<64 hex>","main_size":<bytes>` when the published main firmware's version differs from the form's `main` (below). `410 Gone` when the board's last phone left: back to setup. After a failed Wi-Fi change (`wchg` not 0x04) `checkin` is at most 300 s for 24 h; while an alarm is open the alarm's back-off |
| 8444 | `POST /v1/devices/<id>/feed`, form `result=ok\|short\|stall\|home\|empty\|nofood\|reset&servings=<n>&steps=<n>&fill_before=<n>&fill_after=<n>&at=<unix s>`, optional `home_err=<steps>` (the home found at the end against the step count) and `bat_min=<mV>` (the lowest battery reading during the moves), `open_ms=<ms>` (the upper disc's open time after its first granule; near 20000 the cap fully open may have ended it; since 2026-12-04; one value per fill round, `a,b,c`, from boards before 2026-12-11, still accepted; their `topups=<n>` is ignored since the top-ups went), `tries=<n>` (1 + the extra attempts to get the discs home: the longer search for the magnet, each back-off with a full homing, each reopen of a jammed close; since 2026-12-07), `how=<push>,<saw>,<backoff>,<reopen>,<freed by push>,<by saw>,<by backoff>,<by reopen>` (those attempts by kind and the jams each kind ended; sent with more than one try) and `jam_at=<steps>` (where the closing disc was held, steps from home, negative = still open: the board's estimate from the stroke that freed it; both since 2026-12-13, stored as `how` {..} and `jam_at`), + the metrics and `bat` / `chg`, stored with the report and not part of its identity (a resend is kept once) (every feeding, success or failure; `at` when it ran: an offline record arrives late; integers -1 and up) | a check-in answer `{"checkin","feed","servings","alarm"}` (no Wi-Fi change or OTA offer) once stored (synced, `FEEDER_FEEDS`); 400 for an unknown result, a missing field or `at` over 5 min ahead; 410 no user; a resend of the same report is stored and pushed once |
| 8444 | `POST /v1/devices/<id>/crash`, form `image ver n k t m cup c pc v ra sp st bt` (LEAKCAM's api.c crash form; `cup` = the uptime at the crash in ms, `up` alone from a firmware before 2026-11-26) + the metrics and `bat` / `chg` of the moment it is sent, stored with the record | `{"kept":true}` once stored (synced); a resend of the same record is kept once |
| 8444 | `GET /v1/images/bl616_main` | the published `bl616_main.bin` (any board's certificate; Range requests work; sent in TLS records of 2048 B at most, `RecordMax`: the boards' receive buffer is 4096 B); 404 when there is none with a `feeder-build main` tag |
| 8093 | `GET /v1/devices/<id>` | `{"id","online","last_seen_s","next_checkin","ssid","phones","battery_mv","charging","metrics","intervals":{"checkin"},"wifi_change","pending","next_feed","last_feed","alarm","state","actions","offline_since","unconfirmed_feed","missed_feeds","battery_low","mechanical"}`: `state` / `actions` the app's card and buttons (main.go deviceState); `online` false after three missed check-ins (by the interval its last answer gave it); `next_checkin` unix s, 0 never seen or sent back to setup; `wifi_change` `pending` / `delivered` / `saved` / `failed`; `pending` what waits for its check-ins: the Wi-Fi change not yet answered (`kind` `wifi`, `state` `waiting` / `sent`), a feeding asked from the app and not yet handed over (`kind` `feed`, `state` `waiting`); `next_feed` the next scheduled feeding (unix s, rounded up to the minute's start it is planned for, 0 none); `last_feed` the latest report by when it ran (`result servings steps fill_before fill_after at received`), null none; `alarm` `{"open":true,"reason":<result or noreport>,"since":<unix s it ran>}` or `{"open":false}`; `offline_since` its last contact once a check-in is overdue (unix s, 0 none); `unconfirmed_feed` the planned feeding whose report never came (unix s, 0 none); `missed_feeds` the feedings in a row not given (failed or never reported), 0 after an OK one; `battery_low` the battery at or under `BatLowMV` on the cell |
| 8093 | `GET /v1/devices/<id>/pin?phone=<phone>` | `{"pin":"<6 digits>"}`: HMAC-SHA256 of the 6 ID bytes under `FEEDER_PIN_KEY`, first 4 bytes big-endian mod 10^6 (ble_pairing.c); the phone becomes a user of the board. 503 without a key |
| 8093 (test only; used on the test port 8094) | `PUT /v1/devices/<id>/hold` `{"ms":..,"n":..}`, `GET /v1/devices/<id>/hold` | test only (hold.go, bugs/bug-001): n x `motor hold` of ms each handed over at the board's next check-in (answer fields `hold`, `holds`, `hseq`); `GET` the order waiting and the results (`bat0`, `bat_avg`, `bat_min`, `done`); in memory only |
| 8093 (test only; used on the test port 8094) | `PUT /v1/devices/<id>/home` `{"n":1-5,"pass":bool,"rate":60-600}`, `GET /v1/devices/<id>/home` | test only (home.go): a homing order handed over at the board's next check-in (answer fields `home`, `mseq`, `pass`, `rate`), no feeding. With `pass` each run is the one-pass homing at `rate`, the return home and the park. `GET` gives the open order and the results `{"seq","at","runs","found","pos","offsets"}`, `offsets` per run `<count off at the edge>:<the return's home_err>` |
| 8093 | `PUT /v1/devices/<id>/intervals` `{"checkin":<s>}` (5-3600, 0 = the default `FEEDER_CHECKIN_S`) | the board's intervals now; its next check-in's answer carries them |
| 8093 | `PUT /v1/devices/<id>/wifi` `{"ssid":<1-32 bytes>,"psk":<none or 1-63 bytes>}` | `{"pending":true,"at":<next check-in, unix s>}`; handed over at the next check-in, the passphrase forgotten once delivered; the board reports the result as `wchg` |
| 8093 | `GET /v1/devices/<id>/crashes` | the board's crash records |
| 8093 | `DELETE /v1/devices/<id>` | `{"phones":0}`: off every phone's list, 410 at the board's next check-in (back to setup); 404 when not on the list |
| 8093 | `GET /v1/devices` | every board on this server with a user, each as `GET /v1/devices/<id>`: every allowed phone sees them all (user 2026-12-04; one server and domain per home) |
| 8093 | `PUT /v1/devices/<id>/schedule` `{"times":[{"at":"HH:MM","on":true\|false,"portion":"small\|big"} x 4],"zone":"<IANA zone>"}` (portion per time, absent: big; stored as small or big; exactly four distinct times, an off one keeps its value; any order; the zone must load, e.g. `Europe/Riga`) | the schedule as stored, sorted by time; kept in `FEEDER_SCHEDULE`; the board's next answer carries the next "on" time. `GET` the same path: the schedule, 404 none (the app writes the default at the setup's Done) |
| 8093 | `POST /v1/devices/<id>/feed-again` | the app's Feed now (`?portion=small\|big`, told as the answer's `portion` with the order; since 2026-12-04) and the alarm panel's Feed again (the default, big). **Since 2026-11-27: the order is state, kept and told in every answer (`"feed":0`, `"order":<unix s of the order>`) until the board's feeding report carries `order=<n>` back (a board without it: a feeding made after the order); accepting it closes the open alarm at once (not a battery shutdown), the pending list shows it `waiting` then `sent`.** `{"within_s","at"}`; the next answer to the board (check-in or feeding report) says `"feed":0` once, until then it is in `pending` (`kind` `feed`); **409 after a failed feeding while the battery is under 3600 mV at rest** (`FEEDER_RETRY_MIN_MV`, user 2026-12-24); counts as a request: an open alarm's 15 s pace again |
| 8093 | `GET /v1/devices/<id>/feeds?n=<1-100, default 30>` | the device's latest feeding reports as the board sent them, the newest first by when the feeding ran (the app's History screen) |
| 8093 | `POST /v1/devices/<id>/clear` | `{"cleared":<an alarm was open>}`: All clear, the normal check-in again |
| 8093 | `PUT /v1/phones/<phone>/token` `{"token":<FCM token>}` | `{"kept":true}`; kept in `FEEDER_TOKENS`; a token FCM answers 404 (not registered) is forgotten at that push, the app sends a new one at its next start |
| 8093 | `GET /app`, `GET /app/feeder.apk`, `GET /v1/app` | the app shared from here (app.go): a download page, the APK, `{"version_code","version_name","sha256","url"}`; 404 none published; open without sign-in; all three `Cache-Control: no-store` (a phone's Chrome showed a kept 1.0.0 page, 2026-12-04); a browser at `GET /` is sent to `/app`, anything else gets `"ok"` |

Not here (LEAKCAM's, removed): the leak check and its test answer, thresholds, ignored cameras, capture, photos,
media, video, live, focus, the change net and judge, models, the K230 image, the BLE wake (LEAKCAM dropped it
2026-11-07; `TestRemovedRoutes`).

## Feeding (DESIGN.md 11, feed.go)

- **The next feeding** in every answer to the board: the schedule's next "on" time after now, worked out in the
  schedule's zone (today's, else tomorrow's; a day across a summer-time change is 23 or 25 hours), in seconds from now,
  one serving, `"portion"` that time's size (1 small, 2 big; Feed again: 2); `"feed":-1`, `"servings":0` with no schedule or all four off. A Feed again waiting comes first, once:
  `"feed":0`. The zones are built into the binary (`time/tzdata`).
- **Every feeding ends with `POST .../feed`**, its answer a check-in answer. The newest feeding (by `at`) decides the
  alarm: a failure (`stall`, `home`, `empty`, `nofood`, `short`: fed less than the portion) opens it, `ok`
  closes it (`over`, fed more than the portion, 2026-12-04, was dropped 2026-12-05 and is refused); an older report arriving
  late is only stored. A failure while one is open pushes nothing more.
- **The alarm:** at its opening one push to every phone of this server with a token (2026-12-04), and none at all
  for a board without a user, which is on no phone's list (2026-12-09: a bench board's alarms reached the phones): FCM HTTP v1, Android priority
  HIGH, data `{"type":"feed_failed","id":<device>,"reason":<result>,"at":<unix s it ran>}` (fcm.go, the service
  account's key in `FEEDER_FCM_CREDENTIALS`; without one the push is only logged). While it is open the answers'
  `checkin` follows LEAKCAM's back-off from its opening or the app's last Feed again: 15 s the first day, 60 s the
  second, 300 s the third, then the normal interval (never longer than the board's own). It ends with an OK feeding or
  All clear. Open alarms are kept across a restart (state.go).
- **Silence** (watch.go, every 30 s): the feeding the server last told a board (as a time) with no report for it 10 min
  later opens the alarm with reason `noreport` (the same `feed_failed` push and back-off); its report arriving later
  (a report run no earlier than 5 min before it) closes the alarm if `ok`, else the alarm keeps that report's reason
  (no second push). A feeding already due stays watched when a check-in comes before its report. A check-in overdue
  (the last contact, check-in or report, + the interval its answer gave, back-off included, + 2 min, and silent for
  an hour at least: `OfflineSilence`, since 2026-12-12) is one push
  `{"type":"offline","id","since":<unix s of the last contact>}`, once per silence; the next contact one
  `{"type":"online","id","since"}`. Not for a board sent back to setup (410) nor one never seen. Kept across a
  restart (state.go): no second `offline` for the same silence.
- **The failure cases (DESIGN.md 9.3):** every failed feeding is pushed, also with the alarm open (the alarm shows the
  newest); a silent board's feedings are watched by the schedule itself, each missed one pushed (`noreport`). The board
  never switches itself off for its battery (DESIGN.md 3.6, since 2026-12-09): a flat cell shows as `offline` and
  `noreport`. A check-in's battery at or under `BatLowMV` (3400 mV idle) on the cell, or a feeding's `bat_min` at or
  under `BatLoadLowMV` (3200 mV under load), pushes `{"type":"battery_low","id","mv"}` once, and again with every
  feeding report until the board is on USB power or reads 100 mV more; a notice only, never a lockout.
- **Mechanical notice** (feed.go homeUnseen, user 2026-12-28): an `ok` report with `home_err` 9999 (the return never
  saw the home magnet, only the full homing found it: the drive slips or is blocked) gives the state `mechanical`
  (`"mechanical":true`, Feed now still offered, no alarm) and pushes `{"type":"mechanical","id","at"}` with each such
  report; the next report with any other `home_err` ends it. Test: TestMechanicalNotice.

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
| `FEEDER_ADDR` | `:8093` | the app's plain HTTP; not opened with `FEEDER_DOMAIN` |
| `FEEDER_DOMAIN` | none | the public name `<name>.duckdns.org` (public.go): boards and app on one TLS port; none: app on plain 8093 |
| `FEEDER_DUCKDNS_TOKEN` | none | the DuckDNS account's token (`.secrets/duckdns_token`), needed with `FEEDER_DOMAIN`; never logged |
| `FEEDER_ACME_URL` | Let's Encrypt | the ACME directory; `https://acme-staging-v02.api.letsencrypt.org/directory` for a trial |
| `FEEDER_ACME_EMAIL` | none | Let's Encrypt's contact for expiry notices (optional) |
| `FEEDER_ALLOWED` | `/home/pi/feeder-server/allowed_phones.txt` | the phones allowed on the app's side, one phone code per line (`7F3A-91C2-0B4D-E615`, dashes and case free), `#` comments; kept on the Pi only, edited there (read again on a change); none: nobody |
| `FEEDER_NO_OFFER` | `/home/pi/feeder-server/no_offer.txt` | device IDs, one per line, never offered the published main firmware (a bench board keeps the build flashed over USB: `make usb-slot0`); no file: every board is offered |
| `FEEDER_APP` | `/home/pi/feeder-server/app` | `feeder.apk` + `app.json`, the app shared from here (app.go, android/publish.sh) |
| `FEEDER_ACME_DIR` | `/home/pi/feeder-server/acme` | the ACME account key, `cert.pem`, `key.pem` (600), made by the server |
| `FEEDER_DEV_ADDR` | `:8444` | the boards' mTLS (LAN only, in both modes) |
| `FEEDER_PUBLIC_ADDR` | `:8445` | with `FEEDER_DOMAIN`: the app's TLS port (the router forwards internet 443 here) |
| `FEEDER_TEST_ADDR` | none | with `FEEDER_DOMAIN`: the bench's test port, the app's routes in plain HTTP without a phone key (deploy.sh sets `:8094`, LAN only) |
| `FEEDER_TLS` | `/home/pi/feeder-server/tls` | `ca.crt`, `server.crt`, `server.key` (missing: the server stops) |
| `FEEDER_IMAGES` | `/home/pi/feeder-server/images` | `bl616_main.bin` |
| `FEEDER_PHONES` | `/home/pi/feeder-server/phones.json` | the users |
| `FEEDER_CRASHES` | `/home/pi/feeder-server/crashes.jsonl` | the crash records |
| `FEEDER_METRICS` | `/home/pi/feeder-server/metrics.jsonl` | every check-in: device, time, image, version, main, battery, metrics |
| `FEEDER_CHECKIN_S` | 3600 | the default check-in interval (the bench deploy sets 60) |
| `FEEDER_BAT_LOW_MV` | 3400 | the battery at or under this idle on the cell (a check-in's `bat`) is "low" (DESIGN.md 3.6) |
| `FEEDER_RETRY_MIN_MV` | 3600 | after a failed feeding, the battery at rest (a check-in's `bat`, on USB less the 200 mV the charger lifts it, so 3800, battery.go) before Feed again / Feed now is taken; under it 409, no `feed` in `actions` and `retry_min_mv` = the mark (else 0; the app greys the button and says so) with `battery_rest_mv`, an order still open dropped |
| `FEEDER_BAT_LOAD_LOW_MV` | 3200 | the same for a feeding's lowest reading in the motor's moves (`bat_min`, not on USB power); a feeding stuck (`stall`, `home`, `reset`) while low opens the alarm `stuck_battery` (pushed as such at once) |
| `FEEDER_STATE` | `/home/pi/feeder-server/state.json` | what a restart must keep: alarms, open orders, intervals, last check-ins, the silence watch (state.go); rewritten within 1 s of a change and at a stop (SIGTERM) |
| `FEEDER_WATCH_S`, `FEEDER_NOREPORT_AFTER_S`, `FEEDER_OFFLINE_AFTER_S`, `FEEDER_OFFLINE_SILENCE_S` | 30, 600, 120, 3600 | the silence watch's times; shortened only for a test server (tests/test132, test134) |
| `FEEDER_SCHEDULE` | `/home/pi/feeder-server/schedule.json` | per device its feedings |
| `FEEDER_FEEDS` | `/home/pi/feeder-server/feeds.jsonl` | every feeding report |
| `FEEDER_RESTARTS` | `/home/pi/feeder-server/restarts.jsonl` | every restart on a flat battery (battery.go; `battery_restarts`, `last_battery_restart` in `GET /v1/devices/<id>`) |
| `FEEDER_TOKENS` | `/home/pi/feeder-server/tokens.json` | per phone its FCM token |
| `FEEDER_FCM_CREDENTIALS` | `/home/pi/feeder-server/fcm.json` | the Firebase service account's key (deploy.sh copies `.secrets/fcm.json` when there is one); none: pushes only logged |
| `FEEDER_PIN_KEY` | none | the pairing key, 64 hex digits (`.secrets/feeder_pairing_secret`); without it the PIN route answers 503 |

## Public name (public.go, user 2026-12-04)

With `FEEDER_DOMAIN=<name>.duckdns.org` and `FEEDER_DUCKDNS_TOKEN` the server does by itself:

- **DuckDNS:** the name set to the home line's address now and every 5 min (DuckDNS takes the address the request
  comes from), so a dynamic IP is followed within 5 min (+ DuckDNS's 60 s TTL). Logged at the start and on a change.
- **Let's Encrypt:** a certificate for the name by DNS-01 through DuckDNS's TXT record (no port 80 / 443 needed): at
  the start when none is stored, renewed with 30 days left (checked every 12 h), a failure tried again after 1 h; the
  new one served at once, no restart. The TXT record checked at ns1.duckdns.org before Let's Encrypt is asked, cleared
  after.
- **Two TLS ports, no plain one** (user 2026-12-04: "i need only tls", then "two different ports one for private
  mtls and another for public"): the app on `FEEDER_PUBLIC_ADDR` (8445, servePublic) with the Let's Encrypt
  certificate (no handshake until the first one is there), the boards on their mTLS port 8444 as without a domain.
  Only the app's port is forwarded: the boards' side is not reachable from the internet (a board uses the address
  it was set up with, the app's `BOARD_SERVER`: the Pi's LAN address 192.168.1.159:8444; DESIGN.md 5.1).

- **Phone keys (auth.go, user 2026-12-04: authentication built into the app, no Google):** each phone's app makes its
  own key pair in the Android Keystore and shows a self-signed client certificate on the app's side (asked for, not
  required: a browser still gets the download page). Its code = the first 8 bytes of SHA-256 over the public key,
  shown by the app as `7F3A-91C2-0B4D-E615`. Only codes in `FEEDER_ALLOWED` get in (reads and writes alike): no key
  401, a phone not listed 403 with its code in the answer and in the log (`auth: phone ... not allowed`), to copy into
  the list. Open without a key: `GET /`, `/app`, `/app/feeder.apk`, `/v1/app` (app.go). The bench's plain HTTP port
  has none of this.

The home router (OpenWrt) forwards internet TCP 443 to the Pi's 8445, with NAT loopback, so a phone at home reaches the
public name too; the Pi has a fixed lease (.159). Tests: public_test.go (the DuckDNS update with a stand-in, the renewal
rule, the app's port before and with a certificate), auth_test.go (phone keys through the real port); the real
DuckDNS + Let's Encrypt run needs the token (first with `FEEDER_ACME_URL` = the staging directory; done 2026-12-04).

## Deploy

On the Raspberry Pi (vhome, pi@192.168.1.159, aarch64; it also runs the watermeter service) as the systemd unit
`feeder-server` (feeder-server.service, user pi), everything in `/home/pi/feeder-server`:

```
server/deploy.sh [check-in seconds]   # vet, test, build for linux/arm64, copy, (re)start; FEEDER_CHECKIN_S default 60
```

It needs `.secrets/pki/{ca.crt,server.crt,server.key}` (tools/pki/feeder_pki.py `ca`, `server`) and
`.secrets/feeder_pairing_secret` (64 hex digits); for the public name also `.secrets/feeder_domain` and
`.secrets/duckdns_token` (`FEEDER_ACME_URL` from the shell passes through). The env file and `tls/server.key` go over ssh's stdin into 600 files, never on
a command line. Before it changes anything it checks (`sudo ss -ltnp`) that 8444, 8445, 8093 and 8094 are free or held by
feeder-server itself, and stops with the holder's line otherwise; it ends with `OK: feeder-server listening on 8444 and
8093` (with the public name: `8444 (boards, mTLS) and 8445 (app, TLS)`; the `binary ..` line it printed first is the first
16 hex of the build's SHA-256). Deployed and running there; the public name's ports as in "Public name" above.

The app port 8093 is the next one after the LEAKCAM server's 8090-8092 (the server, its leak judge, its change
service), so the two servers can share a machine.

## The held check-in (longpoll.go)

`POST /v1/poll?id=<id>&wait=<s>` (a board on USB power; DESIGN.md 6.2): an answer with nothing new for the board is
held up to `wait` s (50 at most, the answer's `"wait"`), ended at once by anything to tell, then made again whole.
Without `wait=` nothing is held.

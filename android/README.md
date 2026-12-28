# Feeder (Android)

The phone app of the cat feeder: puts the home Wi-Fi on a new Feeder over the USB cable or BLE, lists this phone's
Feeders as the server sees them, sets a Feeder's four feeding times, changes its Wi-Fi through the server, removes a
Feeder from the phone, and rings the failed-feeding alarm. Copied from LEAKCAM's
setup app (k230d-hw/LEAKCAM/android) on 2026-11-25, the setup use case unchanged; the contract it follows is
[SOFTWARE.md](../SOFTWARE.md). Screen by screen and message by message: [APP.txt](APP.txt).

Package and applicationId `com.feeder.setup`, app name "Feeder". Android 8.0 (API 26) and later; the only library is
Firebase Cloud Messaging (the server's push). **The push needs the Firebase project's `app/google-services.json`**
(Firebase project cat-feeder-ace438, app `com.feeder.setup`; the file is not in git: download it from the Firebase console's
project settings). The google-services plugin is applied only when the file is there: a build without it runs, logs
"no Firebase in this build" and gets no push. The debug build's `TEST_ALERT` broadcast shows every kind without FCM.

## Screens

- **Feeders**: this phone's Feeders from the server, one radio each (serial · network, Wi-Fi and battery icons), the
  picked one's last check-in, last feed and next feed in the status block (three lines, the most important last),
  what waits for its next check-in under it. Action row: **Feed now** (asked first, Small or Big; one serving
  at its next check-in), **Schedule**, and **⋮ > History, Change Wi-Fi, Delete** (Delete confirmed). An empty list opens the setup
  screen. Back from Schedule, History and Change Wi-Fi returns here. The list is read again every 10 s, at once when
  the app comes back in front, and 1 s after a failed read ("Status unknown" only from the third failure in a row; a
  list never read shows a spinner, not the setup).
- **History**: the picked board's latest 30 feedings from the server, the newest first, one line each: when, and
  "Fed, big" (the size) or what failed (red), with ", 3 attempts" when the feeder needed more than one attempt to get
  its discs home; read again every 10 s, 3 s after a failed read.
- **Feeder setup**: new boards only (one set up from this phone is never listed); it keeps scanning BLE and watching
  the USB cable, the cable's board first, else the nearest new one is offered; a plug opens the app here; the Wi-Fi name and password, **Pair, check and save**; the board checks the network before it
  stores it; Done goes back to Feeders with the board picked. **⋮ > Save without checking** after a check that may
  have failed only where the board is now.
- **Feeding alarm** (`FeedAlarm`, `AlertActivity`; DESIGN.md 11): the server's `feed_failed` push is LEAKCAM's leak
  alert: full screen over the lock screen, no sound (user 2026-12-10), vibration repeating until **I see it**, through
  Do Not Disturb (channel `feed_alarm_silent`, `feed_alarm_silent_dnd` once DND access is granted). I see it opens Feeders with that feeder picked and its **alarm panel** on top (what failed
  and when, from the server's `alarm`): **Feed again**, **All clear**. Every permission is asked at the app's first
  start, in one request (Bluetooth and notifications together, then the full-screen and DND settings pages, once per
  install; user 2026-12-04), not only after a setup: a reinstall or a second phone sees its feeders from the server
  without one. With notifications off the Feeders status says so with a link.
- **The problem card** (DESIGN.md 9.3, tests/test130-133): on Feeders the picked feeder's problem in the red card:
  stuck (Retry, Dismiss, how to clean; stuck on a low battery: charge it, 2026-12-06), out of food (Feed now; told again at every feeding time), offline (Set up
  again: the setup screen with that board listed), battery low (how to charge). No "switched off" card since 2026-12-09: the board never
  switches itself off (DESIGN.md 3.6); a flat cell shows as offline. A feeder with a problem carries an alert icon in its row. The battery-low push is a normal notification.
- **Offline / online notices** (tests/test127): a normal high-priority notification (channel `presence`, no alarm
  screen) when the server says a feeder missed its check-in, taken away when it is back (user 2026-12-12).
- **Change Wi-Fi**: the picked board's network sent to the server, which hands it over at the board's next check-in.
- **Schedule** (`Schedule.kt`): the picked board's four feeding times, each a row with the time (the phone's time
  picker) and an on/off switch, Save; default 07:00, 12:00, 17:00, 22:00, all on, also written for a new board at
  setup Done when the server has none.

## What it sends over BLE

The setup firmware's provisioning service (`firmware/bl616_setup/ble_pairing.h`), LEAKCAM's protocol with the
Feeder's UUIDs, over an encrypted link (LE Secure Connections passkey entry, the PIN from the server, entered by the
app):

| Characteristic | UUID | Value |
|---|---|---|
| service | `4644a000-4645-4544-4552-000000000001` | |
| SSID | `...0002` | UTF-8, 1-32 bytes |
| passphrase | `...0003` | 1-63 bytes; not written for an open network |
| commit | `...0004` | `0x01` check then store, `0x02` store without checking; then the attempt id (LE32) |
| status | `...0005` | read/notify: state, detail (LE16), attempt id (LE32); `firmware/bl616_common/wifi_check_calc.h` |
| server address | `...0006` | `host:port` the board checks in at (`BuildConfig.BOARD_SERVER`, since 2026-12-15); a board without it keeps its built-in address |

The board advertises the service UUID, and in the scan response manufacturer data (company 0xFFFF) its device ID (6
bytes, the factory MAC), a flags byte (bit 0 network stored, bit 1 USB power) and the battery in 20 mV steps (0xFF
none). The app asks for an MTU of 247 first, pairs, subscribes to status, then writes SSID, passphrase, the server address and commit and
follows status (notified, and read once a second) to the end.

## Setup over the USB cable

DESIGN.md 3.4a, LEAKCAM's design: the phone (USB host) on the board's USB-C 1, which is the BL616's own USB device
`ffff:fee0` (serial = the device ID), two CDC ACM ports: port 0 the shell (never opened by the app), port 1 the setup
lines (`UsbLink.kt`; `res/xml/usb_device_filter.xml` makes the app the device's default handler, so a plug opens it
without a dialog). The lines, one per command: `ID` -> `ID <id> <stored> <mV> <USB power> setup|main`, `PIN <6
digits>` (the server's, as for BLE), `SSID <hex>`, `PSK <hex>`, `SERVER <hex>` (the boards' address of the server, `BuildConfig.BOARD_SERVER`, default
`192.168.1.159:8444`, `-PfeederBoardServer=<host:port>`; an older board's `ERR CMD` is skipped; over BLE it is
characteristic 6), `COMMIT <1|2> <attempt>`, each `OK` or `ERR ...`, and
`STATUS <state> <detail> <attempt>` lines with the BLE status states; a board answering `ID ... main` gets `PIN` and
`SETUP` first and comes back on the setup firmware. No pairing on the cable.

## Server routes used

`BuildConfig.SERVER`: debug builds `http://192.168.1.159:8093` (plain HTTP on the LAN; `res/xml/network_security_config.xml`
allows cleartext only to 192.168.1.159 and 127.0.0.1; `-PfeederServer=<url>` builds against another one), release
builds `https://chaplin-feeder.duckdns.org` (below).

| Route | When |
|---|---|
| `GET /v1/devices` | the Feeders list (every Feeder on the server, the same on every allowed phone), every 10 s on that screen (`id`, `online`, `last_seen_s`, `ssid`, `next_checkin`, `battery_mv`, `charging`, `pending`, `next_feed`, `last_feed`, `alarm`, `offline_since`, `missed_feeds`, `state`, `actions`: the card and the buttons follow the server's state and actions) |
| `GET /v1/devices/{id}/pin?phone={phone}` | before each pairing (also makes the phone the board's user) |
| `GET /v1/devices/{id}` | after a link lost post-commit: checked in on the new network = Done |
| `PUT /v1/devices/{id}/wifi` | Change Wi-Fi (`{"ssid","psk"}`; the answer's `at` = its next check-in) |
| `DELETE /v1/devices/{id}` | Delete (for every phone), and taking back the user entry of a setup that failed |
| `GET /v1/devices/{id}/schedule` | the Schedule screen, on opening and every 10 s while unchanged; setup Done (404: none stored) |
| `POST /v1/devices/{id}/feed-again` | Feed now (`?portion=small\|big`), and the alarm panel's Feed again (the default, big) (`{"within_s","at"}`) |
| `GET /v1/devices/{id}/feeds?n=30` | the History screen, on opening and every 10 s |
| `POST /v1/devices/{id}/clear` | the alarm panel's All clear |
| `PUT /v1/phones/{phone}/token` | the phone's FCM token, at every start and on a new one |
| `PUT /v1/devices/{id}/schedule` | Save (`{"times":[{"at":"HH:MM","on":bool,"portion":"small\|big"} x4],"zone":"<IANA zone>"}`), and the default at setup Done |
| `GET /v1/app` | every time the app comes to the front: a newer version offered (Update.kt) |

Push messages (FCM data, server/README.md): `feed_failed` `{id, reason, at}` (reason `stall`, `home`, `empty`,
`nofood`, `short`, `reset`, `stuck_battery`, `noreport`) -> the alarm (an `ok` feeding shows in the status line and the
history as fed, with its size: small / big from `servings`); `offline` / `online` `{id, since}`, `battery_low`
`{id, mv}` and `mechanical` `{id, at}` (served, the return never saw the home magnet) -> a notice.

`{phone}` is the Android ID; a debug build takes `settings put global feeder_phone_id <16 hex>` instead (a bench phone
acting as a phone with no boards). Debug builds only: `settings put global feeder_fast_timing 1` runs the periods 3x
faster, `feeder_quiet 1` posts the alarm without vibration (it has no sound anyway since 2026-12-10);
`adb shell am broadcast -a com.feeder.setup.TEST_ALERT -p com.feeder.setup --es type feed_failed --es id <id> --es
reason stall [--es at <unix s>]` (or `--es type offline|online --es since <unix s>`) shows it as the push would, and
`com.feeder.setup.TEST_ACK` clears every notification of the app and closes the alarm screen (tests/test125, test127,
as LEAKCAM's test133).

`adb shell am broadcast -a com.feeder.setup.TEST_PLUG -p com.feeder.setup [--es id <12 hex>]` (debug builds) plugs a
simulated Feeder into the cable (FakeBoard.kt: a new board on its setup firmware whose Wi-Fi check passes; default ID
02AB12CD34EF); `com.feeder.setup.TEST_UNPLUG` pulls it. At the check's internet step it logs `FeederFake: checkin <ID>
ssid=<name>` (never the password), so the board's check-in can be made at a mock server by hand (no script in tools/
does it), as the real check's API step does. `--es fail wrong_password|not_found|no_address|no_internet|no_api` makes its check fail at
that step with the board's failure state (no check-in); a resend with another password passes. For walking the USB
setup without a free board (no test script uses it; the release build has none of it: R8 drops it); it never
talks to a server, so the PIN fetch and the list need one (the Pi, or a local server through
`adb reverse tcp:8093 tcp:8093` with a build made with `-PfeederServer=http://127.0.0.1:8093`).

## Building

```bash
./gradlew assembleDebug                 # app/build/outputs/apk/debug/app-debug.apk
./gradlew testDebugUnitTest             # JVM unit tests: src/test/.../ScheduleTest.kt
```

The APK is signed with the debug key. The SDK needs `platforms;android-35` and `build-tools;35.0.0`, and
`local.properties` with `sdk.dir=<sdk path>` (not in git).

**On an aarch64 Linux host** Google publishes `aapt2` for x86-64 only: it runs under qemu-user with an x86-64 sysroot
(the wrapper in `~/.local/opt/aapt2-x86/aapt2`; how to make it: LEAKCAM's android/README.md, "Building"):

```bash
./gradlew assembleDebug assembleDebugAndroidTest -Pandroid.aapt2FromMavenOverride=$HOME/.local/opt/aapt2-x86/aapt2
```

## Release, sharing and sign-in (user 2026-12-04)

- **Release build** (`./gradlew assembleRelease`): signed with `.secrets/android-release.jks` (password in
  `.secrets/android-release.pass`, read by app/build.gradle.kts, never on a command line; **keep a copy of `.secrets`:
  without that key no update installs over the app**), R8-shrunk, talks only TLS to
  `https://chaplin-feeder.duckdns.org` (src/release/res/xml/network_security_config.xml: no plain HTTP), the
  bench's hooks out (the TEST_ALERT receiver is in src/debug/AndroidManifest.xml; TEST_PLUG and the fast timing act
  only in debug builds). Debug builds keep the bench's LAN server.
- **Sharing:** not in Google Play: Google's free limited-distribution developer account (up to 20 devices) and the
  APK from our server. `android/publish.sh` (raise `versionCode` / `versionName` first) builds, verifies the
  signature, refuses a version not above the published one and puts `feeder.apk` + `app.json` on the Pi
  (server/app.go). A phone opens `https://chaplin-feeder.duckdns.org/app`, taps Download, allows the browser to
  install apps once, taps Install. The app asks `/v1/app` every time it comes to the front (at most every 30 s) and
  offers a newer version until it is installed; Later hides it until the app is started anew (Update.kt).
- **Phone key (no Google sign-in; user 2026-12-04):** the server's app side lets in only phones on its list
  (server/auth.go, `~/feeder-server/allowed_phones.txt` on the Pi). The app makes its own key once in the Android
  Keystore (PhoneKey in Auth.kt; the private key never leaves it) and shows it as the TLS client certificate on
  every https request (Api.call). Refused (401 / 403): "This phone is not allowed yet" with the phone's code
  (`7F3A-91C2-0B4D-E615`) and "Send the code" (the phone's share sheet) for the owner, who adds the line on the Pi.
  A reinstall makes a new key, a new code.

## Test driver

`app/src/androidTest/java/com/feeder/setup/BleOp.kt` drives a board or the app from the phone for the test scripts,
one operation per `am instrument` call, the result as JSON in the status `result`; arguments with `-e key value` or
in a JSON file (`-e argsfile <path on the phone>`, so the Wi-Fi passphrase never reaches adbd's log):

```bash
adb shell am instrument -w -r -e op <op> [-e key value ...] com.feeder.setup.test/androidx.test.runner.AndroidJUnitRunner
```

| op | arguments | does |
|---|---|---|
| `scan` | `secs` | the first advertisement with the service UUID: name, address, rssi, ms |
| `unpair` | `address` | removes the phone's bond |
| `session` | `address`, `pair` (accept / cancel / skip), `pin`, `mtu`, `writes` (`ssid:hex,psk:hex,commit:hex`), `secs`, `drop_at` | a raw BLE session with the system pairing dialog; each write's status, then the STATUS notifications |
| `app` | `ssid`, `psk` (hex), `secs`, `anyway`, `hold` | the app as a user meets it: from the Feeders screen ☰ > Setup, waits for the board picked (the cable's first: tests/test104), types the network, Pair, check and save, every status text with its time; `anyway=1`: then ⋮ > Save without checking where offered; `hold`: seconds the screen is watched after |
| `delete` | `id` | on the Feeders screen: picks that board, ⋮ > Delete, confirms |
| `usb` | `count`, `secs` | the cable's setup port as the app opens it: `ID` sent `count` times; the first answer, answered / lost, round trip median / max ms (tests/test019) |
| `alarm` | `steps`, `id`, `secs` | the failed-feeding alarm (tests/test125): steps `ack` (waits for the full-screen alarm, taps I see it), `open` (the app on Feeders with `id` picked), `read`, `feed_again`, `all_clear` (the panel's button, until its answer); after each a snapshot: alarm screen, panel, its title and text, status text, ms |
| `schedule` | `id`, `steps` | the Schedule screen (tests/test123): opens it for that board (ms until the times are read), then each step of `steps`: `read`, `set:<row>=HH:MM` (the time picker's keyboard mode; a phone set to 12 h is refused), `flip:<row>`, `save`; after each a snapshot: rows (`at`, `on`), status text, Save enabled, screen |

`Screen.kt` dumps the view tree in at most 300 ms (base64 in the status `xml`), under its own runner so the app keeps
running:

```bash
adb shell am instrument -w -e class com.feeder.setup.Screen com.feeder.setup.test/com.feeder.setup.SelfRunner
```

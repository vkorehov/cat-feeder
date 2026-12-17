# test132: a feeder that stopped checking in - the notice, the card with how to set it up again

Status: **UI part pass 2026-11-27 (14 of 14 checks; it found the "back online" notice taken away with the "offline" one, fixed); end to end not run: a feeder silent for 2 min needs the router's Wi-Fi changed by hand (no console way to break the network of both firmwares)** (written 2026-11-26). Whole product flow, in two parts: the app's screens with a fake board
(`run.py`), and end to end on the real feeder (by hand; parts of the firmware are not built yet, named under Needs).

DESIGN.md 9.3 case 3 (user, 2026-11-26: "Lost presence of device. instruction how to re-setup device, setup button
on BLE or usb plug"). A check-in overdue by 2 min is the notice "Feeder <id> is offline" (a normal notification: the
feeder may only be out of Wi-Fi and feeds by itself every 7 h); a feeding it then does not report is the alarm. On
Feeders the card "Feeder offline" says since when, what to check, and **Set up again** opens the setup screen, which
then lists this board although it is one of this phone's (near it over Bluetooth, or on the USB cable).

## Setup

**UI part** (`run.py`, no board): the bench phone on adb, the debug app as a throwaway phone (`feeder_phone_id`), a
fake board that exists only as its calls to the server with a test certificate (tools/test-runner/appui.py). The
server's push is the bench's broadcast `com.feeder.setup.TEST_ALERT` (the Pi's server has its Firebase key since 2026-12-02; the UI part keeps the broadcast); the alarm is
quiet (`feeder_quiet`). The server: the Pi's, or one on this machine through `adb reverse`
(`FEEDER_LOCAL_SERVER=8093,8444`, the app built with `-PfeederServer=http://127.0.0.1:8093`); the local server with short watch times (`FEEDER_OFFLINE_AFTER_S=6 FEEDER_OFFLINE_SILENCE_S=6 FEEDER_WATCH_S=2`; the product waits an hour of silence since 2026-12-12), the board's check-in interval 10 s.

**End-to-end part** (by hand and console, the real feeder): the assembled feeder on its main firmware, set up from
this phone, the server on the Pi with the Firebase key (the real push), the phone locked on the table. The router's Wi-Fi name to change.

## Needs

App: the card, Set up again (the setup list allowing that board). Server: `offline_since`, the watch's test times.
End to end: the main firmware's switch to setup after an hour of failed contacts, three at least (built; 3 alone
until 2026-12-12), the setup firmware's check-ins at the server's interval on the cell too (since 2026-12-12), the 7 h
fallback feeding.

## Steps

UI part (`run.py`):

1. **Online:** the fake board checks in every few seconds: no card.
2. **Silent:** the check-ins stop: within the watch's time the server has `offline_since`; the card "Feeder offline -
   <id>": "No check-in since HH:MM ... one serving every 7 hours", the three steps, Set up again only; the row red,
   the alert icon; the status's "Last check-in" names the same time.
3. **The notice:** the `offline` push: a notification "Feeder <id> is offline", no alarm screen.
4. **Set up again:** opens Feeder setup (the Bluetooth scan on), with this board allowed in its list.
5. **Back:** one check-in: the card goes; the `online` push takes the offline notice away and shows nothing (since
   2026-12-12, user: the alert clears by itself; an "is back online" notice replaced it before).

End to end (the real feeder):

6. **The router's Wi-Fi renamed:** after an hour of failed check-ins (three at least) the board is on its setup
   firmware (BLE advertising), which keeps checking in at the server's interval; the phone gets the offline notice
   an hour after the last check-in. The old name back: the setup firmware's next check-in switches to main, the
   notice goes by itself.
7. **Set up again over Bluetooth:** the phone near the feeder, Set up again: the board is listed, the new network
   typed, Pair, check and save: Done, the card gone, the offline notice gone.
8. **Set up again over the cable:** the same with the feeder plugged into the phone: the plug opens the setup screen
   by itself, the board is the list's first row.
9. **A feeding while offline:** the scheduled time passes: the alarm (reason `noreport`), the card names the feeding
   not confirmed and offers Dismiss.

## Pass

A silent feeder is told once as a notice and shown as a card with the way back; Set up again reaches the setup with the board listed, over Bluetooth and over the cable; it clears by itself when the board checks in.

## Result

UI part (`run.py`): **14/14 checks pass**, 2026-11-27, the bench phone SM-G715FN, the debug app built for a server on this machine (`FEEDER_LOCAL_SERVER=8093,8444`, short watch times), a fake board; the push as the bench's broadcast, the alarm quiet. It found the "back online" notice taken away with the "offline" one (fixed 2026-11-27); since 2026-12-12 the `online` push only takes the offline notice away (step 5) and the product's offline notice waits an hour of silence: run.py has not run since those changes.

End to end: not run: a feeder silent for an hour needs the router's Wi-Fi changed by hand (no console way to break the network of both firmwares; `wifi off` is the main firmware's alone, tests/test127).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | n/a: app only, no board | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: app only, no board | floor image | what this test's part adds to the boot |
| Test run time | 141 s automated (run.py, 2026-11-26), no setup | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step (s) | Set up again 4.2 s; app -> Feeders 1.5 s, offline -> card 3.5 s, Set up again 4.2 s, check-in -> card gone 3.2 s (2026-11-26) | 15 s | every step a person waits for |
| App memory (PSS) start / end | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | n/a: app only, no board | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | n/a: app only, no board | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: app only, no board | - | per feeding for the motor |
| Per day | n/a: app only, no board | - | n per day |
| Temperature BL616 die (start / peak / end) | n/a: app only, no board | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: app only, no board | no leak, no TCP left | BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles |
| Image (sizes) | n/a: app only, no board | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | n/a: app only, no board | fastest that works (rule) |  |
| Features over the minimal image | n/a: app only, no board | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: app only, no board.

## Battery energy

n/a: app only, no board.

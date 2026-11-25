# test106: the app's screens, status block and pending list

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test135, adapted to the feeder.

android/APP.txt: the screens Feeders / Feeder setup / Change Wi-Fi / Schedule, the three-lines menu, the action row + status block, the next check-in in every status, the server's pending list, Setup for new devices only, the last board deleted -> Setup. LEAKCAM's photo, video, leak alert and media links are not on the feeder.

## Setup

The bench phone on adb (tools/test-runner/phone.py, skill android-bench-phone), the debug app com.feeder.setup and its androidTest driver installed by `ready()` (android/: `./gradlew assembleDebug assembleDebugAndroidTest`). The feeder server on the Pi. The app runs as a throwaway phone (debug `feeder_phone_id`) with a fake board, so the person's list is never touched; the real board only for "Setup skips a known board".

## Needs (build features and dependencies)

App: MainActivity (screens, status block, pending, Change Wi-Fi, Delete), the Schedule screen (DESIGN.md 9.1), Screen.kt. Server: pending, next_checkin, the Wi-Fi change.

## Steps

1. **No boards -> Setup at once:** title "Feeder setup", the spinner line "Looking for Feeders nearby…", blank fields, the scan on; the menu holds only Setup.
2. **A board -> Feeders:** title, the row "serial · SSID", the status text with "next check-in"; no scan; the menu holds Feeders and Setup.
3. **Setup skips a known board** (conclusive when step 1 saw it advertise, within 8 s): not listed within 3x the
   time step 1 took to see it.
4. **Change Wi-Fi:** its own screen, no search, the SSID filled in, the password as dots; the same network without a password refused; a new one sent -> Feeders, the note with the next check-in.
5. **Pending:** the change listed, the action row unmoved; the next check-in delivers it.
6. **Schedule:** its own screen with the four default times (07:00, 12:00, 17:00, 22:00); in depth: test123.
9. **The last board deleted -> Setup.**
10. Restored in `finally`: the test's phone ID removed from the phone's settings, the fake board and the real one
    unregistered from it, the app stopped.

## Pass

Every check above; every user-facing step (screen opens, a send, a delete) under 15 s (`r.user_step`).

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Slowest user-facing step | **MISSING** | - | 15 s the most a person waits |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | n/a: no board | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | n/a: no board | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | n/a: the app only | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | n/a: the app only | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

n/a: no board

## Battery energy

n/a: an app test.

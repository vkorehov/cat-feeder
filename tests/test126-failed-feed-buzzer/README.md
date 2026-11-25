# test126: a failed feeding or empty hopper beeps and blinks at the feeder, each its own rhythm, every 5 minutes (whole product flow)

Status: **planned, not run** (written 2026-11-25).

DESIGN.md 11 (user, 2026-11-25: "on a failed feed we should not only send notifications but activate the buzzer every
5 minutes"): at a failed feeding the board sounds the piezo (BZ1 on IO22, ~4 kHz, 3 x 200 ms) at once and then every
5 min, besides the phone's alarm (test124 / test125). It stops at the first check-in answer with `"alarm":0` (All
clear, a successful Feed again, a later OK feeding at the server) or at its own next OK feeding; with the server
unreachable it keeps beeping until its own next OK feeding. On the cell each beep is an RTC wake from HBN.

## Setup

Main (feeding) firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with the
Feeder app (user of the board), USB-C 1 on the bench relay box, the cell fitted. Feeder on the bench, homed, food in the
hopper. A sound level meter app or the bench phone's microphone 30 cm from the feeder (`adb` records the level), or the
board's own log line `buzz: <pattern>` with its time. **The 5 min period shortened for the test** to 30 s with the
console override `beep period 30` (RAM only; step 7 checks the real 5 min). Check-in interval 20 s.

## Needs

Main firmware: the beep schedule (`beep` status, `beep period <s>` RAM-only override), `buzz <hz> <ms>` (test005), the
failure path of the feeding (test017), HBN with the RTC wake for the beeps (test122). Server: `"alarm":0|1` in every
answer to the board (DESIGN.md 11), All clear / Feed again (built). App: All clear / Feed again (built).

## Steps

1. **A failure beeps at once:** a stall (wooden stick in the lower opening, TODO.txt SAFETY) at a planned feeding:
   within 2 s of `feed: stall` the log shows `buzz:` and the microphone hears ~4 kHz 3 times; the phone's alarm too
   (test125).
2. **Again every period:** 4 more beeps at 30 s +- 2 s (the override), each with its log line; nothing between them.
3. **On the cell, asleep between beeps:** VBUS out (relay); the beeps keep their period through HBN (the console gone
   between them; heard by the microphone; `hbnw` grows by one per beep wake in the next check-in).
4. **All clear stops it:** All clear in the app -> the next check-in answer `"alarm":0` -> no beep after it (two
   periods of silence).
5. **A successful Feed again stops it:** a new stall; Feed again in the app with the stick removed -> the feeding OK ->
   the beeps stop at once (its own OK feeding), the server's answer `"alarm":0`.
6. **Server unreachable:** a stall with the server stopped: the beeps go on every period (no `"alarm":0` can come);
   refill / remove the stick; the next feeding (fallback or `feed` on the console) OK -> the beeps stop; the server
   back: the records arrive, its alarm closes.
7. **The real period:** reset (the override gone) after a stall: `beep` reports the next beep 300 s after the last
   +- 1 s.
8. **Out of food:** an `empty` failure beeps the same as a stall, and the red LED blinks (DESIGN.md 9.2); refilled +
   All clear: both stop.
8a. **Two rhythms** (DESIGN.md 9.2, user 2026-11-25: fast on failed, slow on empty): a stall: the log's `buzz:` 3 x
   200 ms and `led: fast` (100 / 150 ms); an `empty`: `buzz:` 1 x 800 ms and `led: slow` (200 / 1800 ms); both at
   once (empty hopper, then a stall at the next feeding): the failed rhythm wins. On USB the LED blinks all the time
   (the phone's camera at 60 fps, or the photodiode of the light meter app, counts the blink period); on the cell a
   10 s burst at each beep wake. Each rhythm stops with its state.
9. **No beep for a healthy board:** 15 min of OK feedings and check-ins: no `buzz:` line, silence on the microphone.
10. **Memory:** `mem` before and after 20 beep periods (awake on USB): no leak.

## Pass

A failed feeding beeps at once and every period until the alarm is closed or a feeding succeeds, also asleep on the
cell and with the server away; never a beep for a healthy board; the real period is 5 min.

## Result

Not run.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Failure -> first beep (s) | **MISSING** | 2 s |  |
| Beep period error (s, max) | **MISSING** | +- 2 s |  |
| All clear -> beeps stop (s) | **MISSING** | one check-in |  |
| LED period fast / slow (ms) | **MISSING** | 250 / 2000 ms |  |
| Beep charge per beep wake on the cell (mAh) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

**MISSING**: the BL616's start (reset -> shell: port gone, enumerated, shell) in this test, and this part's share.

## Battery energy

**MISSING**: current -> power -> energy per operation and per day (skill feeder-test-metrics 4).

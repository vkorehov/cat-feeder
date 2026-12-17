# test126: a failed feeding or empty hopper beeps and blinks at the feeder, each its own rhythm, every 5 minutes (whole product flow)

Status: **fail 2026-12-02 (run.py, 34 of 36); both failed checks changed in run.py / harness.py since, not run again** (written 2026-11-25).

DESIGN.md 11 (user, 2026-11-25: "on a failed feed we should not only send notifications but activate the buzzer every
5 minutes"): at a failed feeding the board sounds the piezo (BZ1 on IO22, ~4 kHz, 3 x 200 ms) at once and then every
5 min, besides the phone's alarm (test124 / test125). It stops at the first check-in answer with `"alarm":0` (All
clear, a successful Feed again, a later OK feeding at the server) or at its own next OK feeding; with the server
unreachable it keeps beeping until its own next OK feeding. On the cell each beep is an RTC wake from HBN.

## Setup

Main (feeding) firmware in slot 0, setup in slot 1, network stored, the server on the Pi, the bench phone with the
Feeder app (user of the board), USB-C 1 on the bench relay box, the cells fitted (step 3 runs on them). Feeder on the
bench; the feedings run on the **simulated chamber** (`feed sim`, `feed mode sim`: user 2026-11-27, the real granules
"at very end"): `feed sim 0` = nothing comes (`empty`), `feed sim 50 0` = nothing leaves (`nofood`, the failed rhythm
a stall has too). `run.py` homes first (`motor home`).

**No ears, no eyes** (`run.py`): the firmware prints every beep, `buzz: <n> x <ms> ms at 4000 Hz (a failed feeding |
out of granules)`, and every change of the LED's rhythm, `led: fast|slow|off` (beep.c); `beep` and `led` tell the
state. The console's lines are read with the host time each arrived. A microphone or a camera is not used (the sound
and the light themselves: tests/test005, test004).

**The 5 min period shortened for the test** to 5 s, the lowest the console override takes: `beep period 5` (RAM only;
step 7 checks the real 5 min). It applies from the next beep on; the next beep is due a period after the last one
*ended*, so beep to beep is the period + the beep's own 1 s (3 x 200 ms with two pauses; 0.8 s for the long one).
Part A (the board alone) runs with the check-in interval at 600 s: every answer of the server carries `"alarm":0`
while its own alarm is closed, which would close an alarm only the board knows (a console feeding is not reported).
Part B (the server and the app) with 20 s.

## Needs

Main firmware: the beep schedule (`beep` status, `beep period <s>` RAM-only override, the `buzz:` and `led:` lines),
`led` (state), `feed sim <rate> [out]` and `feed mode sim` (the simulated chamber), `presence` / `presence now`, HBN with
the RTC wake for the beeps (test122). The Pi's server stopped and started for step 6 (ssh). Server: `"alarm":0|1` in every
answer to the board (DESIGN.md 11), All clear / Feed again (built). App: the card's Dismiss (All clear) and Retry
(Feed again) (built). tools/test-runner: e2e.py's app and card helpers, cable.py's relay box.

## Steps

In `run.py`'s order: part A (the board alone) 9, 8, 8a, 2, 10, 6; part B (server and app) 1, 4, 3, 7, 5.

1. **A failure beeps at once:** a feeding ordered from the app (Feed now) on a chamber nothing leaves (`nofood`; a real
   stall with a stick in the lower opening: by hand, not in run.py): the `buzz: 3 x 200 ms` line within 2 s of the
   feeding's result line; the report `nofood`, the server's alarm open, the app's card Feeder stuck (the push itself:
   test125, test127). A check-in answer with the alarm open (`"alarm":1`) keeps it beeping.
2. **Again every period:** 8 more beeps, each a period after the last (5 s + the 1 s beep, +- 2 s), each with its log
   line; nothing between them.
3. **On the cell:** VBUS out (relay) right after a beep, with `beep period 30` set for the next one (longer than the
   LED's 10 s burst + the shortest HBN sleep). The beep due on the cell is made: after the plug `beep`'s "next in"
   gives its time, within the time on the cell and at its due time +- 4 s. The override is RAM only and every wake from
   HBN is a reset, so on the cell the period is the real 300 s after the first sleep: only that one beep can be
   checked on the short period. Asleep between: a check-in from the cell carries `hbnw` >= 1.
4. **All clear stops it:** Dismiss on the app's card -> the next check-in answer `"alarm":0` -> `beep` closed, no beep
   in two periods, the LED off.
5. **Retry stops it:** a second failure; Retry (Feed again) in the app with the chamber working: the server closes its
   alarm as soon as it takes the order (feed.go, user 2026-11-27), so the beeps stop with the check-in answer that
   tells the feeding (`beep: closed (the server's alarm 0)`), before the feeding runs; the feeding OK, the server's
   alarm closed, no beep after it.
6. **Server unreachable:** with the alarm open and the server stopped one contact fails (`presence`: missed 1 of 3):
   the alarm stays open and beeps on (no `"alarm":0` can come); the board's own next OK feeding (`feed sim 50` on the
   console) closes it at once (`beep: closed (an OK feeding)`), two periods of silence; the server back: the board
   checks in again. A console `feed` is not logged or reported (feed.c: only the server's and the fallback's feedings
   are): the late arrival of records is tests/test136's.
7. **The real period:** after a reset (`reboot`, the override gone) with the alarm open: `beep` reports period 300 s,
   no override, the alarm still open, and its "next in" counts down within 300 s of the last beep (two reads, +- 1 s).
8. **Out of food:** an `empty` feeding beeps at once, 1 x 800 ms, and again every period; `beep` open (out of
   granules). The app's Out of food card has no Dismiss (Feed now only): it ends with an OK feeding (step 6's) or the
   server's `"alarm":0`.
8a. **Two rhythms** (DESIGN.md 9.2, user 2026-11-25: fast on failed, slow on empty): `empty`: `buzz: 1 x 800 ms` and
   `led` slow (200 / 1800 ms); a failed feeding on top of it: `buzz: 3 x 200 ms` and `led` fast (100 / 150 ms): the
   failed rhythm wins. The console names the rhythm; the LED's times themselves are not read back (a camera at 60
   fps, tests/test004). On the cell the LED shows in the 10 s burst after each beep and as a flash at every other wake (since 2026-12-03;
   not observable there).
9. **No beep for a healthy board:** `beep` closed, the LED off, two check-ins: no `buzz:` line. (Every OK feeding of
   the run is watched the same way: no beep after `beep: closed`.)
10. **Memory:** `mem` after each of step 2's 8 beep periods (awake on USB): no leak (mem_leak.py).

## Pass

A failed feeding beeps at once and every period until the alarm is closed or a feeding succeeds, also asleep on the
cell and with the server away; never a beep for a healthy board; the real period is 5 min.

## Result

One run, 2026-12-02 (run.py, 500 s): 34 of 36. Every beep, period, All clear, Retry, server-away, real-period and
memory check passed (the figures in Metrics). The two failures were the checks, not the board: (1) the homing before
the test ended `home (short) at 374` (the rest position, off the magnet by design) and was taken as not found:
harness.py `Run.home()` accepts the short homing since; (2) step 8a's beep line came 0.07 s *before* the feeding's
result line (the beep task prints first) and was not counted: run.py's `first_beep()` takes the nearest beep either
side within the tolerance since 2026-12-04. Not run again since, nor since the 48.1 : 1 gears (2026-12-14).

Open: the LED's on / off times have no console read-back (the row below is n/a until a camera run); the sound level
is not measured here (tests/test005); a real stall and real granules by hand.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.97 / 7.97 s (median / max of 1); slowest: port gone 0.37 s, enumerated +3.46 s, shell +4.14 s (2026-12-02, run.py) | - | port gone / enumerated / shell; longest step |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 500 s automated (run.py, 2026-12-02), no setup | - |  |
| Speed against the top | failure -> the beep's line 0.07 s = 4 % of the 2 s budget (2026-12-02) | skill feeder-test-metrics 3 | % of the top |
| Failure -> first beep (s) | console feeding: the beep line -0.07 s from the result line; ordered feeding: the beep line -0.00 s from the result line (2026-12-02, run.py) | 2 s |  |
| Beep period error (s, max) | max 0.93 s over 8 periods of 5 s (`beep period 5`): beep to beep 5.07-6.01 s = the period + the 1 s beep (2026-12-02, run.py) | +- 2 s |  |
| All clear -> beeps stop (s) | 5.3 s from the tap on Dismiss, the check-in asked at once (`presence now`); else at its next check-in (2026-12-02, run.py) | one check-in |  |
| LED period fast / slow (ms) | n/a: the console names the rhythm (`led: fast`, `led: slow`: both seen where the checks say so) but has no read-back of the LED's on / off times (led_task: 100 / 250 ms and 200 / 2000 ms); by camera: tests/test004 | 250 / 2000 ms |  |
| Beep charge per beep wake on the cell (mAh) | n/a: not metered on this run (no meter on the hands-free bench) | - |  |
| Current idle / during (min / avg / peak) | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT min 4190 mV (`bat`), VDD min 3336 mV over 16 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | per feeding for the motor |
| Per day | n/a: not metered on this run (hands-free bench, no meter in USB-C 1 VBUS; a meter run: skill feeder-test-metrics 4) | - | n per day |
| Temperature BL616 die (start / peak / end) | BL616 die 28.6 / 40.7 / 37.0 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243400 / min 213680 / 243376 B, blocks 65 -> 66, deleted 0; no leak (mem_leak.py, 13 snapshots); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 5 network ops: none (2026-12-02) | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | fastest that works (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The main firmware's start, timed by the harness's `reboot` (Boot row: 7.97 s, 2026-12-02); step 7's reset is the same
start. On the cell each beep is an RTC wake from HBN, a reset (test122). This part's share: n/a until a BL616 floor
image exists.

## Battery energy

**MISSING**: current -> power -> energy per operation and per day (skill feeder-test-metrics 4).

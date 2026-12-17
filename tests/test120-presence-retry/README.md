# test120: the fallback feeding switch from setup (replaces LEAKCAM's 6 h retry)

Status: **pass 2026-12-03 (run.py, 43/43 checks, 298 s)** (written 2026-11-25): copied from LEAKCAM test125, adapted to the feeder.

DESIGN.md 11 (user 2026-11-25): LEAKCAM's 6 h presence retry is replaced by the 7 h fallback feeding: the setup firmware switches to the main firmware with reason `fallback` every FALLBACK_FEED_S (7 h, hardcoded; for the test a console override in RAM, e.g. `fallback period 60`), the main firmware homes, gives one serving, keeps an offline record and tries the server once: not answered -> back to setup at once (reason `lost`); answered -> it stays and sends the records. This test covers only the switch cycle and its timing; the feeding until out of granules is test128. `run.py` written 2026-12-02. **The motor moves:** the fallback run gives a real serving since 2026-11-27 (presence.c fallback_feed -> feeding()), here on the simulated chamber (`feed mode sim 50`: the beams faked, the discs turn; user 2026-11-27: real granules "at very end"), re-homed first (`motor home`). Two facts of the code the steps rest on: the override is RAM of the setup firmware and every switch is a reset, so it is set again in every cycle; and the setup firmware's check-in task takes a new period only at its next wake, so `switch_to_main now` follows each `fallback period <s>` (one check-in, failing with the server stopped). On USB power the setup firmware also checks in by itself at the server's interval: held at 3600 s for the run, or its own check-in would end setup before the fallback once the server is back.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC and left there for the whole test: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The setup firmware held without presence (the server stopped over ssh; the bench phone stays the board's user, so the answered try gets 200). The feeder assembled with a working cell fitted (the motor's current is the cell's, also on USB power), the hopper empty or not: the chamber is simulated. The bench phone on adb only for its phone id (no BLE in this test).

## Needs (build features and dependencies)

Setup firmware: the fallback timer and its `fallback period <s>` override (fallback.c), `switch_to_main` / `switch_to_main now`. Main firmware: the reason `fallback`, homing + one serving (test015/test124), the offline record in the feeding log (`feedlog`, the last 4 kept: FEEDLOG_N), one server try, `lost`; `feed mode`, `motor home`, `hall`, `presence` / `presence now`, `switch_to_setup lost`. Both: `fallback`, `metrics` (sw: the slot switches counted), `mem`, `slot`, `reboot`. Server: `PUT /v1/devices/<id>/intervals`, `GET /v1/devices/<id>/feeds`, stopped and started over ssh.

## Steps

0. **Start:** this phone the board's user, the main firmware; `feed mode` read (restored at the end), `feed mode sim
   50`; `motor home` (the Hall on); the feeding log's newest number; the check-in interval 3600 s taken by the board;
   the server stopped; `switch_to_setup lost` (the three failed contacts themselves are test119).
1. **The cycle:** in setup, the console up: `fallback period <last feeding's age + 35 s>` (the RAM override; 35 s =
   two failed check-ins of ~10 s, the start's and the asked one, + a countdown) and `switch_to_main now`; both
   check-ins fail (`switch_to_main`: check-in failed, three reads in a row; within 35 s), no TCP connection left;
   `fallback` counts down (next in N > 0 s: no switch before the period); the console goes at the period's end (not
   more than 2 s before N, at most 15 s after); the main firmware's console within 25 s; one serving: the feeding
   log's next number `ok`, 1 serving, order 0, within 120 s (~45 s expected); one failed report and one failed check-in
   (the server refuses at once), then by itself back in the setup firmware (`lost`) within 55 s of the serving's end;
   there `fallback` says the last feeding was in this run of the main firmware and the period is 25200 s again with no
   override (the switch's reset); `metrics` sw rose by exactly 2 (one cycle per period). Timed per cycle: the switch
   against the period's end, console, serving, the way back.
2. **Cycles:** 2 in a regular run, **8 with `--stress`** (the leak test, ~17 min): `mem` after the failed check-ins of
   each cycle, mem_leak.py over the 8: no leak (each cycle starts on a fresh heap: the switch is a reset); the crash
   record none (the harness).
3. **The real period** (no 7 h wait, skill feeder-test-speed 2): after a `reboot` in setup (the override gone)
   `fallback` says `period 25200 s` (FALLBACK_FEED_S, 7 h) with no override, last feeding + next = 25200 s +- 1.
4. **The server back** between two periods: the override and `switch_to_main now` as in step 1 (20 s more room), both
   check-ins fail, then the server started; `fallback` still counts down; at the period's end the switch, one serving
   `ok`; the main firmware's try is answered: the first report at the server within 15 s of the serving's end, every
   record of the run still in the log (the last 4: FEEDLOG_N) listed by `GET .../feeds`, each `ok`, within 15 s per
   record; `presence`: last check-in state 0x03, missed 0, still the main firmware; its check-in interval is the
   server's, the server says present; a check-in now ends with no TCP connection left.
5. A phone or a USB plug in between still ends setup at once: test103, test112 (not repeated here); a phone connected
   at the period's end holds the switch: test128 step 6.
6. **End:** the server running, this phone a user, the main firmware with the bench network (the switch's reset
   cleared the override), `feed mode` as found, the server's normal check-in interval taken by the board.

## Pass

Every check above: exactly one cycle per period, never before its end; each gives one serving; an unanswered try
goes back to setup at once; an answered one stays and the records reach the server; the product period is 7 h.

## Result

Pass 2026-12-03 (43 of 43 checks, also 07:42 the same day).

Open: run on the 30 : 1 gears at 320 steps/s; not run since the 48.1 : 1 gears and the single 170 steps/s (2026-12-14
/ 15), which make a serving longer than the ~45 s that run.py's 120 s bound (`FEED_S`) was set from.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.93 / 7.93 s (median / max of 1); slowest: port gone 0.35 s, enumerated +3.41 s, shell +4.17 s (2026-12-02, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 20 s automated (run.py, 2026-12-02), no setup | - | setup separately |
| Speed against the top | fallback switch -> the main firmware's console median 7.3 s against 5.5 s (a slot switch on the same BL616 and VM) = 75 % of the top speed (2026-12-03) | skill feeder-test-metrics 3 | % of the top |
| Fallback cycle: setup -> main -> setup | 2 cycles, min / median / max: the switch -0.1 / +0.8 / +0.8 s from the period's end; setup -> main -> setup 38 / 48 / 48 s (median: console 7.3 s, the serving 32 s, the failed try and the switch back 10 s); the server back: the first report 2.8 s after the serving, all 3 in 5.5 s (2026-12-03) | the switch within 15 s of the period's end; console 25 s, serving 120 s, back 55 s after it | per cycle: min / median / max |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4197 mV (`bat`), VDD min 3340 mV over 2 samples, on USB power (the charger's voltage, not the cell under load) (2026-12-02) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 39.9 / 39.9 / 38.8 C (`metrics` tdie) (2026-12-02) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 242640 / min 213708 / 243412 B, blocks 68 -> 65, deleted 0; leak: n/a, 2 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 4384), err 0, tcp seg err 0; TCP left after 1 network ops: none (2026-12-02) | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | main 1202720 B, setup 1409904 B (the builds in firmware/, 2026-12-02) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-12-02) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

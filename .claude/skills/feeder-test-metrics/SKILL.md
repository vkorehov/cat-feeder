---
name: feeder-test-metrics
description: Collect the standard metrics during ANY cat-feeder test (~/cat-feeder/tests), every time - the 14 rows of one standard for low-level and high-level tests alike (BL616 boot breakdown and this part's share, run time, speed against the top - the motor's 160 steps/s among them -, current idle/during, voltage under load, energy per operation and per feeding, per day, BL616 die temperature, memory start/min/end with a leak and TCP verdict, image sizes, compile flags, features over the minimal image, optimised build) plus each test's own rows, and the crash record checked before and after. Use whenever a cat-feeder test is written, changed or run (by hand or tools/test-runner/run_tests.py); never report a feeder test result with a MISSING cell. Companion to skill feeder-test-speed; the LEAKCAM original is leakcam-test-metrics.
---

# Feeder test metrics: all of them, every test, every run

The LEAKCAM rules (skill leakcam-test-metrics, user rules 2026-10-21 to 2026-11-13) applied to the feeder (user,
2026-11-25: "copy same rules to tests to measure all metrics always and check test quality"). The feeder has one
processor, the BL616: no K230 rows. **All metrics always**: every row of every test at its worst case (peak current,
peak temperature, longest step, slowest run) next to the typical value, none skipped because another metric was the
test's focus. Low-level tests measure their own part so a bottleneck shows where it is; the 100+ tests add them up.

## 0. The standard and the tools

- `tools/test-runner/check_tests.py` is the standard: README sections Setup, Needs, Steps, Pass, Result, Metrics,
  Boot time, Battery energy (in this order; "Why" and others may stay), a `Status:` line under the title, HISTORY.md
  with `## Runs` and `## Obstacles`. **One standard for 001-099 and 100+ alike: no short form.**
- The Metrics table `| Metric | Value | Top / budget | Note |` carries the 14 rows of section 6 (row names start as
  check_tests.py's REQUIRED patterns) and then the test's own rows right after "Speed against the top".
- A cell is a value, `n/a: <reason>` (cannot apply to this test or run; the reason named) or `**MISSING**`. Never
  "to fill", "not measured yet" or empty. `check_tests.py --fix` adds missing rows/sections, widens a two-column
  table, orders the rows and starts HISTORY.md.
- **After a run `python3 tools/test-runner/check_tests.py testNNN` must print "every metric filled"** before the run
  is reported. A metric that truly cannot be taken on that run gets `n/a: <reason>`, never stays MISSING.
- Automated runs: `tests/testNNN-*/run.py` on `tools/test-runner/harness.py`, run by `tools/test-runner/run_tests.py`.
  The harness fills by itself (only cells still MISSING, never a recorded reading): boot (`r.reboot()`, or one
  timed reboot in `finish()`), run time, voltage (`bat`/`vdd` of every sample), temperature, memory + leak + TCP,
  image, flags; share and features as n/a while no floor image exists; current / energy / per day as
  `n/a: not metered` unless the run set them (`r.energy()`). The run.py sets the speed row and every own row
  (`r.set("speed", ...)`, `r.set("<regex of the row>", ...)`). Parse what the firmware really prints (read its
  printf once): a wrong pattern gives a false FAIL or a false PASS.

## 1. Boot breakdown (row "Boot, reset -> BL616 shell")

Every BL616 start is paid at every wake (the main firmware's HBN wakes are resets, DESIGN.md 6). `r.reboot()` times
`reboot` in steps from the host: port gone, port back (ROM + boot2 + the firmware's start + the USB enumeration
through the VM), the shell answering (`slot` -> `feeder-build ...`); median / max and the slowest step. A slot switch
(`switch_to_main now`, `switch_to_setup unused`) and an HBN wake (`hbnw` in the check-in) are timed the same way
where the test does them. Row "This part's boot share": what this test's part adds to the boot (its driver, BLE,
Wi-Fi start) over the floor image; while no floor image exists (tests/README.md Open) `n/a` with that reason.

## 2. Test run time

Wall clock of the test and of each step (the harness's log is time-stamped), setup apart (flashing, waiting for a
hand). A run more than 20 % slower than its last is a finding (skill feeder-test-speed).

## 3. Speed against the top (row "Speed against the top")

The test's main speed or rate next to the fastest known, as a percentage, the top named in the Top column with its
source. A setting below its top gets the next step tried (top stable speed, adopted in the product at once); the
feeder has no SPEEDS.txt yet, so the tops are here (LEAKCAM figures on the same BL616 and bench as guides):

| What | Top | Source |
|---|---|---|
| Stepper feed speed (both windings, 8 microsteps) | 160 steps/s (`MOTOR_RATE` on the 48.1 : 1 gears since 2026-12-15, 200 the day before; one speed for the moves and the close; user: 513 / 320 / 240 too noisy, 180 the same as 200), ramp 40 -> 160 -> 40 at 300 steps/s^2 | DESIGN.md 10 (on 30 : 1: user 2026-12-02: 320 "mostly clear", resonance only on the ramps through 250-290; 230 "clearly worse" side by side; 100 from 2026-12-01, 184 before) |
| The close after the fill (cuts granules) | at 160 steps/s since 2026-12-15 (`MOTOR_CLOSE_RATE` = `MOTOR_RATE`; on 30 : 1 it was 120, ~94 % torque (README Motor curve), calculated: 2x/3x harmonics clear of the 250-290 resonance); cut retry full steps at 100 (`CUT_RATE`, 50 until 2026-12-14) | DESIGN.md 10 (user 2026-12-11: steps lost there in 8 of 25 feedings; "full steps on retry"). A feeding's `home_err` over 40 or 9999 = steps lost on the close: record it per test |
| Hall edge sampling | 20 Hz = up to ~8 steps late at 160 steps/s | DRV5032FA datasheet, DESIGN.md 10 |
| A user-facing wait in the app | 15 s budget, 10 s target | LEAKCAM user rule 2026-11-07 |
| `reboot` / slot switch -> shell | ~5.5 s (USB re-enumeration through VMware) | LEAKCAM 2026-11-09 |
| mTLS check-in handshake | 310 ms | LEAKCAM 2026-11-10 (TLS 1.3 on the BL616) |
| Wi-Fi scan + join + DHCP | 6.73 s | LEAKCAM (BL616, bench network) |
| TCP download (OTA) | 26 Mbit/s | LEAKCAM SPEEDS.txt (test100) |

A new figure with a better top goes into this table and the test README.

## 4. Battery: current -> power -> energy, per operation and per day

- **Current:** a meter only in USB-C 1's red VBUS wire on its 10 A range (LEAKCAM: the mA range's shunt reset the
  board; a USB meter caps near 0.6 A), never in GND; no battery-side meter (LEAKCAM user rule 2026-10-30). Idle
  baseline and through the activity: min / avg / peak. A meter reading is the user's, asked as "Read now: <state>",
  never assumed. The hands-free bench has no meter: the harness writes `n/a: not metered on this run`; a meter run
  replaces it.
- **The motor's current is the cell's:** one winding 1.1-1.4 A, both 2.2-2.7 A from the cell through the 9.4 V boost
  (DESIGN.md 2, the bench 2026-11-20, tools/motor_bench.py); the charger's battery path may cut off above ~2 A (datasheet, never measured on the board; bugs/bug-001), so every
  move on the cell is a check against it. The feeder measures the cell itself: `bat` (BAT_SENSE, IO12) during a move
  is the **voltage under load** (its sag and recovery), read by the BL616, no probe needed.
- **Power and energy:** `r.energy(ma, s, v, per_day=n, idle_ma=...)`: P = I x VBAT (the cell's voltage, never 5 V
  USB), E = P x t, Q = I x t (uAh, mAh = A x s / 3.6); the activity's rise over its floor.
- **Energy per feeding** (the feeder's main cost): the motor's current x VBAT x the move time (`motor: moved N in
  <ms> ms`, homing included) + the wake and the report check-in; per day = per feeding x the schedule's servings +
  the check-ins (DESIGN.md 6, 11) + the sleep floor x 24 h. Floors (guides until the feeder's own are measured):
  LEAKCAM HBN 35-36 uA, the setup firmware's BLE advertising 428-540 uA. The cell is a 604050; its capacity is not
  in DESIGN.md yet (open), so "share of the cell per month" waits for it.
- Record in the README's Metrics rows and its "Battery energy" section.

## 5. Temperature

BL616 die (`metrics` tdie, 0.1 C) at the start, the peak and the end of every run (the harness samples it); every
10 s during an activity longer than a minute (long motor runs: the DRV8833 and the boost heat the board).

## 5b. Memory, leaks and TCP

- Every sample: BL616 `mem` (free, largest, min, blocks, used, tasks, deleted) and its lwIP lines (heap used / max /
  err, tcp seg, one `lwip: tcp <state>` line per open connection). The harness's `r.sample(label)` reads them.
- **Every operation a test repeats is a leak test:** a sample before the first cycle and after every cycle, at least
  8 cycles, `r.leak_from = len(r.samples)` where the repeats start (a feature's first allocations are not a leak);
  the verdict `tools/test-runner/mem_leak.py` (steady fall of free, rising blocks or deleted). **A leak fails the
  test.** A test that runs an operation once says so in the Memory row (no verdict possible); a step that ends in a
  reset (a slot switch, an HBN wake) gives a fresh heap: say so.
- `deleted` above 0 for more than a second: IDLE starved (LEAKCAM test100).
- **No leaked TCP connection:** after every network operation with the console up (check-in, OTA download, crash
  upload) `r.tcp_check(op)`: no `lwip: tcp` line except TIME_WAIT (polled up to 2 s), lwIP `err` not rising. A
  connection in LAST_ACK / FIN_WAIT / CLOSE_WAIT fails the test (LEAKCAM test148: check-ins left in LAST_ACK filled
  the 6 KB lwIP heap while the heap figures stayed steady).

## 5c. Crash record before and after (skill firmware-crash-recorder 3)

`harness.Run` checks `crash` at the start (a record there: the run stops, decoded into HISTORY.md: an old crash is
not this test's) and at the end (a record left: FAIL); `run_tests.py` checks before the batch and after every test and
stops on one. A test that crashes on purpose (test128) must leave no record (cleared only after the server's 200).
Decode with `tools/crash_decode.py` against the record's own ELF.

## 6. The record (every README, every run)

```
## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | x.xx / y.yy s; slowest: gone, enumerated, shell | ~5.5 s | longest step |
| This part's boot share | +x ms / n/a: no floor image | floor image | |
| Test run time | mm:ss (setup mm:ss) | - | |
| Speed against the top | x steps/s = z % of 100 | section 3 | |
| <the test's own rows> | | | |
| Current idle / during (min / avg / peak) | x / y / z mA | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | VBAT x mV (`bat`), VDD y mV | charger path ~2 A | |
| Power, energy per operation | x mW, y mJ (z uAh) per feeding | - | |
| Per day | x mAh/day | n per day | |
| Temperature BL616 die (start / peak / end) | a / b / c C | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | free / min / end B, blocks; leak verdict; lwIP; TCP left | no leak, no TCP left | |
| Image (sizes) | main x B, setup y B | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | -Os -g, sections, --gc-sections, no LTO | fastest that works | |
| Features over the minimal image | bytes, boot ms, RAM, current / n/a: no floor image | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test | the faster one stays | |
```

## 7. Image, flags and the minimal image

Every run records the images it ran on (main and setup .bin sizes) and the flags (the SDK default -Os -g, sections,
--gc-sections, no LTO). **Test builds use the default flags** (LEAKCAM user 2026-10-29); -O3 / LTO / -march only in a
test about optimisation, side by side. Each README's `## Needs` lists the console commands, firmware modules, app and
server parts it uses: their union is what the minimal image keeps. The BL616 floor image (console + crash recorder +
`mem` only) does not exist yet: until it does, "This part's boot share" and "Features over the minimal image" are
`n/a: no BL616 floor image built yet`.

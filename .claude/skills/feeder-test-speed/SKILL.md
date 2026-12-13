---
name: feeder-test-speed
description: Keep cat-feeder test runs (~/cat-feeder/tests, tools/test-runner) short, hands-free and well-formed - measurable pass criteria per step, bounds 2-3x the measured time, event polling and triggers instead of fixed sleeps, no waits for what cannot happen, user-facing steps failing above 15 s, hand steps through the relay box or told exactly, every repeated operation a leak test, the board's state restored, the crash record and BLE wedge checked, stop on any issue, obstacles documented. Use whenever a cat-feeder test is written, changed or run, and when a run shows pauses or a step far slower than the firmware's or the app's own log. Companion to skill feeder-test-metrics; the LEAKCAM original is leakcam-test-speed.
---

# Feeder test speed and quality

The LEAKCAM rules (skill leakcam-test-speed, board-bringup "Fast tests", user rules 2026-10-29 to 2026-11-12) for the
feeder (user, 2026-11-25). The bench: the feeder's USB-C 1 through LEAKCAM's relay box (cable.py: unplug, plug,
battery, to the phone), the BL616's console `/dev/feeder-bl616` (port 0, the shell) and `/dev/feeder-setup` (port 1,
the USB cable setup's lines; tools/99-feeder.rules), the bench phone on adb (phone.py, skill android-bench-phone), the
server on the Pi (`ssh pi@192.168.1.159 sudo systemctl stop|start feeder-server`). On battery the board has no
console: the phone's BLE scan and the server tell its state.

## 1. Every test, before it is called written

- **Each step has a measurable pass criterion** (a value, a count, a state, a bound) in the README's Steps / Pass and
  as a check in run.py (`checks.append((name, ok, detail))`, `checks_summary`). "Works" or "looks right" is not one.
- **Every wait has a bound of 2-3x its measured time and fails at it with the reason** (LEAKCAM 2026-11-06: 150 s
  for a 6 s setup). No 60-900 s fallbacks. A new step without a measurement: estimate, then shorten after the first
  run from the Metrics.
- **User-facing waits fail above 15 s** (target 10 s; the app shows a spinner): `r.user_step(name, secs)`. The one
  exception the user allowed: the setup on the cell (`exception="setup on the cell"`). The board's own periods
  (check-in, feeding schedule, 7 h fallback) are not user-facing: shortened in tests, never waited out.
- **The README layout:** Status line, Setup, Needs, Steps, Pass, Result (findings that hold now + Open), Metrics,
  Boot time, Battery energy; HISTORY.md for runs, superseded findings and every obstacle (`problem -> cause -> fix ->
  where`, when it happens, also bench/VM/own mistakes; "None in the run of <date>." when there were none).

## 2. Waiting: events, not time

- **Poll the state, never a fixed sleep for it:** `bl_back()` after a reboot, `to_firmware()` after a switch,
  `usb_seen()` after a relay move (the board's evlog edge), `server_up()` after a server start, the app's result
  JSON, the server's `last_seen_s`. Polls 0.1-0.5 s on cheap reads. A `time.sleep` over 0.5 s needs a comment
  saying why no event can end it (a fault being held on purpose).
- **Trigger, never wait for a period:** `presence now` (a check-in now, main), `switch_to_main now` (setup's
  check-in now), `switch_to_setup lost|unused`, `fallback period <s>` (setup), `clock <s>`, the server's
  `PUT .../intervals`. A missing trigger is added to the firmware (one console line is cheaper than a minute in every
  run).
- **No wait for what cannot happen:** an advert from the main firmware (it has no BLE), a check-in while the server
  is stopped, a console on the cell. Check the precondition first and skip or fail at once.
- **Wait for state, not a line:** a console line printed before the reader started is never seen; ask a state
  command (`presence`, `switch_to_main`, `slot`, `ota`, `usb`, `evlog`). Every console read gets an `until` that also
  matches `not found`.
- Negative checks ("nothing happens") wait one period of the thing plus a margin, or the next event that would show
  it, never a round 10-15 s.
- One app instrumentation per step where possible (`am instrument` ~2-3 s each); screens through
  `phone.screen_xml()`, never `uiautomator dump` on an app screen (10 s per dump on a spinner).

## 2b. No battery self-stops (user 2026-12-09)

The feeder never stops, aborts or switches itself off for its battery: it runs until the motor stalls or the power is
gone ("remove this mechanism, it is pretty stupid", "let it just run, absence of presence will send notification to
user"). The 2.5 V stop in a move and the 3.0 V shutdown (`presence batoff`, `alert=battery`, the server's `shutdown`
alarm) are gone; test129 and test134 retired with them. Never add one back, in firmware, server or a test. A low cell
is told by notices only: `battery_low`, `stuck_battery` on a stall, the offline notice when it goes silent
(DESIGN.md 3.6). A test that drives the board on a low supply expects it to keep running, or to lose power and boot
again (rst=45), never a reset of its own.

## 3. Hands

- Hand steps go through the relay box (`cable.hand()` / `relay()`): USB-C 1 out / in, on the cell, to the phone.
  `hand()` returns None at once when the box does not answer (one retry): the step fails, never a hand fallback.
- A step no relay can do (a magnet taped over, a disc looked at, a meter read, food poured): `r.hand(what, detect,
  secs)` tells the user exactly what to do in one line at that moment and detects it itself (a console state, the
  Hall input, a server value), bounded. Hand tests are grouped and run together after the automatic ones.

## 4. State, crash, wedge, leaks

- **Restore the board's state in `finally`:** this phone a user (`register`), USB-C 1 on the bench, the main firmware
  with the bench network, the server running with its normal intervals, the clock right, a good image published,
  test devices removed. A stopped run must not poison the next test (LEAKCAM test110's decoy network).
- The essential suite sets its start state before every test (`run_tests.py start_state()`); a test never assumes
  "some network stored" is the bench's.
- **Crash record before and after** (harness.Run and run_tests.py, skill feeder-test-metrics 5c) and **no BLE core
  wedge** before and after (phone.wedge()): either stops the batch.
- **Every repeated operation is a leak test** (>= 8 cycles, `r.sample` per cycle, `r.leak_from`) and every network
  operation is followed by `r.tcp_check` (skill feeder-test-metrics 5b).
- **Stop on any issue:** a hang, a FAIL, an odd value: stop the batch, reproduce, find the cause, record it (HISTORY.md
  obstacle + README Result), then continue. Never queue the next test past an open issue.

## 4b. Oscilloscope

Scope connected (Rigol 10.0.0.2): `tools/scope.py fit` before any work on the board and before every picture or
reading (`scope.py shot` fits by itself; scripts call `scope.fit(sc)`), with the signal as it will be measured (user
2026-12-13: "always scale scope before taking picture or even before working with boards if scope connected"; a sweep
with clipped spikes had to be redone). Only V/div and offset; the scales go next to the reading. Skill board-bringup
"Oscilloscope".

## 5. Shape of a run

- Unattended tests in ONE background `tools/test-runner/run_tests.py testA testB ...` (or `--essential` after every
  change), its output to a file under `timeout` (2x the batch's run time), never a pipe; watch it: a log line older
  than its step's bound is a hang.
- Regular runs are one pass; repeats and soaks only with `--stress`.
- Retry a flaky link once (adb, relay, BLE op, server call), then fail.
- Never run anything on the board by hand while run_tests.py runs; never kill a process by name pattern (by PID).
- Metrics are collected by the harness and the run.py, never left MISSING after a run (skill feeder-test-metrics 0).

## 6. Bench traps (2026-12-03)

- **After a VM restart the board is not attached** although the relays stand on "plugged" and the kernel logs no hub
  error: only a real replug brings it (`relay([{1, 2, 3, 4}, set()], [3000])`); run_tests.py does it at the batch
  start when the port stays missing. The xhci reset is for the `hub_ext_port_status` jam only (bench.py watches it).
- **run_tests.py's exit code is the verdict**: 1 for a failed test, a batch not started, a crash record or a wedge.
- **A check the driver "cannot do" is usually doable from the other side**: the app only has the server's PIN, so the
  wrong-PIN-over-the-cable step gives the BOARD a wrong PIN (`provision pin`) and its own back right after and in
  `finally` (test104). Never leave a check failing by design.
- **The app says "unplugged" / "lost" with the cable in:** the board switched firmware under the phone; read the
  app's log against the board's switch lines (skill leakcam-product-firmware, "No automatic switch under a phone's
  setup").

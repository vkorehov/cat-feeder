# test127-server-silence-alerts: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 515 s): **FAIL**

31/36 checks pass. Failed: 2: the `offline` push reached the phone, once (0); 3: the `online` push reached the phone, once (0); 4: the `feed_failed` push reached the phone, once (0); 8: after the restart the same silence is kept, nothing pushed again ((0, [])); 8: the next check-in ends it: one `online`, the board online again ([]). Harness checks failed: 2: the push on the phone under 15 s (none); 3: the push on the phone under 15 s (none); 4: the push on the phone under 15 s (none).


### Automated run 2026-12-02 (run.py, 122 s): **FAIL**

5/9 checks pass. Failed: the motor homed before the test (`motor home`); 2-3: a missed check-in -> `offline`, back -> `online` (not run: the server's watch takes 120 s + a 30 s tick for it; give the Pi's feeder-server its test timing: FEEDER_WATCH_S=2, FEEDER_OFFLINE_AFTER_S=10 and FEEDER_NOREPORT_AFTER_S=75 in /home/pi/feeder-server/env, then a restart); 4-6: a feeding not confirmed -> the alarm `noreport`, the late report settles it (not run: the server waits 600 s for a report (a simulated serving takes ~45 s, the test waits at most 120 s for the rule); give the Pi's feeder-server its test timing: FEEDER_WATCH_S=2, FEEDER_OFFLINE_AFTER_S=10 and FEEDER_NOREPORT_AFTER_S=75 in /home/pi/feeder-server/env, then a restart); 7-8: no push for a board with no user; a server restart inside a silence (not run: they wait for the offline rule (120 s + a 30 s tick); give the Pi's feeder-server its test timing: FEEDER_WATCH_S=2, FEEDER_OFFLINE_AFTER_S=10 and FEEDER_NOREPORT_AFTER_S=75 in /home/pi/feeder-server/env, then a restart).


## Obstacles

- `motor home` before the test did not end on the magnet: 0me[0m[0m
[0mmotor: off
motor: off
motor: home (short) at 374
[36mbouffalolab />[0m[0m
[0m[36mbouffalolab />[0m (2026-12-02, automated run)
- 2026-12-03 23:10-23:44, three runs with the server's test timing (FEEDER_WATCH_S=2, FEEDER_OFFLINE_AFTER_S=10,
  FEEDER_NOREPORT_AFTER_S=75 in the Pi's env; taken out again at 23:50, the server restarted):
  - "the `offline` / `online` / `feed_failed` push reached the phone: 0" (3 checks) -> the pushes arrived within a
    second, but the app logs them under its push service's tag `FeederPush`, and run.py read the app's main tag ->
    `pushes()` reads `FeederPush`; pass in runs 2 and 3.
  - "8: after the restart the same silence is kept: (0, [])" -> a real server fault: state.json was written once a
    second and not at a stop, so a silence noticed 0.5 s before `systemctl stop` was gone after the start -> the server
    saves its state at SIGTERM / SIGINT (state.go keepState, deployed 23:20); pass in runs 2 and 3.
  - **Open:** "8: the next check-in ends it" failed in runs 2 and 3 because the board's USB device left the VM in the
    middle of step 8's silence (kernel: `usb 2-4.1: USB disconnect` at 23:28:00 and 23:42:05, 51 s and 34 s after
    `wifi off`; no hub error; the board's evlog has no unplug: VBUS stayed, the board ran on). The run could not turn
    the radio on again, the board counted three failed contacts and went to its setup firmware and back by itself
    (the server's record 21:43:25Z, `fails` 3), and the VM saw it again only after a real replug by the relays. Not
    reproduced by hand (`wifi off`, 75 s, the server restarted at 48 s: port stayed, missed 2 of 3). Not found: what
    drops the data lines. Seen the same way at 09:14 right after the relay app was force-stopped; the relay box's
    link at 23:42 could not be read from the phone's log any more. The run then hangs until its timeout.
  - Run 3 only: step 6 failed on a guard added that evening (a silence refused unless `presence` shows the run's
    interval): after step 5's alarm the board still had another interval. The guard stays for the answer it gives;
    step 6 needs a check-in after the alarm closes before its silence (not done yet).
- 2026-12-04 00:04: the same USB drop with NO test running: `usb 2-4.1: USB disconnect` 20 min after the last replug
  (23:44), the board alive all the time (a check-in at the server every minute), the relay app's link to the box
  connected, the device's USB power control "on" (no autosuspend), no hub error. So it is not step 8's doing and not
  the relay link dropping. Replugged at 00:25 and watched idle for 45 min: no drop. Still open: the board's USB
  stack or the VM / Mac side. Next at a drop: reconnect the data lines only (K1 + K2, VBUS kept) and ask the board
  (`usb`, `evlog`, uptime): enumerating again without a reset = the host side dropped it.
- 2026-12-04 03:02: the USB drop once more overnight (idle). VMware's freeze list (`interval longer` in
  /var/log/vmware-vmsvc-root*.log) has no freeze at 23:28, 23:42 or 00:04 local, so the closed laptop does not
  explain those. The main firmware never shuts its USB device down (only the setup firmware's sleep does), and the
  drops are not at a fixed time after a check-in (12 s, 19 s, 34 s, 51 s). To see the board's side next time: both
  firmwares now write the USB bus events into the retained log (`evlog`: `usbbus bus reset / suspend / resume /
  disconnected / configured / error`, evlog.h EV_USBBUS; flashed 04:52). After the next drop: replug, read `evlog`.
  The board keeps running on its cell through a relay replug (uptime went on), so the log survives it.

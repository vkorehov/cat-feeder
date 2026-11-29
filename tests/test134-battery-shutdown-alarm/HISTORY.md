# test134-battery-shutdown-alarm: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 34 s): pass

8/8 checks pass.


### Automated run 2026-11-27 (run.py, 109 s): **FAIL**

9/11 checks pass. Failed: 4: the feeding it missed is counted, the alarm still shutdown ((0, {'open': True, 'reason': 'shutdown', 'since': 1795797356})); 4: the card names the feeding not given (It switched itself off at 18:35 to protect the battery. It does not feed until it is charged.).


### Automated run 2026-11-27 (run.py, 120 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 194 s): **FAIL**

9/11 checks pass. Failed: 4: the feeding it missed is counted, the alarm still shutdown ((0, {'open': True, 'reason': 'shutdown', 'since': 1795770148})); 4: the card names the feeding not given (It switched itself off at 11:02 to protect the battery. It does not feed until it is charged.).


### Automated run 2026-11-26 (run.py, 31 s): pass

11/11 checks pass.


### Automated run 2026-11-26 (run.py, 181 s): **FAIL**

not run: no Android phone on adb: neither the phone file nor the relay app's /adb answered.


### Automated run 2026-11-26 (run.py, 129 s): **FAIL**

11/11 checks pass. Harness checks failed: alarm screen under 15 s (none).


## Obstacles

- 2026-11-26: **a run was reported as passed that the harness had failed.** The wrapper counted only the script's own
  CHECK lines; the harness's "alarm screen under 15 s (none)" was in HISTORY.md only. Cause of the failure: with the
  phone unlocked and in use Android shows the alarm as a heads-up notification, not the full screen, and the title
  check passed on the card's identical title. Fix: the alarm is triggered from a dark screen (appui.py
  `alarm_screen()`), its checks need the alarm screen itself, the wrapper prints the harness's verdict.
- 2026-11-26: **from a dark screen the alarm screen came, and every later check failed**: the script looked for the
  button "I see it" by its text, which the phone shows in capitals. Fix: by its id `alert_ack`. Not run again: the
  phone left adb (kernel: USB disconnect 18:39:52) and is not reachable over the network from this machine.
- no Android phone on adb: neither the phone file nor the relay app's /adb answered (phone off Wi-Fi?) (2026-11-26, automated run)

### End to end 2026-11-27 08:02 UTC (tools/test-runner/e2e.py 134, the simulated chamber, 85 s): **FAIL**, 8 of 9 checks

- FAIL: 134: the switch-off voltage moved above the cell (4400 mV)
- pass: 134: USB-C 1 out (relay box)
- pass: 134: the last check-in carried the alert: the server's alarm `shutdown` (4 s)
- pass: 134: the app's card Feeder switched off: battery empty ({'title': 'Feeder switched off: battery empty — 7C3E8262BA4F', 'text': 'It switched itself off at 10:01 to protect the battery. It does not feed until it is charged.', 'steps': '1. Plug a USB-C charge)
- pass: 134: the board is silent afterwards (no check-in for 35 s at a 10 s interval) (last seen 5 -> 40 s ago)
- pass: 134: the USB plug starts it again, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611270751)
- pass: 134: its first check-in on USB power closes the alarm (0 s)
- pass: 134: the card gone in the app ({})
- pass: 134: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 15:36 UTC (tools/test-runner/e2e.py 134, the simulated chamber, 119 s): pass, 9 of 9 checks

- pass: 134: the switch-off voltage moved above the cell (4400 mV)
- pass: 134: USB-C 1 out (relay box)
- pass: 134: the last check-in carried the alert: the server's alarm `shutdown` (4 s)
- pass: 134: the app's card Feeder switched off: battery empty ({'title': 'Feeder switched off: battery empty — 7C3E8262BA4F', 'text': 'It switched itself off at 17:35 to protect the battery. It does not feed until it is charged.', 'steps': '1. Plug a USB-C charge)
- pass: 134: the board is silent afterwards (no check-in for 35 s at a 10 s interval) (last seen 4 -> 39 s ago)
- pass: 134: the USB plug starts it again, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611271525)
- pass: 134: its first check-in on USB power closes the alarm (0 s)
- pass: 134: the card gone in the app ({})
- pass: 134: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 18:37 UTC (tools/test-runner/e2e.py 134, the simulated chamber, 75 s): pass, 9 of 9 checks

- pass: 134: the switch-off voltage moved above the cell (4400 mV)
- pass: 134: USB-C 1 out (relay box)
- pass: 134: the last check-in carried the alert: the server's alarm `shutdown` (4 s)
- pass: 134: the app's card Feeder switched off: battery empty ({'title': 'Feeder switched off: battery empty — 7C3E8262BA4F', 'text': 'It switched itself off at 20:36 to protect the battery. It does not feed until it is charged.', 'steps': '1. Plug a USB-C charge)
- pass: 134: the board is silent afterwards (no check-in for 35 s at a 10 s interval) (last seen 4 -> 39 s ago)
- pass: 134: the USB plug starts it again, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611271827)
- pass: 134: its first check-in on USB power closes the alarm (0 s)
- pass: 134: the card gone in the app ({})
- pass: 134: no crash record before or after (('crash: no record', 'crash: no record'))

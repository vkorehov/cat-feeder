# test130-stuck-feeder: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 53 s): pass

20/20 checks pass.


### Automated run 2026-11-27 (run.py, 53 s): pass

20/20 checks pass.


### Automated run 2026-11-27 (run.py, 137 s): pass

20/20 checks pass.


### Automated run 2026-11-27 (run.py, 152 s): **FAIL**

18/19 checks pass. Failed: 4: Retry is off while the feeding waits (None).


### Automated run 2026-11-26 (run.py, 57 s): pass

19/19 checks pass.


### Automated run 2026-11-26 (run.py, 239 s): **FAIL**

3/19 checks pass. Failed: 2: the full-screen alarm from a dark screen names the case and the feeder (['Feeder stuck — 02CA71DDC071', 'The motor stalled.\n18:34', 'I SEE IT']); 2: and what failed; 3: the card's title (None); 3: what happened and which feeding (None); 3: how to clean it, three steps (None); 3: Retry and Dismiss, both on (None); 3: the row carries the alert icon; 3: the status says the last feed failed; 4: Retry reaches the server; 4: Retry is off while the feeding waits (None); 4: the pending list names it; 4: the board's next check-in is told to feed now ({'alarm': 1, 'checkin': 15, 'feed': 12256, 'servings': 1}); 4: an OK feeding closes the card; 5: another failure brings the card back (None); 5: Dismiss closes the card; 5: and the server's alarm ({'open': True, 'reason': 'nofood', 'since': 1795710961}). Harness checks failed: alarm screen under 15 s (none); I see it -> card under 15 s (none); Retry under 15 s (none); OK feeding -> card gone under 15 s (none); Dismiss under 15 s (none).


### Automated run 2026-11-26 (run.py, 147 s): **FAIL**

19/19 checks pass. Harness checks failed: alarm screen under 15 s (none).


### Automated run 2026-11-26 (run.py, 200 s): **FAIL**

12/19 checks pass. Failed: 3: Retry and Dismiss, both on ({'RETRY': True, 'DISMISS': True}); 4: Retry reaches the server; 4: Retry is off while the feeding waits ({'RETRY': True, 'DISMISS': True}); 4: the pending list names it; 4: the board's next check-in is told to feed now ({'alarm': 1, 'checkin': 15, 'feed': 13667, 'servings': 1}); 5: Dismiss closes the card; 5: and the server's alarm ({'open': True, 'reason': 'nofood', 'since': 1795709540}). Harness checks failed: alarm screen under 15 s (none); Retry under 15 s (none); Dismiss under 15 s (none).


## Obstacles

- 2026-11-26: **a run was reported as passed that the harness had failed.** The wrapper counted only the script's own
  CHECK lines; the harness's "alarm screen under 15 s (none)" was in HISTORY.md only. Cause of the failure: with the
  phone unlocked and in use Android shows the alarm as a heads-up notification, not the full screen, and the title
  check passed on the card's identical title. Fix: the alarm is triggered from a dark screen (appui.py
  `alarm_screen()`), its checks need the alarm screen itself, the wrapper prints the harness's verdict.
- 2026-11-26: **from a dark screen the alarm screen came, and every later check failed**: the script looked for the
  button "I see it" by its text, which the phone shows in capitals. Fix: by its id `alert_ack`. Not run again: the
  phone left adb (kernel: USB disconnect 18:39:52) and is not reachable over the network from this machine.
- 2026-11-26: **the first run failed 6 of 19 checks: the buttons were not found by their text.** The phone's theme
  shows button texts in capitals ("RETRY"), the script looked for "Retry". Fix: the card's buttons are tapped by their
  ids (`feed_again`, `all_clear`), their texts compared without case (appui.py `card()`).
- 2026-11-26: **the Pi was out of reach from the bench machine** (ssh timed out), so the UI part ran against a server
  on this machine through `adb reverse` (phone.py `FEEDER_LOCAL_SERVER`, the app built with `-PfeederServer`).
- 2026-11-26: **the test driver's second runner (`SelfRunner`, the fast screen dump) is not in the built test APK**
  (the manifest merge keeps one instrumentation only; the same in LEAKCAM's APK), so every screen read is
  `uiautomator dump`, ~3 s each. Not fixed: the tests pass, only slower.
- 2026-11-26: with the phone on USB and not on Wi-Fi, phone.py's `connect()` waits 45 s for a Wi-Fi address at every
  start (twice per test). Not fixed.

### End to end 2026-11-27 07:38 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 139 s): **FAIL**, 7 of 11 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (57 s, {'result': 'nofood', 'servings': 0, 'steps': 832, 'fill_before': 7, 'fill_after': 7, 'bat_min': 3540})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795765059})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 09:37 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- FAIL: 130: Retry on the card queued at the server
- FAIL: 130: the board fed one serving and reported ok (18 s, home_err 0, bat_min 3473)
- FAIL: 130: the alarm closed at the server ({'open': True, 'reason': 'empty', 'since': 1795765104})
- FAIL: 130: the card gone in the app ({'title': 'Out of food — 7C3E8262BA4F', 'text': '2 feedings in a row were not given, the last at 09:38.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at )
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 07:46 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 129 s): pass, 11 of 11 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (53 s, {'result': 'nofood', 'servings': 0, 'steps': 846, 'fill_before': 7, 'fill_after': 7, 'bat_min': 3528})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795765496})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 09:44 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- pass: 130: Retry on the card queued at the server
- pass: 130: the board fed one serving and reported ok (31 s, home_err -2, bat_min 3516)
- pass: 130: the alarm closed at the server ({'open': False})
- pass: 130: the card gone in the app ({})
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 07:56 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 126 s): pass, 12 of 12 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (50 s, {'result': 'nofood', 'servings': 0, 'steps': 923, 'fill_before': 7, 'fill_after': 7, 'bat_min': 3366})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795766126})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 09:55 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- pass: 130: Retry on the card queued at the server
- pass: 130: the card went and the alarm closed as soon as the server took Retry
- pass: 130: the board fed one serving and reported ok (39 s, home_err 36, bat_min 3254)
- pass: 130: the alarm closed at the server ({'open': False})
- pass: 130: the card gone in the app ({})
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 14:25 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 127 s): pass, 12 of 12 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (50 s, {'result': 'nofood', 'servings': 0, 'steps': 925, 'fill_before': 7, 'fill_after': 7, 'bat_min': 3479})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795789482})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 16:24 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- pass: 130: Retry on the card queued at the server
- pass: 130: the card went and the alarm closed as soon as the server took Retry
- pass: 130: the board fed one serving and reported ok (35 s, home_err -7, bat_min 3422)
- pass: 130: the alarm closed at the server ({'open': False})
- pass: 130: the card gone in the app ({})
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

### 2026-11-27: run.py step 4 followed the new behaviour

Retry now closes the card as soon as the server took it (DESIGN.md 9.3); the step expected the card to stay with
Retry greyed. It now checks: the card gone, Feed now off while the feeding waits, on again after the OK report that
names the order.

### End to end 2026-11-27 15:52 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 129 s): pass, 12 of 12 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (51 s, {'result': 'nofood', 'servings': 0, 'steps': 925, 'fill_before': 7, 'fill_after': 7, 'bat_min': 3882})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795794670})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 17:51 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- pass: 130: Retry on the card queued at the server
- pass: 130: the card went and the alarm closed as soon as the server took Retry
- pass: 130: the board fed one serving and reported ok (39 s, home_err -12, bat_min 3877)
- pass: 130: the alarm closed at the server ({'open': False})
- pass: 130: the card gone in the app ({})
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 18:31 UTC (tools/test-runner/e2e.py 130, the simulated chamber, 127 s): pass, 12 of 12 checks

- pass: 130: the chamber simulated with nothing leaving it
- pass: 130: Feed now in the app queued at the server
- pass: 130: the board fed and reported `nofood` (49 s, {'result': 'nofood', 'servings': 0, 'steps': 924, 'fill_before': 7, 'fill_after': 7, 'bat_min': 4067})
- pass: 130: the server's alarm is open, reason nofood ({'open': True, 'reason': 'nofood', 'since': 1795804216})
- pass: 130: the app's card Feeder stuck with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'Nothing dropped: the chamber did not empty. The feeding at 20:30 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n)
- pass: 130: back to the normal simulated chamber
- pass: 130: Retry on the card queued at the server
- pass: 130: the card went and the alarm closed as soon as the server took Retry
- pass: 130: the board fed one serving and reported ok (39 s, home_err -11, bat_min 4064)
- pass: 130: the alarm closed at the server ({'open': False})
- pass: 130: the card gone in the app ({})
- pass: 130: no crash record before or after (('crash: no record', 'crash: no record'))

# test131-out-of-food: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 59 s): pass

16/16 checks pass.


### Automated run 2026-11-27 (run.py, 56 s): **FAIL**

15/16 checks pass. Failed: 4: the status shows the feeding (Feeds at the next check-in (within 60 s).
Last check-in: 20:20
Last feed: 20:20 failed. Out of food.
Next feed: 22:00).


### Automated run 2026-11-27 (run.py, 53 s): pass

16/16 checks pass.


### Automated run 2026-11-27 (run.py, 138 s): pass

16/16 checks pass.


### Automated run 2026-11-26 (run.py, 53 s): pass

16/16 checks pass.


### Automated run 2026-11-26 (run.py, 274 s): **FAIL**

4/16 checks pass. Failed: 1: the full-screen alarm from a dark screen: Out of food (['Out of food — 0276014C6C28', 'Out of food.\n18:36', 'I SEE IT']); 1: the card's title (None); 1: which feeding was not given (None); 1: the refill steps (None); 1: Feed now only, no Dismiss (None); 1: the alert icon on the row; 2: the full-screen alarm again for the second one; 2: the card counts the feedings not given (None); 4: Feed now reaches the server; 4: the board's next check-in is told to feed now ({'alarm': 1, 'checkin': 15, 'feed': 11942, 'servings': 1}); 4: the OK feeding closes the card and the icon; 4: the status shows the feeding. Harness checks failed: alarm screen under 15 s (none); I see it -> card under 15 s (none); the alarm again under 15 s (none); Feed now under 15 s (none); OK feeding -> card gone under 15 s (none).


### Automated run 2026-11-26 (run.py, 146 s): **FAIL**

16/16 checks pass. Harness checks failed: alarm screen under 15 s (none).

- the second alarm showed as a heads-up notification


### Automated run 2026-11-26 (run.py, 161 s): **FAIL**

15/16 checks pass. Failed: 2: the alarm rings again for the second one. Harness checks failed: alarm screen under 15 s (none); the alarm again under 15 s (none).


## Obstacles

- 2026-11-26: **a run was reported as passed that the harness had failed.** The wrapper counted only the script's own
  CHECK lines; the harness's "alarm screen under 15 s (none)" was in HISTORY.md only. Cause of the failure: with the
  phone unlocked and in use Android shows the alarm as a heads-up notification, not the full screen, and the title
  check passed on the card's identical title. Fix: the alarm is triggered from a dark screen (appui.py
  `alarm_screen()`), its checks need the alarm screen itself, the wrapper prints the harness's verdict.
- 2026-11-26: **from a dark screen the alarm screen came, and every later check failed**: the script looked for the
  button "I see it" by its text, which the phone shows in capitals. Fix: by its id `alert_ack`. Not run again: the
  phone left adb (kernel: USB disconnect 18:39:52) and is not reachable over the network from this machine.
- 2026-11-26: **the second alarm did not come up as the full screen** (check "the alarm rings again", first run):
  with the phone unlocked and the app in front Android showed the re-posted alarm as a heads-up notification. Not a
  fault of the app; on a locked phone the full-screen intent runs (tests/test125 step 1, not run yet). The first fix (the check
  took either) was replaced the same day by the dark-screen trigger of the entry above.

### End to end 2026-11-27 07:49 UTC (tools/test-runner/e2e.py 131, the simulated chamber, 183 s): **FAIL**, 4 of 12 checks

- pass: 131: the chamber simulated with nothing coming
- FAIL: 131: the board opened fully, timed out and reported `empty` (21 s, steps 848)
- FAIL: 131: the alarm open, reason empty, one feeding missed (({'open': False}, 0))
- FAIL: 131: the app's card Out of food, Feed now only ({})
- pass: 131: the next try empty again (11 s)
- FAIL: 131: the server counts two (1)
- FAIL: 131: the card counts two (The feeding at 09:47 was not given.)
- pass: 131: refilled: the normal simulated chamber
- FAIL: 131: Feed now after the refill: ok (39 s)
- FAIL: 131: the alarm closed, the count back to 0 (({'open': True, 'reason': 'empty', 'since': 1795765716}, 2))
- FAIL: 131: the card gone in the app ({'title': 'Out of food — 7C3E8262BA4F', 'text': '2 feedings in a row were not given, the last at 09:48.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at )
- pass: 131: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 07:59 UTC (tools/test-runner/e2e.py 131, the simulated chamber, 207 s): pass, 13 of 13 checks

- pass: 131: the chamber simulated with nothing coming
- pass: 131: the board opened fully, timed out and reported `empty` (50 s, steps 1700)
- pass: 131: the alarm open, reason empty, one feeding missed (({'open': True, 'reason': 'empty', 'since': 1795766255}, 1))
- pass: 131: the app's card Out of food, Feed now only ({'title': 'Out of food — 7C3E8262BA4F', 'text': 'The feeding at 09:57 was not given.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at every feeding time )
- pass: 131: the card went as soon as the server took Feed now
- pass: 131: the next try empty again: the alarm and the card are back (47 s)
- pass: 131: the server counts two (2)
- pass: 131: the card counts two (2 feedings in a row were not given, the last at 09:58.)
- pass: 131: refilled: the normal simulated chamber
- pass: 131: Feed now after the refill: ok (53 s)
- pass: 131: the alarm closed, the count back to 0 (({'open': False}, 0))
- pass: 131: the card gone in the app ({})
- pass: 131: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 14:29 UTC (tools/test-runner/e2e.py 131, the simulated chamber, 206 s): pass, 13 of 13 checks

- pass: 131: the chamber simulated with nothing coming
- pass: 131: the board opened fully, timed out and reported `empty` (50 s, steps 1700)
- pass: 131: the alarm open, reason empty, one feeding missed (({'open': True, 'reason': 'empty', 'since': 1795789615}, 1))
- pass: 131: the app's card Out of food, Feed now only ({'title': 'Out of food — 7C3E8262BA4F', 'text': 'The feeding at 16:26 was not given.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at every feeding time )
- pass: 131: the card went as soon as the server took Feed now
- pass: 131: the next try empty again: the alarm and the card are back (64 s)
- pass: 131: the server counts two (2)
- pass: 131: the card counts two (2 feedings in a row were not given, the last at 16:28.)
- pass: 131: refilled: the normal simulated chamber
- pass: 131: Feed now after the refill: ok (39 s)
- pass: 131: the alarm closed, the count back to 0 (({'open': False}, 0))
- pass: 131: the card gone in the app ({})
- pass: 131: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 15:55 UTC (tools/test-runner/e2e.py 131, the simulated chamber, 193 s): pass, 13 of 13 checks

- pass: 131: the chamber simulated with nothing coming
- pass: 131: the board opened fully, timed out and reported `empty` (50 s, steps 1700)
- pass: 131: the alarm open, reason empty, one feeding missed (({'open': True, 'reason': 'empty', 'since': 1795794807}, 1))
- pass: 131: the app's card Out of food, Feed now only ({'title': 'Out of food — 7C3E8262BA4F', 'text': 'The feeding at 17:53 was not given.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at every feeding time )
- pass: 131: the card went as soon as the server took Feed now
- pass: 131: the next try empty again: the alarm and the card are back (49 s)
- pass: 131: the server counts two (2)
- pass: 131: the card counts two (2 feedings in a row were not given, the last at 17:54.)
- pass: 131: refilled: the normal simulated chamber
- pass: 131: Feed now after the refill: ok (39 s)
- pass: 131: the alarm closed, the count back to 0 (({'open': False}, 0))
- pass: 131: the card gone in the app ({})
- pass: 131: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 18:34 UTC (tools/test-runner/e2e.py 131, the simulated chamber, 192 s): pass, 13 of 13 checks

- pass: 131: the chamber simulated with nothing coming
- pass: 131: the board opened fully, timed out and reported `empty` (50 s, steps 1700)
- pass: 131: the alarm open, reason empty, one feeding missed (({'open': True, 'reason': 'empty', 'since': 1795804351}, 1))
- pass: 131: the app's card Out of food, Feed now only ({'title': 'Out of food — 7C3E8262BA4F', 'text': 'The feeding at 20:32 was not given.', 'steps': '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at every feeding time )
- pass: 131: the card went as soon as the server took Feed now
- pass: 131: the next try empty again: the alarm and the card are back (47 s)
- pass: 131: the server counts two (2)
- pass: 131: the card counts two (2 feedings in a row were not given, the last at 20:33.)
- pass: 131: refilled: the normal simulated chamber
- pass: 131: Feed now after the refill: ok (38 s)
- pass: 131: the alarm closed, the count back to 0 (({'open': False}, 0))
- pass: 131: the card gone in the app ({})
- pass: 131: no crash record before or after (('crash: no record', 'crash: no record'))

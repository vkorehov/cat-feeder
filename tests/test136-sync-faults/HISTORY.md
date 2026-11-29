# test136-sync-faults: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### End to end 2026-11-27 14:37 UTC (tools/test-runner/e2e.py 136, the simulated chamber, 173 s): pass, 17 of 17 checks

- pass: 136: the order told to the board
- pass: 136: the radio off during the feeding
- pass: 136: the feeding ran, its report waits in the board (presence: no feeding told, a report waits)
- pass: 136: the server holds no report yet, the order still open ((0, [{'kind': 'feed', 'asked': 1795790102, 'state': 'sent'}]))
- pass: 136: the app keeps Feed now off: a feeding is in progress ([])
- pass: 136: the radio back: the report arrives (1)
- pass: 136: one report, ok, with its number ([{'device': '7C3E8262BA4F', 'result': 'ok', 'servings': 1, 'steps': 925, 'fill_before': 7, 'fill_after': 0, 'at': 1795790141, 'received': 1795790148, 'home_err': -11, 'bat_min': 755, 'seq': 7, 'metric)
- pass: 136: the order closed by it, Feed now back (([], ['feed']))
- pass: 136: two more check-ins: no second report, no second feeding ((0, 'presence: next feeding in 1440 s', 'feedlog: newest 7, last order 1795790102'))
- pass: 136: the next order told to the board
- pass: 136: the board restarted in the feeding
- pass: 136: the feeding reported as reset after the restart (0 s, {'device': '7C3E8262BA4F', 'result': 'reset', 'servings': 0, 'steps': 0, 'fill_before': 0, 'fill_after': 0, 'at': 1795790180, 'received': 1795790180, 'home_err': 0, 'seq': 8, 'metrics': {'bat': 3)
- pass: 136: the alarm open, the order closed (({'open': True, 'reason': 'reset', 'since': 1795790180}, []))
- pass: 136: the app's card says the feeder restarted, with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'The feeder restarted during the feeding. The feeding at 16:36 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n2. )
- pass: 136: the board does not feed again by itself (0)
- pass: 136: Retry: the card goes at once, an OK feeding (homed again) closes it (59 s, home_err 57)
- pass: 136: no crash record before or after (('crash: no record', 'crash: no record'))

## Obstacles

- 2026-11-27: the first run had no working cell on the board (tests/test133 HISTORY): run on USB-C 1 only, the battery
  figures in its reports mean nothing.

### End to end 2026-11-27 15:59 UTC (tools/test-runner/e2e.py 136, the simulated chamber, 210 s): **FAIL**, 16 of 17 checks

- pass: 136: the order told to the board
- pass: 136: the radio off during the feeding
- pass: 136: the feeding ran, its report waits in the board (presence: no feeding told, a report waits)
- pass: 136: the server holds no report yet, the order still open ((0, [{'kind': 'feed', 'asked': 1795794955, 'state': 'sent'}]))
- pass: 136: the app keeps Feed now off: a feeding is in progress ([])
- FAIL: 136: the radio back: the report arrives (0)
- pass: 136: one report, ok, with its number ([{'device': '7C3E8262BA4F', 'result': 'ok', 'servings': 1, 'steps': 925, 'fill_before': 7, 'fill_after': 0, 'at': 1795794991, 'received': 1795795000, 'home_err': -4, 'bat_min': 3875, 'seq': 18, 'metri)
- pass: 136: the order closed by it, Feed now back (([], ['feed']))
- pass: 136: two more check-ins: no second report, no second feeding ((0, 'presence: next feeding in 14551 s', 'feedlog: newest 18, last order 1795794955'))
- pass: 136: the next order told to the board
- pass: 136: the board restarted in the feeding
- pass: 136: the feeding reported as reset after the restart (0 s, {'device': '7C3E8262BA4F', 'result': 'reset', 'servings': 0, 'steps': 0, 'fill_before': 0, 'fill_after': 0, 'at': 1795795069, 'received': 1795795069, 'home_err': 0, 'seq': 19, 'metrics': {'bat': )
- pass: 136: the alarm open, the order closed (({'open': True, 'reason': 'reset', 'since': 1795795069}, []))
- pass: 136: the app's card says the feeder restarted, with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'The feeder restarted during the feeding. The feeding at 17:57 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n2. )
- pass: 136: the board does not feed again by itself (0)
- pass: 136: Retry: the card goes at once, an OK feeding (homed again) closes it (58 s, home_err -11)
- pass: 136: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 16:51 UTC (tools/test-runner/e2e.py 136, the simulated chamber, 172 s): pass, 17 of 17 checks

- pass: 136: the order told to the board
- pass: 136: the radio off during the feeding
- pass: 136: the feeding ran, its report waits in the board (presence: no feeding told, a report waits)
- pass: 136: the server holds no report yet, the order still open ((0, [{'kind': 'feed', 'asked': 1795798150, 'state': 'sent'}]))
- pass: 136: the app keeps Feed now off: a feeding is in progress ([])
- pass: 136: the radio back: the report arrives (1)
- pass: 136: one report, ok, with its number ([{'device': '7C3E8262BA4F', 'result': 'ok', 'servings': 1, 'steps': 924, 'fill_before': 7, 'fill_after': 0, 'at': 1795798190, 'received': 1795798195, 'home_err': -12, 'bat_min': 4064, 'seq': 21, 'metr)
- pass: 136: the order closed by it, Feed now back (([], ['feed']))
- pass: 136: two more check-ins: no second report, no second feeding ((0, 'presence: next feeding in 11392 s', 'feedlog: newest 21, last order 1795798150'))
- pass: 136: the next order told to the board
- pass: 136: the board restarted in the feeding
- pass: 136: the feeding reported as reset after the restart (0 s, {'device': '7C3E8262BA4F', 'result': 'reset', 'servings': 0, 'steps': 0, 'fill_before': 0, 'fill_after': 0, 'at': 1795798227, 'received': 1795798227, 'home_err': 0, 'seq': 22, 'metrics': {'bat': )
- pass: 136: the alarm open, the order closed (({'open': True, 'reason': 'reset', 'since': 1795798227}, []))
- pass: 136: the app's card says the feeder restarted, with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'The feeder restarted during the feeding. The feeding at 18:50 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n2. )
- pass: 136: the board does not feed again by itself (0)
- pass: 136: Retry: the card goes at once, an OK feeding (homed again) closes it (57 s, home_err -7)
- pass: 136: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 18:57 UTC (tools/test-runner/e2e.py 136, the simulated chamber, 162 s): pass, 17 of 17 checks

- pass: 136: the order told to the board
- pass: 136: the radio off during the feeding
- pass: 136: the feeding ran, its report waits in the board (presence: no feeding told, a report waits)
- pass: 136: the server holds no report yet, the order still open ((0, [{'kind': 'feed', 'asked': 1795805721, 'state': 'sent'}]))
- pass: 136: the app keeps Feed now off: a feeding is in progress ([])
- pass: 136: the radio back: the report arrives (1)
- pass: 136: one report, ok, with its number ([{'device': '7C3E8262BA4F', 'result': 'ok', 'servings': 1, 'steps': 925, 'fill_before': 7, 'fill_after': 0, 'at': 1795805765, 'received': 1795805773, 'home_err': 0, 'bat_min': 4080, 'seq': 40, 'metric)
- pass: 136: the order closed by it, Feed now back (([], ['feed']))
- pass: 136: two more check-ins: no second report, no second feeding ((0, 'presence: next feeding in 3814 s', 'feedlog: newest 40, last order 1795805721'))
- pass: 136: the next order told to the board
- pass: 136: the board restarted in the feeding
- pass: 136: the feeding reported as reset after the restart (0 s, {'device': '7C3E8262BA4F', 'result': 'reset', 'servings': 0, 'steps': 0, 'fill_before': 0, 'fill_after': 0, 'at': 1795805803, 'received': 1795805803, 'home_err': 0, 'seq': 41, 'metrics': {'bat': )
- pass: 136: the alarm open, the order closed (({'open': True, 'reason': 'reset', 'since': 1795805803}, []))
- pass: 136: the app's card says the feeder restarted, with Retry ({'title': 'Feeder stuck — 7C3E8262BA4F', 'text': 'The feeder restarted during the feeding. The feeding at 20:56 was not given.', 'steps': '1. Take the food container off and tip the granules out.\n2. )
- pass: 136: the board does not feed again by itself (0)
- pass: 136: Retry: the card goes at once, an OK feeding (homed again) closes it (43 s, home_err 8)
- pass: 136: no crash record before or after (('crash: no record', 'crash: no record'))

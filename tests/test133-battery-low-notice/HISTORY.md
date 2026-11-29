# test133-battery-low-notice: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 32 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 41 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 120 s): pass

11/11 checks pass.


### Automated run 2026-11-26 (run.py, 39 s): pass

11/11 checks pass.


### Automated run 2026-11-26 (run.py, 119 s): pass

11/11 checks pass.


## Obstacles

None yet.

### End to end 2026-11-27 08:01 UTC (tools/test-runner/e2e.py 133, the simulated chamber, 99 s): pass, 10 of 10 checks

- pass: 133: the battery reading faked at 3450 mV
- pass: 133: USB-C 1 out (relay box)
- pass: 133: the server says battery low after a check-in on the cell (3 s, bat 3450 mV, charging False)
- pass: 133: the app's card Battery low, nothing to tap ({'title': 'Battery low — 7C3E8262BA4F', 'text': '5 % left (3.45 V). It switches itself off when the battery gets too low to turn the motor; you are told again with every serving until it is charged.',)
- pass: 133: a serving on the low battery: fed, the report carries bat_min (60 s, bat_min 3450)
- pass: 133: still battery low after it (True)
- pass: 133: USB-C 1 back in, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611270751)
- pass: 133: on USB power with the real reading: no longer low (3450)
- pass: 133: the card gone in the app ({})
- pass: 133: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 14:31 UTC (e2e.py 133): not valid, the board had no working cell

After the relay box unplugged USB-C 1 the board went silent and the run failed at "the server says battery low".
Measured after the plug: `metrics` boots=1 and hbnw=0 (everything kept across sleeps lost: the board was without
power), and on USB power `bat` read 1812, 526, 288, 119, 3731, 3957 mV in six reads a few seconds apart, spread up
to 984 mV (a connected cell holds the line; this is the charger on open battery terminals). Why the cell did not
hold the line was not measured; found afterwards by the user: a bad crimp on the JST plug's positive pin, the wire
came off easily when pulled (the cells were re-soldered the same afternoon, two in parallel). Not a firmware or
test fault; test133 and test134 end to end wait for a working cell.

### End to end 2026-11-27 15:34 UTC (tools/test-runner/e2e.py 133, the simulated chamber, 116 s): **FAIL**, 9 of 10 checks

- pass: 133: the battery reading faked at 3450 mV
- pass: 133: USB-C 1 out (relay box)
- pass: 133: the server says battery low after a check-in on the cell (4 s, bat 3450 mV, charging False)
- FAIL: 133: the app's card Battery low, nothing to tap ({'title': 'Feeder offline — 7C3E8262BA4F', 'text': 'No check-in since not known yet. It may still feed by itself: without the server it gives one serving every 7 hours. The feeding at 17:00 was not gi)
- pass: 133: a serving on the low battery: fed, the report carries bat_min (48 s, bat_min 3450)
- pass: 133: still battery low after it (True)
- pass: 133: USB-C 1 back in, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611271525)
- pass: 133: on USB power with the real reading: no longer low (3450)
- pass: 133: the card gone in the app ({})
- pass: 133: no crash record before or after (('crash: no record', 'crash: no record'))

### End to end 2026-11-27 15:44 UTC (tools/test-runner/e2e.py 133, the simulated chamber, 95 s): pass, 10 of 10 checks

- pass: 133: the battery reading faked at 3450 mV
- pass: 133: USB-C 1 out (relay box)
- pass: 133: the server says battery low after a check-in on the cell (4 s, bat 3450 mV, charging False)
- pass: 133: the app's card Battery low, nothing to tap ({'title': 'Battery low — 7C3E8262BA4F', 'text': '5 % left (3.45 V). It switches itself off when the battery gets too low to turn the motor; you are told again with every serving until it is charged.',)
- pass: 133: a serving on the low battery: fed, the report carries bat_min (61 s, bat_min 3450)
- pass: 133: still battery low after it (True)
- pass: 133: USB-C 1 back in, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611271525)
- pass: 133: on USB power with the real reading: no longer low (4021)
- pass: 133: the card gone in the app ({})
- pass: 133: no crash record before or after (('crash: no record', 'crash: no record'))

### 2026-11-27 afternoon: a second cell soldered in parallel; e2e 133 pass 10 of 10

The first run on the two cells failed one check: the card was "Feeder offline ... The feeding at 17:00 was not
given", an alarm left from the hour the board was off the bench, which ranks above the battery notice. e2e.py now
clears a left-over alarm before every case. One feeding on the cells alone with the real reading (USB-C 1 out by the
relay box): 3946 mV at rest, lowest 3684 mV in its moves, result ok, home error -15 steps, no crash record.

### End to end 2026-11-27 18:36 UTC (tools/test-runner/e2e.py 133, the simulated chamber, 86 s): pass, 10 of 10 checks

- pass: 133: the battery reading faked at 3450 mV
- pass: 133: USB-C 1 out (relay box)
- pass: 133: the server says battery low after a check-in on the cell (3 s, bat 3450 mV, charging False)
- pass: 133: the app's card Battery low, nothing to tap ({'title': 'Battery low — 7C3E8262BA4F', 'text': '5 % left (3.45 V). It switches itself off when the battery gets too low to turn the motor; you are told again with every serving until it is charged.',)
- pass: 133: a serving on the low battery: fed, the report carries bat_min (47 s, bat_min 3450)
- pass: 133: still battery low after it (True)
- pass: 133: USB-C 1 back in, the console answers (feeder-build main 0.1+gc049ebf-dirty-202611271827)
- pass: 133: on USB power with the real reading: no longer low (3450)
- pass: 133: the card gone in the app ({})
- pass: 133: no crash record before or after (('crash: no record', 'crash: no record'))

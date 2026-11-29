# test122-main-hbn-sleep: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 377 s): pass

13/13 checks pass.


### Automated run 2026-11-27 (run.py, 416 s): **FAIL**

11/13 checks pass. Failed: 3: 6 check-ins through the sleep, each 20 s + its own time apart (spread <= 2 s) ([23, 22, 21, 23, 22, 16]); 6: the check-in after it says usbw 1 ({'blocks': 103, 'boots': 390, 'ch': 11, 'crash': 0, 'dhcp': 13, 'fails': 0, 'free': 230756, 'hbnw': 1, 'join': 214, 'minfree': 224888, 'rssi': -39, 'rst': '75', 'scan': 1034, 'sw': 0, 'tdie': 245, 'up': 1, 'usbw': 0, 'vdd': 3334}).


### Automated run 2026-11-27 (run.py, 665 s): **FAIL**

10/13 checks pass. Failed: 3: each a wake by the RTC: hbnw grows by one ([1, 1, 1, 1, 1, 1, 1]); 4: the board woke for it by its RTC, fed and reported (no report); 6: usbw counted it ((0, 0)).


## Obstacles

None yet.

# test122-main-hbn-sleep: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 421 s): **FAIL**

11/13 checks pass. Failed: 3: 6 check-ins through the sleep, each 20 s + its own time apart (spread <= 2 s) ([23, 23, 30, 22, 23, 22]); 6: this boot a wake by USB (hbn: command not found.).


### Automated run 2026-12-02 (run.py, 439 s): **FAIL**

11/13 checks pass. Failed: 3: 6 check-ins through the sleep, each 20 s + its own time apart (spread <= 2 s) ([21, 43, 25, 22, 22, 22]); 3: each check-in after one wake by the RTC (hbnw 1, the same boots) (([1, 1, 1, 2, 1, 1, 1], [24, 24, 24, 24, 24, 24, 24])).


### Automated run 2026-12-02 (run.py, 400 s): **FAIL**

12/13 checks pass. Failed: 7: the motor's position kept through the sleeps: the short homing from the rest position finds its edge (motor: home at 420).


### Automated run 2026-11-27 (run.py, 377 s): pass

13/13 checks pass.


### Automated run 2026-11-27 (run.py, 416 s): **FAIL**

11/13 checks pass. Failed: 3: 6 check-ins through the sleep, each 20 s + its own time apart (spread <= 2 s) ([23, 22, 21, 23, 22, 16]); 6: the check-in after it says usbw 1 ({'blocks': 103, 'boots': 390, 'ch': 11, 'crash': 0, 'dhcp': 13, 'fails': 0, 'free': 230756, 'hbnw': 1, 'join': 214, 'minfree': 224888, 'rssi': -39, 'rst': '75', 'scan': 1034, 'sw': 0, 'tdie': 245, 'up': 1, 'usbw': 0, 'vdd': 3334}).


### Automated run 2026-11-27 (run.py, 665 s): **FAIL**

10/13 checks pass. Failed: 3: each a wake by the RTC: hbnw grows by one ([1, 1, 1, 1, 1, 1, 1]); 4: the board woke for it by its RTC, fed and reported (no report); 6: usbw counted it ((0, 0)).


## Obstacles

- 2026-12-03 07:26 run: two failures. (1) Step 6: `hbn` typed 4.9 s after the plug was answered `hbn: command not
  found.` -> most likely a stray byte in front of the first line on the port just back (the later commands answered) ->
  run.py asks the state until it is answered (8 s bound). (2) Step 3 again: one check-in 30 s after the last
  (05:27:28Z -> 05:27:58Z; others 22-23 s), this time with `hbnw 1`, `fails 0`, `up 1` and normal join / scan / dhcp at
  both check-ins: the connect was not slow and no contact failed, so the 8 s were spent awake after the earlier
  check-in or in the sleep itself. Not found: on the cell there is no console. Open: the awake time of the last wake
  as a check-in metric would show it.
- 2026-12-03 00:09 (the rerun after the rest-position fix; step 7 passed, `home (short) at 373`): step 3 failed, one
  of the 7 wakes on the cell did not reach the server: check-ins 43 s apart once (22:09:14Z -> 22:09:57Z), the board's
  own counters at the next one `fails 1`, `hbnw 2` -> one failed contact; its cause is not known (no console on the
  cell; join 238 ms, scan 938 ms and rssi -45 around it are normal; the server ran, nothing else used the bench) ->
  the board recovered at the next wake by itself, as designed (three in a row are needed for the setup firmware).
  Open: rerun to see whether it repeats.
- 2026-12-02: step 7 failed, `motor: home at 420` in place of `home (short)` -> since MOTOR_RATE went to 320 steps/s
  the move onto the rest edge ran its ramp down ~120 steps further (parked at 529-530, not 413), so the short homing's
  250 steps back no longer reached the magnet and every feeding did the full homing -> the rest-edge move runs at
  HOME_REST_RATE 100 steps/s again and HOME_REST_STEPS is the measured 374 (the homing at 320 sets its zero ~40 steps
  later); on the bench then: parked at 373-374, `home (short) at 372-373` three times (motor.h, motor.c).

# test101-usb-plug-wake-ble-sleep: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test121-usb-plug-wake-ble-sleep (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-12-03 (run.py, 192 s): **FAIL**

59/60 checks pass. Failed: cycle 8: USB-C 1 out: asleep, found within 6 s. Stopped at: cycle 8.


### Automated run 2026-12-03 (run.py, 99 s): **FAIL**

24/25 checks pass. Failed: cycle 3: USB-C 1 out: asleep, found within 6 s. Stopped at: cycle 3.


### Automated run 2026-12-02 (run.py, 76 s): **FAIL**

6/7 checks pass. Failed: cycle 1: plugged: the console back, `usb plugged` the evlog's latest USB event within 15 s (15.6 s). Stopped at: cycle 1: plugged: the console back, `usb plugged` the evlog's latest USB event within 15 s.


## Obstacles
- 2026-12-03 09:09: cycle 8 "asleep, found within 6 s" failed (not found in the scan's 10 s; cycles 2-7 took
  1.8-5.3 s) on the setup firmware with the cable-start hold -> the known reception problem (test100 HISTORY: the
  phone hears ~40 % of the adverts), not the new firmware: nothing in the sleep path changed. Open with test100.
- 2026-12-03 09:14: the bench went offline in the middle of a restore (the home LAN and every USB device gone from the
  VM: the Mac left the desk). The board was left in its setup firmware, this phone removed as its user. First step of
  the next session: `register` + `switch_to_main now`, relay box checked.

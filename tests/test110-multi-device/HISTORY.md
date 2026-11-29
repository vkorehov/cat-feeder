# test110-multi-device: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test111-multi-device (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 113 s): pass

27/27 checks pass.


### Automated run 2026-11-27 (run.py, 112 s): pass

27/27 checks pass.


### Obstacles of the first runs on the feeder

- 2026-11-26 UTC: the app checks looked for "online" and the Wi-Fi name in the status text, both removed from it on the user's word (2026-11-26); they now read the row as drawn (`row <id> wifi 0|1 ... name <id> · <SSID>` in the app's log). One failing batch was caused by a second test run on the same board (test102 HISTORY).

### Automated run 2026-11-26 (run.py, 112 s): pass

27/27 checks pass.


### Automated run 2026-11-26 (run.py, 98 s): **FAIL**

16/27 checks pass. Failed: app: the board listed and online (None); app: the board's network shown (the SSID from its check-in) (None); app: second Feeder online after its check-in (None); app: second Feeder's network shown (None); app: the board still online next to it (None); app: second Feeder offline when it stopped (None); app: the board online throughout (None); app: second Feeder deleted ([]); app: the board still listed after the delete (None); server: this phone registered as a user (when it was issued the PIN) (0); app: the board deleted ({'error': 'no result from the phone'}).


### Automated run 2026-11-26 (run.py, 141 s): **FAIL**

26/27 checks pass. Failed: setup Done (0.0 s). Harness checks failed: setup: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 122 s): **FAIL**

18/27 checks pass. Failed: app: the board listed and online (Last check-in: 23:55); app: the board's network shown (the SSID from its check-in) (Last check-in: 23:55); app: second Feeder listed, not seen yet (Last check-in: none yet); app: second Feeder online after its check-in (Last check-in: 23:56); app: second Feeder's network shown (Last check-in: 23:56); app: the board still online next to it (Last check-in: 23:56); app: second Feeder offline when it stopped (Last check-in: 23:56); app: the board online throughout (Last check-in: 23:56); app: the board still listed after the delete (Last check-in: 23:56).


## Obstacles

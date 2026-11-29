# test117-crash-record-to-server: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test128-crash-record-to-server (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 114 s): pass

7/7 checks pass.


### Automated run 2026-11-27 (run.py, 127 s): **FAIL**

7/7 checks pass. Harness checks failed: no TCP left after step 7's upload (no lwip line in `mem`: no network stack up?).


### Automated run 2026-11-27 (run.py, 154 s): **FAIL**

6/7 checks pass. Failed: step 7: one record with count 2 ([]).


### Automated run 2026-11-27 (run.py, 118 s): pass

7/7 checks pass.


### Obstacles of the first runs on the feeder

- 2026-11-26 UTC: step 5 removed the phone as the board's user after it had stopped the server (connection refused, the script died and left its deliberate crash record, which stopped the batch). Reordered: unregister, then server_stop.

### Automated run 2026-11-26 (run.py, 124 s): pass

7/7 checks pass.


## Obstacles

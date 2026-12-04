# test120-presence-retry: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test125-presence-retry (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-12-03 (run.py, 298 s): pass

43/43 checks pass.


### Automated run 2026-12-03 (run.py, 283 s): pass

43/43 checks pass.


### Automated run 2026-12-03 (run.py, 60 s): **FAIL**

5/7 checks pass. Failed: start: the board's check-in interval held at 3600 s (every 15 s); restored: the server up, the main firmware with the bench network, its normal check-in interval, the feeding mode as found (main, every 15 s (server 60 s), feed mode real (was feed mode real)). Stopped at: start: the board's check-in interval held at 3600 s.


### Automated run 2026-12-02 (run.py, 20 s): **FAIL**

4/5 checks pass. Failed: start: the motor re-homed (`motor home`, the Hall on). Stopped at: start: the motor re-homed (`motor home`, the Hall on).


## Obstacles

- `motor home` before the test did not end on the magnet: 0me[0m[0m
[0mmotor: off
motor: off
motor: home (short) at 372
[36mbouffalolab />[0m[0m
[0m[36mbouffalolab />[0m (2026-12-02, automated run)

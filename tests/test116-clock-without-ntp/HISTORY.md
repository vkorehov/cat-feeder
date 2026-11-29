# test116-clock-without-ntp: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test138-clock-without-ntp (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-28 (run.py, 51 s): pass

11/11 checks pass.


### Automated run 2026-11-28 (run.py, 123 s): **FAIL**

9/11 checks pass. Failed: main -> setup (no user) (main); 30 s off in the setup firmware: its check-in set it, the main firmware reads it within 2 s of UTC (main after 0 s, off +29.2 s).


### Automated run 2026-11-28 (run.py, 51 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 51 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 52 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 53 s): pass

11/11 checks pass.


### Automated run 2026-11-27 (run.py, 48 s): pass

11/11 checks pass.


### Automated run 2026-11-26 (run.py, 52 s): pass

11/11 checks pass.


## Obstacles

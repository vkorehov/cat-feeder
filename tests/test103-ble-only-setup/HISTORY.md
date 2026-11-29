# test103-ble-only-setup: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test116-ble-only-setup (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 118 s): pass

16/16 checks pass.

- unplugged: app opened -> result: 16.3 s (allowed: the setup on the cell (user))
- battery start: app opened -> result: 27.9 s (allowed: the setup on the cell (user))


### Automated run 2026-11-27 (run.py, 96 s): pass

16/16 checks pass.


### Automated run 2026-11-27 (run.py, 109 s): pass

16/16 checks pass.

- unplugged: app opened -> result: 24.6 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 95 s): pass

16/16 checks pass.


### Automated run 2026-11-26 (run.py, 111 s): **FAIL**

10/11 checks pass. Failed: USB back in: the board's own plug edge. Stopped at: USB back in: the board's own plug edge.


### Automated run 2026-11-26 (run.py, 103 s): **FAIL**

10/11 checks pass. Failed: USB back in: the board's own plug edge. Stopped at: USB back in: the board's own plug edge.


### Automated run 2026-11-26 (run.py, 117 s): **FAIL**

10/11 checks pass. Failed: USB back in: the board's own plug edge. Stopped at: USB back in: the board's own plug edge.

- unplugged: app opened -> result: 21.4 s (allowed: the setup on the cell (user))
- battery start: app opened -> result: 16.4 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 100 s): **FAIL**

4/5 checks pass. Failed: unplugged: set up from the app on battery (PIN, no dialog) (0.0 s, pairing None). Stopped at: unplugged: set up from the app on battery (PIN, no dialog). Harness checks failed: unplugged: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 108 s): **FAIL**

8/9 checks pass. Failed: battery start: set up from the app on battery (PIN, no dialog) (10.5 s, pairing ). Stopped at: battery start: set up from the app on battery (PIN, no dialog).

- unplugged: app opened -> result: 25.4 s (allowed: the setup on the cell (user))


## Obstacles

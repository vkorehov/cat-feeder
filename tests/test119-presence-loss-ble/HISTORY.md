# test119-presence-loss-ble: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test117-presence-loss-ble (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 183 s): pass

19/19 checks pass.


### Automated run 2026-11-27 (run.py, 165 s): **FAIL**

19/19 checks pass. Harness checks failed: setup (t117-gone): app opened -> result under 15 s (15.2 s).


### Automated run 2026-11-27 (run.py, 169 s): **FAIL**

19/19 checks pass. Harness checks failed: setup (t117-gone): app opened -> result under 15 s (15.8 s).


### Automated run 2026-11-26 (run.py, 171 s): pass

18/18 checks pass.

- setup (t117-gone): app opened -> result: 18.7 s (allowed: the setup on the cell (user))
- setup (the bench network): app opened -> result: 18.5 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 189 s): **FAIL**

17/18 checks pass. Failed: USB-C 1 back in: the board's own plug edge.

- setup (t117-gone): app opened -> result: 37.3 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 193 s): **FAIL**

17/18 checks pass. Failed: USB-C 1 back in: the board's own plug edge.

- setup (t117-gone): app opened -> result: 22.8 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 178 s): **FAIL**

19/19 checks pass. Harness checks failed: setup (t117-gone): app opened -> result under 15 s (15.5 s).


### Automated run 2026-11-26 (run.py, 297 s): **FAIL**

13/18 checks pass. Failed: start: set up from the app (56.9 s); server back, on battery: the phone sets the network (9.8 s); network gone: saved without checking (no result from the phone); network gone: the phone sets the real network at once (0.0 s); USB-C 1 back in: the board's own plug edge. Harness checks failed: setup (t117-gone): app opened -> result under 15 s (none); setup (the bench network): app opened -> result under 15 s (none).

- setup (the bench network): app opened -> result: 56.9 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 221 s): **FAIL**

13/18 checks pass. Failed: start: set up from the app (0.0 s); network gone: saved without checking (no result from the phone); network gone: the phone sets the real network at once (21.2 s); network back: present at the server (30 s after the setup started); network back: no BLE again (7C3E8262BA4F). Harness checks failed: setup (the bench network): app opened -> result under 15 s (none); setup (t117-gone): app opened -> result under 15 s (none); setup (the bench network): app opened -> result under 15 s (21.2 s).


### Automated run 2026-11-26 (run.py, 309 s): **FAIL**

14/18 checks pass. Failed: start: set up from the app (58.1 s); network gone: saved without checking (no result from the phone); network gone: the phone sets the real network at once (0.0 s); USB-C 1 back in: the board's own plug edge. Harness checks failed: setup (t117-gone): app opened -> result under 15 s (none); setup (the bench network): app opened -> result under 15 s (none).

- setup (the bench network): app opened -> result: 58.1 s (allowed: the setup on the cell (user))
- setup (the bench network): app opened -> result: 17.8 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 213 s): **FAIL**

17/18 checks pass. Failed: network gone: the phone sets the real network at once (0.0 s). Harness checks failed: setup (t117-gone): app opened -> result under 15 s (15.6 s); setup (the bench network): app opened -> result under 15 s (none).


## Obstacles

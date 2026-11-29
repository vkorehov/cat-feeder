# test112-usb-handover-to-main: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test127-usb-handover-to-full (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 73 s): pass

10/10 checks pass.


### Automated run 2026-11-27 (run.py, 87 s): pass

10/10 checks pass.


### Obstacles of the first runs on the feeder

- 2026-11-26 UTC: **the script removed the phone as the board's user after it had stopped the server** (hold_setup inside the server-down case): connection refused, the script died. The server is now stopped just before the plug (`before_plug`), the phone stays removed for that case.
- 2026-11-26 UTC: **"no network stored" read "410"**: with no network the setup firmware's check-in task never updated its state, so `switch_to_main` kept the last check-in's outcome. Fixed (firmware/bl616_setup/switch_to_main.c: the state as it is now); LEAKCAM's switch_to_full.c already sets it. The test polls the state for 5 s after `switch_to_main now`.
- 2026-11-26 UTC: `make flash` in bl616_setup wrote the old binary: it does not build. `make` first (firmware/README.md).
- 2026-11-26 UTC, OPEN: **"plug, server down: the check-in fails, the setup firmware stays" failed in 2 of 4 runs** with `switch_to_main: command not found` 4 s after the plug (the answer of a shell without that command: the main firmware), the phone found the setup firmware advertising 3 s later. By hand the same steps gave `check-in failed: setup stays` 2 s after the plug. The run prints the event log when it fails again.

### Automated run 2026-11-26 (run.py, 80 s): pass

10/10 checks pass.


### Automated run 2026-11-26 (run.py, 84 s): **FAIL**

9/10 checks pass. Failed: plug, server down: the check-in fails, the setup firmware stays (switch_to_main: command not found.).


### Automated run 2026-11-26 (run.py, 99 s): **FAIL**

9/10 checks pass. Failed: no network stored: the setup firmware stays (switch_to_main: 410, no phone left: setup stays (state 0x19 detail 410), main 0.1+gc049ebf-dirty-202611262324).


### Automated run 2026-11-26 (run.py, 84 s): **FAIL**

8/10 checks pass. Failed: plug, server down: the check-in fails, the setup firmware stays (switch_to_main: command not found.); no network stored: the setup firmware stays (switch_to_main: 410, no phone left: setup stays (state 0x19 detail 410), main 0.1+gc049ebf-dirty-202611262313).


### Automated run 2026-11-26 (run.py, 98 s): **FAIL**

8/10 checks pass. Failed: plug, server down: the check-in fails, the setup firmware stays (switch_to_main
[WPA]: command not found.
bouffalolab />
bouffalolab />); no network stored: the setup firmware stays (switch_to_main: 410, no phone left: setup stays (state 0x19 detail 410), main 0.1+gc049ebf-dirty-202611262043).


### Automated run 2026-11-26 (run.py, 89 s): **FAIL**

8/10 checks pass. Failed: plug, server down: the check-in fails, the setup firmware stays (switch_to_main
sm_connect_ind: command not found.
bouffalolab />
bouffalolab />); no network stored: the setup firmware stays (switch_to_main: 410, no phone left: setup stays (state 0x19 detail 410), main 0.1+gc049ebf-dirty-202611262043).


### Automated run 2026-11-26 (run.py, 111 s): **FAIL**

9/10 checks pass. Failed: no network stored: the setup firmware stays (switch_to_main: 410, no phone left: setup stays (state 0x19 detail 410), main 0.1+gc049ebf-dirty-202611262043).


## Obstacles

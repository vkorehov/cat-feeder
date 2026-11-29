# test102-wifi-setup-from-phone: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test106-wifi-setup-from-phone (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 191 s): pass

23/23 checks pass.


### Automated run 2026-11-27 (run.py, 197 s): pass

23/23 checks pass.


### Automated run 2026-11-27 (run.py, 190 s): **FAIL**

23/23 checks pass. Harness checks failed: save without checking: app opened -> result under 15 s (15.9 s).


### Automated run 2026-11-27 (run.py, 225 s): **FAIL**

23/23 checks pass. Harness checks failed: save without checking: app opened -> result under 15 s (15.9 s).


### Obstacles of the first runs on the feeder

- 2026-11-26 UTC: **every app setup ended "no result from the phone" after 45 s although the board stored the network.** After a Done the app asks for the feeding alarm's permissions; Do Not Disturb access was not granted on the bench phone, so Android's settings page covered the app and the driver never saw the answer. LEAKCAM's phone.ready() grants the three permissions over adb; the feeder's copy lacked the lines. Added (tools/test-runner/phone.py), with `feeder_quiet`. Found by a screenshot; my first diagnosis (the offline card) was wrong.
- 2026-11-26 UTC: one batch's results were spoilt by a second test102 I had started by hand for screenshots and that still ran: never two runs on one board and phone.
- 2026-11-26 UTC, `--battery`: **"USB-C 1 back in: the board's own plug edge" failed**: only the setup firmware wrote the plug into the event log. The main firmware now logs every plug and unplug, the plug that woke it from HBN, and the USB state at a start that is not a wake (firmware/bl616_main/main.c, hbn_sleep.c).

### Automated run 2026-11-26 (run.py, 192 s): pass

23/23 checks pass.


### Automated run 2026-11-26 (run.py, 54 s): pass

7/7 checks pass. (on battery)

- setup: app opened -> result: 16.4 s (allowed: the setup on the cell (user))


### Automated run 2026-11-26 (run.py, 62 s): **FAIL**

6/7 checks pass. Failed: USB-C 1 back in: the board's own plug edge. (on battery)


### Automated run 2026-11-26 (run.py, 190 s): **FAIL**

23/23 checks pass. Harness checks failed: save without checking: app opened -> result under 15 s (15.2 s).


### Automated run 2026-11-26 (run.py, 64 s): **FAIL**

6/7 checks pass. Failed: USB-C 1 back in: the board's own plug edge. (on battery)


### Automated run 2026-11-26 (run.py, 172 s): **FAIL**

14/21 checks pass. Failed: save without checking: said so (28.8 s); save without checking: the new network stored; save without checking: its check-in fails, the setup firmware stays; change back: Done (0.0 s); 1 setups in a row: every one Done (0/1); after the reset: Done with no Forget by hand (0.0 s, pairing None); restored: the main firmware with the bench network (setup). Harness checks failed: save without checking: app opened -> result under 15 s (28.8 s); change back: app opened -> result under 15 s (none); repeat 1: app opened -> result under 15 s (none); after a reset: app opened -> result under 15 s (none); restore: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 91 s): **FAIL**

5/7 checks pass. Failed: 1 setups on battery: every one found and Done (0/1, found after 5 s); USB-C 1 back in: the board's own plug edge. (on battery) Harness checks failed: setup: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 298 s): **FAIL**

16/20 checks pass. Failed: first setup: Done (0.0 s, pairing None); save without checking: said so (0.0 s); change back: Done (0.0 s); 1 setups in a row: every one Done (0/1). Harness checks failed: first setup: app opened -> result under 15 s (none); save without checking: app opened -> result under 15 s (none); change back: app opened -> result under 15 s (none); repeat 1: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 265 s): **FAIL**

18/21 checks pass. Failed: save without checking: said so (0.0 s); 1 setups in a row: every one Done (0/1); after the reset: Done with no Forget by hand (0.0 s, pairing None). Harness checks failed: save without checking: app opened -> result under 15 s (none); repeat 1: app opened -> result under 15 s (none); after a reset: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 92 s): **FAIL**

5/7 checks pass. Failed: 1 setups on battery: every one found and Done (0/1, found after 6 s); USB-C 1 back in: the board's own plug edge. (on battery) Harness checks failed: setup: app opened -> result under 15 s (none).


### Automated run 2026-11-26 (run.py, 276 s): **FAIL**

17/20 checks pass. Failed: first setup: Done (0.0 s, pairing None); change back: Done (0.0 s); after the reset: Done with no Forget by hand (0.0 s, pairing None). Harness checks failed: first setup: app opened -> result under 15 s (none); save without checking: app opened -> result under 15 s (15.4 s); change back: app opened -> result under 15 s (none); after a reset: app opened -> result under 15 s (none).


## Obstacles

- the BL616 shell did not answer within 20 s of `reboot` (2026-11-27, automated run)

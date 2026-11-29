# test115-checkin-metrics: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test136-checkin-metrics (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 61 s): pass

20/20 checks pass.


### Obstacles of the first runs on the feeder

- 2026-11-27, closed by measurement: `rst` after the shell's `reboot` and after every firmware switch is 00 (seen each
  time on two days, boots 138 -> 139 the last), 08 after a watchdog reset (the flash), 7d after a power-on or a wake, 75
  after the power loss of 2026-11-27. The record's bits (bl616_glb.h): 0 power, 1 external reset pin, 2 PDS, 3
  watchdog, 4-6 CPU / system resets. The firmware's own reset sets none of them on this chip: 00 means "the firmware
  reset itself". The check now expects 00 there. Not found in a datasheet: taken from the readings.
- 2026-11-26 UTC, (was open) **"reboot: boots +1, up small, rst set" failed: boots 282 -> 283, up 1 s, rst 00.** After the shell's `reboot` the GLB reset record reads 00 on this board (the event log shows rst=00 after every firmware switch too, rst=7d after a wake or a power-on, rst=08 after a flash). metrics_boot() reads it before wdg_guard_start() as in LEAKCAM. Whether 00 is what this reset really leaves or the record is cleared earlier: not found yet.

### Automated run 2026-11-26 (run.py, 98 s): **FAIL**

19/20 checks pass. Failed: reboot: boots +1, up small, rst set (boots 282 -> 283, up 1 s, rst 00).


## Obstacles

- the BL616 shell did not answer within 20 s of `reboot` (2026-11-26, automated run)

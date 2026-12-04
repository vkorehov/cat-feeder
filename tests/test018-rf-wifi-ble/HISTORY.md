# test018-rf-wifi-ble: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

### Automated run 2026-12-02 (run.py, 310 s): **FAIL**

5/9 checks pass. Failed: firmware has no `wifi ap` (the answer: bouffalolab />); 1 m: board and phone both read the home router (board -45 dBm, phone - dBm); firmware has no `ble chan` (the answer: bouffalolab />); the phone moved to 5 m (the board's BLE level fell at least 6 dB) (not seen within 90 s).


## Obstacles

- hand step not done in 90 s: move the phone on its stand to 5 m from the board, same height, same orientation, line of sight, then step out of the line (2026-12-02, automated run)

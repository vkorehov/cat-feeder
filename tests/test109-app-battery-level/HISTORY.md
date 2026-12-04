# test109-app-battery-level: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 688 s): pass

10/10 checks pass.


### Automated run 2026-12-02 (run.py, 70 s): pass

10/10 checks pass.


### Automated run 2026-12-02 (run.py, 69 s): **FAIL**

9/10 checks pass. Failed: 7: the row is not redrawn while the level is steady (three refreshes) (1 redraws).


### Automated run 2026-12-02 (run.py, 70 s): **FAIL**

9/10 checks pass. Failed: 7: the row is not redrawn while the level is steady (three refreshes) (1 redraws).


### Automated run 2026-12-02 (run.py, 70 s): **FAIL**

9/10 checks pass. Failed: 7: the row is not redrawn while the level is steady (three refreshes) (1 redraws).


### Automated run 2026-11-27 (run.py, 79 s): pass

10/10 checks pass.


## Obstacles

- 2026-12-02: step 7 failed with one redraw of the row in 33 s of identical check-ins (it passed on 2026-11-27 by
  luck) -> the list's redraw key held the presence line, whose "Last check-in: HH:MM" changes with the minute, so the
  rows (radio, name, icons) were rebuilt each time the minute rolled -> MainActivity.render() rebuilds the rows only
  when a row's own value changes (`shownRows`); the status line below still follows the minute. The forced redraw at
  every resume went too (the notification permission is part of the compared state). 10/10 after the fix.

# test132-feeder-offline: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-11-27 (run.py, 189 s): pass

14/14 checks pass.


### Automated run 2026-11-27 (run.py, 191 s): pass

14/14 checks pass.


### Automated run 2026-11-27 (run.py, 144 s): pass

14/14 checks pass.


### Automated run 2026-11-27 (run.py, 142 s): **FAIL**

13/14 checks pass. Failed: 5: the online notice replaces the offline one.


### Automated run 2026-11-26 (run.py, 54 s): pass

14/14 checks pass.


### Automated run 2026-11-26 (run.py, 141 s): pass

14/14 checks pass.


## Obstacles

None yet.

### 2026-11-27: the "back online" notice was removed by the app (found by run.py step 5, fixed)

The app takes notifications away when the server's state no longer has their cause (DESIGN.md 9.4). The "is
offline" and "is back online" notices share one place, so the state `ok` removed "back online" as soon as the app
refreshed. PushService now marks the offline notice (`EXTRA_OFFLINE`) and MainActivity takes only that one away.

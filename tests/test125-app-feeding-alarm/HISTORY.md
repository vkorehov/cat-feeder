# test125-app-feeding-alarm: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 104 s): pass

37/37 checks pass.


### Automated run 2026-12-03 (run.py, 144 s): **FAIL**

34/37 checks pass. Failed: 1/4: reset: the full-screen alarm from a dark screen within 15 s (15.8 s); 1/4: reset: it names the feeder and the case (['Out of food — 7C3E8262BA4F', 'Out of food.\n22:25', 'I SEE IT']); 1/4: reset: and the reason in words (['Out of food — 7C3E8262BA4F', 'Out of food.\n22:25', 'I SEE IT']). Harness checks failed: alarm screen (reset) under 15 s (15.8 s).


### Automated run 2026-12-03 (run.py, 102 s): pass

37/37 checks pass.


### Automated run 2026-12-02 (run.py, 101 s): pass

37/37 checks pass.


### Automated run 2026-11-27 (run.py, 118 s): pass

37/37 checks pass.


### Automated run 2026-11-27 (run.py, 151 s): **FAIL**

32/37 checks pass. Failed: 1/4: stall: the full-screen alarm from a dark screen within 15 s (not shown); 1/4: empty: the full-screen alarm from a dark screen within 15 s (not shown); 1/4: noreport: the full-screen alarm from a dark screen within 15 s (not shown); 1/4: noreport: it names the feeder and the case (['пт, 27 ноября']); 1/4: noreport: and the reason in words (['пт, 27 ноября']). Harness checks failed: alarm screen (stall) under 15 s (none); alarm screen (empty) under 15 s (none); alarm screen (noreport) under 15 s (none).


### Automated run 2026-11-27 (run.py, 99 s): **FAIL**

34/37 checks pass. Failed: 1/4: shutdown: the full-screen alarm from a dark screen within 15 s (not shown); 1/4: shutdown: it names the feeder and the case (['Feeders', '02738DABD09E · TESTNET', 'FEED NOW', 'SCHEDULE', 'Last check-in: 21:56\nLast feed: none yet\nNext feed: 22:00']); 1/4: shutdown: and the reason in words (['Feeders', '02738DABD09E · TESTNET', 'FEED NOW', 'SCHEDULE', 'Last check-in: 21:56\nLast feed: none yet\nNext feed: 22:00']). Harness checks failed: alarm screen (shutdown) under 15 s (none).


## Obstacles

None yet.
- 2026-12-03 22:27: "reset: the full-screen alarm ..." failed: the screen read was "Out of food - 7C3E8262BA4F 22:25",
  not the test's board -> test124, run right before, had left its real `empty` push on the phone (it cleared the
  alarm at the server only) -> test124 takes the app's notifications away at its end, test125 at its start
  (`ui.ack_all()`).

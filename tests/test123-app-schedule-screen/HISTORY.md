# test123-app-schedule-screen: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 174 s): pass

14/14 checks pass.


### Automated run 2026-12-02 (run.py, 173 s): pass

14/14 checks pass.


### Automated run 2026-12-02 (run.py, 167 s): pass

14/14 checks pass.


### Automated run 2026-12-02 (run.py, 185 s): **FAIL**

14/14 checks pass. Harness checks failed: Save with the server down -> said under 15 s (24.3 s).


### Automated run 2026-12-02 (run.py, 187 s): **FAIL**

14/14 checks pass. Harness checks failed: Save with the server down -> said under 15 s (24.1 s).


### Automated run 2026-12-02 (run.py, 185 s): **FAIL**

13/14 checks pass. Failed: 1: and the screen says they are the default (Tap a time to change it, use the switch to turn it off, then Save. Next feeding tomorrow 07:00.). Harness checks failed: Save with the server down -> said under 15 s (24.6 s).


### Automated run 2026-12-02 (run.py, 376 s): **FAIL**

5/14 checks pass. Failed: 1: no schedule stored: the default four times, all on ([('06:15', True), ('12:30', True), ('17:00', False), ('22:00', True)]); 1: and the screen says they are the default (Tap a time to change it, use the switch to turn it off, then Save. Next feeding tomorrow 06:15.); 2: Save: the server holds the four times, all on, in the phone's time zone ((None, [('07:00', True), ('12:00', True), ('17:00', True), ('22:00', True)], 'Europe/Riga', 'Europe/Riga')); 3: saved: the server has 12:30 ([('07:00', True), ('12:00', True), ('17:00', True), ('22:00', True)]); 4: 17:00 switched off: the server keeps its time, off ([('07:00', True), ('12:00', True), ('17:00', True), ('22:00', True)]); 6: two feedings at the same time: Save off and the reason said (('Tap a time to change it, use the switch to turn it off, then Save. Next feeding tomorrow 06:15.', [('06:15', True), ('07:00', True), ('12:30', True), ('17:00', True)])); 5: all four off: saved, the board's next check-in is told no feeding (([('07:00', True), ('12:00', True), ('17:00', True), ('22:00', True)], {'ack': 0, 'alarm': 0, 'checkin': 60, 'feed': 27491, 'main': '0.1+gdbb6bc5-dirty-202612021855', 'main_sha': 'f3cce43506cdf253e55720d5845e8f1304f1ba560886d2b805b5b843485d756e', 'main_size': 1202720, 'servings': 1})); 5: the Feeders status says no feeding planned (Schedule saved. Taken at the next check-in (any moment now).
Last check-in: 23:09
Last feed: none yet
Next feed: tomorrow 17:00); 7: the server back: Save succeeds ((None, [('06:15', True), ('12:30', True), ('17:00', False), ('22:00', True)])). Harness checks failed: open Schedule under 15 s (none); Save under 15 s (24.5 s); open Schedule again under 15 s (none); Save with the server down -> said under 15 s (24.0 s).


### Automated run 2026-12-02 (run.py, 258 s): **FAIL**

6/14 checks pass. Failed: 1: and the screen says they are the default; 6: two feedings at the same time: Save off and the reason said (('', [('07:00', True), ('07:00', True), ('12:30', True), ('17:00', False)])); 6: put right: Save on again ([('07:00', True), ('07:00', True), ('12:30', True), ('22:00', False)]); 5: all four off: saved, the board's next check-in is told no feeding (([('07:00', True), ('12:30', True), ('17:00', False), ('22:00', True)], {'ack': 0, 'alarm': 0, 'checkin': 60, 'feed': 27892, 'main': '0.1+gdbb6bc5-dirty-202612021855', 'main_sha': 'f3cce43506cdf253e55720d5845e8f1304f1ba560886d2b805b5b843485d756e', 'main_size': 1202720, 'servings': 1})); 5: the Feeders status says no feeding planned (Two feedings at the same time (07:00): change one of them to save.); 9: a change made elsewhere shows when the screen is opened again ([('07:00', False), ('07:00', False), ('12:30', True), ('22:00', True)]); 7: the server down: Not saved said, the screen stays with the times as set ((None, '')); 7: the server back: Save succeeds ((None, [('06:15', True), ('12:30', True), ('17:00', False), ('22:00', True)])). Harness checks failed: Save with the server down -> said under 15 s (23.9 s).


## Obstacles

All 2026-12-02, the first runs of run.py; every one a fault of the script or the bench, none of the app:

- Every switch read as None -> `appui.dump()` did not keep the views' `checked` attribute -> added (tools/test-runner/appui.py).
- The screen's message read as empty -> `schedule_status` is the status block; its text view is `status_text` -> `note()` in run.py.
- "Put right: Save on again" failed -> the rows are kept in the order of the day, so after 22:00 became 07:00 the
  duplicate sat in row 2, and the run changed row 4 -> it changes row 2.
- The screen showed another feeder's times (06:15) -> a batch stopped by hand before its `finally` left the earlier
  run's fake board registered to the test phone (two feeders in the list) -> the leftovers 02DD5689010F and
  024C0B38CD1E removed at the server (clear + DELETE .../phones/<phone>).
- "The screen says they are the default" failed -> `FakeBoard.register()` stores a schedule by default -> `register(schedule=False)`.
- "Save with the server down" 24 s, over the 15 s budget -> the app logs `saved: -1`, the run waited 20 s for
  `saved: \d+` -> `-?\d+`; the app itself answers within its 5 s connect timeout.
- The run's own metric rows stayed MISSING -> run.py sets them now (step times, the app's PSS).

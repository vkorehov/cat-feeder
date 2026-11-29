# test106-app-screens: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test135-app-screens (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 172 s): pass

47/47 checks pass.


### Automated run 2026-11-27 (run.py, 179 s): pass

47/47 checks pass.


### Automated run 2026-11-27 (run.py, 193 s): pass

47/47 checks pass.


### Automated run 2026-11-27 (run.py, 186 s): pass

47/47 checks pass.


### Automated run 2026-11-27 (run.py, 276 s): **FAIL**

45/47 checks pass. Failed: 3: Setup skips a board set up from this phone (not conclusive: the board did not advertise in step 1); 9: the last board deleted -> the setup screen (not shown).


### Automated run 2026-11-27 (run.py, 270 s): **FAIL**

46/47 checks pass. Failed: 3: Setup skips a board set up from this phone (not conclusive: the board did not advertise in step 1).


### Automated run 2026-11-27 (run.py, 281 s): **FAIL**

45/47 checks pass. Failed: 3: Setup skips a board set up from this phone (not conclusive: the board did not advertise in step 1); 7: acknowledged by the board: off the pending list, Feed now on again.


### Automated run 2026-11-27 (run.py, 264 s): **FAIL**

44/46 checks pass. Failed: 3: Setup skips a board set up from this phone (not conclusive: the board did not advertise in step 1); 7: taken by the board: off the pending list, Feed now on again.


### Obstacles of the first runs on the feeder

- 2026-11-26 UTC: against the local test server (a board offline after 6 s) 4 checks failed: the "Feeder offline" card pushed the row and the pending note off the screen. The app now shows no offline card for a minute after an action's answer for that board. Stale expectations updated (title "Feeding schedule", the problem card "Out of food", button texts whatever their case); the run clears any board a killed run or a demo left under its phone id. Pass against the Pi.

### Automated run 2026-11-26 (run.py, 173 s): pass

46/46 checks pass.


### Automated run 2026-11-26 (run.py, 202 s): **FAIL**

42/46 checks pass. Failed: 4: the note names the next check-in (['Feeders', 'Feeder offline — 027D42246F78', 'No check-in since 23:35. It may still feed by itself: without the server it gives one serving every 7 hours.', '1. Check that the Wi-Fi router is on and the feeder is in its range.\n2. Wi-Fi name or password changed? Bring the phone to the feeder, or plug the feeder into the phone with a USB-C cable, and tap Set up again.\n3. No light on the feeder at all: charge it with a USB-C charger.', 'SET UP AGAIN']); 5: the pending list names the Wi-Fi change (['Feeders', 'Feeder offline — 027D42246F78', 'No check-in since 23:35. It may still feed by itself: without the server it gives one serving every 7 hours.', '1. Check that the Wi-Fi router is on and the feeder is in its range.\n2. Wi-Fi name or password changed? Bring the phone to the feeder, or plug the feeder into the phone with a USB-C cable, and tap Set up again.\n3. No light on the feeder at all: charge it with a USB-C charger.', 'SET UP AGAIN']); 5: the action row did not move with the longer status ([53, 405, 477, 531] -> None); 9: the last board deleted -> the setup screen (not shown).


### Automated run 2026-11-26 (run.py, 201 s): **FAIL**

40/46 checks pass. Failed: 4: the note names the next check-in (['Feeders', 'Feeder offline — 02058F0E964A', 'No check-in since 23:31. It may still feed by itself: without the server it gives one serving every 7 hours.', '1. Check that the Wi-Fi router is on and the feeder is in its range.\n2. Wi-Fi name or password changed? Bring the phone to the feeder, or plug the feeder into the phone with a USB-C cable, and tap Set up again.\n3. No light on the feeder at all: charge it with a USB-C charger.', 'SET UP AGAIN']); 5: the pending list names the Wi-Fi change (['Feeders', 'Feeder offline — 02058F0E964A', 'No check-in since 23:31. It may still feed by itself: without the server it gives one serving every 7 hours.', '1. Check that the Wi-Fi router is on and the feeder is in its range.\n2. Wi-Fi name or password changed? Bring the phone to the feeder, or plug the feeder into the phone with a USB-C cable, and tap Set up again.\n3. No light on the feeder at all: charge it with a USB-C charger.', 'SET UP AGAIN']); 5: the action row did not move with the longer status ([53, 405, 477, 531] -> None); 6: title Schedule; 8: the failed feeding's alarm panel shows (['Feeders', 'Out of food — 02058F0E964A', 'The feeding at 23:33 was not given.', '1. Fill the food container.\n2. Tap Feed now.\nUntil then the feeder tries again at every feeding time and tells you each time.', 'FEED NOW', '02058F0E964A · TESTNET', 'FEED NOW', 'SCHEDULE', '02058F0E964A feeds at its next check-in (within 60 s).\nLast check-in: 23:34\nLast feed: 23:33 failed. Out of food.\nNext feed: none planned']); 9: the last board deleted -> the setup screen (not shown).


### Automated run 2026-11-26 (run.py, 219 s): **FAIL**

37/46 checks pass. Failed: 2: the action row: Feed now, Schedule, the three dots; 4: the note names the next check-in; 5: the pending list names the Wi-Fi change; 5: the action row did not move with the longer status ([53, 405, 477, 531] -> None); 6: Schedule opens its own screen (not shown); 6: title Schedule; 6: the four default times; 6: Back returns to Feeders; 8: the failed feeding's alarm panel shows. Harness checks failed: open Schedule under 15 s (26.2 s).


### Automated run 2026-11-26 (run.py, 338 s): **FAIL**

15/46 checks pass. Failed: 1: no boards -> the setup screen at once (not shown); 1: title Feeder setup; 1: the status block's spinner line says it looks (no spinner line); 1: the Wi-Fi fields blank; 1: the Bluetooth scan on; 1: the menu holds only Setup (['Feeders', 'Setup']); 2: the status: last check-in, last feed, next feed (Last check-in: 22:01
Last feed: 17:40
Next feed: tomorrow 07:00); 2: the action row: Feed now, Schedule, the three dots; 4: Change Wi-Fi opens its own screen; 4: the SSID filled in (HomeNet); 4: the note names the next check-in; 5: the pending list names the Wi-Fi change; 5: the action row did not move with the longer status ([53, 1733, 477, 1859] -> None); 5: the server queued it; 5: the next check-in delivers it (['alarm', 'checkin', 'feed', 'servings']); 6: Schedule opens its own screen (not shown); 6: title Schedule; 6: the four default times; 6: Back returns to Feeders; 7: Feed now asks first, naming the next check-in (Feed one serving from 02CA7FEED001? It feeds at its next check-in (any moment now).); 7: Feed now reaches the server (19.1 s); 7: the pending list names the feeding; 7: the status says when it feeds (02CA7FEED001 feeds at its next check-in (within 60 s).
Last check-in: 22:01
Last feed: 17:40
Next feed: tomorrow 07:00); 7: the next check-in is told to feed now ({'alarm': 0, 'checkin': 60, 'feed': -1, 'servings': 0}); 7: taken by the board: off the pending list, Feed now on again; 8: the status names the last feeding and what failed (02CA7FEED001 feeds at its next check-in (within 60 s).
Last check-in: 22:01
Last feed: 17:40
Next feed: tomorrow 07:00); 8: the failed feeding's alarm panel shows; 8: History opens and reads the feedings (not read); 8: title names the feeder; 8: two lines, the newest first (['чт, 26 нояб., 17:40 · Fed', 'чт, 26 нояб., 17:00 · Fed', 'чт, 26 нояб., 12:00 · Fed', 'чт, 26 нояб., 07:00 · Fed', 'ср, 25 нояб., 22:00 · Fed', 'ср, 25 нояб., 17:00 · Fed', 'ср, 25 нояб., 12:00 · Fed', 'ср, 25 нояб., 07:00 · Fed', 'вт, 24 нояб., 22:00 · Fed', 'вт, 24 нояб., 17:00 · Fed', 'вт, 24 нояб., 12:00 · Fed', 'вт, 24 нояб., 07:00 · Fed', 'пн, 23 нояб., 22:00 · Fed', 'пн, 23 нояб., 17:00 · Out of food.', 'пн, 23 нояб., 12:00 · Fed', 'пн, 23 нояб., 07:00 · Fed', 'вс, 22 нояб., 22:00 · Fed']); 9: the last board deleted -> the setup screen (not shown). Harness checks failed: open Schedule under 15 s (26.0 s); Feed now under 15 s (19.1 s); open History under 15 s (18.7 s).


## Obstacles

### 2026-11-27: run.py step 7 followed the new behaviour; two unstable runs on the phone's link

Feed now stays off from the order until the board's report names it (a feeding in progress), not only until the
check-in that hands it over: step 7 now sends that report. Two runs in between failed for other reasons: once the
last step (Delete -> Setup) did not show the setup screen (not reproduced), once the phone left adb in step 8 (the
laptop was being moved). Clean run afterwards: 47 of 47 against the Pi with the real feeder in range.

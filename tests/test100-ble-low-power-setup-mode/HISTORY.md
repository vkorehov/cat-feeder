# test100-ble-low-power-setup-mode: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test120-ble-low-power-setup-mode (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-12-03 (run.py, 131 s): **FAIL**

7/8 checks pass. Failed: asleep: the phone finds the board in 10 of 10 scans, each within 6 s (6 of 10: -, 3.5, -, 2.4, 3.5, 4.1, 4.0, -, -, 4.0 s). Stopped at: the board was not found asleep every time, or its sleep is not in the evlog.

- plug -> the board's plug edge: 3.5 / 3.5 / 3.5 s (min / median / max of 1)


### Automated run 2026-12-02 (run.py, 136 s): **FAIL**

7/8 checks pass. Failed: asleep: the phone finds the board in 10 of 10 scans, each within 6 s (7 of 10: 1.4, 1.0, 4.0, -, 1.8, 2.9, -, 1.5, -, 1.7 s). Stopped at: the board was not found asleep every time, or its sleep is not in the evlog.

- plug -> the board's plug edge: 3.7 / 3.7 / 3.7 s (min / median / max of 1)


## Obstacles

- 2026-12-02 / 12-03, three runs: the phone found the sleeping board in 7, 6 and (test101, cycle 3) not in every scan
  of 6 s -> investigated 2026-12-03 08:00 with a probe (BleOp `listen`, new: every advertisement heard with its time
  and RSSI; a scratch script, the board held in setup with no network):
  - awake on USB, 100 ms adverts: 74 heard in 20 s of ~200 sent (37 %), gaps up to 1.57 s, RSSI -33 to -35 dBm;
  - asleep on the cell, 2 s adverts: 10 and 14 heard in 60 s of 30 sent (33 % and 47 %), gaps 2 to 14 s in whole
    multiples of 2 s, RSSI -30 to -38 dBm; the board's evlog: 69 advertising wakes, one per 2 s; single scans found it
    after 0.2 to 7.9 s.
  -> the board advertises as it should, asleep exactly like awake, at full strength, on all three channels
  (bt_dev.adv_ch_map = all); **the phone hears only about four adverts in ten**, whatever the board's state. With 2 s
  adverts three in a row are then missed in about one scan of four: the "10 of 10 within 6 s" criterion cannot hold.
  Why the phone hears so few is not proven. Most likely its radio time: since 2026-11-11 the bench phone is on the
  2.4 GHz Wi-Fi only (adb runs over it) and keeps a BLE connection to the relay box; LEAKCAM's 10 of 10 (median
  1.14 s) dates from 2026-11-01, before that, and LEAKCAM's open "not seen on battery" (2026-11-19) and its "1-2 of 10
  scans missed" (test042) fit the same cause. Not changed yet: the test's bound and the 2 s interval are the user's
  decision (a longer scan, or a shorter sleep advertising interval at more sleep current).
- 2026-12-03 09:11-09:13 (awake, 100 ms adverts, 20 s each): the relay app's open BLE link is NOT the cause of the
  ~40 % heard: 88 and 76 adverts with the relay app running, 77 and 91 with it force-stopped (of ~200 sent, RSSI
  -36). The gaps between heard adverts are whole multiples of the ~105 ms interval (37 x 1, 16 x 2, 5 x 3) plus
  holes of ~630-650 ms that recur: real losses in bursts, not a wrong count. Still open: board or phone. Next: count
  the same adverts with a second receiver (the Pi's Bluetooth was being checked when the bench went offline).
- 2026-12-03 22:45 **the cause of the ~40 %: the phone's own 2.4 GHz Wi-Fi.** Same 20 s listen, board awake (100 ms
  adverts): Wi-Fi on 85 heard, longest gap 1563 ms (six runs today: 76-91); Wi-Fi off 151 heard, longest gap 441 ms.
  The board sends them all; the phone's radio shares its time between Wi-Fi and the BLE scan. Done with a script on
  the phone (`svc wifi disable`, the listen op, `svc wifi enable`; adb over Wi-Fi drops meanwhile and comes back
  through the relay app's port). The Pi has no Bluetooth adapter enabled (/sys/class/bluetooth empty): no second
  receiver there. A user's phone on 2.4 GHz Wi-Fi is a normal case, so the product has to live with ~40 %:
  asleep at 2 s per advert a 10 s scan misses the board 0.6^5 = 8 % of the time (test101: 1 of 8), at 1 s 0.6 %.
- 2026-12-04 04:55-05:10: the repeat of the Wi-Fi idle / Wi-Fi off listens did not get a result: the phone left the
  network during the first "Wi-Fi on, idle" listen (adb `offline`, the relay app's HTTP port timing out, no ping from
  the VM or the Pi for 10 min). No `svc wifi disable` had been sent in these two attempts (both stopped in the
  Wi-Fi-on case), so the script did not switch it off; cause not known (the phone has to be looked at). A background
  job started with `adb shell "( ... ) &"` keeps the adb call open until it ends (15 s timeout, and phone.adb() then
  ran the command a second time): start such a job with subprocess.Popen and do not wait. Yesterday's single
  Wi-Fi-off figure (151 heard) is therefore still one run.

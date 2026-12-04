# test104-usb-setup-from-phone: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 242 s): pass

60/60 checks pass.


### Automated run 2026-12-03 (run.py, 220 s): pass

60/60 checks pass.


### Automated run 2026-12-03 (run.py, 202 s): **FAIL**

49/50 checks pass. Failed: a wrong PIN over the cable is named by the app (the app's test driver has no op that sends a wrong PIN over the cable (BleOp `usb` sends ID only, `app` uses the server's PIN)).


### Automated run 2026-12-03 (run.py, 203 s): **FAIL**

48/50 checks pass. Failed: a wrong PIN over the cable is named by the app (the app's test driver has no op that sends a wrong PIN over the cable (BleOp `usb` sends ID only, `app` uses the server's PIN)); set up again: Done over the cable (Enter the Wi-Fi network 7C3E8262BA4F should use (2.4 GHz; em).


### Automated run 2026-12-03 (run.py, 145 s): **FAIL**

15/17 checks pass. Failed: a wrong PIN over the cable is named by the app (the app's test driver has no op that sends a wrong PIN over the cable (BleOp `usb` sends ID only, `app` uses the server's PIN)); after a network not seen: USB-C 1 to the bench: the console answers (None after 20.0 s).


### Automated run 2026-12-03 (run.py, 181 s): **FAIL**

48/50 checks pass. Failed: a wrong PIN over the cable is named by the app (the app's test driver has no op that sends a wrong PIN over the cable (BleOp `usb` sends ID only, `app` uses the server's PIN)); set up again: Done over the cable (Enter the Wi-Fi network 7C3E8262BA4F should use (2.4 GHz; em).


### Automated run 2026-12-02 (run.py, 198 s): **FAIL**

48/50 checks pass. Failed: a wrong PIN over the cable is named by the app (the app's test driver has no op that sends a wrong PIN over the cable (BleOp `usb` sends ID only, `app` uses the server's PIN)); set up again: Done over the cable (Enter the Wi-Fi network 7C3E8262BA4F should use (2.4 GHz; em).


## Obstacles

- 2026-12-03 08:11: "USB-C 1 to the bench: the console answers" failed after 20 s -> the VM's USB controller jammed
  at the relay's move back to the bench (`hub 2-0:1.0: hub_ext_port_status failed (err = -32)` from 08:10:59, several
  a second; 993 such lines in the 9 h before): the board's port could not enumerate until the controller was reset,
  which the harness did only at the next test's start -> bench.py now watches for it: port missing + that kernel line
  in the last 3 s = reset at once (`_xhci_watch`). The same jam explains test128's and test019's "port missing" at
  their start (07:33, 07:49) and test101's 15.6 s plug (00:26).
- 2026-12-03 08:13: "set up again: Done over the cable" failed, the app said the cable was unplugged before the board
  confirmed the network -> the app's log: the board went to its setup firmware on `SETUP` with the old network still
  stored; the setup firmware's start check-in succeeded and switched back to the main firmware 1.7 s into "now
  joining" -> firmware/bl616_setup/switch_to_main.c holds its own check-ins after a `cable` start (120 s at most,
  ended by the phone's credentials, the cable leaving or `switch_to_main now`); pass at 08:58 and 09:03.
- 2026-12-03 08:51: batch not started, "BL616 port missing", no kernel hub error -> the VM had restarted (08:49) and
  VMware attached no device while the relays already stood on "plugged" -> a real replug (all four relays cut, 3 s,
  plugged) brought the board at once; run_tests.py now does that when the port stays missing, and exits 1 when a
  batch does not start (it returned 0).
- 2026-12-03: the wrong-PIN check failed by design since the test was written (no driver op) -> no op needed: the
  board gets a wrong PIN for the step (`provision pin`), its own back right after; pass.

# test019-phone-usb-link: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

### Automated run 2026-12-03 (run.py, 226 s): pass

27/27 checks pass.


### Automated run 2026-12-03 (run.py, 205 s): pass

27/27 checks pass.


### Automated run 2026-12-03 (run.py, 16 s): **FAIL**

not run: not the product pair on the console.


### Automated run 2026-12-02 (run.py, 208 s): **FAIL**

26/27 checks pass. Failed: at most one Android dialog on the plug (2).

- Android's USB dialog answered 2 time(s) ('always' ticked: not again on this phone)


## Obstacles

- 2026-12-03 00:28: "at most one Android dialog on the plug" failed with 2 -> the app had been reinstalled an hour
  before (the redraw fix), which drops Android's "always open for this device" choice: the dialog came once for each
  of the first two plugs -> answered "always" by the run; the next run (08:05, alone) passed with none.
- 2026-12-03 07:49: not run, "the product pair is needed on the bench console" -> the board's port was missing at
  the start (the test before it had stopped inside an unplug cycle), the harness reset the VM's USB controller and
  the firmware was asked before the console was back -> rerun alone: pass.
- the product pair is needed on the bench console (the board runs main) (2026-12-03, automated run)

# test009-hall-sensor: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 22:19 EET, board 7C3E8262BA4F (V1), setup firmware, by hand during test003 (not a test009 run): the
  `pins` readout of IO11 (HALL_IN, plain GPIO input since this evening): **pad 1 with no magnet** (4 reads), **pad 0
  with a magnet held at U2** (8 reads over 8 s). The sensor switches both ways. Distances, both poles and the 20 Hz
  sampling: the test proper (the main firmware's `hall`).
  The magnet at 45 degrees (user, 22:20): pad 1 on all 8 reads = not seen. The field through the sensor falls with
  the angle; the mounted magnet's pole must face U2 (to measure in the test proper: angle and distance).
  At 70 degrees (22:20:44): pad 0 on all 8 reads = seen. So by hand, at an unrecorded distance: seen straight on and
  at 70 degrees, lost at 45 degrees (the user's angles; which axis is 0 not recorded).
  The user's summary (22:25): **the magnet engages over about +-20 degrees of the main shaft's turn** (a ~40 degree
  window, by hand and by eye). At 7.5 : 1 and 200 full steps per motor turn (1500 steps per turn of the disc) that
  is ~167 full steps of window if the main shaft is the disc's. The firmware's placeholders (motor.h) are
  HOME_WINDOW_STEPS 20 and HOME_CLEAR_STEPS 60: far from this; test015 measures the real window and sets them.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **`hall` read "magnet" with none near** on the first try. Cause: the pin's readout at the reset default
  function (test003's HISTORY), not the sensor. Fix: IO11 configured as a GPIO input; then high without and low with
  the magnet.

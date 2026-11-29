# test003-bl616-pins-parked: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 22:00 EET, board 7C3E8262BA4F (V1), state 2 (setup firmware after boot, USB-C 1 from the Mac, cell
  fitted, charging). `pins` added to bl616_common/board_pins.c (both firmwares) and flashed. Read by the chip, no meter:
  - The 9 outputs (AIN1 IO0, AIN2 IO1, BIN1 IO10, BIN2 IO15, RED_LED IO21, BUZZ IO22, LEVEL_ON IO28, VMOT_EN IO29,
    VIBRATOR_ON IO30): all func GPIO, oe 1, no pulls, drv 0, **pad 0**: parked low, pass.
  - PGOOD IO3: GPIO input, no pulls, pad 0 (USB in), pass. AI_BOOT IO2: input (func JTAG, the reset default), no
    pulls, pad 0 (R35), pass. BAT_SENSE IO12: ANALOG, pass.
  - LEVEL0..3 (IO27, 20, 14, 13): func GPIO, ie 0, oe 0, no pulls (high impedance; the README's "analog in" is the
    main firmware's level.c: the setup firmware never reads them). XTAL32K IO16/17: not driven.
  - HALL_IN IO11: the reset default (func 15, ie 1, no pulls: the setup firmware does not use it), **pad 0** = the
    Hall output low: a magnet at the sensor, or U2 not driving (to settle in test009; the README expects 3V3_SLEEP
    without a magnet).
  - Unused pads 4-9, 18, 19, 23-26, 31-34: GPIO, ie 0, oe 0, no pulls (IO18 reads 1: not bonded out, floating).
  - HALL_IN settled the same evening (no magnet near, user): the low reading was the readout, not the sensor: at
    function 15 the pad's input does not reach the GPIO input register. board_pins_park() now also sets HALL_IN as
    a plain GPIO input (both firmwares); reflashed: `pin 11 HALL_IN ... func GPIO ie 1 ... pad 1` four times = high
    with no magnet, pass.
  - **Found: PDS gives the pads back** (22:35, after the USB out / in cycles of the Hall trials): `pins` after a
    sleep and wake showed all nine parked outputs high impedance (raw 00400b02, oe 0) and IO10 / IO11 at the reset
    default (func 15): the SDK's PDS entry resets the pad configuration and nothing parked them again. Fixed in
    bl616_setup/setup_sleep.c lp_exit(): board_pins_park() first at every wake (built, flashed 22:40). **Verified 22:45**
    after a USB out / in (`usb: ... edges 2`): all nine outputs oe 1, pad 0 again, HALL_IN GPIO input pad 1.
    Asleep the pads float by design of PDS: VMOT_EN (R25) and VIBRATOR_ON (R18) are held by
    their 100 k pull-downs, LEVEL_ON only by the emitter board's R15, AIN/BIN (driver asleep while VMOT_EN is low),
    BUZZ and RED_LED by nothing. State 6's meter step must record these; V2: a pull-down for LEVEL_ON on the main board.
  States 1 and 3-6 open: the meter steps (state 1), the main firmware (not on the board: OTA needs the server),
  the cell-only sleeps (no console).

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the Hall input (IO11) read low with no magnet.** Cause: the pad was still at the reset default pin
  function (15), where the GPIO input register does not show its level; no fault of U2. Fix: board_pins_park() makes
  it a GPIO input (float, Schmitt).
- 2026-11-25, board 7C3E8262BA4F (V1): **after a PDS sleep all nine parked outputs were high impedance.** Cause: PDS returns every pad's configuration
  to its reset default. Fix: board_pins_park() first in setup_sleep.c lp_exit() at every wake; checked with `pins`
  after an unplug / replug. Found only because `pins` was added for this test (the README had it as "to add").
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.
- 2026-11-27, main 0.1+gc049ebf-dirty-202611270638, `pins`: LEVEL_ON (28), VMOT_EN (29), VIBRATOR_ON (30) outputs (oe 1, parked low by board_pins_park()), LEVEL0 (27) and the unnamed pins 25, 26, 31-34 with input and output off, no pull.

# test006-usb-plug-pgood: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

- 2026-11-25 ~21:47 EET, board 7C3E8262BA4F (V1), setup firmware, on the cell, USB-C 1 from the Mac (not a test006
  run, found during test001): `pgood` (ADC on IO3, 2000 samples) 0 mV min/max/mean with USB in; USB out ~5 s and back:
  `usb: power, wake usb, edges 2 (plugged 1, unplugged 1)`; evlog: unplugged -> advertising 2000 ms -> PDS sleep ->
  plugged -> sleep ends (the plug's IO3 edge woke it). A meter on R23 pad 2 / U11.7 read 2.0-2.4 V with USB in, not
  what the chip sees: trust `pgood`, not the meter, on this node.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): the PGOOD chase (the meter's 2 V on a node the chip reads as 0 mV) is in test001's HISTORY: the
  comparator threshold was changed to 2.85 V and back to 1.65 V the same evening, this README with it.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

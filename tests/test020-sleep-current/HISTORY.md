# test020-sleep-current: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder (from LEAKCAM test031, whose runs are not carried over).

## Runs

- 2026-11-25 22:30-22:55 EET, board 7C3E8262BA4F (V1), nothing connected but the cell (no stepper, vibrator or
  sensor boards), setup firmware, USB out, the user's multimeter in the cell lead (not a test020 run):
  **350 uA** with the board asleep in PDS and advertising every 2 s. The firmware's `evlog` over those minutes:
  "usb unplugged -> adv on, 2000 ms -> sleep begins -> advertising wakes -> usb plugged", no boot entry, `crash: no
  record`. In line with the expectation: LEAKCAM's working figure for the same firmware state is 428 uA (vendor) /
  ~420 uA (calculated: board ~26 uA + PDS ~50 uA + the awake share ~340 uA), never measured on its battery side; the
  feeder's 350 uA is the first battery-side reading of it. Range, cell voltage and whether min / avg not recorded;
  the user also noted that the charger does not work with the meter in current mode (USB in, charging through the
  meter's burden): take sleep readings on the cell only.

## Obstacles

- None recorded (2026-11-25, board 7C3E8262BA4F (V1)).
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

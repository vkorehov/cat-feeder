# test004-red-led: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 ~20:50 UTC, board 7C3E8262BA4F (V1), main 0.1+gb1a15e0-dirty-202611252039 (by OTA): `led` -> "off (auto,
  alarm none)"; `led fast` -> "led: fast", held. A first look only (the user asked to see it blink); the steps not run.
  D10 stayed dark (user). The firmware side right: `pins` IO21 func GPIO, oe 1, the pad read toggling 0/1 over 8
  samples in `led fast`. `led on`, by meter: R26's IO21 end 3.3 V, its D10 end a few mV. `led off`, ohms across R26:
  open (the meter finds no resistance; 100 R ordered: BOM_ASSEMBLY.csv C25076 with R1, R3, R10, R13; PickPlace has
  it). **R26 is open on this board** (joint or part); D10's polarity not yet proven (no current has reached it).
  The second V1 board's R26 reads 100 Ohm (user): the right part was placed, this board's one was broken: cracked by the
  cutters when D10's legs were trimmed (user). R26 sits 1.6 mm from D10's anode hole: trim the legs away from it.
  Probe pictures: docs/v1-probe-4-led-r26.png, v1-probe-4b-led-d10.png.
  R26 replaced by hand with another 100 Ohm (user, the same evening): `led on` lights D10 (user: "works
  now"). So D10's polarity is right as soldered (anode in the hole next to R26). `led fast`: blinks (user, by eye); `led slow`: the slow flash seen (user, by eye). Steps 2-8 still to run.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **D10 dark on `led fast`.** Cause: R26 (0402, 1.6 mm from D10's anode hole) cracked by the cutters when
  D10's legs were trimmed (user). Found by: `pins` (IO21 an output, the pad toggling), the meter (3.3 V on R26's IO21
  end, a few mV on the other, open on Ohm), the second board's R26 100 Ohm. Fix: another 100 Ohm soldered by hand.
- 2026-11-25, board 7C3E8262BA4F (V1): **the user took the dark LED for a wrong polarity instruction.** The instruction of 2026-11-24 ("the right-hand
  pad when the board is upside down") was right for a board turned over sideways but named the hole by left / right,
  which reverses when the board is turned end over end. Fix: name a hole by its neighbour (the anode's is next to R26);
  docs/v1-probe-4-led-r26.png and v1-probe-4b-led-d10.png drawn from the V1 netlist.
- 2026-11-25, board 7C3E8262BA4F (V1): **no way to light the LED by hand**: `led` only printed the alarm's state, and this README said both that the
  command was "to add" and that the main firmware blinks at 1 Hz (neither true). Fix: `led on|off|fast|slow|auto`
  (beep.c), the README corrected.
- 2026-11-25, board 7C3E8262BA4F (V1): **a quick net lookup written on the spot printed wrong net names** (the wrong column of the ODB++ component
  file: "J5.1 RED_LED"). Caught before use; the nets were then read from the raw lines (pad -> net number -> name).
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

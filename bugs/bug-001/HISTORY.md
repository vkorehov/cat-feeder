# bug-001 history

The full bug note as it stood on 2026-12-09 23:40, kept for its measurements, captures and corrections. The
current conclusions are in [README.md](README.md). Note: "fix 1" in the text below is item 3 of its fixes list (boost from the cells).

## bug-001: the motor stalls with the cells still near full

Found 2026-12-08 (schematic + datasheet review after the run-down of 2026-12-06). Board: V1, the boards in use
(export at git 9bfecff, 2026-11-16). The working tree's schematic and layout are V2, not ordered: the same circuit
(V1's POWER sheet has the same VBAT, BAT and VMOT nets), the parts round the boost placed differently. What goes into
V2: [../v2.txt](../v2.txt).
Status: **open; measured 2026-12-13** (section "Boost characteristic on a bench supply with short leads"): with the
boost fed from the cell's node it holds the motor's supply under the full load down to 3.5 V at the board and loses
it gradually below (13 % at 3.0 V). The cause below is read from the schematic, the board export and the datasheet.

2026-12-09: the user patched the **second V1 board** (7C3E8262B1E9) with fix 1 (cut + wire from the battery plug to
the boost), **no capacitor added**. 2026-12-11: the same rework on the first board, the one in the feeder.

## Problem

The feeder uses only the top of its cells' charge. On 2026-12-06 the motor stalled several times at a rest `bat` of
4027 mV and 3805 mV in the moves (DESIGN.md 3.6); the server therefore calls the battery low at 4100 mV idle. A Li-ion
cell at 4.0 V rest is roughly 80 % full.

## What the circuit does (checked)

- **The boost is fed through the charger, not from the cells.** Net VBAT = U1 (BQ24072) OUT 10/11, and on it: U3.5
  (MT3608 IN), L1.1, C7, and also U5 (TPS63802, the 3.3 V) and the vibrator. All motor current passes U1's internal
  battery switch (BAT -> OUT). Netlist: POWER.SchDoc.
- **That switch (datasheet SLUS810K):** VBAT - VOUT 50 mV typical, 100 mV maximum at 1 A (VBAT > 3 V), so 50-100
  mohm at 25 C. With VBAT - VOUT above VO(SC2) 200 / 250 / 300 mV for tDGL(SC2) 250 us it switches OUT off, and tries
  again after tREC(SC2) 60 ms. That is a cut-off somewhere between 2 A (100 mohm, 200 mV) and 6 A (50 mohm, 300 mV).
- **The motor's draw is there:** 9.4 V on 25 ohm windings without current regulation = 0.38 A per winding, 7.1 W for
  both; measured from the cells 2.2-2.7 A (DESIGN.md 2), peaks above that not measured.
- **Constant power:** the boost holds 9.4 V, so a lower cell voltage means more input current and more drop.
- **`bat` cannot see it:** BAT_SENSE (R16 / R17) is on the cell side of the switch. The 0.22 V between rest and move
  on 12-06 is lost in the cells, their protection board, the leads and the PH plug JB1 (rated 2 A); what the switch
  takes after that (0.12-0.27 V at 2.4 A by the datasheet) is in no reading.
- **No torque reserve:** U4 (DRV8833) has AISEN / BISEN on GND, so the winding current, and the torque, follow VMOT.
- **Little capacitance:** 10 uF at the boost's input (C7; C3 and C15 further away on the same net), 10 uF (C6) +
  10 uF (C8) on VMOT at 9.4 V bias.
- **The feed track (V1):** the boost side hangs on the charger side by a pour about 2 mm wide and one 0.51 mm track
  (top layer, y 30.0, from x 38.0); neither limits.

## What does not fit yet

A cut-off of OUT would also take the 3.3 V away (U5 is on the same net, 30 uF hold only microseconds at the motor's
current, about 1 ms at the board's own) and reset the BL616. The stalls seen were mostly quiet (result `ok` with
`home_err` 9999, or `stall`), not `reset`. So it may be VMOT sagging (the boost at its limit on a lower input) and not
a full cut-off. The server's feed history has to be checked for `reset` results at the stalls (the home network was
not reachable on 2026-12-08).

The "~2 A battery path" in DESIGN.md 2 and TODO.txt is this datasheet limit, never measured on the board.

## Model (2026-12-09)

[boost_sim.py](boost_sim.py): a cycle-by-cycle model of U3 + L1 + D8 from the parts' datasheet figures, with both
windings fully on (7.1 W, the worst case). Not a measurement. What it says:

- With the boost on the cell (fix 1), VMOT holds 9.4 V down to a 3.0 V cell if the source resistance (cell + its
  protection + plug + copper) is 0.05 Ohm, to about 3.2 V at 0.15-0.20 Ohm, and only to about 3.6 V at 0.30 Ohm. The
  cell's current is 2.0-2.3 A at 4.0 V and 2.7-3.9 A at 3.2 V.
- **2026-12-11:** the 4 A below is the datasheet's typical limit at VIN 5 V and 50 % duty only (no minimum, reduced
  above 50 % duty), so the model now also runs 2 and 1.5 A. **Measured 2026-12-13** (next section): under the full
  load the supply's current peaks at 2.86 A with 3.2 V at the board and the output is held down to 3.5 V; the model's
  "holds 9.4 V down to 3.0 V at 0.05 ohm" is too good by 0.5 V. On the cell (~0.1 ohm, from a feeding's rest `bat`
  minus `bat_min`) the 2026-12-11 closes (full steps, both windings) worked first try at `bat_min` 3.90-3.95 V.
- What ends it is the MT3608's switch current limit (4 A typ at 50 % duty, less at our 60-70 %): with 3 A instead of
  4 A every limit above comes about 0.2 V of cell voltage earlier. So the unknowns that decide are the source
  resistance and the real current limit: both show on the oscilloscope (boost input sag, VMOT falling with it).
- Through the charger's switch (V1 as made) the cell's current is 0.1-0.3 A higher at the same cell voltage, and at the
  datasheet's worst corner (100 mOhm, 200 mV) BAT - OUT is above the cut-off level at every cell voltage; at the
  typical corner (50 mOhm, 250 mV) it is below it everywhere. The model cannot say which board we have.

## Boost characteristic on a bench supply with short leads (2026-12-13): the measurement that counts

**The only bench-supply measurement kept for this bug** (user 2026-12-13: "make this last series of measurement the
only one for bug001, and remove previous noisy measurements"). The runs of 2026-12-09 to 12-13 on the first supply
(0.3-0.5 ohm of leads, so the board's node sat 0.4-1 V under the setting, and a scope scale that let the spikes leave
the screen) are taken out of this file with their pictures; git history has them (before this commit).

**Set-up.** The second V1 board 7C3E8262B1E9 (boost fed from the cell's node, the rework below; no capacitor on the
battery node), a bench supply on short leads in place of the cell, USB-C 1's VBUS cut (relay box K4 alone: with VBUS
in the charger pushes current into the supply), the motor connected and free. The load is `motor hold`: both windings
fully on, no stepping, the most the motor can take. Each hold is ordered over Wi-Fi (the server's test port:
`PUT :8094/v1/devices/<id>/hold {"ms":5000,"n":2}`, check-in every 5 s), the scope picture and the averages taken
~1.5 s into it. Rigol DS2000 (`tools/scope.py`), 20 us/div: channel 1 (yellow) the battery node at the board,
1 V/div; channel 2 (blue) VMOT, 10x probe, 2 V/div (offset -8 V: the switching spikes, 7.9 to 12.5 V at the top
points, stay on the screen). Supply voltage = the setting, current = the user's reading at the supply in the hold.
Taken from 4.4 V down, 18:51-19:02.

| Supply set | Battery node, hold | VMOT, hold | VMOT of the level held | Supply current | In (set x current) | Picture |
|---|---|---|---|---|---|---|
| 4.4 V | 4.44 V | **10.06 V** | 100 % | 1.83 A | 8.1 W | [scope/4v4_short.png](scope/4v4_short.png) |
| 4.3 V | 4.34 V | **10.03 V** | 100 % | 1.91 A | 8.2 W | [scope/4v3_down.png](scope/4v3_down.png) |
| 4.2 V | 4.24 V | **10.02 V** | 100 % | 1.95 A | 8.2 W | [scope/4v2_down.png](scope/4v2_down.png) |
| 4.1 V | 4.13 V | **10.03 V** | 100 % | 2.01 A | 8.2 W | [scope/4v1_down.png](scope/4v1_down.png) |
| 4.0 V | 4.03 V | **10.01 V** | 100 % | 2.08 A | 8.3 W | [scope/4v0_down.png](scope/4v0_down.png) |
| 3.9 V | 3.93 V | **10.01 V** | 100 % | 2.16 A | 8.4 W | [scope/3v9_down.png](scope/3v9_down.png) |
| 3.8 V | 3.82 V | **10.02 V** | 100 % | 2.26 A | 8.6 W | [scope/3v8_down.png](scope/3v8_down.png) |
| 3.7 V | 3.72 V | **10.00 V** | 100 % | 2.37 A | 8.8 W | [scope/3v7_down.png](scope/3v7_down.png) |
| 3.6 V | 3.61 V | **9.98 V** | 100 % | 2.51 A | 9.0 W | [scope/3v6_down.png](scope/3v6_down.png) |
| 3.5 V | 3.51 V | **9.96 V** | 99 % | 2.62 A | 9.2 W | [scope/3v5_down.png](scope/3v5_down.png) |
| 3.4 V | 3.41 V | **9.84 V** | 98 % | 2.67 A | 9.1 W | [scope/3v4_down.png](scope/3v4_down.png) |
| 3.3 V | 3.30 V | **9.64 V** | 96 % | 2.73 A | 9.0 W | [scope/3v3_down.png](scope/3v3_down.png) |
| 3.2 V | 3.20 V | **9.39 V** | 94 % | 2.86 A | 9.2 W | [scope/3v2_down.png](scope/3v2_down.png) |
| 3.1 V | 3.11 V | **9.05 V** | 90 % | 2.70 A | 8.4 W | [scope/3v1_down.png](scope/3v1_down.png) |
| 3.0 V | 3.00 V | **8.67 V** | 87 % | 2.50 A | 7.5 W | [scope/3v0_down.png](scope/3v0_down.png) |
| 2.9 V | 2.91 V | **8.26 V** | 82 % | 2.33 A | 6.8 W | [scope/2v9_down.png](scope/2v9_down.png) |
| 2.8 V | 2.81 V | **7.81 V** | 78 % | 2.07 A | 5.8 W | [scope/2v8_down.png](scope/2v8_down.png) |
| 2.7 V | 2.72 V | **7.30 V** | 73 % | 1.85 A | 5.0 W | [scope/2v7_down.png](scope/2v7_down.png) |
| 2.6 V | 2.63 V | **6.75 V** | 67 % | 1.65 A | 4.3 W | [scope/2v6_down.png](scope/2v6_down.png) |
| 2.5 V | 2.54 V | **6.19 V** | 62 % | 1.42 A | 3.5 W | [scope/2v5_down.png](scope/2v5_down.png) |
| 2.4 V | 2.37 V (dips to 1.84 V) | **not steady**: jumps between ~5.6 V and a sawtooth at ~7.3 V | - | not readable (user: "boost fails, cannot measure current") | - | [scope/2v4_down.png](scope/2v4_down.png) |

![VMOT, torque, supply current and power over the voltage at the board](boost_sweep.png)

(`draw_boost.py`; the power is the setting x the current: 8.1 W at 4.4 V, most at 3.2-3.5 V, 9.0-9.2 W, then falling
with the voltage to 3.5 W at 2.5 V.)

- **The boost holds its output under the full load down to a 3.5 V input** (10.0 V on the scope from 4.4 to 3.5 V;
  the current rises as the voltage falls, 1.83 -> 2.62 A, as a regulating converter's does).
- **Below 3.5 V it is at its limit and VMOT falls with the input:** 2 % down at 3.4 V, 4 % at 3.3 V, 6 % at 3.2 V,
  10 % at 3.1 V, 13 % at 3.0 V, 22 % at 2.8 V, 38 % at 2.5 V. With no current regulation in the driver the winding
  current and the torque go with VMOT, so these are the torque lost.
- **The most current is 2.86 A, at 3.2 V**; below that the current falls too (2.5 A at 3.0 V, 1.42 A at 2.5 V): the
  MT3608 gives less the lower its input.
- **At 2.4 V the boost fails:** VMOT jumps between two states, the node dips to 1.84 V. The last steady point is
  2.5 V.
- **For a cell (an estimate, not measured):** the node is what counts. The full load needs 3.5 V there at ~2.6 A; a
  cell with ~0.1 ohm to the board is then at ~3.75 V open circuit. That fits the feeder's record: the closes that
  missed the magnet came mostly with `bat_min` at or under ~3.8 V. A microstepped move takes about half of the
  hold's power, so normal moves keep their torque lower down.
- **The board without the boost** (same evening, motor off, supply stepped down 0.1 V at a time, check-in every 5 s):

  | Supply set | Node on the scope | Board |
  |---|---|---|
  | 2.3 V | 2.38 V | checks in, `vdd` 3340 mV |
  | 2.2 V | 2.28 V | checks in, `vdd` 3340-3342 mV |
  | 2.1 V | 2.19-2.20 V | checks in, `vdd` 3340 mV |
  | 2.0 V | 2.08-2.09 V | checks in, `vdd` 3338-3340 mV |
  | 1.9 V | 1.97-1.99 V | **silent**: no check-in in 40 s |

  **The BL616 with its 3.3 V regulator (U5 TPS63802) runs and talks over Wi-Fi down to 2.0 V on the battery plug**,
  the 3.3 V rail still in regulation; at 1.9 V it is gone. Whether the chip reset there or only could not send, and
  where it starts again on the way up: not measured (the run ended there). USB's data lines and CC were still
  connected (VBUS cut): they cannot carry a board that sends over Wi-Fi every 5 s, but the last steps were not
  repeated with them open.
- **Open:**
  - The scope shows the held level as 10.0 V; the divider is set for 9.42 V (R19 100 k / R20 6.8 k) and the meter
    read 9.43 V with no load on the other board (tests/test013). Channel 2 reads the idle VMOT 0.16-0.20 V over the
    supply's setting (the node less a diode should be under it), so part is the channel's offset; the rest (the 10x
    probe's gain, the divider's real values) is not checked. A multimeter on VMOT in a hold settles it. The
    percentages above do not depend on it.
  - Channel 1 reads 0.08-0.09 V over the setting at idle (2.0-2.3 V points), 0.0-0.04 V over it in the holds.
  - The board started fresh once in the sweep, between the 3.9 V and 3.8 V points (`up` 168 s at the 3.7 V point,
    `boots` 1, rst=45 = a power-on, no crash record). Whether the supply's output was switched there is not known.
- Found on the way: the hold order crashed the board at every check-in until 82b8f60 (`motor_hold()` before the
  motor's `init()`).


## Can the two cells give the current? Model against the field record (2026-12-13)

Question (user): are two 1000 mAh cells in parallel simply unable to give ~3 A? Answer from the feeder's own
record: they can; the cells are not the cause of the stalls seen so far.

- **Source resistance, measured in the field.** Every feeding report has the rest voltage (`bat`) and the lowest in
  the moves (`bat_min`), both read at the board, so cells + protection + leads + plug. The current at `bat_min` is
  taken from the bench sweep above (5 A supply, short leads). 46 feedings on the cells since 2026-11-28
  (`feeds.jsonl` on the Pi): **0.08-0.14 ohm, median 0.09 before the rework (40) and 0.10 after (6)**; the dip is
  200-265 mV at 2.1-2.3 A. About 0.2 ohm per cell.
- **Model** ([cell_model.py](cell_model.py)): a typical Li-ion rest-voltage curve, that resistance (1.5-2 x under
  10 %), and the measured load curve of the board, solved for the voltage at the board.

  | Charge | Rest | At the board | Current (per cell) | Torque |
  |---|---|---|---|---|
  | 100 % | 4.20 V | 3.99 V | 2.11 A (1.06) | 100 % |
  | 80 % | 3.98 V | 3.75 V | 2.34 A (1.17) | 100 % |
  | 50 % | 3.82 V | 3.56 V | 2.56 A (1.28) | 100 % |
  | 30 % | 3.77 V | 3.51 V | 2.62 A (1.31) | 100 % |
  | 20 % | 3.74 V | 3.48 V | 2.64 A (1.32) | 99 % |
  | 10 % | 3.68 V | 3.26 V | 2.78 A (1.39) | 95 % |
  | 5 % | 3.45 V | 3.01 V | 2.52 A (1.26) | 87 % |

  Full torque needs a rest voltage of 3.77 V at 0.10 ohm, 3.90 V at 0.15, 4.03 V at 0.20 (one cell, or two cold or
  aged ones), 4.30 V at 0.30.
- **The current never runs away:** the boost's limit caps the draw at 2.86 A (bench), so each cell gives at most
  1.4 A = 1.4 C, for the seconds of a move. That is above the 1 C continuous a plain 1000 mAh pouch is usually rated
  for but under the usual 2 C peak and under a protection board's usual 2-3 A trip (the cells' own figures are not
  known: no datasheet). No feeding shows a protection cut (it would read as a deep `bat_min` or a reset).
- **Field against bench:** the lowest `bat_min` on the cells was 3.77 V, where the bench gives 100 % torque. The
  feedings that needed retries came at `bat_min` 3.77 V (2026-12-09, 4 tries), 3.81 V (2026-12-12, 8 tries, after
  the rework) and 4.02 V on USB (2026-12-13, 11 tries): all with the full torque available. So those jams are
  mechanical (food in the cut), not the supply. Before the rework the charger's switch sat between this reading and
  the boost, so `bat_min` does not show what the boost got then.
- **Limits of this:** `bat_min` is sampled every 250 ms (short dips missed); the rest-voltage curve is a typical
  one, not these cells'; nothing was recorded on the cells under 3.99 V rest, so the lower half of the table is
  model only. One cell alone (0.2 ohm) would lose torque from about 80 % charge: that fits the user's 2026-11-27
  "one is clearly not enough".

## Scope, second board, motor unloaded (2026-12-09)

The patched second board (fix 1, no extra capacitor), on USB with its cell, the motor free on the bench (no gear, no
disc), `motor move 6400 320` out and back in a loop. Rigol DS2000 over LXI (`tools/scope.py`), channel 1 on C6.1 against
C6.2, 10x probe with its normal ground lead, DC, full bandwidth.

![VMOT during a move, 2 V/div, 200 us/div](scope/unloaded_user_1.png)

- **VMOT 9.60 V average, 8.56 to 10.48 V (1.92 V peak to peak)** in this 2.8 ms window. No collapse: the lowest point
  is far above the DRV8833's undervoltage level.
- The ripple comes in bursts: about 0.5 V wide most of the time, up to the 1.9 V over about 1 ms, as a tone of roughly
  16-25 kHz read off the picture. The motor's PWM is 25 kHz (`PWM_PERIOD` in motor.c), so this is most likely the
  windings' chopped current on the 3 uF that C6 really has at 9.4 V, not the boost's 1.2 MHz. Not confirmed: it needs
  a zoomed capture with the cursor on one period.
- The cell under this load, read by the board itself: 4185 mV before a move, 3760-3815 mV lowest in it (six moves).
- **Motor loaded by hand (the user's fingers on the shaft): the ripple did not change** (user, watching the scope).
  The scope's own readings at that moment: 9.60 V average, 8.56 to 10.64 V (2.08 V peak to peak), against 1.92 V
  unloaded. No picture kept of it.
- **Kept from the bench-supply runs of that evening** (their readings and pictures are removed, see the section
  above: that supply's leads took 0.5 ohm and the readings were mixed with the firmware's own stops):
  - C6 (10 uF) came off its pads by accident (user) and its pads are destroyed; a ceramic on the motor supply
    replaces it, fitted elsewhere on the net ([c6-copper.png](c6-copper.png)). C8 (10 uF at the driver) is there.
  - Most "resets" of that evening were the firmware stopping itself, not lost power: in a move a battery reading
    under 2.5 V (`BAT_LOST_MV`: motor off, a fatal error, a reset, rst=08) and, off USB, a check-in at or under
    3000 mV (`BAT_OFF_MV`: `alert=battery`, then HBN until the USB plug). Both are out of the firmware (0.1+g7cd81c4
    and 0.1+g1fccf89; user: "simply remove this", "remove this mechanism"; DESIGN.md 3.6).
  - A console move may last half an hour since 0.1+gbefb6cb (`MOVE_MAX` 600000 steps).
  - A 220 uF and then a 1000 uF electrolytic on the battery node changed neither the averages nor the currents nor
    the sound (user); taken off again, the board has none.
  - **On its cell the same board ran** (22:27, USB in, the 220 uF on the battery node then): `motor move 20000 320`
    its full 63 s, "battery 4182 mV before, lowest 3721 mV at 63500 ms, ended", no reset; VBAT on the scope between
    4.08 and 4.40 V through the start.
- Not measured yet: the same on the cell alone without USB, the motor under its real load, and the first, unpatched
  board for comparison.

Battery + (the probe moved there by the user, same run, 1 V/div, 2 ms/div):

![battery + during a move, 1 V/div, 2 ms/div](scope/unloaded_cell_2ms.png)

- **3.87 V average, 3.40 to 4.28 V (0.88 V peak to peak) with the spikes counted.** The middle of the trace moves
  between about 3.85 and 4.05 V in a wave of about 10 ms (the motor's electrical cycle at 320 steps/s is 12.5 ms);
  the rest is a band of about 0.4 V of fast ripple on top, not resolved at this timebase.
- At 200 us/div ([scope/unloaded_cell_200us.png](scope/unloaded_cell_200us.png)): 3.90 V average, 3.52 to 4.20 V
  (0.68 V peak to peak), an even band of fast ripple, no dips.
- The average agrees with the board's own reading in a move (3.76-3.82 V lowest).
- With USB plugged the charger adds current here, so the cell alone will sag further.

## Measure first (oscilloscope)

On the cells, USB-C unplugged (with USB the charger's input feeds OUT too and hides the fault). A feeding by the
app's Feed now, or the schedule. Twice: cells full, and at about 4.0 V rest. Ground clip on C7.2.

| Probe | Where | Why |
|---|---|---|
| VMOT | C6.1 (or D8 cathode, U4.12) | the motor's voltage: the torque |
| VBAT | C7.1 (or L1.1) | the boost's input, after the charger's switch |
| BAT | C11.1 (or JB1.2) | the cells at the board; BAT - VBAT is the switch's drop |
| 3V3 | C14.1 | whether the processor's rail dips |

1. VMOT + VBAT, single shot, trigger VMOT falling through 8.5 V, 20 ms/div, 20 % pre-trigger. No trigger in a whole
   feeding: VMOT holds, look elsewhere (mechanics).
2. VBAT + BAT, 200 ms/div over a move (trigger VBAT falling 0.3 V below its rest), then the same at 20 ms/div.
3. VMOT at 1 us/div, AC coupled: the ripple; and the switch node U3.1 for the duty.

Reading the result:

| Seen | Meaning | Fix that follows |
|---|---|---|
| VBAT falls to ~0 for ~60 ms, BAT stays up | the charger's switch cuts off (SC2) | boost from BAT (below) |
| BAT - VBAT above ~0.15 V, no cut-off, VMOT sags | the switch's resistance starves the boost | boost from BAT |
| VBAT stays above ~3.4 V and VMOT still sags | the boost itself: current limit, inductor, output capacitors | capacitors on VMOT, then the boost |
| BAT itself sags far (below ~3.4 V at the board) | cells, protection board, leads, PH plug | leads soldered, plug, cells |
| VMOT dips only at single steps, recovers | too little capacitance | capacitors |

## Fixes, all possible on the V1 board (user 2026-12-08: "we can do all things even on current revision if cut traces?")

None done. Order by cost; the measurement picks.

1. **Firmware:** one winding at a time as the normal move (half the current, about 70 % of the torque), both
   windings only for the retry after a stall. TODO.txt "Firmware notes" planned this; the feed speed later went to
   both windings.
2. **Capacitors, soldered on:** a few hundred uF across C7 (boost input) and about 100 uF, 16 V or more, across C6
   (VMOT).
3. **Boost from the cells directly (trace cut + one wire), V1 board:** from the V1 export (check on the board before
   cutting; the first pictures of 2026-12-08 were drawn from the V2 layout by mistake and showed a cut under C7 that
   does not exist on V1: redrawn the same day):
   - cut the top-layer VBAT copper east of the 3.3 V's branch: a line at x 39.0 from y 29.45 to y 31.6 (2.2 mm),
     through the pour and the 0.51 mm track at y 30.0. No part sits on the line, nothing comes off. West of the cut
     stay U1 OUT, C3, C15, U5, R12 and the vibrator; east of it C7.1, L1.1 and U3.5. No VBAT copper crosses on the
     bottom layer there;
   - check with a meter: C7.1 to C15.1 open, C7.1 to L1.1 and U3.5 closed;
   - one wire, 0.5 mm2, from JB1.2 (the cells' plus, a through-hole pin on V1) to L1.1's pad, about 30 mm.
   What it changes: the motor's current no longer passes the charger (no drop, no cut-off, and the 3.3 V no longer
   shares the motor's sag). The motor branch is then guarded only by the cells' protection board, not by the
   charger's short-circuit cut-off: the user's decision. No new back-feed path: from the cells the current can only
   go forward through L1 and D8 into VMOT. As now, VMOT idles at the cell voltage through L1 / D8 with the boost off
   (R19 + R20 draw ~35 uA) and the motor needs the cells (USB alone cannot feed it). A capacitor of fix 2 at the
   boost's input then sits straight on the cells: a spark at plugging the cells in, and their protection may trip
   for a moment (USB wakes it).
4. **The plug:** JB1 (PH 2.0) is rated 2 A; the cells' leads soldered to its pads, or two pins in parallel in a
   next revision.

Pictures (drawn from the **V1** board export by `draw.py` in this folder; top layer seen from the top side):

- [rework-1-overview.png](rework-1-overview.png): the cut and the wire from JB1.2 to L1.1;
- [rework-2-cut.png](rework-2-cut.png): the cut close up, between C15 and the track's bend towards C7;
- [rework-3-caps.png](rework-3-caps.png): the capacitors of fix 2: A across C7 (plus on C7.1 or L1.1, minus on
  C7.2), B across C6 (plus on C6.1 or D8's cathode, minus on C6.2).

Fix 3 alone (cut + wire) is the whole cure if the traces show the charger's switch as the cause; the capacitors
only when a trace shows VMOT or the boost's input dipping at single steps with the wire in.

V2 takes 3 and 4 into the layout, with the capacitor footprints of 2: [../v2.txt](../v2.txt).

## The run-down to empty, closed (2026-12-24)

The feeder ran on its two cells from the full charge of 2026-12-14 20:09 to 2026-12-24 22:00 (Riga). Rest `bat` 4167 ->
3206 mV; the lowest in a feeding fell slowly to 3.40 V (12-23), then 3359, 3230, 3053, 2736 mV in the last four served.
22:00: power lost in the feeding (start counter 75 -> 1, `bat` 2845 after it). USB in at 22:02:22, Feed again from the
app at 22:02:41 at 3242 mV on the charger: power lost again, 2584 mV at 22:07:10. Homed on the first try at 22:13 with
3677 mV on the charger. After it a retry waits for 3600 mV at rest (server/battery.go). The user closed the bug.

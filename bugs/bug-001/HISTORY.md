# bug-001 history

The full bug note as it stood on 2026-12-09 23:40, kept for its measurements, captures and corrections. The
current conclusions are in [README.md](README.md). Note: "fix 1" in the text below is item 3 of its fixes list (boost from the cells).

## bug-001: the motor stalls with the cells still near full

Found 2026-12-08 (schematic + datasheet review after the run-down of 2026-12-06). Board: V1, the boards in use
(export at git 9bfecff, 2026-11-16). The working tree's schematic and layout are V2, not ordered: the same circuit
(V1's POWER sheet has the same VBAT, BAT and VMOT nets), the parts round the boost placed differently. What goes into
V2: [../v2.txt](../v2.txt).
Status: **open. The cause below is read from the schematic, the board export and the datasheet; nothing of it is
measured yet.** Next: the oscilloscope traces of section "Measure first" (user 2026-12-08: "lets maybe trace with
oscilloscope first").

2026-12-09: the user patched the **second V1 board** with fix 1 (cut + wire from the battery plug to the boost), **no
capacitor added**. Flashed the same day (board 7C3E8262B1E9: our boot2, setup firmware, PIN and certificate; on USB it
reads cell 4139 mV, charging, VDD 3342 mV, no crash record). No motor run yet, so no result for the bug. The first
board (in the feeder) is unchanged.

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
  above 50 % duty), so the model now also runs 2 and 1.5 A. The bench sweep is a real limit at ITS point: voltage
  scoped at the board, current at the supply (the same current), so at a 2.5-2.7 V input (~76-80 % duty) the MT3608
  stopped near 1.35 A while the motor wanted more (less current, not more: not lost efficiency). The leads' ~0.44 ohm
  only put the input that low (user: "bench supply has long wires", then "oscilloscope took voltages at board, and
  bench took current before long wires"). At the feeder's 3.4-4.1 V input (60-67 % duty) nothing is measured: the
  unloaded motor never asked for more than 3.9 W (1.1-1.4 A), while both windings need ~2.3-2.7 A. On the cell (~0.1
  ohm, from a feeding's rest `bat` minus `bat_min`) the input stays above ~3.4 V until the cell is nearly empty; the 2026-12-11 closes (full steps, both windings, ~2.2 A) worked first try at
  `bat_min` 3.90-3.95 V. The limit at 60-67 % duty: VMOT during `motor hold` with the board's input at 3.6 V (Next 1).
- What ends it is the MT3608's switch current limit (4 A typ at 50 % duty, less at our 60-70 %): with 3 A instead of
  4 A every limit above comes about 0.2 V of cell voltage earlier. So the unknowns that decide are the source
  resistance and the real current limit: both show on the oscilloscope (boost input sag, VMOT falling with it).
- Through the charger's switch (V1 as made) the cell's current is 0.1-0.3 A higher at the same cell voltage, and at the
  datasheet's worst corner (100 mOhm, 200 mV) BAT - OUT is above the cut-off level at every cell voltage; at the
  typical corner (50 mOhm, 250 mV) it is below it everywhere. The model cannot say which board we have.

## Boost characteristic on the bench supply, main feeder (2026-12-12)

The main feeder (boost on the cell's node since the 12-11 rework, fix 1) with the bench supply in place of the cell,
`motor hold` (both windings on, no stepping: the full load) from the console. Rigol DS2202 (`tools/scope.py`): channel 1
(yellow) the battery node at the board, 1 V/div; channel 2 (blue) VMOT, 10x probe, 2 V/div. The supply's current is the
user's reading at the supply (before the leads).

- **Method:** USB-C 1 must be in for the console, but with VBUS in the charger charges into the supply, which cannot
  sink: the battery node then wanders (3.09 V on the scope while `bat` read 3926 mV, 4.16 V a moment before). So the
  hold is started with VBUS in and VBUS is cut by the relay box (K4 alone, `cable.relay([{4}])`, 0.8 s) during it; the
  firmware keeps running the hold (`usb: unplugged` printed, `motor: off` at the end); VBUS back after. With VBUS cut
  before the command the board went to sleep and the console was gone (main firmware on its "cell").
- The first two holds (12:0x) had channel 2's ratio at 1x for a 10x probe (my error, read as 0.4-1.05 V); not used.

| Supply set | Battery node, hold (avg, min-max) | VMOT, hold (avg, min-max) | Supply current | Picture |
|---|---|---|---|---|
| 3.0 V (idle at the board 3.03 V; VMOT idle 3.24 V) | 2.50 V, 2.20-2.80 | **5.70 V, 4.16-7.20** | (user) | [scope/3v0_hold_novbus.png](scope/3v0_hold_novbus.png) |
| 3.0 V, USB in, 5 x 5 s holds back to back (12:12) | 2.53 V, 2.20-2.26 min | **6.05-6.21 V**, 4.2-4.6 to 7.7 | (user) | 1 ms/div, numbers only |
| 3.0 V, USB in, 20 us/div (12:13) | 2.18 V, min 1.90 | **6.18 V** | (user) | [scope/3v0_hold_20us.png](scope/3v0_hold_20us.png) |
| 3.0 V, USB in, 6 x 5 s holds (12:14:35-12:15:06), repeat | 2.52-2.54 V (first hold 2.16), min 2.28-2.32 | **6.19-6.30 V** (first hold 6.13) | **1.33 A** at 3.0 V (2.2 A for a short time, user) | [scope/3v0_hold_20us_b.png](scope/3v0_hold_20us_b.png) |

- The min / max of VMOT are the boost's switching spikes on the probe (20 us/div picture: a 6.2 V line with a band of
  spikes round it), not its level: read the average. The 1 s/div captures (3v0_hold_1s.png, 3v0_hold_unplugged.png)
  showed the same 0.5 s sawtooth before, during and after the hold and with USB out, peaks above the supply: aliasing
  at 500 kSa/s, not used.
- **3.0 V point, worked out:** in 1.33 A x 2.53 V at the board = 3.37 W (the leads take 0.47 V = ~0.35 ohm, 0.6 W);
  out VMOT 6.25 V into both windings (26 ohm each): 2 x 0.24 A = 0.48 A, 3.0 W: ~89 % efficient. The boost is not
  losing power: it gives what ~1.33 A in allows, the same ~1.35 A as the 12-09 sweep at this input (duty for 9.42 V
  from 2.53 V: 73 %). The 2.2 A peak is the start (C6/C8 and the windings charging; the first hold read 2.16 V at the
  board). USB was in: the charger may add a little current into the node (pre-charge below 3.0 V), so the supply's
  1.33 A is at most the boost's input.
- At a 3.0 V supply the boost does not hold 9.42 V under the full load: VMOT 5.7 V average (60 % of the set point),
  with the input at 2.5 V at the board (0.5 V lost in the leads).

## Boost characteristic over Wi-Fi, second board, no USB (2026-12-13)

The second (bench) board 7C3E8262B1E9 on the bench supply, USB-C 1 out (relay box K4 alone = VBUS cut), so the charger
adds and takes nothing. The hold is ordered through the server's test port (`PUT :8094/v1/devices/<id>/hold
{"ms":5000,"n":6}` after `PUT .../intervals {"checkin":10}`); the board runs it at its next check-in and reports the
cell's voltage by its own ADC (`GET .../hold`). Scope as on 12-12: channel 1 the battery node, channel 2 VMOT (10x),
20 us/div, averages read every ~1.2 s (9.9e37 = no reading, dropped), medians given.

| Supply set | Battery node idle / hold (scope) | VMOT idle / hold (scope) | Board's ADC: before / avg / min | Supply current | Picture |
|---|---|---|---|---|---|
| 3.0 V | 3.15 V / **2.59 V** (2.58-2.60, 18 readings) | 3.08 V / **5.96 V** (5.91-5.97) | 2947 / 2340 / 2332 mV | not read | [scope/3v0_wifi.png](scope/3v0_wifi.png) |
| 3.0 V, again (18:12) | 3.13 V / **2.56 V** (2.55-2.57, 19 readings) | 3.13 V / **5.99 V** (5.95-6.03) | 2947 / 2337 / 2327 mV | **1.4 A** (user) | numbers only |

- **Sweep 3.0 to 4.2 V in 0.1 V steps (18:15-18:30), one picture per point** (two 5 s holds per point, check-in
  5 s, the picture and the averages ~1.5 s into the first hold). Supply voltage = the set value, current = the user's
  reading at the supply in the hold. Power in = node voltage x current; power out = VMOT^2 / 13 ohm (the two 26 ohm
  windings, the DRV8833's drop not counted, so a little high).

| Supply set | Battery node, hold | VMOT, hold | Supply current | Lost in the leads | In at the board | Out (windings) | Out / in | Picture |
|---|---|---|---|---|---|---|---|---|
| 3.0 V | 2.58 V | **5.96 V** | 1.40 A | 0.42 V = 0.30 ohm | 3.61 W | 2.73 W | 76 % | [scope/3v0_sweep.png](scope/3v0_sweep.png) |
| 3.1 V | 2.63 V | **6.28 V** | 1.52 A | 0.47 V = 0.31 ohm | 4.00 W | 3.03 W | 76 % | [scope/3v1_sweep.png](scope/3v1_sweep.png) |
| 3.2 V | 2.68 V | **6.57 V** | 1.65 A | 0.52 V = 0.32 ohm | 4.42 W | 3.32 W | 75 % | [scope/3v2_sweep.png](scope/3v2_sweep.png) |
| 3.3 V | 2.73 V | **6.85 V** | 1.76 A | 0.57 V = 0.32 ohm | 4.80 W | 3.61 W | 75 % | [scope/3v3_sweep.png](scope/3v3_sweep.png) |
| 3.4 V | 2.77 V | **7.11 V** | 1.89 A | 0.63 V = 0.33 ohm | 5.24 W | 3.89 W | 74 % | [scope/3v4_sweep.png](scope/3v4_sweep.png) |
| 3.5 V | 2.83 V | **7.43 V** | 2.03 A | 0.67 V = 0.33 ohm | 5.74 W | 4.25 W | 74 % | [scope/3v5_sweep.png](scope/3v5_sweep.png) |
| 3.6 V | 2.88 V | **7.70 V** | 2.15 A | 0.72 V = 0.33 ohm | 6.19 W | 4.56 W | 74 % | [scope/3v6_sweep.png](scope/3v6_sweep.png) |
| 3.7 V | 2.93 V | **7.97 V** | 2.26 A | 0.77 V = 0.34 ohm | 6.62 W | 4.89 W | 74 % | [scope/3v7_sweep.png](scope/3v7_sweep.png) |
| 3.8 V | 2.99 V | **8.26 V** | 2.43 A | 0.81 V = 0.33 ohm | 7.27 W | 5.25 W | 72 % | [scope/3v8_sweep.png](scope/3v8_sweep.png) |
| 3.9 V | 3.04 V | **8.47 V** | 2.48 A | 0.86 V = 0.35 ohm | 7.54 W | 5.52 W | 73 % | [scope/3v9_sweep.png](scope/3v9_sweep.png) |
| 4.0 V | 3.09 V | **8.68 V** | 2.60 A | 0.91 V = 0.35 ohm | 8.03 W | 5.80 W | 72 % | [scope/4v0_sweep.png](scope/4v0_sweep.png) |
| 4.1 V | 3.16 V | **8.98 V** | 2.75 A | 0.94 V = 0.34 ohm | 8.69 W | 6.20 W | 71 % | [scope/4v1_sweep.png](scope/4v1_sweep.png) |
| 4.2 V | 3.23 V | **9.22 V** | 2.75 A | 0.97 V = 0.35 ohm | 8.88 W | 6.54 W | 74 % | [scope/4v2_sweep.png](scope/4v2_sweep.png) |

- **VMOT never reaches the 9.42 V set point with the full load, even at a 4.2 V supply (9.22 V)**, and falls in a
  straight line with the supply: ~0.27 V per 0.1 V, to 5.96 V at 3.0 V.
- **The leads take a large share:** the node at the board is 0.42 V (3.0 V) to 0.97 V (4.2 V) under the supply's
  setting, a steady ~0.3-0.35 ohm between the supply and the board. So this sweep covers only 2.58-3.23 V at the
  boost's input; a cell's working range at the node (3.3-4.0 V under load) is not in it and needs a higher setting or
  shorter, thicker leads.
- Against the node the output follows closely: VMOT / node goes from 2.31 (2.58 V) to 2.85 (3.23 V).
- The current grows with the voltage (1.4 -> 2.75 A): the boost takes more as its input rises, it is not held at one
  current limit over this range; 4.1 and 4.2 V read the same 2.75 A.
- 3.9 V was taken twice: the first picture's trigger took the idle VMOT (4.05 V) for a hold; the second, from a real
  hold, gave the same values (3.02 / 8.46 against 3.04 / 8.47 V).

- Same result as 12-12 with USB in (2.53 V, 6.19-6.30 V): the charger was not what held VMOT down.
- **The scope's channel 1 reads high, about +0.15 to +0.18 V** (2 V/div, one step of its converter ~0.08 V): idle
  with the supply set to 3.0 V it showed 3.15 V, set to 4.2 V 4.38 V, more than the supply gives. The board's ADC read
  2947 mV idle at 3.0 V, within 0.05 V of the supply. So the node voltages of the tables above are probably ~0.15 V
  too high (4.2 V point: ~3.05-3.1 V, not 3.23 V) and the leads' loss that much larger; "the board's ADC reads 0.2 V
  low", written here first with the scope as the reference, was mostly this offset. In the hold the ADC is still
  0.25 V under the scope (2340 against 2.59 V): ~0.1 V of that is not explained. Not checked with a multimeter; the
  supply's display taken as right. To be remeasured with a supply on short leads (user, 2026-12-13).
- The first tries crashed the board at every check-in: `motor_hold()` ran before the motor's `init()` (gpio NULL in
  `vmot_up`), fixed in 82b8f60.

## Boost characteristic, short leads (2026-12-13, 18:40-18:52)

The same board and method (holds over Wi-Fi, no USB, one picture ~1.5 s into a hold), another bench supply on short
leads (user). Supply voltage = the set value, current = the user's reading in the hold. Power in = set voltage x
current (the scope's node reading is not used for it: channel 1 reads high, see below); power out = VMOT^2 / 13 ohm,
VMOT as the scope shows it.

| Supply set | Battery node, hold (scope) | VMOT, hold (scope) | Supply current | In | Out (windings) | Out / in | Picture |
|---|---|---|---|---|---|---|---|
| 3.0 V | 3.01 V | **8.38 V** | 2.45 A | 7.35 W | 5.40 W | 73 % | [scope/3v0_short.png](scope/3v0_short.png) |
| 3.1 V | 3.12 V | **8.81 V** | 2.70 A | 8.37 W | 5.97 W | 71 % | [scope/3v1_short.png](scope/3v1_short.png) |
| 3.2 V | 3.21 V | **9.17 V** | 2.85 A | 9.12 W | 6.47 W | 71 % | [scope/3v2_short.png](scope/3v2_short.png) |
| 3.3 V | 3.34 V | **9.44 V** | 2.85 A | 9.40 W | 6.85 W | 73 % | [scope/3v3_short.png](scope/3v3_short.png) |
| 3.4 V | 3.44 V | **9.72 V** | 2.85 A | 9.69 W | 7.27 W | 75 % | [scope/3v4_short.png](scope/3v4_short.png) |
| 3.5 V | 3.55 V | **9.89 V** | 2.70 A | 9.45 W | 7.52 W | 80 % | [scope/3v5_short.png](scope/3v5_short.png) |
| 3.6 V | 3.66 V | **9.96 V** | 2.60 A | 9.36 W | 7.63 W | 82 % | [scope/3v6_short.png](scope/3v6_short.png) |
| 3.7 V | 3.75 V | **9.98 V** | 2.48 A | 9.18 W | 7.66 W | 83 % | [scope/3v7_short.png](scope/3v7_short.png) |
| 3.8 V | 3.86 V | **9.99 V** | 2.35 A | 8.93 W | 7.68 W | 86 % | [scope/3v8_short.png](scope/3v8_short.png) |
| 3.9 V | 3.98 V | **10.00 V** | 2.24 A | 8.74 W | 7.69 W | 88 % | [scope/3v9_short.png](scope/3v9_short.png) |
| 4.0 V | 4.08 V | **10.00 V** | 2.13 A | 8.52 W | 7.69 W | 90 % | [scope/4v0_short.png](scope/4v0_short.png) |
| 4.1 V | 4.18 V | **10.01 V** | 2.04 A | 8.36 W | 7.71 W | 92 % | [scope/4v1_short.png](scope/4v1_short.png) |
| 4.2 V | 4.31 V | **10.00 V** | 1.96 A | 8.23 W | 7.69 W | 93 % | [scope/4v2_short.png](scope/4v2_short.png) |
| 4.3 V | 4.40 V | **10.02 V** | 1.89 A | 8.13 W | 7.72 W | 95 % | [scope/4v3_short.png](scope/4v3_short.png) |
| 4.4 V | 4.44 V | **10.06 V** | 1.83 A | 8.05 W | 7.78 W | 97 % | [scope/4v4_short.png](scope/4v4_short.png) |

- **With short leads the boost holds its output under the full load from a ~3.5 V supply up**: VMOT flat at
  9.96-10.06 V from 3.6 to 4.4 V, the current falling with the voltage (2.60 -> 1.83 A), as a regulating converter's
  does.
- **Below ~3.5 V it does not:** 8.38 V at 3.0 V, 8.81 at 3.1, 9.17 at 3.2, 9.44 at 3.3, 9.72 at 3.4, with the current
  at its highest, 2.85 A at 3.2-3.4 V (a limit: the same reading at three settings).
- **The scope shows the regulated level as 10.0 V, not the 9.42 V the divider is set for.** Not explained: channel 2
  also reads high at idle (3.15 V at a 3.0 V setting, 4.56 V at 4.4 V, like channel 1), which is 0.15 V, not 0.6 V;
  a 10x probe's gain error or the divider's real values are the candidates. To check with a multimeter on VMOT.
- The node on the scope sits 0.0-0.1 V over the setting in the hold; with channel 1's +0.15 V taken off, the short
  leads lose ~0.05-0.15 V at 2-2.85 A (the long ones 0.4-1 V).
- The long leads' sweep above is this curve seen through ~0.33 ohm: its 4.2 V point (node 3.23 V on the scope, VMOT
  9.22 V) matches the 3.2 V point here (3.21 V, 9.17 V).
- Scope: channel 1 2 V/div (offset -6.88 V), channel 2 2 V/div (offset -4 V) up to 4.3 V, where channel 2's spikes
  reached the top of the screen (max 12.4 V); for the 4.4 V picture channel 1 1 V/div offset -6 V, channel 2 offset
  -8 V (user: "scale damn scope"): spikes 7.9 to 12.5 V round the 10.0 V line.
- 3.3 V was first given as 2.75 A and corrected to 2.85 A (user).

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
- **Bench supply in place of the cell, 3.5 V, motor turning at 320 steps/s: 1.29 A** (the supply's display, read by
  the user) = 4.5 W in. The model's 2.0-2.3 A at 4.0 V is for both windings fully on (7.1 W, `motor hold`); a
  microstepped move at 320 steps/s takes about half of that.
- **On that supply the board shut down when USB was pulled during the move** (user). The board's own records after
  it: `motor bat` "battery 3487 mV before, lowest 2514 mV at 260 ms, DID NOT END (power lost or a reset during the
  move)"; `evlog` USB unplugged 26984 ms after the boot, then a new boot (rst=45); no crash record. So the battery
  node fell 1 V at the start of the move (the windings are held fully on first and the boost charges C6), and with
  USB in the 3V3 rail rides through that on USB power; without USB it has only the battery node. A fall of 1 V at
  2-3 A is 0.3-0.5 ohm between the supply and the board, or the supply's current limit; which one is not known
  (leads and limit setting not recorded). The cell did not do this: 4185 -> 3760 mV in the same move.

Motor supply on the 3.5 V bench supply (the user's capture, frozen on the scope after the move that ended in the
shutdown; 2 V/div, 1 ms/div):

![VMOT on the 3.5 V bench supply, 2 V/div, 1 ms/div](scope/bench_3v5_vmot_1ms.png)

- **VMOT 8.68 V average, 6.32 to 10.7 V (4.4 V peak to peak), a sawtooth at 336 Hz = the step rate.** In every
  step it falls by about 3 V in 1.5 ms and is pumped back up: the boost does not hold 9.4 V here, it runs at its
  limit for part of every step. On the cell at 4.1 V the same point stayed within 8.56-10.48 V with no such wave.
- This is the picture the model gives for a high source resistance (0.30 ohm: VMOT lost below a 3.6 V source), and
  it fits the 1 V dip at the battery node above. Whether the resistance is the supply's leads or its limit is open.

**Second board changed, 2026-12-09 evening:** C6 (10 uF) came off its pads by accident (user); in its place a
**220 uF 25 V electrolytic from D8's cathode to ground** ([c6-copper.png](c6-copper.png) shows the pads and the net).
C8 (10 uF at the driver) is still there. Every reading above this line is with C6 fitted and no electrolytic; nothing
measured with the 220 uF yet.

- **With the 220 uF, on the 3.5 V bench supply and USB in, the board resets at the start of every move** (three of
  three, 21:27): `motor bat` "battery 3491 mV before, lowest 2484 mV at 0 ms, DID NOT END", `evlog` a new boot with
  rst=08 each time, no crash record, USB re-enumerated. With C6's 10 uF the same supply dipped to 2514 mV at 260 ms
  and the move ran (USB in). The likely cause, not measured: switching the boost on now has to lift 220 uF from the
  battery voltage to 9.4 V, so it runs at its current limit for much longer than with 10 uF, and this supply sags
  1 V under that. Why the 3.3 V rail does not ride through on USB power this time is not explained. Not tried on the
  cell yet.
- The same at 3.9 V on the battery plug (21:29, the board read 3900 mV before): reset at the move's start again, and
  **the 3.3 V rail goes to ground at that moment** (user, on the scope). So with 220 uF on the boost's output the
  start of the boost takes the 3.3 V rail down, USB in or not.
  ![3V3_SLEEP at the start of a move with 220 uF on VMOT, 2 V/div, 1 ms/div](scope/c220_3v3_at_start_1ms.png)
  Probed on **3V3_SLEEP** (user). The rail leaves 3.3 V with a few small dips and is near 0 V about 1 ms later, then stays there for the rest of the
  screen (4 ms and more). The jump back to 3.3 V in the middle of the screen is at the trigger point and looks like
  two sweeps drawn over each other, not something the rail did.
- **Doubt on the three 220 uF findings above (user, same evening):** the motor supply rail may have been shorted by
  solder while the electrolytic was fitted. Not a plain short to ground: L1 and D8 pass the battery to VMOT even
  with the boost off, and the board read 3491 mV on the battery node before each move. A solder bridge to another
  net (a driver output, the switch node) is possible, so the resets may not have been the 220 uF's doing. A ceramic
  is back on the motor supply now (C6's pads are destroyed; fitted elsewhere on the net).
- **Settled, 22:27: on the cell the same board runs.** Ceramic back on VMOT, the 220 uF now on the battery node,
  USB in: `motor move 20000 320` ran its full 63 s, "battery 4182 mV before, lowest 3721 mV at 63500 ms, ended", no
  reset; VBAT on the scope stayed between 4.08 and 4.40 V through the start (the falling trigger at 1.68 V never
  fired). With the bench supply on the battery plug the 3.3 V rail still went to zero at the start (user).
  **So tonight's resets belong to the bench supply** (it gives way when the windings switch on), not to the board,
  the 220 uF or a solder bridge; the bench-supply readings above (the 4.4 V sawtooth on VMOT, the dips to 2.5 V) say
  nothing about the cell. Also to know: a drive loop of mine kept sending `motor move` about once a minute from 20:52
  to 22:23 whenever the board was on USB, the soldering time included.
- **Bench supply at 4.0 V (22:29):** the first move ran its full 62 s (4060 mV before). Battery rail in it:

  ![battery rail on the 4.0 V bench supply, 1 V/div, 1 ms/div](scope/bench_4v0_bat_1ms.png)

  3.35 V average for 4.0 V set, 2.44 to 3.96 V (1.52 V peak to peak), a dip in every step: 0.65 V lost at about
  1.4 A = about 0.45 ohm between the supply and the board. The next move, started right after it, lost the board:
  "battery 3992 mV before, lowest 522 mV at 260 ms, DID NOT END", USB power gone too in `evlog`, a power-on boot.
  0.5 V on the battery node is the supply's output gone (its limit or protection at the start, when both windings
  are held fully on), not a sag. The supply's limit setting is not recorded.
- **Bench supply 4.0 V, board off USB during the move (22:32): the motor runs, 1.16 A on the supply's display**
  (user). Battery rail ([scope/bench_4v0_bat_nousb_1ms.png](scope/bench_4v0_bat_nousb_1ms.png)): 3.40 V average,
  2.64 to 3.92 V (1.28 V peak to peak). 0.6 V lost at 1.16 A = about 0.5 ohm from the supply to the board. The
  board's own record of this move cannot be read until it is back on USB.
- **The supply turned down to 3.5 V in the same run: 1.4 A** (user), the motor still turning. Battery rail
  ([scope/bench_3v5_bat_nousb_1ms.png](scope/bench_3v5_bat_nousb_1ms.png)): **2.82 V average, 2.12 to 3.36 V**
  (1.24 V peak to peak); 0.68 V lost at 1.4 A = about 0.5 ohm again. The board ran on with its battery node at
  2.8 V average: the start of a move is what this supply cannot carry, not the running.
- **Correction, 22:50: most of tonight's "resets" were the firmware's own stop, not a loss of power.** In a move
  the firmware reads the battery every 250 ms and below 2.5 V (`BAT_LOST_MV`, motor.c, DESIGN.md 10) switches the
  motor off, records a fatal error and resets. The server holds the records: "battery lost in a move: 2461 / 2465 /
  2484 / 2490 / 2497 / 2474 / 2485 / 2481 mV" at 21:25, 21:27 (twice), 21:28, 21:29, 21:30, 21:33 and 22:24, each
  with a boot rst=08. `crash` showed "no record" each time because the record had already gone to the server. Only
  the boots with rst=45 were real power losses (the supply's output gone: 522 mV at 22:29; USB pulled). The
  statements above that the supply "gave way" or "tripped" at a start are wrong for the rst=08 cases: the battery
  node read just under 2.5 V there and the firmware stopped.
- That reading is not one ripple trough: BAT_SENSE is the battery halved by 1 M / 1 M with 100 nF (a 50 ms filter)
  and the firmware takes the mean of 64 conversions. So at those starts the node's average really was about 2.5 V:
  3.5 V at the supply less about 1 V in the 0.5 ohm of leads while both windings are held on. Running, the average
  was 2.82 V on the scope and the stop did not fire.
- 3V3_SLEEP seen at zero on the scope at such a start (user) is not explained by a firmware reset, which leaves the
  rail up. Open.
- **The 2.5 V stop removed (firmware 0.1+g7cd81c4, user: "simply remove this"; flashed 22:44).** With it a move
  started on the 3.5 V bench supply (the board read 3488 mV before) and **the motor keeps working** (user), where
  the same start reset the board eight times before. Battery rail in that move
  ([scope/bench_3v5_bat_nostop_1ms.png](scope/bench_3v5_bat_nostop_1ms.png)): 2.77 V average, 2.20 to 3.28 V
  (1.08 V peak to peak). The board went off USB at the start of the move (pulled, or not: not known), so its own
  record of the move is not read yet.
- **Battery-node capacitor changed to 1000 uF 6.3 V** (user, about 23:00; the 220 uF before it). Firmware
  0.1+gbefb6cb: a console move may last half an hour (`MOVE_MAX` 600000 steps), so a run is no longer a chain of
  62 s moves. The user also noted: no difference in torque felt by hand between 3.5 V and 4.0 V on the supply.
- **1000 uF, supply 4.0 V** ([scope/c1000_4v0_bat.png](scope/c1000_4v0_bat.png), battery rail, 1 V/div, 1 ms/div):
  3.44 V average, 2.80 to 3.92 V (1.12 V peak to peak). With 220 uF at the same setting: 3.40 V, 2.64 to 3.92 V
  (1.28 V). The step-rate wave is flatter, the average the same (the leads' 0.5 ohm).
- **1000 uF, supply 3.5 V, 1.46 A** (user) ([scope/c1000_3v5_bat.png](scope/c1000_3v5_bat.png)): 2.78 V average,
  2.16 to 3.40 V (1.24 V peak to peak). With 220 uF at the same setting: 2.77-2.82 V, 2.12-2.20 to 3.28-3.36 V
  (1.08-1.24 V), 1.40 A. No gain worth the name at this setting: the wave at the step rate is about 0.3 V in both,
  the rest is a band of fast ripple (the scope counts above 25 kHz) that the electrolytic does not take out.
  0.72 V lost at 1.46 A = 0.49 ohm.
- **The low end on the bench supply (1000 uF, no USB, the long move started 22:58):** the user turned the supply
  down from 3.5 V; **audibly weaker at about 3.2 V, then the motor stopped; 3.0 V could not be measured.** The
  board's check-ins in that run: 22:58:56 battery 3270 mV, VDD 3340 mV; **22:59:57 battery 2426 mV, VDD still
  3340 mV, the board alive 124 s after its boot**; 23:00:14 a new boot, rst=45 (power lost), no crash record. So
  the 3.3 V rail and the MCU held with the battery node at 2.43 V average, and the board lost its power within the
  next 16 s somewhere below that. With the 0.5 ohm of the bench leads that is about 3.2 V at the supply. (`motor
  bat` keeps only the lowest reading written to flash before the end: 2837 mV at 47 s.)
- Rough translation to a cell (not measured): the board needs about 2.45 V average at its plug while it draws
  about 1.6 A; a cell with 0.25 ohm including its plug would then be at about 2.85 V open circuit, under where its
  protection and the feeder's 3.0 V limit stop it anyway.
- **1000 uF, supply 4.0 V, 1.11 A** (user, 23:03, no USB) ([scope/c1000_4v0_bat_b.png](scope/c1000_4v0_bat_b.png)):
  3.47 V average, 2.96 to 3.96 V (1.00 V peak to peak); 0.53 V lost at 1.11 A = 0.48 ohm.
- **1000 uF, supply 3.5 V, 1.44 A** (user, 23:05, no USB) ([scope/c1000_3v5_bat_b.png](scope/c1000_3v5_bat_b.png)):
  2.77 V average, 2.24 to 3.28 V (1.04 V peak to peak); 0.73 V lost at 1.44 A = 0.51 ohm.
- **Correction, 23:06: the stops at 23:00, 23:01 and 23:04 were the firmware's low-battery shutdown, not a lost
  supply.** Off USB, a check-in that reads the battery at or under 3000 mV (`BAT_OFF_MV`, presence.c, DESIGN.md 3.6)
  tells the server "alert=battery" and puts the board into HBN with no wake but the USB plug, a running move or
  not. The server's log has all three: "shut down for its battery" at 22:59:57 (2426 mV), 23:01:32 (2407 mV) and
  23:04:31 (2732 mV), and the next boots are wakes by USB (hbnw=1, usbw=1). **So the "low end" found above (alive at
  2.43 V, power lost just under it; about 3.2 V at the supply) is wrong: no electrical limit has been reached yet.**
  Every time the supply was at 3.5 V or under and a check-in came (one a minute), the board switched itself off.
  The reading is taken under the motor's load, through the bench leads' 0.5 ohm. For the bench:
  `presence batoff <mV>` moves the floor (kept in flash).
- **Both self-stops out of the firmware (0.1+g1fccf89, flashed 23:10; user: "remove this mechanism").** First
  capture with it, **USB still in**, supply 3.5 V, 1.30 A (user)
  ([scope/c1000_3v5_bat_c.png](scope/c1000_3v5_bat_c.png)): 2.86 V average, 2.28 to 3.32 V (1.04 V peak to peak).
  USB carries part of the board's load here: 1.30 A against 1.44 A without it.
- **No USB, firmware without the self-stops, 1000 uF** (user's supply readings, battery rail on the scope):

  | Supply | Current | Rail average | Rail range | Power at the supply | Power at the board |
  |---|---|---|---|---|---|
  | 3.5 V | 1.46 A | 2.78 V | 2.24-3.28 V | 5.1 W | 4.1 W |
  | 3.3 V | 1.38 A | 2.64 V | 2.12-3.12 V | 4.6 W | 3.6 W |
  | 3.2 V | 1.30 A | 2.57 V | 2.08-3.04 V | 4.2 W | 3.3 W |
  | 3.0 V | 1.0 A (user: "3V and 1V") | 2.06 V | 1.60-2.68 V | 3.0 W | 2.1 W |

  ([scope/c1000_3v5_bat_d.png](scope/c1000_3v5_bat_d.png), [scope/c1000_3v3_bat.png](scope/c1000_3v3_bat.png)).
  From 3.5 V to 3.3 V the current falls with the voltage: the boost no longer takes what the motor asks, it is at
  its limit, so the motor supply must be sagging (not probed in this run). The board keeps running at 2.64 V.
- At 3.0 V ([scope/c1000_3v0_bat.png](scope/c1000_3v0_bat.png)) the rail sits flat at about 2.0 V between short
  rises: the MT3608's undervoltage lockout is 1.98 V, so the boost pulls its own input down to where it switches
  off. (2.06 V at the board for 3.0 V at the supply would be 1.9 A through the leads' 0.5 ohm, not 1.0 A: one of
  the two readings is off, not resolved.) The motor's sound changes clearly on the way down (user), and **not
  because of the ripple** (user): the ripple is about 1.0 V peak to peak at every setting from 4.0 V to 3.0 V;
  what changes is the power the boost can deliver.
- **Where it stands:** full power down to about 2.8 V average at the board's battery node; under that the boost
  is at its limit and the motor weakens; the board itself still runs at 2.06 V. For a cell with about 0.25 ohm
  including its plug, 2.8 V at the node under 1.5 A is about 3.15 V open circuit (an estimate, not measured).
- **The battery-node capacitor taken off again** (user, 23:13; the ceramic on VMOT stays), same settings, no USB:

  | Supply | Current | Rail average | Rail range | Peak to peak |
  |---|---|---|---|---|
  | 4.0 V | 1.12 A | 3.47 V | 2.80-4.08 V | 1.28 V |
  | 3.5 V | 1.38 A | 2.85 V | 2.24-3.52 V | 1.28 V |
  | 3.3 V | 1.32 A | 2.68 V | 2.20-3.28 V | 1.08 V |
  | 3.2 V | 1.27 A | 2.61 V | 2.08-3.12 V | 1.04 V |
  | 3.1 V | 1.19 A | 2.54 V | 2.12-3.00 V | 0.88 V |
  | 3.0 V | 1.09 A | 2.50 V | 2.12-2.96 V | 0.84 V |

  ([scope/nocap_4v0_bat.png](scope/nocap_4v0_bat.png)). The same average and current as with 1000 uF (3.47 V,
  1.11 A); the shape is a sawtooth of about 0.7 V per motor step with a burst of fast ripple at its foot, where
  the 1000 uF gave a smooth wave of about 0.3 V. The motor seemed noisier without the capacitor (user), but with
  it soldered back and the supply at 3.5 V again the noise was the same (user, 23:21): no audible difference by
  the capacitor. Confirmed directly at 23:23: the capacitor taken off while the motor ran, no change in the sound
  (user). The board is now without a capacitor on the battery node.
- Read across the two runs: with or without the capacitor the current peaks at 3.5 V (1.46 A with 1000 uF, 1.38 A
  without) and falls below it, 1.09 A at 3.0 V; every row fits 0.46-0.51 ohm in the leads. At the lower settings
  the step-rate wave on the rail fades (user: "no ripple on lower voltages"; 1.28 V peak to peak at 4.0-3.5 V,
  0.84 V at 3.0 V): the boost is at its limit there and draws a steadier current instead of following each step.
  The 3.0 V row of the 1000 uF run (2.06 V at the board) does not fit this one (2.50 V): that capture was probably
  taken with the supply already lower than 3.0 V.
- **The first real power loss, 23:17: at 3.0 V on the supply the user stalled the motor by hand and the board shut
  down.** Check-ins: 23:16:32 battery 2540 mV, VDD 3342 mV, up 124 s (running); 23:17:37 up 1 s, rst=45, no USB
  wake (hbnw 0, usbw 0), battery 2956 mV with the motor off. No firmware rule is left that could do this and no
  crash record came, so the 3.3 V rail itself gave way: with the node at 2.5 V average and dips to 2.1 V in normal
  running, the stalled motor's extra current took it under what the 3.3 V regulator needs. The board restarted by
  itself once the load was gone.
- **3.5 V on the supply (about 2.8 V at the board), no capacitor, no USB: the motor stalled by hand and the chip
  stays up** (user, 23:25: "works quite reliably"). Against the same stall at 3.0 V, which took the power away.
  At 3.4 V the same: the chip stays up in a stall and not much torque is lost (user, 23:27); 1.37 A, the rail
  2.66 V average, 2.32 to 3.12 V ([scope/nocap_3v4_bat.png](scope/nocap_3v4_bat.png)).
  At 3.3 V, 1.34 A: "got a bit weaker" (user); the rail 2.69 V average, 2.36 to 3.12 V
  ([scope/nocap_3v3_bat_b.png](scope/nocap_3v3_bat_b.png)). The two captures are 0.03 V apart the wrong way round:
  the 3.4 V one was probably taken with the supply already on its way to 3.3 V.
  At 3.2 V, 1.29 A: "even more weaker", but a stall by hand does not reset the board (user, 23:25)
  ([scope/nocap_3v2_bat_b.png](scope/nocap_3v2_bat_b.png)).
  At 3.1 V, 1.22 A: "even weaker", still no reset in a stall (user, 23:25)
  ([scope/nocap_3v1_bat_b.png](scope/nocap_3v1_bat_b.png)).
  At 3.0 V, 1.12 A: weak, and the user could not reproduce the reset by stalling it
  ([scope/nocap_3v0_bat_b.png](scope/nocap_3v0_bat_b.png): 2.51 V average, 2.16 to 2.96 V, 0.80 V peak to peak).
- **The user's recollection differs from the record on the 23:17 loss:** "it was down with capacitor soldered on 3V
  and I could not bring it down without it". By the captures' times the capacitor was off from the no-capacitor
  sweep (23:15:42) to its resoldering after 23:18, so the record puts the 23:17 loss without it. Either way the loss
  came once and did not come again in later stalls at 3.0 V without the capacitor: not reproducible.
- **Conclusions (user, 2026-12-09):** the battery-node capacitor is clearly not needed (the board works without it,
  no audible difference, the same averages and currents). The practical limit on the battery is 3.1 V: the motor
  weakens below about 3.3 V on the supply, and at 3.0 V it is weak. The limit seen at the board's battery node is
  lower by the leads' drop (supply minus 0.5 ohm x the current), about 2.55 V average under the motor at 3.1 V.
- **What the board itself reads** (`bat` of its check-ins, one sample of BAT_SENSE at the check-in, so a point
  anywhere on the step ripple; the scope's average for the same setting next to it):

  | Time | Supply | Motor | Board `bat` | Scope average (range) |
  |---|---|---|---|---|
  | 23:15:30 | 4.0 V | running | 3425 mV | 3.47 V (2.80-4.08) |
  | 23:16:32 | 3.3 V | running | 2540 mV | 2.68 V (2.20-3.28) |
  | 23:17:37 | 3.0 V | off, after the loss | 2956 mV | - |
  | 23:21:32 | 3.5 V | running | 2850 mV | 2.85 V (2.24-3.52) |
  | 23:23:35 | 3.4 V | running | 2725 mV | 2.66 V (2.32-3.12) |
  | 23:24:37 | 3.2 V | running | 2566 mV | 2.60 V |
  | 23:25:38 | 3.1 V | running | 2452 mV | 2.56 V |
  | 23:26:39 | 3.0 V | running | 2449 mV | 2.51 V (2.16-2.96) |
  | 23:28:43 | 3.0 V, USB back | off | 2950 mV | - |

  The board's readings lie inside the scope's ranges and within about 0.1 V of the averages: BAT_SENSE reads the node
  right. With the motor off the node is the supply less a few mV (2950 mV at 3.0 V).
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

# bug-001: the motor stalls with the cells still near full

Status: **open.** Measurements, captures, corrections and the full reasoning: [HISTORY.md](HISTORY.md).
Working conclusion (user, 2026-12-09): the cure is the boost fed straight from the cells plus the firmware's
battery self-stops removed (done, 0.1+g1fccf89). Still to prove: the same sweep with the trace restored (Next 2) and
the patched board in the feeder under its real load on the cell (Next 3).

## Problem

On 2026-12-06 the motor stalled in moves with the cells at 4027 and 3805 mV at rest (about 80 % full), so the server
calls the battery low at 4100 mV and the feeder uses only the top of its charge.

## Suspected cause (from the schematic and datasheet, not proven)

On V1 the boost (U3 MT3608, 9.4 V for the motor) is fed from VBAT, the charger U1's OUT, so all motor current passes
U1's battery switch: 50-100 mohm, and a cut-off for 60 ms when its drop goes above 200-300 mV. The 3.3 V regulator
sits on the same net. The board's `bat` reading is on the cell side and cannot see that drop.

## Rework on the second V1 board (7C3E8262B1E9, 2026-12-09)

The boost now runs straight from the cells: VBAT cut at x 39.0, y 29.45-31.6 (top layer), and a wire from JB1.2 to
L1.1 ([rework-1-overview.png](rework-1-overview.png), [rework-2-cut.png](rework-2-cut.png)). C6 is destroyed; a
ceramic on the motor supply replaces it. No capacitor on the battery node.

## Results so far (that board, motor unloaded, 320 steps/s, both self-stops removed from the firmware)

- **On its cell (4.18 V):** VMOT 9.6 V average, ripple 1.9 V peak to peak at the motor's 25 kHz PWM; a 63 s move
  ran, cell 3.72 V lowest.
- **Bench supply on the battery plug, no USB:** about 0.5 ohm in the bench leads, so the board's battery node is
  about 0.5-0.7 V under the supply setting.

  | Supply | Current | Battery node (average) | Motor | Hand stall |
  |---|---|---|---|---|
  | 4.0 V | 1.12 A | 3.47 V | full | - |
  | 3.5 V | 1.38 A | 2.85 V | full | board stays up |
  | 3.4 V | 1.37 A | 2.66 V | about full | board stays up |
  | 3.3 V | 1.34 A | 2.69 V | a bit weaker | - |
  | 3.2 V | 1.29 A | 2.60 V | weaker | board stays up |
  | 3.1 V | 1.22 A | 2.56 V | weaker | board stays up |
  | 3.0 V | 1.12 A | 2.51 V | weak | stays up; one power loss at 23:17, not reproduced |

- **Practical limit on the battery: 3.1 V** (user). On the board's battery node this shows lower, about 2.55 V
  average while the motor runs.
- Below about 3.4 V the current falls with the voltage: the boost is at its limit, so the motor supply most likely
  sags. This is not probed yet.
- **Torque estimate from the currents** (not measured as torque): the board takes 3.9 W at 4.0 V and at 3.5 V alike
  (the motor's full demand), then less: 3.6 W at 3.4-3.3 V, 3.35 W at 3.2 V, 3.1 W at 3.1 V, 2.8 W at 3.0 V. With
  no current regulation the winding current, and the torque, go with VMOT, and the motor's power with VMOT squared,
  so torque is about the square root of the power share: **about 3-4 % lost at 3.4-3.3 V, 7 % at 3.2 V, 11 % at
  3.1 V, 15 % at 3.0 V.** The boost is less efficient at a low input, so the real loss is somewhat larger. To check
  with VMOT on the scope (Next 1).
- What sets it is the battery node: full power down to about 2.8 V there. The bench leads' 0.5 ohm cost 0.6-0.7 V;
  a cell with about 0.2 ohm including its plug would lose about 0.3 V, so on a cell full power would hold down to
  about 3.1 V open circuit (estimate).
- **A battery-node capacitor (220 or 1000 uF) makes little difference** (user): the same averages, currents and
  sound, only a smoother ripple shape. It is not needed.
- The board's own `bat` reads the node within about 0.1 V of the scope's average.
- The resets earlier that evening were the firmware stopping itself, not lost power: the 2.5 V in-move stop and
  the 3.0 V low-battery shutdown. Both were removed at the user's request (firmware 0.1+g1fccf89).

## Next

1. Probe the motor supply (C6/C8 plus) at 3.5 V and 3.1 V on the supply: does it fall below 9.4 V where the motor
   weakens?
2. Restore the cut trace (boost back on VBAT, through the charger) and repeat the sweep without USB. If torque goes
   earlier or stalls reset the board, the charger's switch matters and the rework is needed.
3. Then: the motor under its real load, on the cell alone, and the unpatched board for comparison.

## Fixes (V1 by rework; V2 takes them into the layout, [../v2.txt](../v2.txt))

1. Boost from the cells (cut + wire, above): done on the second board, effect still to be shown (Next 2).
2. Firmware: one winding at a time for normal moves (half the current, about 70 % of the torque).
3. JB1 (PH 2.0, 2 A): solder the cell leads, or two pins in parallel.
4. Capacitors: not needed on the battery node (measured). Whether VMOT needs more is open (Next 1).

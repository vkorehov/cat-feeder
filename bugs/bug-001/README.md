# bug-001: the motor stalls with the cells still near full

Status: **closed (user, 2026-12-24; resolved 2026-12-17).** Measurements, captures, corrections and the full reasoning: [HISTORY.md](HISTORY.md).
The cure: the boost fed straight from the cells (both V1 boards reworked, the second 2026-12-09, the feeder's
2026-12-11; V2 has it in the layout, bc1753a, 2026-12-16) and the firmware's battery self-stops removed
(0.1+g1fccf89). Measured 2026-12-13: the motor's supply is held under the full load down to 3.5 V at the board. With the
48.1 : 1 gear and the gears greased (user, 2026-12-17) the feeder runs much better on its cell, the motor sounds
different. **Proven by a full run-down, 2026-12-14 to 12-24: 10 days and 40 feedings on one charge, to an empty
battery** (next section). Next 2 and 3 (trace restored, the unpatched board
for comparison) are not needed any more.

## Proof: the run-down on the cells (2026-12-14 to 2026-12-24)

![The feeder's battery at rest and its lowest in each feeding, from full to empty](discharge.png)

- From full (4167 mV, 2026-12-14 20:09 Riga) on two cells, with only two plug-ins of 2-4 minutes (12-16, 12-20):
  **10 days 2 h, 40 feedings served** (27 with the cells at 3.5 V or more under load, the motor's full supply; 13 below it).
- The last one served started at 3430 mV at rest and sagged to **2736 mV** under load (12-24 17:01), first try.
- The next, at 22:00 from 3206 mV at rest, took the board's power away (`reset`, 0 servings). Feed again at 22:02,
  just plugged in, did the same. So the limit is the empty battery, no longer the boost's feed.
- One feeding needed 4 tries (12-21 17:03, 3442 mV lowest); before the fix the motor stalled at 4027 mV at rest.
- Data: [discharge/](discharge/) (from the server's metrics.jsonl and feeds.jsonl), drawn by `draw_discharge.py`.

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

## Results so far (the second board, both self-stops removed from the firmware)

- **On its cell (4.18 V), motor unloaded at 320 steps/s:** VMOT 9.6 V average, ripple 1.9 V peak to peak at the
  motor's 25 kHz PWM; a 63 s move ran, cell 3.72 V lowest.
- **Bench supply on short leads in place of the cell, no USB, both windings held on (the full load), 2026-12-13.**
  The only bench-supply measurement kept (the earlier runs, through 0.3-0.5 ohm of leads, are removed). One scope
  picture per point in [scope/](scope/), all 20 points in HISTORY.md:

  | At the board | VMOT (scope) | Torque against full | Supply current |
  |---|---|---|---|
  | 4.4 V | 10.06 V | 100 % | 1.83 A |
  | 4.0 V | 10.01 V | 100 % | 2.08 A |
  | 3.7 V | 10.00 V | 100 % | 2.37 A |
  | 3.5 V | 9.96 V | 99 % | 2.62 A |
  | 3.4 V | 9.84 V | 98 % | 2.67 A |
  | 3.3 V | 9.64 V | 96 % | 2.73 A |
  | 3.2 V | 9.39 V | 94 % | 2.86 A (the most) |
  | 3.1 V | 9.05 V | 90 % | 2.70 A |
  | 3.0 V | 8.67 V | 87 % | 2.50 A |
  | 2.8 V | 7.81 V | 78 % | 2.07 A |
  | 2.5 V | 6.19 V | 62 % | 1.42 A |
  | 2.4 V | not steady: the boost fails | - | not readable |

  ![VMOT, torque, supply current and power over the voltage at the board](boost_sweep.png)

  (`draw_boost.py` draws it from the table in HISTORY.md.)

- **Full torque down to 3.5 V at the board**; below it the boost is at its limit and the torque goes with VMOT.
  For a cell with ~0.1 ohm to the board that is ~3.75 V open circuit under the full load (estimate); a microstepped
  move takes about half the power and holds lower.
- **The BL616 and its 3.3 V regulator work down to 2.0 V on the battery plug** (motor off: check-ins over Wi-Fi,
  `vdd` 3340 mV); silent at 1.9 V.
- The scope shows the held level as 10.0 V against the divider's 9.42 V: not explained (HISTORY.md, Open); the
  torque percentages do not depend on it.
- **The two cells can give the current** (model + the field record, 2026-12-13, HISTORY.md): 0.10 ohm to the board
  measured over 46 feedings, so full torque down to ~3.77 V at rest (about 30 % charge), at most 1.4 A per cell. The
  feedings that needed retries had the full torque available: those jams are mechanical.
- **A battery-node capacitor (220 or 1000 uF) makes no difference** (user, 2026-12-09): it is not needed.
- The resets of 2026-12-09 were the firmware stopping itself, not lost power: the 2.5 V in-move stop and the 3.0 V
  low-battery shutdown. Both were removed at the user's request (firmware 0.1+g1fccf89).

## Next (closed 2026-12-17: not needed after the fix)

1. Done 2026-12-13 (the table above). Left of it: a multimeter on VMOT in a hold (the scope's 10.0 V against
   9.42 V), and where the board starts again when the supply comes back up from under 1.9 V.
2. Restore the cut trace (boost back on VBAT, through the charger) and repeat the sweep without USB. If torque goes
   earlier or stalls reset the board, the charger's switch matters and the rework is needed.
3. Then: the motor under its real load, on the cell alone, and the unpatched board for comparison.

## Fixes (V1 by rework; V2 takes them into the layout, [../v2.txt](../v2.txt))

1. Boost from the cells (cut + wire, above): done on both V1 boards; V2 layout bc1753a. This was the fix.
2. Firmware: one winding at a time for normal moves (half the current, about 70 % of the torque): not needed.
3. JB1 (PH 2.0, 2 A per pin against 2.86 A at most): still open for V2 ([../v2.txt](../v2.txt) item 5).
4. Capacitors: not needed on the battery node (measured). On VMOT the level is held with what is fitted down to
   3.5 V at the board (2026-12-13).

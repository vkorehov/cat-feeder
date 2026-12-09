# test021: brown-out - a falling supply in place of the cell: where the 3V3_SLEEP rail and the BL616 give up, no flash damage

Status: **partial 2026-11-27: the falling supply down to 2.55 V at the board over Wi-Fi (3V3 steady, no reset, the motor's limit found); the real stop under 2.55 V, the starts near the edge and the 20 brown-outs: not run** (written 2026-11-25; from LEAKCAM test038 step 4 and 7, which waited for a lab supply; run.py written 2026-12-02, not run yet).
Low level, on the main firmware's console; **wanted** (user 2026-11-26: "need to find lowest brownout voltage still",
"can test on bench, instead of battery": the user's variable bench supply in place of the cell; it was optional, "if
quick", on 2026-11-25). Its brown-out voltage sets tests/test129's shutdown threshold. `run.py` reads the board over Wi-Fi while it is on
the supply (tools/test-runner/supply.py) and uses the console only before the swap and after the cells are back.
Bring-up order 21 (last).

The circuit (V1 schematic = git bad6f9c electronics/POWER.SchDoc, netlist checked 2026-11-25): the cell on JB1 (1 GND,
2 BAT) -> U1 BQ24072's battery FET -> OUT = net VBAT -> U5 TPS63802 (buck-boost, VIN = EN = VBAT, always on) ->
3V3_SLEEP -> the BL616 (U11.9 VDD33, U11.22 VDDIO). **The BL616 never sees the cell's voltage directly:** the
buck-boost holds 3.30 V while its input falls well below the cell's range (its datasheet: a 1.3 V minimum input
once running), so the BL616's own brown-out comes only when U5 stops regulating; the 604050's protection board (~2.4-
2.5 V, LEAKCAM bug-004: the BQ24072 has no discharge cut-off) normally cuts first. The firmware's guard is its own
(DESIGN.md 3.6: the lowest battery voltage). What can be damaged by a slow brown-out: a flash write in flight - every
main firmware start writes the boot guard's `main_starts` (DESIGN.md 3.3), easyflash holds the network, PIN and TLS
identity, and the partition table chooses the slot.

## Setup

**Over Wi-Fi, no USB** (user 2026-11-26: "design test to communicate over wifi to board"): with the supply in place of
the cell the test reads the board through its check-ins (`bat`, `vdd`, `up`, `boots`, `rst`, `crash` at the server,
`GET /v1/devices/{id}`; interval 20 s by `PUT .../intervals`) and loads it with a serving (`POST .../feed-again`), as
tests/test129 does: no VBUS-cut cable is needed. A missing check-in for 3 intervals = down; coming back, `boots` and
`rst` tell a brown-out reset. The console (`evlog`, `provision`, `slot`, `crash`) is read afterwards with USB back. The
lines below about USB-C 1 with VBUS cut are the older plan, kept as the fallback.

- A variable bench supply (0-5 V, current limit 1 A) in place of the cell on JB1 (pin 2 +, pin 1 -), starting at
  3.70 V; a 10 k on JT (TS) as the NTC; the meter on VBAT (C15.1) and 3V3_SLEEP (C14.1 / PR1.6) with min/max hold.
- USB-C 1 with VBUS cut and D+/D- kept (relay K4 alone once cable.py has it; or a USB cable with its red VBUS wire
  cut), so the console runs on the supply's power; without it, the meter only and the console checks after USB is
  back.
- Main firmware, the bench network stored; the server running.

**`run.py`** (2026-12-02): starts on USB and the cells (the console's reference, `presence batoff 2000`, check-in
every 10 s), takes USB-C 1 out by the relay box and then tells the person each step in one line, at the moment it is
due, and detects it from the board's next check-in (tools/test-runner/supply.py): the cells swapped for the supply
(a start seen at 3.70 V), each level (`bat` within 70 mV of the level less the leads' ~35 mV), a board gone silent
(no check-in for three intervals + 10 s), each brown-out or cut (a check-in from a start after the step was told:
`up` restarted, `hbnw` 0), the cells back. USB-C 1 comes back by the relay box only after the cells were seen back
(never USB onto the supply; a stopped run leaves it out and says so). The supply's current is asked ("Read now")
only when run in a terminal. `presence batoff` and the check-in interval are put back at the end.

## Needs

Main firmware: `slot`, `provision` (lengths and CRCs of the stored settings), `presence` / `presence now`, `presence
batoff <mV>` (test only: the firmware's own switch-off voltage; 2000 mV is the lowest it takes), `evlog`, `crash`,
`metrics`; the check-in's `bat`, `vdd`, `up`, `boots`, `rst`, `crash`, `hbnw`. Server: `GET /v1/devices/{id}`,
`PUT .../intervals`. Bench: the supply (the user's), the relay box (USB-C 1 out and in), tools/test-runner/supply.py.

## Steps

1. **Before** (USB and the cells): `slot` (active, the table's age), `provision` (each stored item's length and CRC),
   a check-in (`presence now`): the reference. `presence batoff 2000`, so the firmware's own switch-off does not end
   the sweep at 2.55 V as on 2026-11-27.
2. **Down in steps** (the supply in place of the cells, USB-C 1 out): 3.70 V, then 3.00 and 2.70 V (the range found
   steady on 2026-11-27, taken in two steps), then 0.10 V steps to 2.00 V; at each a check-in with `bat`, `vdd`,
   `boots`, `rst`, `crash` (and the supply's current, typed, at 3.70 / 3.00 / 2.50 / 2.00 V). Recorded: where `vdd`
   leaves 3.20-3.40 V, and where the board goes silent (no check-in for three intervals: the BL616 or its rail
   stopped) - or where its last check-in carries the battery alert instead (the firmware's own switch-off at 2000 mV,
   the lowest `presence batoff` takes: then the stop lies under 2.0 V and this run cannot reach it; steps 3 and 4
   are not run and say so).
3. **Back up slowly** (only after a real stop): the person raises the supply 0.10 V every 20 s until the runner sees
   the first check-in: its `bat` is where the BL616 starts again; the next three check-ins show it started once, no
   restart loop (each start writes `main_starts`).
4. **10 brown-outs at the edge** (only after a real stop): the supply 0.05 V above the last level that answered, then
   10 x: down 0.2 V for 2 s and back; after each a check-in from a new start.
5. **The fast cut:** the supply's output switched off and on at 3.70 V 10 times; after each a check-in from a new
   start. (The first cut also starts a board that its firmware switched off: it sleeps until the USB plug or a
   power loss.)
6. **After them** (the cells back, USB-C 1 in): `slot` the same table (the setup firmware active after three starts
   without a check-in: recorded, `switch_to_main now`), `provision` every length and CRC unchanged, `crash` no record
   (a brown-out is a reset, not a crash), `presence now` passes (the network intact). The resets are counted from
   the check-ins: `evlog` lives in HBN RAM and a power loss empties it, so it lists only the boots since the last one.

## Pass

3V3_SLEEP within 3.20-3.40 V down to the input recorded (expected far below the cell's 2.5 V protection); the BL616
restarts cleanly every time, no latch-up; after 20 brown-outs the slot table, every stored setting and the network are
intact and the board checks in.

## Result

2026-11-27, the user's bench supply (limit 5 A) in place of the two cells on its clip leads, USB-C 1 out by the relay
box, the board commanded and read over Wi-Fi alone (check-in every 10 s, one simulated serving per level ordered at
the server, `presence batoff 2600` for the run, back to the default 3300 after it):

| Supply's display (V) | Board at rest, `bat` (V) | Lowest in the serving's moves, `bat_min` (V) | Supply's peak current (A, user) | Serving | `home_err` (steps) |
|---|---|---|---|---|---|
| 4.0 | 3.974 | 2.884, 2.885 | 2.0-2.3 | ok, ok | -4, -5 |
| 3.8 | 3.771 | 2.756 | - | ok | -7 |
| 3.6 | 3.566 | 2.648 | 1.75 | reported ok | -15 |
| 3.4 | 3.364 | 2.546 | 1.55 | reported ok; the user saw steps missed, then a complete stall | 0 |

- **The supply's leads cost about 0.5 ohm** (1.09 V lost at about 2 A; nothing limited: 2.3 A against 5 A). The two
  soldered cells: about 0.12 ohm (4.166 V at rest, 3.93 V in the move). The display's voltages are therefore not the
  cells' rest voltages; the board's own `bat_min` is the number to judge by.
- **The motor works to about 2.75 V at the board in the move, loses steps at 2.65 V, stalls at 2.55 V.** The supply's
  current falls with the voltage (2.3 -> 1.55 A): the boost no longer holds the motor's voltage there.
- `BAT_LOST_MV` 2500 (DESIGN 10) lay under the stall and never tripped in the sweep; the stop was removed from the
  firmware 2026-12-09 (user; bugs/bug-001).
- **Open: the 3.4 V serving reported `ok` with `home_err` 0 while it stalled** - not reproduced on the console yet,
  no cause named. Known from the code: `home_err` 0 also means "not checked" (a return that starts on the magnet
  has no edge to check: a serving on USB power the same evening reported 0 too), and the moves after the close
  (empty, rest) have no check until the next serving's homing. Since firmware ...2122 a return that never saw the
  magnet reports `home_err` 9999 (`HOME_ERR_UNSEEN`) after the full homing found home; that path was not provoked
  on the bench.
- Not repeated on the simulated chamber (user, after the run); the lowest voltage that serves without a jam is
  found with real granules (tests/test129).
- **The electronics alone, no motor** (display 3.4 -> 2.6 V in 0.1 V steps, ~20 s each): a check-in at every step,
  `bat` 3.364 / 3.262 / 3.164 / 3.057 / 2.957 / 2.855 / 2.753 / 2.651 / 2.551 V, **3V3 (`vdd`) 3.334-3.340 V at all of
  them**, boots 1, no reset, no crash record. The board never gave up by itself down to 2.55 V; the firmware's
  switch-off (set to 2600 mV for the run) ended it there: the last check-in, the server's state `shutdown` with the
  alarm open, then silent; back at 4.0 V it stayed off (it wakes by the USB plug alone), and woke on the cells + USB.
- Not reached: the voltage where the rail or the BL616 really stops (under 2.55 V: the console is needed to move the
  switch-off lower, and USB cannot be in with the supply on the cell's terminals), the 20 brown-outs with the flash
  check, the supply's current per voltage (50 mA awake at 4.0 V, user).
- `run.py` (2026-12-02, not run yet) moves the switch-off to 2000 mV on the console before the swap and goes on from
  there. Open with it: under 2.0 V at the board nothing can be measured (`presence batoff` refuses less than 2000
  mV); the 3V3 rail under the BL616's stop needs the meter (no reading once the board is silent).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | the starts near the edge |
| This part's boot share | n/a: the brown-out adds no boot step | floor image | |
| Test run time | **MISSING** | - | |
| Speed against the top | n/a: a supply-limit check, no rate | skill feeder-test-metrics 3 | |
| Input where 3V3_SLEEP leaves 3.20-3.40 V / falls below 2.5 V (V) | not above 2.55 (3.334-3.340 V down to it); lower **MISSING** | below 2.5 V (the cell's protection) | step 2 |
| Input where the BL616 stops / starts again (V) | **MISSING** | - | step 2, 3 |
| Supply current at 3.7 / 3.0 / 2.5 / 2.0 V (mA) | 50 awake at 4.0 V (user); the rest **MISSING** | - | step 2 |
| After 20 brown-outs: slot table, settings CRCs, network, check-in | **MISSING** | all intact | step 4, 5, 6 |
| Current idle / during (min / avg / peak) | **MISSING** | - | the supply's meter |
| Voltage under load (min) | VBAT 2.546 V in a serving (stall); 3V3 3.334 V | - | VBAT and 3V3_SLEEP min hold |
| Power, energy per operation | n/a: a fault condition, not an operation | - | |
| Per day | n/a: as energy | - | |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | every brown-out a fresh heap: no verdict |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | n/a: no feature of its own | floor image | |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: on the supply there is no console to time a start near the edge (step 3, 4); the harness times one
`reboot` on USB and the cells at the end of the run (reset -> shell: port gone, enumerated, shell).

## Battery energy

n/a: a fault condition; the cell's protection and the firmware's lowest-voltage guard (DESIGN.md 3.6) decide the real
end of a charge.

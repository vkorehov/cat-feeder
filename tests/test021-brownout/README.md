# test021: brown-out - a falling supply in place of the cell: where the 3V3_SLEEP rail and the BL616 give up, no flash damage

Status: **partial 2026-11-27: the falling supply down to 2.55 V at the board over Wi-Fi (3V3 steady, no reset, the motor's limit found); the real stop under 2.55 V, the starts near the edge and the 20 brown-outs: not run** (written 2026-11-25; from LEAKCAM test038 step 4 and 7, which waited for a lab supply).
Low level, on the main firmware's console; **wanted** (user 2026-11-26: "need to find lowest brownout voltage still",
"can test on bench, instead of battery": the user's variable bench supply in place of the cell; it was optional, "if
quick", on 2026-11-25). Its brown-out voltage sets tests/test129's shutdown threshold. run.py open: the console on the supply needs USB-C 1
with VBUS cut and the data lines kept (relay K4 alone, tests/README.md Open). Bring-up order 21 (last).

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

## Needs

Main firmware: `bat`, `metrics` (rst, vdd, boots), `slot`, `provision` (lengths and CRCs of the stored settings),
`evlog`, `crash`, `presence`. Bench: the supply (the user's), cable.py's K4-only cut (to add, tests/README.md Open).

## Steps

1. **Before:** `slot` (active 0, the table's age), `provision` (each stored item's length and CRC), `presence` (the
   network), `metrics` boots: recorded as the reference.
2. **Down in steps:** the supply from 3.70 V down in 100 mV steps, 10 s each, to 1.0 V: at each step VBAT, 3V3_SLEEP
   (meter) and, while the console answers, `bat` and `metrics` vdd. Recorded: the input where 3V3_SLEEP leaves 3.20-
   3.40 V, where it falls below 2.5 V, where the console stops (the BL616 resets or stops), and the supply's current
   at each step (rising as U5 boosts).
3. **Back up slowly:** 1.0 -> 3.70 V in 100 mV steps: where the BL616 starts again (the console back), whether it
   starts once or loops (each start writes `main_starts`); no latch-up (current at 3.70 V back to step 1's).
4. **10 brown-outs at the edge:** the supply set 50 mV above the step-2 reset point, then 10 x: down 200 mV for 2 s and
   back (the chip resets and boots near its edge each time). After the 10: `slot` the same table (or setup active, if
   the boot guard switched after 3 starts without a check-in: then `switch_to_main now` and record that), `provision`
   every CRC unchanged, `crash` no record (a brown-out is a reset, not a crash), `presence now` passes (the network
   intact), `evlog` shows the resets.
5. **The fast cut:** the supply switched off and on at 3.70 V (its output switch) 10 times: the same checks as step 4.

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
- `BAT_LOST_MV` 2500 (DESIGN 10) lies under the stall: it never tripped in the sweep.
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
| After 20 brown-outs: slot table, settings CRCs, network, check-in | **MISSING** | all intact | step 4, 5 |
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

**MISSING**: the starts near the edge (step 3, 4): reset -> shell over the K4-only USB.

## Battery energy

n/a: a fault condition; the cell's protection and the firmware's lowest-voltage guard (DESIGN.md 3.6) decide the real
end of a charge.

# test006: USB plug detection - PGOOD on IO3, awake, from PDS (setup) and from HBN (main)

Status: **pass 2026-11-27: plug and unplug seen on the setup firmware (2026-11-25) and on the main firmware (2026-11-27: the plug in the event log after the battery tests 102, 103, 112, also as the wake from HBN); hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25; from LEAKCAM test035, which passed 2026-10-22 on the same circuit).
Low level, on the product firmwares' own console commands (no test firmware, user 2026-11-25).

The circuit (V1 schematic, checked 2026-11-25): BQ24072 U1.7 PGOOD, open drain, low while USB power is valid; R23 100 k
to 3V3_SLEEP; to U11.7 IO3 = ADC channel 3. Read as LEAKCAM: IO3 analog, comparator ACOMP0 at 1.65 V (vio_sel 33 x
50 mV), 50 mV hysteresis. `pgood` samples IO3 with the ADC (2000 samples: min / max / mean): the chip's own view of
the level, which a meter on R23 did not match on the first V1 board (tests/test001 HISTORY 2026-11-25). Used for: the plug wake in both firmwares (DESIGN.md 3.4a, 6.2), `chg` in the check-in and
the advertisement's USB flag, "on USB: stay awake" (no sleep while it is low).
What PGOOD does **not** tell: charging or full (the CHG pin drives only the charging LED D1 (V2 yellow, V1 a red 0603), not wired to the BL616;
DESIGN.md 7). The cell's voltage is BAT_SENSE (IO12): another test.

## Setup

Setup firmware in slot 1, main firmware in slot 0, a network stored, the cell fitted, USB-C 1 through the bench relay
box (tools/test-runner/cable.py: VBUS switched by relay K4, so plugs and unplugs are hands-free and repeatable), the
console on USB-C 1 when it is in (port 0, `/dev/feeder-bl616`; it disappears with the unplug). Console `usb`: PGOOD's
state, this boot's wake source, the count of edges seen; a line `usb: plugged` / `usb: unplugged` per edge.
A plain 5 V charger and the bench phone (OTG host) as the two kinds of source.

## Needs

Both firmwares: PGOOD on ACOMP0 (from LEAKCAM's usb_sense / usb_power code), the `usb` console command; setup: the
PDS plug wake (built, from LEAKCAM setup_sleep.c); main: HBN with the ACOMP0 wake (built: hbn_sleep.c, DESIGN.md 6.2).
Tools: cable.py with K4 (VBUS) switching for the feeder's USB-C 1.

## Steps

1. **Awake, both firmwares:** on each firmware, unplug VBUS (relay): `usb: unplugged` at once, the board stays up on
   the cell; plug: `usb: plugged`. 20 cycles each, 2 s apart: every edge seen, none doubled, the final state right.
2. **Setup firmware asleep (PDS) -> plug:** setup firmware on the cell, asleep between advertisements (`evlog` shows
   the sleep); plug: it wakes, attaches USB, stays awake, the next advertisement's USB flag set, `usbw` counted. Time
   from the relay to the console's listing. 10 times.
3. **Main firmware in HBN -> plug:** main firmware on the cell, asleep in HBN between check-ins (test122's state, a
   long check-in interval, 600 s, so the RTC cannot be the waker); plug mid-interval: wake source `usb` (not `rtc`),
   the console back within 2 s, stays awake on USB, `usbw` +1 in the next check-in. 10 times.
4. **Unplug while awake on USB -> back to sleep:** after the unplug the setup firmware returns to PDS advertising
   every 2 s, the main firmware to HBN at its next idle; neither wakes again until its RTC or the next plug.
5. **The phone as the source:** step 2 and 3 with the relay moving USB-C 1 to the bench phone (OTG host, its 5 V on
   VBUS): PGOOD goes low the same, the wake the same (the cable setup depends on it, tests/test104).
6. **Fast cycles:** 100 plug / unplug cycles with random 0.2-5 s gaps, half of them while asleep: no missed wake, no
   stuck state (PGOOD's state and the firmware's agree after each), no reset other than the intended wakes, no BLE
   core wedge (the setup firmware's `evlog` detector).
7. **Threshold margin:** with the meter, PGOOD's level plugged (expect ~0 V; `pgood` too) and unplugged (3.3 V): both far from 1.65 V;
   the 3V3_SLEEP rail during the plug (the charger's switch-over) does not dip below the BL616's brown-out.

## Pass

Every plug and unplug is seen, awake and asleep, on both firmwares and both kinds of source; a plug wakes the main
firmware from HBN at once (not at its RTC); no stuck state over 100 random cycles.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25, on the setup firmware only: PGOOD reads 0 mV on IO3's ADC with USB in (`pgood`, 2000 samples, three runs); USB out for 5 s and in again gave `usb: ... edges 2 (plugged 1, unplugged 1)`, a PDS sleep and a wake by the plug. The comparator stays at 1.65 V (test001 HISTORY has the meter's 2 V story).

Main firmware, 2026-11-27: the plug is in its event log after the battery runs of test102, 103 and 112, also as the
wake from HBN.

Open: the main firmware's measured steps (ACOMP0 timing, the HBN wake against a 600 s check-in, the 100 random cycles).

Open (test quality review, 2026-11-25): no run.py yet; step 2's plug -> console time has no bound (LEAKCAM: 2 s, as step 3); step 1 waits a fixed 2 s between cycles (poll `usb_seen` instead); step 7's "3V3_SLEEP does not dip below brown-out" needs a scope (none on the bench): judge by no reset (`metrics` rst / boots unchanged); the main firmware's HBN (step 3) is not built.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Plug -> console back, setup in PDS (s, median / max) | **MISSING** | - |  |
| Plug -> console back, main in HBN (s, median / max) | **MISSING** | - |  |
| Edges missed over 100 random cycles (must be 0) | **MISSING** | - |  |
| PGOOD level plugged / unplugged (V) | **MISSING** | - |  |
| 3V3_SLEEP minimum during a plug (V) | **MISSING** | - |  |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB-C 1 VBUS meter; the motor's from the cell |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per feeding for the motor |
| Per day | **MISSING** | - | n per day |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | BL616 `mem`; before / after (free, lowest, blocks), leak |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the images this run used |
| Compile flags | **MISSING** | fastest that works (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

Both firmwares' starts after a plug wake (PDS: the setup firmware's wake; HBN: a reset, the main firmware's whole boot): timed from the relay switch to the shell (port back, then `usb`); the main's HBN wake needs HBN (not built yet).

## Battery energy

A plug or unplug edge costs only its wake; the armed comparator's floor (LEAKCAM 35 uA asleep with ACOMP armed) is test122's. Not metered on the hands-free bench.

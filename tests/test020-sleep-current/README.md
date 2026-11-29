# test020: sleep current - the board's floor on the cell, part by part, kept minimal

Status: **pass 2026-11-27 on the one reading: 350 uA asleep in setup (2026-11-25), LEAKCAM's floor 35 uA on the same circuit cited; the HBN floor of the main firmware: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25; from LEAKCAM test031, its sleep floor 35 uA). Low level, on the
product firmwares (no test firmware, user 2026-11-25). User, 2026-11-25: "we need to ensure during sleep we keep
minimal current". The feeder lives on its 604050 cell: the sleep current is most of its battery life.

## The budget from the circuit (V1 schematic, checked 2026-11-25)

| Drain in sleep | From | Expected |
|---|---|---|
| **Boost feedback divider R19 100 k + R20 6.8 k** | VBAT -> L1 -> D8 -> VMOT -> R19/R20 -> GND: the MT3608 off (VMOT_EN low) still passes the cell through its inductor and diode into its divider | **~35 uA** (3.8 V / 106.8 k): the largest part; a V2 change if it matters (larger divider or a switch) |
| TPS63802 (U5, 3V3_SLEEP) quiescent + its divider R22 511 k / R24 | VBAT, always on | ~11 uA + ~5 uA (LEAKCAM measured the same part) |
| BQ24072 (U1) on battery | VBAT | ~4 uA (LEAKCAM) |
| BAT_SENSE divider R16 1 M + R17 1 M | the cell | ~2 uA |
| DRV5032FA Hall (U2) | 3V3_SLEEP, samples at 20 Hz | ~1.6 uA (datasheet typ) |
| DRV8833 (U4) asleep (nSLEEP = VMOT_EN low) | VMOT (~VBAT through L1/D8) | ~1.6 uA (datasheet) |
| BL616 HBN level 0 + RTC (Y3) + ACOMP0 (PGOOD) | 3V3_SLEEP | ~6 uA (LEAKCAM: 29 RTC only, +3 per comparator, of which ~20 was the board) |
| Emitters (Q5 off), vibration (Q6 off), red LED, buzzer, D1 the charging LED (no USB) | gates low, pull-downs R15 / R18 | 0 |
| **Main firmware asleep (HBN), total expected** | | **~65 uA** |
| Setup firmware asleep (PDS + BLE advertising every 2 s) | | ~430-540 uA (LEAKCAM measured) |

## Setup

- The cell charged (~4.1 V); a meter in series with the cell's + lead **through a JST PH pass-through** (cell
  plug -> adapter with the BAT wire through the meter's uA input -> JB1), the NTC wire straight (V1: JB1 is 2-pin GND /
  BAT and the NTC has its own 2-pin JT, so the adapter is 2-pin and JT stays as it is; V2: JB1 3-pin with the NTC).
- **USB-C 1 unplugged** for every reading (its VBUS powers the board, the USB lines feed the PHY).
- Stepper on J5, vibration motor on JB2, both sensor boards on J1 / J2: as in the product.
- uA range for sleep; mA range (or a meter with auto range and low burden) before a wake: a wake draws 40-100 mA and
  the uA shunt's drop resets the board (LEAKCAM: switch range or give the sleep long enough).
- Main firmware with its HBN sleep (DESIGN.md 6.2; built: hbn_sleep.c) and a long check-in interval for the reading (600 s,
  `PUT .../intervals`); setup firmware for step 6.

## Needs

Main firmware: HBN sleep with the RTC + ACOMP0 wake (DESIGN.md 6.2), every output parked before the sleep (DESIGN.md
2: VMOT_EN, LEVEL_ON, VIBRATOR_ON, RED_LED, BUZZ, AIN/BIN low), `hbn sleep <s>` (enter the product's HBN now for s seconds,
for the test). Setup firmware: its PDS sleep (built).

## Steps

1. **Main firmware asleep:** `hbn sleep 120`, USB-C 1 out, read the meter after 10 s settled: the HBN floor. Pass: within
   the budget (<= 80 uA, the table's ~65 uA + 20 %). Record the reading over 60 s (min / average).
2. **Part by part** (each a difference against step 1, plugs pulled while asleep is fine):
   - J5 (stepper) out: DRV8833's VM side unchanged (it is on the board) - expect no change;
   - J1 / J2 (sensor boards) out: expect no change (emitters off);
   - JB2 (vibration motor) out: no change;
   - with `hbn sleep 120 noacomp` (the PGOOD comparator off, test only): -~3 uA;
   - the boost divider cannot be pulled: its share from the table (or from a board with R20 lifted, once, if the floor
     is far above the budget).
3. **Outputs parked:** the same sleep entered right after a `feed` (the motor and emitters just used): the same floor as step 1 within 2 uA (nothing left on by the last job).
4. **Awake idle for comparison:** the main firmware awake on the cell, Wi-Fi idle between check-ins (mA range): record.
5. **One check-in's charge:** the meter's average over 10 RTC-wake cycles at a 30 s interval minus the floor: mAh per
   check-in (the energy row).
6. **Setup firmware asleep (PDS, BLE every 2 s):** USB-C 1 out, the meter's average over 60 s: within LEAKCAM's 430-540
   uA; while a phone is connected (the app's Setup screen open): record.
7. **The day:** floor x 24 h + check-ins x 24 + 4 feedings (test017's energy per serving) = mAh a day; the 604050's
   capacity (assume 2000 mAh until its label is read) / that = days on the cell. Into the Per day row.

## Pass

The main firmware's HBN floor within the budget (<= 80 uA) with every output parked, no part drawing more than the
table, the same floor after a feeding; the setup firmware's sleep within LEAKCAM's figure; the battery life per day
computed from measured figures.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25: **350 uA** from the cell with the setup firmware asleep in PDS and advertising every 2 s (the user's meter; LEAKCAM's figure for the same state 428 uA).

Open: every other state (the main firmware's HBN floor, the wakes).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | port gone / enumerated / shell; longest step |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - |  |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Main firmware HBN floor (uA, min / avg) | **MISSING** | <= 80 uA (budget ~65) |  |
| Floor after a feeding / after vib (uA) | **MISSING** | = the floor +- 2 uA |  |
| Comparator ACOMP0 share (uA) | **MISSING** | ~3 uA |  |
| Setup firmware PDS + BLE 2 s (uA avg) | **MISSING** | 430-540 uA (LEAKCAM) |  |
| Awake idle on the cell (mA) | **MISSING** | - |  |
| One check-in's charge (mAh) | **MISSING** | LEAKCAM ~0.036 mAh |  |
| Days on the cell (mAh a day, days) | **MISSING** | - |  |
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

**MISSING**: the BL616's start (reset -> shell: port gone, enumerated, shell) in this test, and this part's share.

## Battery energy

**MISSING**: current -> power -> energy per operation and per day (skill feeder-test-metrics 4).

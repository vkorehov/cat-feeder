# test018: Wi-Fi and BLE radio - the antenna across the 2.4 GHz band, the board transmitting, the bench phone measuring

Status: **planned, not run** (written 2026-11-25). From LEAKCAM test042, where the same module's receive path was level
with the bench phone's, board - phone -3 .. +1 dB. Low level (the radio and antenna), on the main firmware's console
for Wi-Fi and the setup firmware's for BLE (no test firmware, user 2026-11-25). run.py open: it needs `wifi ap` and
`ble chan` (to add). Bring-up order 18.

No RF instruments on the bench (no VNA, no spectrum analyser): the board's antenna is judged by the bench phone, a
fixed known receiver, at the same spot. **The method (user, 2026-11-25): the board is the transmitter on a channel the
test chooses, the phone measures** - the home router's channel cannot be changed (every home device would drop). So
this measures the board's **transmit path** (power amplifier, match, antenna) at the band's low, middle and high end;
the **receive path** comes from the board's join RSSI to the home router (its one channel) in the check-in metrics,
side by side with the phone's RSSI of the same router.

The antenna (V1 schematic = git bad6f9c electronics/WIFI.SchDoc, netlist checked 2026-11-25): U11.2 RF_O -> ANT1 (the
printed MIFA kept from LEAKCAM) with CT1 to GND **not fitted** (value NF), U11.1 / U11.3 GND either side. CST on the
simplified board model (electronics/README.md "Antenna model", 2026-11-16): S11 below -18 dB over 2.40-2.50 GHz (-19.7
dB at 2.40, -23.7 dB at 2.444, -18.5 dB at 2.50): a flat antenna across the band is expected; this test checks it on
the real board.

## Setup

- The board in its working orientation (in the feeder, standing as installed; or flat if the feeder is not
  assembled: record which), USB-C 1 to the bench PC (console, and USB power: the setup firmware then advertises every
  100 ms, DESIGN.md 3.1).
- The bench phone (SM-G715FN) on adb over Wi-Fi (skill android-bench-phone), on a stand at **1 m** and then **5 m**
  from the board, line of sight, the same height, the same orientation for every reading; Wi-Fi and Bluetooth on.
- Nothing metal moved between readings; the person stays out of the line.

## Needs

Main firmware: **to add: `wifi ap <channel> [secs]`** (a SoftAP, SSID `FEEDER-TEST-<device id>`, open, beacons only,
no clients needed, on channel 1, 6 or 13; ends by itself after secs, default 120, and goes back to the station; logs
`wifi: ap ch <n> for <s> s` and `wifi: station again`); `metrics` (rssi, ch of the last join), `presence now`.
Setup firmware: **to add: `ble chan 37|38|39|all`** (a test-only restriction of the advertising channel map, back to
all at a reset); its advertising (built). Phone: `phone.wifi_scan(ssid)` (tools/test-runner/phone.py, added
2026-11-25: `cmd wifi start-scan` + `list-scan-results`, no root -> [(rssi, MHz)]), the app driver's `scan` op (BleOp:
name, address, rssi). `phone.hold_setup()` to keep the setup firmware for the BLE part.

## Steps

1. **Wi-Fi transmit across the band (1 m):** for channel 6, 1, 13, 6 again (the repeat shows drift): `wifi ap <ch>
   180`, then 20 phone scans: the RSSI of `FEEDER-TEST-<id>` (the frequency 2437 / 2412 / 2472 MHz checked) and, in
   the same scans, the home router's RSSI (its fixed channel: the phone's own drift; a change over 2 dB between the
   channels' runs makes that run's comparison void and it is repeated). Median per channel.
2. **The same at 5 m.**
3. **Flat across the band:** board RSSI at channel 1 and 13 minus channel 6 (each corrected by the home router's
   median change between the runs): within **+- 3 dB** at 1 m and 5 m.
4. **Wi-Fi receive (the one channel):** `presence now` (a join + check-in), then `metrics` rssi = the board's RSSI of
   the home router; the phone's median of the same router in step 1's scans at the same spot: board - phone recorded
   (LEAKCAM: -3 .. +1 dB on the same module), at 1 m and 5 m. The check-in passes (a join and a check-in at 5 m).
5. **BLE transmit per advertising channel:** `phone.hold_setup()` (the setup firmware stays), `ble chan 38`, 20 `scan`
   ops: the RSSI of the board's advertisement (its name = the device ID); then 37 (2402 MHz) and 39 (2480 MHz), then
   38 again; `ble chan all` at the end. 37 and 39 within **+- 3 dB** of 38 at 1 m and 5 m; every scan finds it.
6. **Restore:** `wifi ap` ended by itself (the station back: `presence now` passes), `ble chan all`, the phone a user
   again (`phone.release_setup()`), the main firmware.
7. **Memory:** `mem` after each of 8 `wifi ap` runs (on/off cycles of the SoftAP) and `r.tcp_check` after each
   `presence now`.

## Pass

Wi-Fi channel 1 and 13 within 3 dB of channel 6 (corrected for the phone's drift) at 1 m and 5 m; BLE 37 and 39 within
3 dB of 38; the board joins and checks in at 5 m; every BLE scan finds it; the absolute gaps (board RX - phone RX on
the home router) recorded; no leak, no TCP left.

## Result

Not run.

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | Wi-Fi start in the main firmware |
| Test run time | **MISSING** | - | |
| Speed against the top | **MISSING** | 6.73 s (LEAKCAM scan + join + DHCP) | the join (`metrics` scan/join/dhcp ms) as % of the top |
| Wi-Fi TX at the phone, ch 1 / 6 / 13 at 1 m (median dBm), board - ch 6 (dB) | **MISSING** | +- 3 dB | step 1, 3 |
| Wi-Fi TX at the phone, ch 1 / 6 / 13 at 5 m (median dBm), board - ch 6 (dB) | **MISSING** | +- 3 dB | step 2, 3 |
| The phone's drift: home router median per run (dBm) | **MISSING** | < 2 dB between runs | step 1 |
| Wi-Fi RX: board join RSSI vs phone, home router, 1 m / 5 m (dBm, difference) | **MISSING** | LEAKCAM -3 .. +1 dB | step 4 |
| BLE at the phone, ch 37 / 38 / 39 at 1 m and 5 m (median dBm), 37 / 39 - 38 (dB); scans found | **MISSING** | +- 3 dB; 20 / 20 | step 5 |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB meter: station idle / SoftAP beacons / advertising |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per check-in (join + TLS + answer) from the current |
| Per day | **MISSING** | - | check-ins per day (DESIGN.md 6.2) x per check-in |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie; the SoftAP's 3 min runs |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | 8 SoftAP cycles; `r.tcp_check` after each check-in |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `wifi ap`, `ble chan` (to add, test only) |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell (port gone, enumerated, shell); Wi-Fi's start share needs the floor image.

## Battery energy

**MISSING**: per check-in (the join and the TLS exchange) from the USB meter's rise x VBAT x its time; per day with the
check-in interval; the SoftAP and `ble chan` are test-only (no product cost).

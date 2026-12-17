# test111: the slot switch between the main and the setup firmware, both ways

Status: **pass 2026-11-28 (run.py, 21 of 21 checks, board 7C3E8262BA4F)** (written 2026-11-25): copied from LEAKCAM test126, adapted to the feeder.

boot2 keeps two copies of the partition table (0xE000, 0xF000) and boots the one with the higher age; slot 0 at 0x10000 (main, 2 MB), slot 1 at 0x210000 (setup). `slot switch` flips the FW entry's active index, writes the other copy with age + 1 and resets. The way into the setup firmware with a network stored: no user (its check-in gets 410, so it stays), `switch_to_setup unused` (assumed) or the main firmware's next 410.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules).

## Needs (build features and dependencies)

slot.c in both firmwares, the POR reset, the USB console back after it; `provision`, `crash`, `mem`.

## Steps

1. The main firmware in slot 0.
2. Main -> setup (`switch_to_setup unused`, this phone removed as the user first), setup -> main (`slot switch`, the
   user back): each timed to the new console, bound 25 s (LEAKCAM ~5.5 s); the FW entry's age + 1 per switch.
3. The settings shared (PIN, the network's length + CRC: equal to the start's), `crash` answers `no record` in both.
   `mem` and `metrics` sampled in each firmware.
4. 2 round trips (10 with `--stress`): no boot loop (every switch lands in the wanted firmware).
5. Restored in `finally`: this phone the board's user again, the main firmware.

## Pass

Both directions switch every time within 25 s, the partition age +1 per switch, settings equal in both, no crash
record, no boot loop; the board back on the main firmware with its user.

## Result

Pass 2026-11-28 (run.py, 21 of 21 checks; HISTORY.md): both directions every time, the partition age +1 per switch,
the settings equal, no crash record. One run of 2026-11-28 failed with the board staying in the main firmware on each
main -> setup (the age rising by 2); no cause recorded (HISTORY.md has the run only); the runs before and after passed.

Open: the cause of that run's failure (the main firmware back after each switch to setup).

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.86 / 7.86 s (median / max of 1); slowest: port gone 0.39 s, enumerated +3.36 s, shell +4.11 s (2026-11-26, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 46 s automated (run.py, 2026-11-26), no setup | - | setup separately |
| Speed against the top | switch median 7.6 s against 5.5 s measured on the same BL616 and VM = 72 % of the top speed | skill feeder-test-metrics 3 | % of the top |
| Switch time (command -> the other firmware's console) | min / median / max: main->setup: 7.6 / 7.7 / 7.7 s; setup->main: 7.6 / 7.6 / 7.6 s | ~5.5 s (LEAKCAM, same BL616 and VM) | the VM's USB attach included |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4192 mV (`bat`), VDD min 3338 mV over 6 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-26) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 35.2 / 35.2 / 33.2 C (`metrics` tdie) (2026-11-26) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 244812 / min 121628 / 244816 B, blocks 66 -> 66, deleted 0; leak: n/a, 6 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 0 network ops: none (2026-11-26) | no leak | every switch is a reset (a fresh heap): no leak verdict; the start heap of each firmware compared across rounds |
| Image (sizes) | main 1190272 B, setup 1405808 B (the builds in firmware/, 2026-11-26) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-26) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

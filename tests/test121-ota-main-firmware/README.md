# test121: OTA of the main firmware: published on the server, downloaded by the setup firmware into slot 0

Status: **pass 2026-11-27 (run.py, 10 of 10; the second firmware kept or built by the test; the boot guard's action through `switch_to_setup guard`, its counting of starts not reached on the bench)** (2026-11-25): copied from LEAKCAM test130 (rewritten for the feeder's OTA), adapted to the feeder.

SOFTWARE.md "Check-in and OTA of the main firmware": the server offers what `make publish` put in FEEDER_IMAGES/bl616_main.bin (its version from its own build tag, SHA-256 and size of the file) to every check-in whose `main=` differs. The main firmware, offered one, stores `setup_why=ota` and switches to the setup firmware, which downloads it straight into slot 0 (`main_broken` set before the first erase, each sector erased as the download reaches it), reads the SHA-256 back, stores `main_ver` / `main_sha`, clears `main_broken` and switches. A failure leaves the setup firmware, retried at the next check-in. The boot guard: three starts without a check-in -> setup (`guard`), the version kept out until another is offered. Unlike LEAKCAM (the full firmware downloaded an .xz copy beside itself, the setup firmware unpacked it), no copy and no unpack; LEAKCAM's K230 image steps are not on the feeder.

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). Two main firmware builds with different versions: the one in firmware/bl616_main/build/build_out and another given with `--other <bin>`. The runner publishes them itself (scp to a temporary name, then renamed, as `make publish`), stops and starts the server.

## Needs (build features and dependencies)

Main firmware: the offer -> `setup_why=ota`, the boot guard (its count in HBN RAM). Setup firmware: ota.c, flash_sha.c, the streaming download in wifi_check.c, `ota`, `switch_to_main [now]`. Server: the image's meta reread on a new time stamp or size, GET /v1/images/bl616_main.

## Steps

1. **The offer to the main firmware:** a version the board does not run published; `presence now`: the switch to setup, the download, the SHA-256, the main firmware running the new version (`version`); the evlog's OTA events; the times (download, read-back, offer -> running).
2. **Other bytes than offered** (the half-copied publish): the second version published, read by the server, then one byte flipped with its time stamp and size kept: the server still offers the good SHA-256; the read-back refuses the download, the setup firmware stays (`switch_to_main`: download failed, `ota`: broken / none, evlog: failed).
3. **The download cut:** the good file again; the server stopped 2 s into the download: refused (`n of m B`), the setup firmware stays.
4. **The next check-in** downloads it again: the main firmware on the second version.
5. **The boot guard:** the server stopped, the main firmware reset after each start's failed check-in: after three starts the setup firmware, `ota`: broken; the same version is not taken again; another version published -> downloaded, the main firmware on it.
6. **Restored** in `finally`: the product interval; after a failure a good image published again and the main firmware.

Bounds: download + read-back 60 s, a switch 40 s (2-3x the expected); no TCP connection left after each upgrade's
check-in.

## Pass

Every offer upgrades within one check-in (60 s download, 40 s switch); every bad image is refused and the next good check-in recovers; the guard keeps a version that never checked in out of slot 0.

## Result

First run on a board, board 7C3E8262BA4F (V1), 2026-11-25: the main firmware (1,186,096 B) downloaded in 15.1 s (78 KB/s), its SHA-256 read back in 169 ms, the switch to it by itself; done three more times that evening. The first two attempts stopped after 3868 B: the server's TLS records grew past the board's 4096 B receive buffer; the server now sends the image in 2048 B pieces (`RecordMax`, test `TestOTARecordsFitTheBoard`).

Pass 2026-11-27 21:11 (run.py, 10 of 10 checks; HISTORY.md): the offer upgrades within one check-in, a download
with other bytes than offered and a cut download are refused (the setup firmware stays) and the next check-in
recovers, the guard's action (`switch_to_setup guard`) keeps that version out of slot 0. The guard's counting of three
starts without a check-in is not shown on the bench: the board joins Wi-Fi and tries the server before its console is
back, so the server lost (three failed contacts) comes first.

Open: wifi_check.c does not tell a read error from the end of the answer.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | `reboot` -> shell 7.99 / 7.99 s (median / max of 1); slowest: port gone 0.36 s, enumerated +3.49 s, shell +4.13 s (2026-11-27, run.py) | - | `reboot` / a switch -> the shell |
| This part's boot share | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | what this test's part adds to the boot |
| Test run time | 0 s automated (run.py, 2026-11-27), no setup | - | setup separately |
| Speed against the top | download 0.65 Mbit/s into slot 0 against TCP down 26 Mbit/s on the same radio = 3 % | skill feeder-test-metrics 3 | % of the top |
| Download, read-back, offer -> running | offer to the main firmware: offer -> running 64 s; after the refusals: the next check-in: download 1198592 B in 14667 ms, SHA-256 168 ms; after the refusals: the next check-in: offer -> running 24 s; boot guard: another version offered: offer -> running 64 s | TCP down 26 Mbit/s (LEAKCAM test100) | per step |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | VBAT min 4191 mV (`bat`), VDD min 3338 mV over 5 samples, on USB power (the charger's voltage, not the cell under load) (2026-11-27) | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | BL616 die 40.5 / 41.9 / 38.5 C (`metrics` tdie) (2026-11-27) | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | BL616 free 243404 / min 213684 / 243400 B, blocks 66 -> 66, deleted 0; leak: n/a, 5 snapshots of a repeated operation (mem_leak.py needs >= 8); lwIP heap used 60 -> 60 B (max 3916), err 0, tcp seg err 0; TCP left after 3 network ops: none (2026-11-27) | no leak, no TCP left | each upgrade ends in a reset (a fresh heap): no leak verdict; TCP checked after each upgrade's check-in |
| Image (sizes) | main 1198592 B, setup 1409904 B (the builds in firmware/, 2026-11-27) | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | BL616 main and setup firmware -Os -g (SDK Kconfig default), sections + --gc-sections, no LTO (2026-11-27) | smallest code (rule) |  |
| Features over the minimal image | n/a: no BL616 floor image built yet (tests/README.md Open) | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

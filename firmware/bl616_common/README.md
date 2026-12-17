# Feeder BL616 shared modules

Only the modules **both** BL616 firmwares build (the setup firmware `bl616_setup`, the main firmware `bl616_main`), as
LEAKCAM's rule (user, 2026-11-02): a module used by one firmware lives in that firmware's folder. From LEAKCAM's
`firmware/bl616_common` (k230d-hw) minus the K230 (power, session, link, its battery reading), the AHT20 and the climate,
the leak thresholds and the NetHub link.

| Module | Does |
|---|---|
| board_pins.h, board_pins.c | the feeder's pin map (SOFTWARE.md "Pins") and `board_pins_park()`: every output low, first thing in both `main()`s; `pins` |
| api.c | the server's address (flash key `api_addr`, written at setup with the network; default 192.168.1.159:8444), the check-in (POST /v1/poll, the form with the metrics and `main=`), the feeding report, the crash upload, the answer's JSON values |
| wifi_check.c, wifi_check_calc.h | the run: join (on the remembered AP's channel and BSSID without a scan, flash key `wifi_ap`; a full scan only when that fails), DHCP, the connectivity probe and/or the API, a download into a sink; the states the app reads |
| wifi_sta.c | the BL616's own Wi-Fi station for wifi_check.c (LEAKCAM's setup firmware's wifi_setup.c) |
| tls_link.c | mTLS to the server (name `feeder-server`, the feeder's CA) |
| metrics.c | the check-in's metrics: the battery (BAT_SENSE IO12, VBAT / 2, a 64-sample mean; `bat`), USB power, die temperature, supply, uptime, boots, reset cause, crashes, heap, Wi-Fi, counters; the server's interval; `metrics` |
| crash_rec.c | the crash recorder (skill firmware-crash-recorder); `crash`, `version` |
| wdg_guard.c | the watchdog, `isp`, the feeding held during the setup firmware's sleep |
| slot.c | `slot`, `slot switch`: the other firmware's slot made active, then reset |
| evlog.c, evlog_calc.h | the retained event log in HBN RAM; `evlog` |
| wall_clock.c, rtc_clock.c | the wall clock from the server's X-Time, kept against the HBN RTC; `clock` |
| usb_console2.c | the two-port USB device (ffff:fee0, the device ID as serial number): port 0 the shell (/dev/feeder-bl616), port 1 the setup lines (/dev/feeder-setup); detached around the setup firmware's sleep |
| setup_port.c | the setup lines on port 1 (DESIGN.md 3.4a): line assembly, `ID`, `PIN` (5 tries), the rest to the firmware's `setup_port_line()` |
| usb_sense.c | the `usb: plugged/unplugged` lines and `usb` (PGOOD state, the boot's wake, edges); each firmware reads PGOOD its own way |
| fallback.c | the 7 h fallback feeding's clock (the last feeding in HBN RAM against the RTC); `fallback [period <s>]` |
| provision_cmd.c | `provision`: the stored network (length + CRC) and the server's address, `erase`, `server <host[:port]>`, the pairing PIN, `main ver\|sha` (`make usb`) and the TLS identity stored at flash time |
| mem_stat.c | `mem`: heap free / lowest / blocks (also in the metrics) |
| device_id.c | the device ID (factory MAC) |
| feeder_version.cmake, version_gen.cmake | feeder_version.h on every build: the image name and the version (../VERSION + git commit) |
| bl616_feeder.ld.in | the linker script (.hbn_noinit in HBN RAM, sorted by name: the same addresses in both firmwares) |
| host.mk | the build in LEAKCAM's container (k230d-hw read-only), `make flash` (setup), `make publish`, `make push`, `make usb` (main) |
| sdk_check.py | stops the build when the shared SDK lacks LEAKCAM's sdk_patch.py changes |

A module here changes only with both firmwares rebuilt. Both firmwares must link every `.hbn_noinit` record (crash_rec,
fallback, metrics, wall_clock, evlog), or the records after a missing one move.

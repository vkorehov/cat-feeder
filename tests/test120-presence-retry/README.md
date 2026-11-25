# test120: the fallback feeding switch from setup (replaces LEAKCAM's 6 h retry)

Status: **not run on the feeder yet** (2026-11-25): copied from LEAKCAM test125, adapted to the feeder.

DESIGN.md 11 (user 2026-11-25): LEAKCAM's 6 h presence retry is replaced by the 7 h fallback feeding: the setup firmware switches to the main firmware with reason `fallback` every FALLBACK_FEED_S (7 h, hardcoded; for the test a console override in RAM, e.g. `fallback period 60`), the main firmware homes, gives one serving, keeps an offline record and tries the server once: not answered -> back to setup at once (reason `lost`); answered -> it stays and sends the records. This test covers only the switch cycle and its timing; the feeding until out of granules is test128. No run.py yet: `fallback period <s>` and the fallback switch exist (fallback.c, presence.c); the serving is a placeholder until the feeding firmware (test015, test124).

## Setup

The product pair on the feeder board: the main firmware in slot 0 (published with `make publish` in firmware/bl616_main, written by the setup firmware's OTA), the setup firmware in slot 1 (`make flash` in firmware/bl616_setup through PR1), the pairing PIN and the mTLS identity stored (tools/provision_pin.py, tools/provision_tls.py); the bench network stored. The feeder server on the Pi (pi@192.168.1.159, `server/deploy.sh`: mTLS 8444, app 8093). USB-C 1 through the bench relay box (tools/test-runner/cable.py) to the bench PC: the BL616's only console, /dev/feeder-bl616 (tools/99-feeder.rules). The setup firmware held without presence (the server stopped).

## Needs (build features and dependencies)

Setup firmware: the fallback timer and its `fallback period <s>` override (fallback.c). Main firmware: the reason `fallback`, homing + one serving (test015/test124), the offline record, one server try, `lost`.

## Steps

1. **The cycle:** the server stopped, the board in setup, `fallback period 60` (the RAM override; `fallback` shows the
   next feeding): within 60 s + 15 s a switch to the main firmware (`fallback`), one serving (a placeholder line until
   the feeding exists: presence.c fallback_feed), one try at the server (refused at once), back to setup within 30 s of
   the switch (`lost`); the time in the main firmware per cycle; no switch between periods (`fallback` counts down).
2. **8 cycles** (the leak test, ~10 min): `mem` at each setup start, mem_leak.py over the 8: no leak; `crash` none.
3. **The server back** between two periods: at the next one the main firmware's try is answered within 15 s: it stays,
   sends the offline records (the server lists them), checks in at its interval.
4. A phone or a USB plug in between still ends setup at once (test103, test112).
5. **The real period** (no 7 h wait, skill feeder-test-speed 6): after a `reboot` (the override gone) `fallback` says
   `period 25200 s` (FALLBACK_FEED_S, 7 h).
6. **End:** the server running, `fallback period` cleared by a `reboot`, the main firmware with the bench network.

## Pass

Every check above: exactly one cycle per period; an unanswered try goes back to setup at once; an answered one stays
and the records reach the server; the product period is 7 h.

## Result

Not run on the feeder yet.

## Metrics (skill feeder-test-metrics)

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | - | `reboot` / a switch -> the shell |
| This part's boot share | **MISSING** | floor image | what this test's part adds to the boot |
| Test run time | **MISSING** | - | setup separately |
| Speed against the top | **MISSING** | skill feeder-test-metrics 3 | % of the top |
| Fallback cycle: setup -> main -> setup | **MISSING** | period + 15 s; back within 30 s | per cycle |
| Current idle / during (min / avg / peak) | n/a: on USB power (the bench), not metered | - | USB-C 1 VBUS meter |
| Voltage under load (min) | **MISSING** | - |  |
| Power, energy per operation | n/a: not metered (no meter on the hands-free bench) | - |  |
| Per day | n/a: not metered | - |  |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak | BL616 `mem`; mem_leak.py over >= 8 |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | the builds in firmware/ |
| Compile flags | **MISSING** | smallest code (rule) |  |
| Features over the minimal image | **MISSING** | floor image | bytes, boot ms, RAM, current |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays |  |

## Boot time

The BL616 resets of this test (a `reboot` or a slot switch): the console back, timed by the harness when the test reboots.

## Battery energy

n/a: on USB power at the bench.

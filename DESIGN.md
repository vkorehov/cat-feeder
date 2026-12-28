# cat-feeder design and decisions

The cat feeder doses dry food from a 50 mm plumbing pipe: two gear discs on one shaft, turned by a stepper, cut one
serving off the column and drop it. One BL616 runs everything: the motor, the sensors, Wi-Fi to the feeder server and
BLE to the phone app for the setup. It runs on a Li-ion cell, charged over USB-C.

This file records what was decided and why. Its firmware, server and app decisions were copied from LEAKCAM on
2026-11-25 (the setup use case: two BL616 firmwares, BLE provisioning, presence, OTA, crash records, time, mTLS) and
cut to a board with no K230. Where a decision was inherited it keeps LEAKCAM's date and says so ("from LEAKCAM");
"LEAKCAM DESIGN.md 5.x" points to the history behind it. Details live in the documents it links to:

| Topic | Document |
|---|---|
| The contract between firmware, server and app (names, flash layout, BLE, routes, check-in, OTA, pins) | [SOFTWARE.md](SOFTWARE.md) |
| The product and its mechanics (pipe, discs, gears, printed parts, printing) | [README.md](README.md) |
| The controller and sensor boards (Altium, parts, pins, fab files) | [electronics/README.md](electronics/README.md) |
| The server (routes, OTA images, environment, deploy) | [server/README.md](server/README.md) |
| The phone app (screens, BLE protocol, routes, test driver) | [android/README.md](android/README.md) |
| The app screen by screen, every message | [android/APP.txt](android/APP.txt) |
| What is left to do (hardware, mechanics, sourcing, firmware notes from the circuit) | [TODO.txt](TODO.txt) |
| Manufacturing and costs | [MANUFACTURING.txt](MANUFACTURING.txt), [MARKETING.txt](MARKETING.txt) |
| The two firmwares | [firmware/bl616_setup](firmware/bl616_setup), [firmware/bl616_main](firmware/bl616_main), [firmware/bl616_common](firmware/bl616_common) |

Status (2026-12-17): version 1 boards hand-soldered (both reworked: the boost on the cells, bugs/bug-001), version 2
(all SMD, JLCPCB) laid out with the boost on the cells, order files rebuilt 2026-12-16 (git bc1753a), not ordered
(bugs/v2.txt). The gear train is 48.1 : 1 since 2026-12-14 (section 10). The feeder runs at home on its cells on
the main firmware with the feeding (feed.c: scheduled small / big portions, the fill beams, alarms), updated over the
air from the server; the server is deployed on the Pi on its public name, the app shared from it. Where code was
checked this file says "built"; "decided, not built yet" marks a decision with no code behind it so far.

## 1. Ground rules

These apply to every part of the project (from LEAKCAM, user 2026-09/10).

- **One version.** One firmware image per role, one boot path, one flash layout, one pin map; no build variants,
  configuration switches between alternatives or board-revision checks in firmware (version 1 and version 2 boards
  have the same nets, SOFTWARE.md "Pins"). When there is a choice, pick one and delete the other.
- **Lightest runtime.** Only what the feeder uses is built in; SDK features it does not use are left out.
- **Fix the source, not the output.** Design problems are fixed in the schematic or PCB; fab files (gerbers, drill,
  pick-and-place, BOM) are regenerated, never edited by hand.
- **The schematic is the part list.** Every purchasable part carries its LCSC number; BOM and cart files are generated
  from the sheets; fee-free JLC parts preferred.
- **Memory is measured and leaks fail.** Every check-in carries the BL616 heap (free, lowest free, live allocations,
  section 6); every operation the product repeats (check-in, join, BLE session, firmware switch) gets a leak test over
  several cycles once tests exist. No task may keep the IDLE task from running: it frees deleted tasks' memory.
- **Fail fast, with a record.** A fatal error resets the chip at once with one log line and the crash record written
  (section 6.4); no silent retries. Every firmware has the watchdog, the crash recorder and `isp` (the jump to the ROM
  flasher, so a USB cable reflashes it).
- **Understand what is happening before explaining it** (user 2026-11-27, after the board lost all power in a motor
  run): an unexplained event is measured and reproduced before a cause is named or the work goes on; a guess is
  checked against what was seen before (long stalls the day before had no such effect). The measurement is added to
  the firmware when it is missing (the battery during every motor move, kept in flash: `motor bat`).
- **The setup firmware is fixed in two projects.** It is a copy of LEAKCAM's: every fix, rename or change to it (and to
  the shared `bl616_common` code and the app's matching constants) is made in LEAKCAM and here in the same piece of
  work, both built (user, 2026-11-26). **The same for every setup fix** (user, 2026-11-27: "setup fixes also should go
  to leakcam if applicable"): the app's setup flow (connect, pair, send, the reconnect after a lost link), the setup
  tests and their runner helpers go into LEAKCAM too where it has the same code or flow; where it does not apply,
  that is said in one line.
- **State, not events.** Every protocol keeps readable state and reconciles by reading it again (BLE STATUS by
  attempt id, the server's lists, the app's screens), so a lost message only costs a re-read.

## 2. Hardware and architecture

```
 USB-C 1 ---- VBUS ---> BQ24072 charger ---> 604050 Li-ion cell (JB1, own 10 k NTC on TS)
   |  D+/D-                  | OUT                       | BAT -> 1 M / 1 M -> BAT_SENSE (IO12, ADC)
   |                         v                           |
   |                   TPS63802 -> 3V3_SLEEP (always on) |
   v                         |
 +----------------------------------------------------+       BAT -> MT3608 boost 9.4 V (VMOT) -> DRV8833 -> NEMA 16 stepper (J5)
 | BL616 (U11, Ai-M62-CBS): the only processor        |--IO29 VMOT_EN (boost EN + DRV8833 nSLEEP, 100 k to GND)
 |  - setup firmware (slot 1): BLE in PDS, OTA        |--IO0/IO1/IO10/IO15 AIN1/AIN2/BIN1/BIN2
 |  - main firmware (slot 0): feeding, check-ins      |<-IO11 HALL_IN (DRV5032, home position)
 |  - Wi-Fi station of its own (no bridge)            |--IO28 LEVEL_ON (4 IR emitters) / IO27 IO20 IO14 IO13 LEVEL0..3 (ADC)
 |  - USB device: console, flashing (`isp`)           |--IO30 VIBRATOR_ON / IO22 BUZZ (piezo) / IO21 RED_LED (D10)
 +----------------------------------------------------+<-IO3 PGOOD (USB power, PDS wake)
   PR1 pads: D+, D-, GND, AI_BOOT, AI_EN (first flash of a blank chip)       D1 yellow: BQ24072 CHG, no firmware
```

| Area | Decision | Why |
|---|---|---|
| One chip | The BL616 alone; no K230 (2026-11-15, the board started from the LEAKCAM main board) | A feeder needs a motor, a few sensors and the radios, no camera computer |
| USB | USB-C 1 goes **straight to the BL616's USB** (U11.27/28), as well as to PR1.1/PR1.2 | The console and `make flash` (through the running firmware's `isp`) work over a plain USB-C cable; only a blank chip needs PR1's BOOT strap and EN. No CH340, no relay through another chip |
| Power | BQ24072 charger (U1, the RGT variant: LEAKCAM bug-001, the T variant never charged), TPS63802 3V3_SLEEP, 604050 cell (two in parallel on the feeder since 2026-11-27, section 10; 6 x 40 x 50 mm, 3-wire with its own 10 k NTC on TS: V2 JB1.3; on the version 1 board JB1 is 2-pin GND / BAT and the NTC goes to the separate 2-pin JT, JT.1 = TS) | As LEAKCAM; a 2-wire cell does not charge (TS open) |
| Motor | NEMA 16 stepper (16HS2405L20) through a DRV8833 (no current regulation) from an MT3608 boost at 9.4 V, **fed from the cells' node BAT** (the rework on both V1 boards, 2026-12-09 / 12-11; V2 in the layout, bc1753a, 2026-12-16; no large boost capacitor: bugs/v2.txt items 1-2). One winding draws 1.1-1.4 A from the cell, both 2.2-2.7 A (2.86 A at most, bugs/bug-001); as first designed (V1) the boost sat behind the charger's battery switch, which drops and cuts off near that current: bugs/bug-001, resolved 2026-12-17. The feed speed uses both windings (section 10) | The cell alone is too low for the stepper's torque |
| Home position | DRV5032 Hall switch (U2) under a magnet in the stop arm: low while the discs are both closed; the other positions by step count | One cheap sensor; the end stops are mechanical ribs |
| Fill level | Four IR beams across the dosing chamber at 20/40/60/80 % of a serving: IR26-21C emitters switched together by LEVEL_ON (Q5), PT26-21C phototransistors on four ADC pins (beam free = low, blocked = high) | electronics/README.md "Chamber fill" |
| Vibration motor | Q6 switch with a flyback diode, IO30 | Not used (user 2026-11-26: the stepper alone shakes the granules enough); the firmware only parks IO30 low |
| Beeper | SMD9018 passive piezo straight on IO22, a ~4 kHz square wave | |
| Side LEDs | D1 yellow = charging (the charger's CHG pin, hardware only; on the version 1 board D1 is a red 0603 KT-0603R, V1 BOM 2026-11-16, so V1 shows two red LEDs); D10 red on IO21, firmware driven (section 9; V1: THT 3 mm 204-10SURD) | Light out of the board's edge beside the USB-C |
| Battery reading | BAT -> R16 1 M -> BAT_SENSE (IO12) -> R17 1 M -> GND, C1 100 nF (POWER.SchDoc, netlist checked 2026-11-25) | LEAKCAM measured the cell only from the K230; the feeder's BL616 reads it itself (section 7) |
| Clock | 32.768 kHz crystal on IO16/IO17; the HBN RTC keeps the wall clock (section 5) | The setup firmware sleeps on the RC32K with the SDK's calibration (section 3.5) |
| Outputs at start | Both firmwares park every output low as the first thing in `main()`, before `board_init()` (board_pins.c, built): boost and driver off, stepper inputs low (coast), vibrator, emitters, piezo and red LED off | From reset the pads float; a floating DRV8833 input or MOSFET gate could switch on. Only the feeding firmware drives them |

Pins: SOFTWARE.md "Pins" and firmware/bl616_common/board_pins.h (checked against the V1 schematic 2026-11-25).

## 3. Two firmwares: setup and main

### 3.1 The split (from LEAKCAM, user 2026-11-01 / 2026-11-02; feeder 2026-11-25)

The BL616 runs one of two firmwares, each in its own flash slot (decided 2026-11-25: LEAKCAM's two firmwares copied).
**All setup activity runs in the setup firmware, the normal product run in the main firmware.** The setup firmware is
there so the app can always reach a board that is not online.

| | Setup firmware (firmware/bl616_setup, slot 1) | Main firmware (firmware/bl616_main, slot 0) |
|---|---|---|
| Runs while | no network stored, the main firmware sent it back (section 3.3), or no main firmware in slot 0 | the normal run: the feeding and the check-ins |
| BLE | advertising every 2 s while the chip sleeps in PDS, every 100 ms while awake on USB power; a phone sets the Wi-Fi | **none** (from LEAKCAM, user 2026-11-02): every BLE need switches to the setup firmware |
| Wi-Fi | the credential check, its own check-in, **the main firmware's OTA download** (section 4) | the check-ins |
| Changes by | wire only (`make flash` over USB-C or PR1) | over the air, from the server (section 4) |

**Why two images** (from LEAKCAM): the SDK's low-power BLE firmware (lpfw, `CONFIG_LPAPP`) takes 30 KB of the Wi-Fi RAM
and the BLE controller 32 KB more; the main firmware gets all of it back and needs no BLE coexistence. For the feeder
there is a second reason: the setup firmware is the one that never changes in the field, so it can safely replace the
main firmware (section 4).

### 3.2 Slots and versions (from LEAKCAM; SOFTWARE.md "Flash layout")

- boot2 and the partition table (both copies, 0xE000 and 0xF000); slot 0 = main at 0x10000 (2 MB), slot 1 = setup at
  0x210000. The switch (bl616_common/slot.c, `slot switch`) writes the FW entry's active index into the other table
  copy with a higher age and resets (~1 s).
- `make flash` in firmware/bl616_setup writes the setup image into slot 1, and the partition table with slot 1 active
  when slot 0 holds no main firmware yet (the first flash of a blank board through PR1). Then it stores the pairing PIN
  and the mTLS identity once (firmware/bl616_common/host.mk: tools/provision_pin.py, tools/provision_tls.py).
- **One product version for both images** (from LEAKCAM, user 2026-11-02): firmware/VERSION (0.1) plus git describe;
  each image carries `feeder-build <image> <version>` (`setup` or `main`), printed at boot and by `slot`; the server
  reads the main firmware's version from that tag (section 4).
- Shared by both images: the settings in easyflash (credentials, PIN, TLS identity, `setup_why`, `main_ver`,
  `main_sha`, `main_broken`), the records in HBN RAM (crash record, metrics, wall clock, event log: `.hbn_noinit.*`
  sections sorted by name, so both firmwares put each at the same address; lost only with the battery), the
  watchdog and `isp`.

### 3.3 Switching

- **Main -> setup** (main firmware, built: presence.c): `setup_why` stored for the setup firmware, then the
  switch, on:
  - no network stored;
  - `410 Gone` to its check-in: the board's last phone left (`unused`, section 6.3);
  - an OTA offer in its check-in answer (`ota`, section 4);
  - the **boot guard**: three starts in a row without a successful check-in (`guard`; the count is kept in HBN RAM
    since 2026-12-17, not flash: it survives wakes, crashes and watchdog resets, a power loss starts it from 0; cleared
    by a check-in the server answered). So a main firmware that
    hangs, crashes or cannot reach the server at its start cannot strand the board (feeder, 2026-11-25).
  - **Server lost: failed server contacts in a row for an hour (at least three) -> setup** (reason `lost`; user
    2026-11-25: "switch to setup and back, same design as with leakcam, if cannot reach server 3 times"; a contact = a
    check-in or a feeding report; LEAKCAM DESIGN.md 5.3.1). Since 2026-12-12 the misses must also span `LOST_AFTER_S`
    3600 s (missed x the check-in period; user: "3 checkin attempts is too little. wifi may intermittently fail, maybe
    do it if it is 1h"): at the bench's 60 s period three misses sent the prod feeder to setup in 3 min, where on the
    cell it checks in only at the 7 h fallback feeding. presence.c `MISSED_MAX` / `LOST_AFTER_S`; tests/test119.
- **Setup -> main** (setup firmware, switch_to_main.c, built): with a network stored the setup firmware checks in
  itself (unlike LEAKCAM's, which had no check-in of its own) at its start, after new credentials (once the phone has
  left), on a USB plug, and again while it stays: every `checkin` s from the server, 60 s until it gave one, on USB
  power and on the cell alike (since 2026-12-12, user: "it is not normal to go to setup and never retry to presence
  again", "always try to recover again, even in setup firmware"; before, the cell retried only at the fallback
  feeding below). Then:
  - an offer in the answer: the download into slot 0 (section 4), then the switch;
  - no offer and slot 0 recorded and intact (`main_sha` stored, `main_broken` absent): the switch;
  - `410`: setup stays (nobody uses the board);
  - a failed check-in: setup stays, tried again later.
  - The switch waits while a phone is connected.
- **The network check's end goal is the API reachable** (from LEAKCAM, user 2026-11-02): join -> address (DHCP) ->
  internet (generate_204) -> the API (a check-in answered by the feeder server). The internet step stays so a failure
  names the right cause: the network's (no internet) or the server's (`Feeder server silent` in the app). New
  credentials are stored only after the check passed, or on the app's "Save without checking" (section 3.4).
- **While the server is lost: back to the main firmware every 7 hours to feed, briefly** (user, 2026-11-25: "in contrast
  to LEAKCAM we should keep feeding every 7 hours, hardcoded, until out of granules"; "if we lose the server, we
  switch from the setup firmware to the main firmware every 7 hours for that briefly"). LEAKCAM's setup firmware only
  retried presence every 6 h; the feeder's replaces that retry with a **fallback feeding**:
  - the period is **7 h, a firmware constant** (`FALLBACK_FEED_S`), counted from the last feeding (the server's or a
    fallback one; the time kept in HBN RAM against the RTC, so sleeps and switches do not lose it);
  - at it the setup firmware switches to the main firmware with reason `fallback` (stored for the main firmware); the
    main firmware homes, feeds **one serving**, keeps the result (the offline record, section 11), tries the server
    once: answered -> presence is back, it stays and sends its records; not answered -> straight back to setup (reason
    `lost`), which advertises BLE again until the next 7 h;
  - **until out of granules** (decided, **not built yet**: the firmware has no `feed_empty`, so a fallback feeding
    comes every 7 h whatever the fill level; tests/test128's pass of 2026-12-03 ran on USB power with two feedings
    and never reached the empty steps): a fallback feeding whose fill level reads empty (before or after) is the last: the
    flag `feed_empty` is stored, no more fallback feedings until food is seen again (a later fallback switch checks the
    fill level only, no move) or the server answers; the red LED blink (section 9.2) needs the main firmware awake, so
    while in setup the empty state shows only to the app and the server (open: a short blink at each advertising wake);
  - the server's schedule wins again as soon as it answers; the fallback feedings arrive there as offline records
    (`at` = their own time), so the person sees what the cat got while the server was away;
  - a phone connected over BLE holds the switch until it leaves (as every switch).
  tests/test120 (the retry cycle), tests/test128 (the fallback feeding).
- Partition-table writes: two per round trip; at the 7 h fallback ~7 a day, far inside the flash's endurance.

### 3.4 BLE: Wi-Fi credentials only, in the setup firmware only (from LEAKCAM DESIGN.md 5.3)

- **One GATT service**, LEAKCAM's protocol unchanged with the feeder's own UUID base `4644a000-4645-4544-4552-
  00000000000N` (1 service, 2 SSID, 3 passphrase, 4 commit, 5 STATUS, 6 the server's address: section 3.4b; feeder 2026-11-25, so the two apps never see
  each other's boards). SSID, passphrase and commit are write only; STATUS is read and notify (the check's progress
  and result, with the attempt id). Commit `0x01` checks then stores, `0x02` stores without checking.
- **Authenticated link: LE Secure Connections passkey entry** (from LEAKCAM, user 2026-11-01). Each board holds its own
  6-digit PIN, stored when it is flashed; only the flashing host and the server know how it is derived (HMAC-SHA256 of
  "feeder-pin" + the device ID, the BL616 chip ID, under the key in `.secrets/feeder_pairing_secret`, `FEEDER_PIN_KEY` on the
  server; its own key, not LEAKCAM's, and the label keeps the PINs apart even under one key). The app asks the server
  for it right before pairing and enters it itself. Just Works is refused. A board without a stored PIN does not
  advertise at all (it sleeps instead).
- **A phone that does not pair is dropped** (from LEAKCAM, user 2026-11-04): not paired 10 s after it connected, or a
  failed pairing, and the link is cut (ble_pairing.c `AUTH_DEADLINE_MS`), so a neighbour cannot hold the board's one
  connection.
- **No pairings kept** (from LEAKCAM, user 2026-10-29): no bond keys in flash (`CONFIG_BT_SETTINGS` off); every setup
  pairs anew. The app removes the phone's old bond itself before each send.
- **Stored in easyflash** (`wifi_ssid`, `wifi_psk`), nothing else from the phone.
- **The advertisement** carries the device ID (manufacturer data, company 0xFFFF: the BL616's factory MAC, 12 hex
  digits; the same ID goes with every check-in and is the USB serial number), a flags byte (bit 0 a network stored,
  bit 1 USB power) and the battery in 20 mV steps from BAT_SENSE (0xFF when there is no reading; section 7).
- **No other BLE features:** no shell, no OAD, no status beyond STATUS.

### 3.4a Setup over the USB cable, as LEAKCAM (user, 2026-11-25: "same design on provisioning over USB as with LEAKCAM")

LEAKCAM DESIGN.md 5.3.4 and tests/test113: the phone (USB host, OTG) on the board's USB-C 1 by a USB-C cable sets up
the board with no Bluetooth; USB first, then BLE, then (for a set-up board's network) the server. The feeder keeps the
whole design; only the path is shorter: **USB-C 1 is the BL616's own USB**, so the setup firmware itself is the
phone's USB device (LEAKCAM: the K230's USB device relaying lines to the BL616 over the link UART). The app side is
built (2026-11-25: android/UsbLink.kt opens CDC port 1 of ffff:fee0, interfaces 2/3); the firmware side is
firmware/bl616_common/usb_console2.c, setup_port.c and firmware/bl616_setup/usb_setup.c. Run: tests/test019 and
tests/test104 pass (2026-12-03).
- **Its own CDC port, never the console** (LEAKCAM's rule: no credentials on a console): the setup firmware's USB
  device is a composite of two CDC ACM ports, port 0 the shell (as now), port 1 the setup lines. USB ID ffff:fee0
  (the feeder's own, `tools/99-feeder.rules`; the app's USB filter matches it), serial number = the device ID.
- **The lines, LEAKCAM's** (its usb_setup.c, the BLE provisioning's operations without the GATT): `ID` ->
  `ID <id> <stored> <mV> <usb> setup|main`, `PIN <6 digits>` (the same PIN as BLE, from the server, wrong -> refused),
  `SSID <hex>`, `PSK <hex>`, `SERVER <hex>` (the feeder's own, since 2026-12-15: the server's `host[:port]`, section
  3.4b; optional), `COMMIT <1|2> <attempt>` (1 check, 2 store unchecked), `STATUS <state> <detail>
  <attempt>` (the BLE status states: joining, address, internet, saved, the failures), `SETUP`.
- **The plug:** the phone's VBUS is USB power: PGOOD wakes the setup firmware from PDS, it attaches its USB device and
  stays awake; the app is opened by the plug (Android's USB_DEVICE_ATTACHED filter on ffff:fee0: LEAKCAM's "auto-launch
  on plug, spinner, own screens") and the Setup screen picks the cable's board first.
- **The main firmware answers the cable too, with port 1's `ID` (ending in `main`) and `SETUP` only** (with the
  board's PIN): it switches to the setup firmware (reason `cable`), the USB device goes and comes back, the app asks
  `ID` again and goes on as for a new board (LEAKCAM: a set-up board's Wi-Fi over the cable). A board already set up
  from this phone is not listed by Setup (its network changes through the server, LEAKCAM 2026-11-07).
- **After SAVED** the setup firmware switches to the main firmware as after a BLE setup (section 3.3); the USB device
  comes back as the main firmware's.
- **A failed setup takes the phone's registration back** (DELETE, as LEAKCAM), so the board stays new for the retry.
- **The app's link icons** come back (LEAKCAM 5.3.4): a USB icon while the app holds the cable link, a plug icon for
  USB power without a link, the battery icon otherwise.
- tests/test019 (the phone sees the board's USB device, low level), tests/test104 (the whole setup over the cable).

### 3.4b The server's address is a setup parameter (user 2026-12-15: "setup should include server address")

- **Not built into the firmware any more.** Until 2026-12-15 both firmwares carried the server as a constant
  (192.168.1.159:8444); another server meant another build. Now the phone writes it at setup with the Wi-Fi network:
  BLE characteristic 6 (write, authenticated like SSID and PSK) or the cable's `SERVER <hex>` line, the text
  `host[:port]` (host: letters, digits, `.`, `-`, up to 63; port 1-65535, none = 8444).
- **Checked before it is kept:** from the commit on, the credential check runs against that server (join, address,
  internet, then the check-in there). Only when it answers are network and address stored together (flash key
  `api_addr`, written only when it differs). A failed check leaves the stored address in use.
- **Both firmwares read the key** (firmware/bl616_common/api.c `api_host()`, `api_port()`): check-in, feeding report,
  crash upload, OTA download. The mTLS session is for exactly that host and port; the certificate's name is checked
  as before, whatever the address.
- **Without it nothing changes:** a board never told an address (set up before this, or by an app that does not
  write it) uses the built-in default, the bench server. An app meeting a setup firmware without the characteristic
  or the `SERVER` line (`ERR CMD`) skips it.
- **Where the app gets it:** its build setting `BOARD_SERVER` (android/app/build.gradle.kts, `-PfeederBoardServer=`),
  192.168.1.159:8444 in both build types: the boards stay on the Pi's private address (server/public.go).
- **A dotted address is preferred:** a name costs a DNS query in every check-in.
- **By hand:** `provision server <host[:port]>` on the console stores one; `provision` prints the one in use.
  `tools/usb_setup.py <seconds> <host:port>` sends it over the cable.
- A change of server needs a new setup (cable or BLE); the server cannot move a board to another server by itself.

### 3.5 The setup firmware's sleep: BL616 chip rules (from LEAKCAM, user 2026-10/11; skill bl616-ble-low-power)

These are rules of the BL616 and its SDK, learned on LEAKCAM rev 1; the feeder uses the same chip and the same code.

- **Low power:** the SDK's lpfw (`CONFIG_LPAPP`, from examples/pmu/wl_ble_lp), PDS between advertisements, the RC32K
  with the SDK's auto calibration (no crystal needed for it). A phone connecting keeps the chip awake; when it leaves
  the chip sleeps again. On USB power the board stays awake (the charger feeds it) and advertises every 100 ms.
- **Never enter the low-power sleep path while BLE is up but idle** (no advertising, no connection): the SDK asks the
  BLE controller for its next deadline before any veto; with none the BLE core went to sleep for good, and after any
  software reset its init hung forever, cleared only by EN or a power loss. The idle hook checks
  `ble_pairing_sleep_ok()` first (setup_sleep.c, built).
- **The BLE controller's PDS reset hook stays empty** (`btblecontroller_software_pds_reset` in ble_pairing.c): the
  BL616's USB PHY is controlled from PDS, and the SDK's reset at BLE start dropped the running USB device for good.
  Instead the PDS block is reset once in `main()` before `board_init()` brings USB up, which also clears a BLE core
  left asleep by the run before (LEAKCAM bug-006; built).
- **The BLE core wedge is detected and recorded** (from LEAKCAM, user 2026-11-09): "parked" (asleep, advertising per the
  host, but no BLE wake for 30 s) and "init spin" (the BLE start not done within 5 s) go into the event log (evlog, HBN
  RAM) with the core's registers, read after the next plug (`evlog`, `blecore`). No software recovery is known: only
  EN or a power loss clears it (section 12).
- **Clocks after a wake:** the low-power board init gates the USB, watchdog and ADC clocks; the firmware enables them
  again after each wake.
- **USB across the sleep:** detached once for the whole sleep, not around each advertising wake. The watchdog's feeding
  is held while asleep; each wake restarts its counter, so a firmware hung while awake is still reset.
- **Measured on LEAKCAM rev 1** at 2 s advertising: 99.4 % of the time in PDS, ~12 ms awake per advertisement; the
  phone found the sleeping board 10/10, median 1.1 s. A setup on battery may take 16-26 s (the phone's 5 s connect
  limit runs out now and then; user: 2 s kept). Not measured on a feeder yet.
- **The HBN RAM rule** (both firmwares, built): with HBN_SRAM retention or sleep mode set, an HBN RAM access right after
  an AON register write is corrupted, and the mode survives resets; both are cleared in `main()` before the first HBN
  RAM access.
- **Wi-Fi RAM:** the BLE controller's 32 KB exchange memory and lpfw's 30 KB are only in the setup firmware.

### 3.6 The battery's lowest voltage (from LEAKCAM, user decision, bug-004 accepted)

The BQ24072 has no battery undervoltage cutoff (its UVLO is on IN). The cell's own protection board cuts the discharge
at ~2.4 V; the BL616's brown-out reset (2.40 V on its own 3.3 V rail, enabled by the SDK's startup) keeps the chip
from running erratically on the way down; the next USB plug recharges it. **The BL616 itself works far below the
cell's range: its 3.3 V comes from the buck-boost U5 (TPS63802), and on the bench supply the board ran and checked in
over Wi-Fi down to 2.0 V on the battery plug with the rail still at 3.34 V, silent at 1.9 V (measured 2026-12-13,
motor off, the second V1 board; bugs/bug-001, tests/test021).** So the cell's protection (~2.4 V) cuts before the
processor stops, and what ends the feeder's work is the motor's supply, not the BL616. That the bought 604050 has a protection board is assumed as on
LEAKCAM's cell, to be confirmed on the cell.

**The board never stops itself for its battery** (user 2026-12-09: "simply remove this", "remove this mechanism, it is
pretty stupid", "stall will happen first and we dont need server to device to shutdown", "let it just run, absence of
presence will send notification to user"). It runs until the motor stalls or the power is gone. The user learns of it
from the stall alarm (`stuck_battery` on a low battery), the battery-low notice and the offline notice. No firmware
rule switches the board off, aborts a move or skips a feeding for a low reading; never add one.

**A retry waits for the battery (server, user 2026-12-24: "do not attempt retry before minimum charge", "allow retry
only once idle estimate is 3.6V so 3.8V during charging"):** after a failed feeding Feed now / Retry are refused (409)
until the battery is at 3600 mV at rest; on USB the server takes off the 200 mV the charger lifts the reading
(`battery_rest_mv`, less near full). The app greys the button and says why. The schedule's feedings are not held back.
Each restart on a flat battery is kept (`restarts.jsonl`, `battery_restarts`). It is on the server because the board's
HBN RAM is lost with the power (the start counter went 75 -> 1). All in server/battery.go.

- **Gone 2026-12-09:** the 2.5 V stop in a move (`BAT_LOST_MV`, section 10) and the low-battery shutdown (`BAT_OFF_MV`
  3000: a last check-in with `alert=battery`, then HBN with only the USB plug to wake it; `presence batoff`; the
  server's `shutdown` alarm and state). On the bench supply both fired while the motor still turned (bugs/bug-001).
- **What the server does with the battery:** it calls the battery low at 3400 mV idle (a check-in's `bat`,
  `FEEDER_BAT_LOW_MV`) or 3200 mV under load (a report's `bat_min`, `FEEDER_BAT_LOAD_LOW_MV`), not on USB power: the
  `battery_low` notice, again with each serving. A feeding stuck (`stall`, `home`, `reset`) while the battery is low
  opens the alarm `stuck_battery`, pushed at once: the motor got stuck because the battery is low, charge it.
- **How the marks came (history):** 2026-11-26 the rule was a shutdown 10 % above the lowest working voltage. The
  run-down of 2026-12-05/06 (shutdown at 3000 mV) stalled the motor at a rest `bat` of 4027 mV and 3805 mV in the
  moves; the user: "maybe dont switch off, just report low battery instead, try to feed until stuck", "make sure stuck
  with low battery reports straight away stuck because low battery". The notice marks were briefly 3700 / 3300 the
  same day and restored ("barely feeded with low battery, please restore warning back to previous level").
- **Why the motor stalled high (bugs/bug-001, resolved 2026-12-17):** on V1 as designed the boost is fed through the
  charger's battery switch. With the boost fed from the cell's node (the rework, both V1 boards; V2 in the layout,
  bc1753a) it holds the motor's supply under the full load (both
  windings on) down to 3.5 V at the board; below that VMOT and the torque fall: 2 % at 3.4 V, 6 % at 3.2 V, 13 % at
  3.0 V, 38 % at 2.5 V, and at 2.4 V the boost fails (bench supply on short leads, 2026-12-13, the only bench-supply
  measurement kept; bugs/bug-001). The supply's current peaks at 2.86 A (3.2 V). A battery-node capacitor is not
  needed (user, 2026-12-09).

## 4. Main firmware upgrades over the air, done by the setup firmware (feeder, 2026-11-25)

- **Why:** the main firmware (the feeding firmware) is developed over the air, without the programming header: build,
  `make publish`, and the board switches by itself. A broken main firmware must never strand the board.
- **Who downloads: the setup firmware, not the main firmware** (unlike LEAKCAM, where the full firmware staged a
  compressed copy that the setup firmware unpacked, LEAKCAM DESIGN.md 5.3.7). The setup firmware runs from slot 1, so
  it writes the plain image straight into slot 0: no .xz, no unpack, no room needed for a second copy.
- **Who starts it: the server, automatically** (from LEAKCAM, user 2026-11-05). `FEEDER_IMAGES/bl616_main.bin` holds
  the published image; its version is read from its own `feeder-build main <v>` tag. Every check-in answer (setup or
  main firmware) whose form field `main` (the version slot 0 holds, or `none`) differs gets
  `"main":"<v>","main_sha":"<64 hex>","main_size":<bytes>`. No prompt, no app, no user action. Publishing needs no
  server restart (the file is read again when its time stamp or size changes).
- **The main firmware, offered one:** stores `setup_why=ota` and switches to slot 1 (built, presence.c).
- **The setup firmware's download** (ota.c, built): `main_broken` stored before the first erase; each 4 KB sector
  erased as the download reaches it, never past the offered length; the SHA-256 read back from slot 0 must equal
  `main_sha`; then `main_ver` and `main_sha` stored, `main_broken` cleared, and the switch to slot 0. A failed download
  or a power cut mid-write leaves `main_broken` set: the board stays in setup, reports `main=none`, and the next
  check-in is offered the image again. A board that read the file while it was half copied to the server fails the
  SHA-256 check the same way.
- **After the boot guard** (section 3.3) `main_broken` is set with `main_ver` kept: the server goes on offering only a
  different version, so a firmware that failed three starts is not installed again.
- **Checksum, not signature:** the SHA-256 proves the transfer, not the origin; the download runs over mTLS to the
  feeder's own server (section 5.2). Signed images: open (section 8).
- **The setup firmware is not upgradeable over the air** (as LEAKCAM): it changes only by wire, `make flash` over a
  USB-C cable (the running firmware's `isp`) or through PR1.

## 5. Server, time and the board's TLS

### 5.1 The server (feeder, 2026-11-25; server/README.md)

- On the Raspberry Pi 192.168.1.159 (systemd unit `feeder-server`, `server/deploy.sh`; a fixed lease on the home
  router since 2026-12-04), Go, the standard library plus golang.org/x/crypto/acme. **Since 2026-12-04 two TLS
  ports:** the boards' mTLS on 8444, LAN only (not forwarded), and the app on 8445 as
  https://chaplin-feeder.duckdns.org/ (server/public.go: DuckDNS + Let's Encrypt; the router forwards internet 443 to
  8445, the only open port; only allowed phones, server/auth.go; user 2026-12-04: "two different ports one for
  private mtls and another for public"); clear of the LEAKCAM server's ports. The bench and a mock server without FEEDER_DOMAIN: boards on mTLS 8444, the app on plain
  HTTP 8093.
- **The board stays on the Pi's LAN address** (192.168.1.159:8444: the address the app writes at setup, section 3.4b,
  and the firmware's default, api.h `API_HOST_DEFAULT`; user 2026-12-04: "leave private ip"): the feeder lives at home with its server, so it keeps working without the internet, DuckDNS or the router's
  loopback; only the phones use the public name. Its mTLS checks the feeder CA's server certificate, not the address.
- **The server is the one source of truth; clients are views** (from LEAKCAM, user 2026-11-04): users, their boards and
  every state live on the server; the app keeps no list of its own and reads `GET /v1/devices`: every allowed phone sees every Feeder on the server and
  gets every alert (user 2026-12-04: one feeder, many phones; another home gets its own server and domain). A board
  without a user is on no list and pushes nothing (user 2026-12-09: a bench board's battery and offline alerts reached the phones).
- Kept on disk across a restart since 2026-11-27 (`state.json`, server/state.go; rewritten within a second of a
  change and at a stop): the open alarms, the app's orders not yet acknowledged, the intervals, every board's last check-in, the
  silence watch. In memory only: a waiting Wi-Fi change (it holds the password; sent again from the app).
  On disk: the users, the crash records, every check-in's metrics and every feeding report (one JSON line each), the
  schedules, the phones' FCM tokens.
- Not in the feeder's server: LEAKCAM's leak check, pictures, video, focus, thresholds, the change net and judge, the
  K230 image, and **no wake route** (feeder, 2026-11-25; LEAKCAM dropped its own on 2026-11-07). Push alerts come back
  for the failed-feeding alarm (section 11; built in the server 2026-11-25, server/fcm.go).

### 5.2 mTLS for the boards, TLS for the app (from LEAKCAM, user 2026-11-10; feeder 2026-11-25; the app's TLS 2026-12-04)

- **The check-in over mTLS both ways**, as LEAKCAM (decided 2026-11-25): the feeder's own CA (tools/pki/feeder_pki.py,
  files in `.secrets/pki/`, outside git) signs the server's certificate (name `feeder-server`) and each board's (CN =
  its device ID). The board holds the CA certificate (`tls_ca`, the trust anchor: no CA compiled in), its certificate
  (`tls_crt`) and key (`tls_key`) in flash, stored once at `make flash`, never printed. Device certificates are
  long-lived (~20 years), so a board never renews by its own idea of the date. The server lets a certificate speak only
  for its own ID (403 otherwise).
- **The client** (bl616_common/tls_link.c, built): mbedTLS 3.6 with the SDK's hardware AES/SHA/P-256, the server's name
  `feeder-server` checked whatever the address, the whole session on the heap and freed after each request. Every
  board request goes through it: the check-in, the crash record, the OTA image. Nothing goes plain to the server.
- **Dates ignored only on the first check without a clock** (after a battery loss or a first boot): the chain and the
  name are checked as always; the `X-Time` of that verified answer sets the clock; from then on dates are checked.
  Time is taken only from a verified answer, never from a plain or failed exchange; no plain-HTTP fallback.
- **The app over TLS on the public name** (since 2026-12-04; the release build, android/README.md "Release, sharing
  and sign-in"): its own Keystore key as the client certificate, no plain HTTP. Debug builds for the bench keep plain
  HTTP 8093 to a server without FEEDER_DOMAIN (cleartext only to 192.168.1.159 and 127.0.0.1). The Pi also serves the
  app's routes on the bench's test port 8094, plain HTTP on the LAN with no phone key (server/deploy.sh
  `FEEDER_TEST_ADDR`, user 2026-12-13), for the test runner and tools.
- HTTP/1.1 over TLS 1.3 (1.2 the fallback) over TCP, one request at a time. QUIC was tried on LEAKCAM and dropped
  (user, 2026-11-10: slower on the BL616, twice the heap, +223 KB flash, LEAKCAM DESIGN.md 5.3.12).

### 5.3 Time without NTP (from LEAKCAM, user 2026-11-07; LEAKCAM DESIGN.md 5.4, BL616 part)

- Every answer of the server carries `X-Time: <unix s>`; the BL616 sets its wall clock from the last verified exchange
  (wifi_check.c). The clock changes only when it is more than 5 s off (wall_clock.c `DRIFT_S`), so it is checked on
  every exchange but not stepped for small drift.
- The wall clock is kept against the HBN RTC (rtc_clock.c), which runs through sleep, every wake and every reset and
  stops only with the battery; the base lives in HBN RAM, so the clock survives resets and the switch between the
  firmwares. `clock` on the console prints it.
- All times are UTC on the board and the server; the app shows the phone's time zone.
- The next feeding is kept as an RTC second for the HBN wake (hbn_sleep.c; section 11); the schedule itself is the
  server's.

## 6. The check-in

### 6.1 What it carries (from LEAKCAM DESIGN.md 5.3.10, user 2026-11-06)

`POST /v1/poll?id=<id>` over mTLS with a form: **every metric the board can give**. Built (api.c, metrics.c):

| Key | What |
|---|---|
| `ssid`, `setup` or `main`, `main` | the network, the running image and its version, the version slot 0 holds (`none` without one) |
| `bat`, `chg` | the battery (mV, BAT_SENSE, section 7), USB power (BQ24072 PGOOD) |
| `tdie`, `vdd` | the BL616's die (0.1 C) and its supply (mV) |
| `up`, `boots`, `rst`, `crash` | uptime of this firmware, boots since the battery, the reset cause (the chip's reset record, hex: 00 the firmware's own reset - `reboot`, a firmware switch, a fatal error -, 08 the watchdog, 7d / 75 a power-on or a wake; measured 2026-11-26/27), the crash record's count |
| `free`, `minfree`, `blocks` | the heap: free, lowest since boot, live allocations. Read when the report is written, which since 2026-12-15 (main 94d0842) is with the TLS session up: the session's ~14.6 KB and 44 blocks are in it (the feeder: free 229.9 -> 215.3 KB, blocks 102 -> 146, steady from one check-in to the next; not a leak) |
| `rssi`, `ch`, `scan`, `join`, `dhcp`, `fails` | this check-in's access point, the time of each step (ms), failed check-ins before it. Since 2026-12-15 the access point of the last join is remembered (flash key `wifi_ap`: SSID, channel, BSSID) and joined without a scan: `scan` ~22 ms (the radio's start alone) instead of ~1010 ms, `join` ~215 ms, `dhcp` ~55 ms (bench board, 8 check-ins). A join the remembered access point does not take (wrong channel or BSSID tried on the bench) falls back to the scan in the same check-in, ~0.9 s longer |
| `sw`, `usbw`, `hbnw` | since the last good check-in: firmware switches, USB plug wakes, HBN wakes |
| `fseq`, `ford` | main firmware only: the newest feeding number and the last order executed (section 11.1) |
| `fpoff`, `fpoffpc`, `fpofft` | only when found: how often since the boot running code had the FPU off (mstatus FS 0; looked for at every tick and in the motor's step interrupt), the first find's pc (hex) and task. The search for what crashed the feeding of 2026-12-07 05:00 UTC (tests/test017 HISTORY) |
| `wchg` | the result of a remote Wi-Fi change (section 6.2), only after one |

- Sensors are read before the radio starts (metrics_sample()). Counters live in HBN RAM, start again after a check-in
  the server answered, and keep counting through a failed one.
- A feeding's own figures (result, servings, steps, fill levels, `home_err`, `bat_min`, `tries`) go in its report
  (`POST .../feed`, section 11), not in the check-in.
- The server keeps the last check-in's metrics in `GET /v1/devices/{id}` and appends every check-in to `FEEDER_METRICS`.
- **Every call of a board carries all the metrics** (user 2026-11-26: "add all metrics to all api calls"): the check-in,
  a crash record (built 2026-11-26: api.c appends them; the record's own uptime is `cup`) and a feeding's report (the
  server takes them with `home_err` and `bat_min`, built 2026-11-26; the main firmware's report carries them, api.c). The
  server stores them with the record. A test without a console (tests/test021) reads the board from them.
  Unknown keys are dropped.

### 6.2 Intervals and the answer (from LEAKCAM DESIGN.md 5.3.12, user 2026-11-07)

- **The server drives the check-in interval:** every answer carries `"checkin":<s>` (5 s - 1 h; the server's built-in
  default 3600, main.go `CheckinS`; the Pi's deploy sets `FEEDER_CHECKIN_S` 60, server/deploy.sh: **the feeder checks
  in every minute**, a user decision that stays; ENERGY.txt counts its cost), per device through `PUT
  /v1/devices/<id>/intervals`. The board keeps it in HBN RAM across resets and firmware switches (built in both
  firmwares). Both firmwares start at 60 s until they have one; the setup firmware uses it on USB power and on the
  cell alike since 2026-12-12 (section 3.3; 6 h on the cell before).
- **Offline** at the server after an hour of silence at least (`OfflineSilence`, user 2026-12-12: "only alert if device
  missing presence for more than 1h"), and never before the interval told + 2 min (`OfflineAfter`).
- The answer also carries a pending Wi-Fi change and the OTA offer (section 4); `410 Gone` when the board has no user.
- **The main firmware sleeps in HBN between events, as LEAKCAM's full firmware** (LEAKCAM DESIGN.md 5.3.12, user
  2026-11-07; for the feeder user 2026-11-25: "same HBN sleep in main firmware, wake by RTC only"). LEAKCAM measured
  36 uA asleep against 428-540 uA for the setup firmware's BLE advertising. Once nothing runs (no move, no check-in, no
  report) and the next event is 10 s or more away, HBN level 0 until the earliest of the next check-in and the next
  feeding (section 11). **Wake by the RTC and the USB plug only** (user 2026-11-25 "wake by RTC only", then the
  same day: the plug must be seen at once, or a phone on the cable (section 3.4a) would wait up to a check-in
  interval): the RTC, and PGOOD (IO3, open drain, R23 100 k to 3V3_SLEEP, low with USB power) on ACOMP0 at 1.65 V
  (IO3 = ADC channel 3), as LEAKCAM (its test035: both edges wake HBN, 35 uA sleep floor with the comparators armed).
  Nothing else wakes it: no GPIO, not the Hall sensor (LEAKCAM also woke on its leak probe; the feeder has none). Every wake is a reset:
  the next check-in and feeding, the motor's position and last direction (section 10: valid only at home, so the motor
  is always homed before the sleep), the wall clock and the metrics' ages are kept in HBN RAM against the RTC (the HBN
  RAM rule, section 3.5); a wake counts as `hbnw` in the check-in, not as a boot. On USB power it does not sleep (as
  LEAKCAM: the charger runs the system from USB, staying awake costs the cell nothing). Built
  (firmware/bl616_main/hbn_sleep.c, 2026-11-25) and in use on the feeder on its cells (section 9.2; ENERGY.txt: `hbnw`
  1 per check-in); tests/test122 itself not run yet. The feeder's budget is ENERGY.txt (from
  LEAKCAM's measured sleep and check-in figures and the stepper's design current; the stepper is by far the largest item).

**The held check-in on USB power** (user 2026-12-20: "long polling on usb", "over usb UI actions should be done
instantly", "on battery same 1 minute checkins"; from LEAKCAM DESIGN.md 5.3.11). Every answer carries `"wait"`, the
longest hold the server gives (50 s; `"hold"` is the motor test's order). The main firmware on USB power adds
`&wait=<s>` to its check-in. The server takes the check-in as usual; when its answer holds nothing new for the board,
it keeps the request open until there is something (Feed now, a schedule, interval or Wi-Fi change, an alarm opened or
closed, a test order, a new firmware, no user left) or the wait is over, looking every 0.2 s, and then makes the whole
answer again. The board starts the next check-in 1 s after the answer (never closer than 5 s to the last start). While
it waits it asks every 0.5 s whether something else is due (a planned feeding, `presence now`, USB power gone) and
gives the hold up without a failure; no answer 10 s after the hold's end is a failed check-in. Nothing is told only
once: an answer the board never got is told again at the next check-in (11.1). On the cell the board sends no
`wait=` and sleeps between its check-ins as before. The app still reads the server every 10 s (user 2026-12-20).
Measured on the bench board (2026-12-20, 7C3E8262B1E9): a motor hold order on the board 0.2-0.3 s after the
server took it, a new interval within ~2 s (the test reads the console once a second).

**A bench board keeps its own build:** the boards listed in the server's `no_offer.txt` (`FEEDER_NO_OFFER`, on the Pi
only) are never offered the published main firmware, so a build flashed over USB (`make usb-slot0`) stays and nothing
has to be published for a test.

### 6.3 A board nobody uses (from LEAKCAM DESIGN.md 5.3.5, user 2026-11-04 / 2026-11-07)

- A phone becomes a user of a board when the server issues it the board's pairing PIN (every setup asks for it); the
  board is then on every allowed phone's list (section 5.1). The app's Delete removes it for everyone (`DELETE
  /v1/devices/<id>`, user 2026-12-04).
- **Deleted (no user left):** the server answers the board's check-in `410 Gone`, and the main firmware switches to the setup
  firmware (`unused`, built): ready to be set up again, and the setup screen lists it as a new device. The setup
  firmware, answered 410, stays.
- A setup that fails takes back the user entry its PIN fetch made, so the board stays new for the retry.
- Open for the feeder: whether an unused feeder keeps feeding on its last schedule (section 12).

### 6.4 Crash records go to the server (from LEAKCAM DESIGN.md 5.3.3, user 2026-11-02)

- Both firmwares keep a crash record (crash_rec.c: kind, task, registers, backtrace, the build that wrote it) in HBN
  RAM; the console prints it at boot and with `crash`; the watchdog (wdg_guard.c) turns a hang into a reset and a
  record. Built.
- It is sent over Wi-Fi only, by whichever firmware reaches the API first, to `POST /v1/devices/{id}/crash`; the board
  clears it only after the server's answer; the server keys it by the whole record text, so a resend is harmless; a new
  crash before the old one was sent overwrites it (the count tells how many were lost). Built on both sides (the
  board's: wifi_check.c `send_crash()` at the first contact with the API; tests/test117 pass 2026-11-26).
- Every allocation failure is fatal (from LEAKCAM, user 2026-11-19): one FATAL line, the record, the reset.

## 7. The battery level on every channel (from LEAKCAM DESIGN.md 5.3.9, user 2026-11-06; feeder BAT_SENSE)

- **Measured by the BL616 itself** on BAT_SENSE (IO12): the cell through a 1 M / 1 M divider with 100 nF (LEAKCAM had
  no BL616 battery input; its K230 measured). The divider is always on: ~2 uA from the cell at 4 V.
- As on LEAKCAM, **built** (metrics.c, both firmwares; tests/test007 for the reading): read before the radio or the
  motor starts, reported on every channel:
  - Wi-Fi: `bat=<mV>&chg=<0|1>` in every check-in; the server answers `battery_mv` and `charging`;
  - BLE: the advertisement's battery byte (20 mV steps, 0xFF none) and the USB-power flag.
- **On USB power** the BQ24072 charges the cell and its voltage reads high: whether such a reading is kept or only the
  last one on battery (LEAKCAM's rule) is settled when it is measured (tests/test007).
- **Charging vs full is not detected, and not needed** (user, 2026-11-25): the charger's CHG pin drives only the
  yellow LED D1 and is not wired to the BL616; the firmware knows USB power (PGOOD, tests/test006) and the cell's
  voltage, nothing more. **No board change for it, in version 2 either** (user, 2026-11-25): the BL616 has no free
  pin left, and the voltage gives the same information: on USB power (PGOOD low) a reading that has risen to the
  charger's ~4.2 V and stays there means full, a lower one means charging.
- Tests: tests/test007 (the reading against a meter, the divider's drain, on battery and on USB), tests/test109 (the
  level on every channel and the app's icon).
- **The app** (built) shows one battery icon per board, filled to the charge by a 1-cell Li-ion curve, green on USB
  power, red at 15 % and below, only the outline while no level is known; the percent on a long press.
- The battery-low rule: notices only, from the server (3400 mV idle, 3200 mV under load); the board never stops or
  skips a feeding for its battery (section 3.6, user 2026-12-09).

## 8. Wi-Fi

### 8.1 The BL616's own station (from LEAKCAM DESIGN.md 5.5, BL616 rules)

- The feeder's BL616 owns the whole Wi-Fi: radio, supplicant and lwIP (DHCP, DNS, sockets); no bridge, no other IP
  stack. Both firmwares use wifi_sta.c.
- **Switching networks never waits on the old one** (from LEAKCAM, LEAKCAM DESIGN.md 5.3): after a failed join the supplicant keeps
  retrying, and a connect sent into those retries never returns. Every join and every check first leaves until the
  supplicant is idle (`wifi_sta_leave()`).
- **The Wi-Fi manager's event callback never blocks** (it runs with the scheduler suspended): it only queues; one
  worker does the work. One scan at a time.
- The Wi-Fi check at provisioning fetches `http://connectivitycheck.gstatic.com/generate_204` over plain HTTP and sends
  nothing of the owner's; the API step is the mTLS check-in.

### 8.2 Change Wi-Fi through the server (from LEAKCAM DESIGN.md 5.3.2 / 5.3.13, user 2026-11-01 / 2026-11-07)

- A set-up board's Wi-Fi changes only through the server ("too complex for user" otherwise; no wake, no Bluetooth
  change for a board that is online). The person types the new network in the app; the app sends it to the server
  (`PUT /v1/devices/<id>/wifi`) and is done. At the board's next check-in the answer carries it; the board tests it with
  the whole check (join, address, internet, the API) and stores it only when all pass, else keeps the old one, and
  reports the result (`wchg`). The server forgets the passphrase once delivered. The app's pending list shows it until
  the board has it.
- For Bluetooth instead the person deletes the board in the app; with no user left it goes to the setup firmware and
  is listed as new (section 6.3).
- Built on all three sides (after a failed change the server answers `checkin` of at most 300 s for 24 h, so a new
  attempt reaches the board sooner; the board's side: presence.c `wifi_change()`, tests/test118 pass 2026-11-26).
- Open (security, from LEAKCAM DESIGN.md 5.3.2): the passphrase must not rest at the server in clear, and a remote
  change needs the app authorized for that device (section 8.3).

### 8.3 Security (from LEAKCAM's security notes, the parts that apply)

- **What is worth protecting:** the owner's Wi-Fi passphrase (on the BL616, sent once over BLE); the device (firmware
  that could be replaced, a motor that could be driven); the server (a device that can post could flood it or fake
  reports).
- **BLE:** LE Secure Connections passkey entry with the per-device PIN (section 3.4): P-256 ECDH, AES-CCM, safe against
  passive sniffing and, while the PIN stays secret, an active man in the middle. Legacy pairing is not acceptable. No
  keys, passphrases or tokens are ever printed (the SDK's LTK print is removed by the SDK patch; tools print only
  lengths and CRCs). The passphrase is write-only over BLE.
- **On the board:** `wifi_ssid`, `wifi_psk`, the PIN and the TLS key are in easyflash, not encrypted. Whoever has the
  board in hand can read them (USB console, ISP). Accepted for now; flash encryption and eFuse locks are open.
- **Gaps:** on the public name only allowed phones get through (server/auth.go), but the bench's test port 8094 serves
  the PIN route and every app route in plain HTTP to anyone on the LAN (section 5.2); a
  6-digit PIN resists only online guessing (one pairing attempt per connection, no lockout yet); anyone holding the
  server's pairing key derives every PIN; the remote Wi-Fi change passes the passphrase through the server; OTA images
  are checked by SHA-256 only, not signed; the release build's shell commands are not decided.

## 9. The phone app and the board's indicators

### 9.1 The app (from LEAKCAM DESIGN.md 5.3.4 / 5.3.20, user 2026-11-04 .. 2026-11-13; android/APP.txt)

- **Screens:** Feeders (this phone's boards as the server sees them; the action row **Feed now** and **Schedule**;
  History, Change Wi-Fi and Delete behind the three dots; the pending list under the status); Feeder setup
  (new boards only, over BLE, the nearest new one offered); Change Wi-Fi (through the server); History.
- **The Feeders status is three lines: the last check-in, the last feed, the next feed, the most important last** (user, 2026-11-26: "no need to show online, and
  duplicate info from radio button", "no need to show next checkin, better only show next feeding, it overloads with
  info"): "Last feed: 17:40" (or "failed" with the reason) and "Next feed: 22:00", in the phone's time
  zone. The serial, the network and online are in the row (the Wi-Fi icon, a red name when not online) and are not
  repeated. First line "Last check-in: 17:52" (user: "maybe leave last checkin as well"), which also tells how long an
  offline board has been silent. This replaces LEAKCAM's "the status always names the next
  check-in" for the feeder: the next check-in is named only where something waits for it (the pending list, Feed
  now's question, the note after an action).
- **Feed now** (2026-11-26): one serving at the board's next check-in, asked first with its size (Cancel / Small / Big,
  user 2026-12-04); the server's `feed-again?portion=`, in the pending list ("Feed one serving") and the button off until the board took it.
- **History** (2026-11-26): the board's latest 30 feeding reports from the server (`GET .../feeds`), the newest
  first, one line each: when, "Fed" or what failed (red).
  **Schedule** (user, 2026-11-25; section 11): the four feeding times of the picked feeder, default 07:00 / 12:00 /
  17:00 / 22:00, each with an on/off switch, Save. Built in the app (2026-11-25, android/APP.txt 6; JSON
  `{"times":[{"at","on","portion"} x4],"zone"}`, portion small or big per time, user 2026-12-04); tests/test123 pass 2026-12-02.
- **The setup channel: USB cable > BLE > Wi-Fi, as LEAKCAM** (user, 2026-11-25; section 3.4a): a board on the cable
  is set up over it, else over BLE; a set-up board's network changes through the server.
- **Link icons:** Bluetooth with the signal as 1-4 bars (the dBm on a long press) on the setup screen; Wi-Fi presence
  and the battery icon on the Feeders screen; the USB link and plug icons with the cable setup (section 3.4a).
- **Design principles** kept from LEAKCAM: content, then the action row (buttons that never move, rare actions in one
  three-dots menu), then the status block (spinner line, then the message); every user-facing step well under 15 s
  with a spinner (a setup on battery may take longer: the app tries 5 connects to a board on battery, 3 on USB power);
  a denied permission comes with an "Open settings" link; views redraw only on change (live values at most once a
  second).
- **Every screen recovers by itself** (from LEAKCAM, user 2026-11-13): a screen shows the board's and the server's
  state, read again and again (the Feeders list every 10 s), never the memory of an event; every wait names what it
  waits for and until when, every failure says what happens next and it does happen on a timer; a tap that did not
  reach the server is not shown as done.
- **Notifications** (built in the app 2026-11-25, android/APP.txt 7; tests/test125 pass 2026-12-03, tests/test127
  fails at its step 8 so far): the
  failed-feeding alarm (section 11) brings back LEAKCAM's push and full-screen alert (FeedAlarm, AlertActivity, the
  alarm panel with Feed again / All clear); `offline` / `online` are normal notifications. The push comes through the
  Firebase project cat-feeder-ace438 (android/app/google-services.json in the build, the server's key .secrets/fcm.json; both out
  of git); delivery to the phone proven 2026-12-02, app in the background and with its process ended. A failed Wi-Fi change still shows only as the board keeping its old
  network.

### 9.2 The red LED: blinking = out of granules (user, 2026-11-25)

- **The red LED D10 (IO21) blinking means the feeder is out of granules:** the fill level sensors say the hopper /
  dosing chamber is empty. It is the main firmware's signal.
- The main firmware drives it (beep.c): slow, 200 ms in 2 s, while the hopper is empty; fast, 100 ms in 250 ms,
  after a failed feeding; otherwise off. The setup firmware keeps it off (board_pins_park()). The SDK's boot2 lit it
  for a moment at every boot, so at every HBN wake about once a minute (its UART download sets IO21 up as UART0 TX,
  idle high): the feeder's own boot2 (firmware/boot2, 2026-12-05) drives IO21 low instead.
- **Two rhythms, the LED and the buzzer alike** (user, 2026-11-25: "if end of granules also a different rhythm,
  buzzer and blinking LED: fast blinking on failed and slow blinking on empty granules"):

  | State | Red LED D10 | Buzzer BZ1 (every 5 min, section 11) |
  |---|---|---|
  | **failed feeding** (`stall`, `home`, `nofood`, `short`, `reset`, `noreport`) | **fast**: 100 ms on / 150 ms off (4 Hz) | 3 x 200 ms short beeps |
  | **out of granules** (`empty`) | **slow**: 200 ms on / 1800 ms off (0.5 Hz) | 1 x 800 ms long beep |

  Failed wins when both hold. On USB power the LED blinks all the time; on the cell the board sleeps in HBN between
  events (the LED pin is not held in HBN), so the LED blinks in a 10 s burst at each 5 min beep wake and flashes at every
  other wake for as long as the board is awake: with an alarm open it checks in every 15-20 s, so the LED shows a
  flash that often at no extra awake time (user 2026-12-03, after an `empty` alarm on the cell that looked dead between
  the beeps: "then yes change it"; the sleep current of section 6.2 is kept). Both stop when the state ends (section 11). tests/test004 (the LED),
  test005 (the buzzer), test126 (both rhythms in the product flow).
- **Faults show on the red LED too** (user, 2026-11-25), e.g. a stall the firmware gives up on (TODO.txt "SAFETY"),
  with a pattern of their own, not yet decided. This replaces the earlier rule "red D10 = faults only" (2026-11-17).
- The yellow D1 is the charger's (on while charging, no firmware).

### 9.3 The failure cases on the phone (user, 2026-11-26)

User: "design failure notification and failure screen on phone: 1. stucked feeder. button to retry, instruction how to
clean it. 2. end of granules notification, attempt to feed by schedule and send again and again notification and add
on main screen. most important error case. 3. Lost presence of device. instruction how to re-setup device, setup
button on BLE or usb plug. 4. Battery low and soon shutdown notification. beforehand and repeat notifications with
each serving on low battery. 5. Device lockup out of battery. instruction how to charge." Built in the app and the
server 2026-11-26 (android/APP.txt 7; server/watch.go, feed.go). Case 5 is gone since 2026-12-09: the board never
switches itself off (section 3.6). One test per case, each with a UI part (a fake board) and an end-to-end part:
tests/test130-133 (test134, case 5, retired with it).

**Two levels of telling.** The **alarm**: full screen over the lock screen, vibration until "I see it", no sound (user
2026-12-10: "remove sound from alarm on phone"), through Do Not Disturb (section 11): for everything that means the cat is not fed. The **notice**: a normal
high-priority notification: for what needs doing soon but has not cost a feeding.

**One rule for repeats: every feeding that is not given is told** (the alarm again), whatever the cause: a failed
report from the board, or a scheduled feeding that passes with no report from a silent board (the server watches the
schedule by itself then). So out of granules rings at every feeding time until refilled, and a silent feeder (offline,
a flat cell) rings at every feeding it misses.

**The problem card.** On Feeders the picked feeder's problem stands in a red card above the list: a title naming the
case and the feeder, what happened (with the time, and "N feedings in a row were not given" from the second on), what
to do as numbered steps, and at most one main button. A feeder with a problem carries an alert icon in its row, so a
problem of a feeder that is not picked is seen. The card is the server's state read every 10 s, never the memory of a
notification: it goes when the state does. Only one card shows, the most important first: out of food > stuck > a feeding not reported / offline > battery low.

| # | Case | From | Told as | Card: what to do | Button | Ends |
|---|---|---|---|---|---|---|
| 1 | **Feeder stuck** | a feeding reported `stall`, `home` or `nofood` | alarm, at each failed feeding | take the container off and tip the granules out; clear what is jammed between the discs and in the outlet; put it back, Retry | **Retry** (one serving at its next check-in, the board homes first); Dismiss | an OK feeding, or Dismiss |
| 1c | **Stuck: battery low** | a feeding reported `stall`, `home` or `reset` while the battery is low (row 4; 2026-12-06) | alarm `stuck_battery` at once ("stuck because the battery is low") | plug a USB-C charger, then Feed now | **Feed now**, Dismiss | an OK feeding |
| 1b | **Portion too small** | a feeding reported `short` (the chamber under the portion's beam after the fill) | alarm | check the container has food | **Feed now**, Dismiss | an OK feeding; Feed now or Dismiss accepted |
| 2 | **Out of food** (the most important) | a feeding reported `empty`; the feeder tries again at every scheduled time | alarm, **again at every feeding time** | fill the container, Feed now | **Feed now**; no Dismiss | an OK feeding only |
| 3 | **Feeder offline** | no check-in for an hour (at least the interval + 2 min) | notice, once (taken away when it checks in again); a feeding it then does not report: alarm (`noreport`) | check the router and the range; Wi-Fi changed: phone near the feeder or the USB cable, Set up again; no light: charge it. Says that it still feeds by itself every 7 h | **Set up again** (the setup screen, which lists this board although it is one of this phone's: over Bluetooth, or the cable's plug); Dismiss when a feeding was not confirmed | its next check-in |
| 4 | **Battery low** | a check-in's battery at or under the server's `BatLowMV` (3400 mV) on the cell, or a feeding's `bat_min` in the moves at or under `BatLoadLowMV` (3200 mV) | notice, beforehand, **again with every serving** | plug a USB-C charger; it keeps feeding while charging; ~1.5 h | none | on USB power, or 100 mV more |
| 5 | ~~Switched off: battery empty~~ | gone 2026-12-09 (section 3.6): the board never switches itself off; a flat cell shows as case 3 (offline) and the feedings it misses as `noreport` | | | | |

- **`BatLowMV` 3400 mV idle, `BatLoadLowMV` 3200 mV under load** (2026-12-14, user, with the 48.1 : 1 gears fitted:
  "move also low bettery notification to 3.2V under load and maybe 3.4V idle", "feeder will be left on battery now, and
  lets see in practice how low it can go"; so the marks are a guess until that run-down shows where the feedings fail).
  Before: 3900 / 3605 (2026-12-11; 4100 / 3805 from 2026-12-06, after a
  feeding at ~4.03 V that barely fed, section 3.6). Lowered 200 mV when the boost was rewired to take the cell directly
  (user): no BQ24072 BAT->OUT FET in the motor's path any more (0.11-0.27 V at 2.2-2.7 A, datasheet VDO(BAT-OUT) 50 /
  100 mV at 1 A) and no supplement-mode short-circuit cut (VBAT - VOUT > 250 mV, the "~2 A trip"). The board
  feeds on until it is stuck or its power is gone; it never switches itself off (section 3.6).
- **The cleaning steps of case 1 are a first wording**: tests/test130 step 7 checks them on the real mechanism.
- **Feed now is off for a feeder that cannot take it** (user 2026-11-27: "feed now should be disabled if feeder
  self-shutdown and not presence"; the self-shutdown is gone since 2026-12-09): greyed while the feeder is not present
  at the server (the row's red Wi-Fi icon); on again with its next check-in.
- **The status text does not repeat the feeder's ID** (user 2026-11-27: "no need to repeat same board id in status
  report, it is clear by selected radio already"): the notes under the list ("Feeds at the next check-in ...", "Schedule
  saved ...", "Done. Joined ...", the Wi-Fi change, All clear) speak of the picked row. The cards' titles, the alarm
  screen and the notifications keep the ID: they are also read away from the list.
- **A button's command hides the card and the notification as soon as the server took it** (user 2026-11-27, watching
  the first end-to-end runs: "i pressed retry and nothing happened instantly", "pressing retry should hide popup",
  "pressing dismiss also", "same problem with feed now, notification not disappearing"; "pressing such button need to
  reset notification after server accepted our command, command should be delivered to board in reliable way
  afterwards"): on the server's 200 for Retry / Feed now / Feed again / Dismiss the app removes the card and cancels
  the alarm's notification at once; the server closes the alarm with the command (every phone, and the feeder's
  beeps at its next answer). If the feeding then fails again, that is a new alarm.
- **No offline card for a minute after an action's answer for that board** (2026-11-27): just set up or its Wi-Fi
  changed, the server still counts it offline until its next check-in; the card then pushed the row and the answer
  off the screen (seen in test106 against a server that calls a board offline after 6 s).
- **Open:** a quiet window at night for the repeats is not decided (the default schedule has no night feeding). (The
  7 h fallback feeding named on the offline card is built, section 3.3, tests/test128; the push runs through Firebase
  since 2026-12-02, section 9.1.)

### 9.4 The feeder's state machine drives the app (user, 2026-11-27)

User: "drive UI buttons from server", "base on device state machine", "always drive from server", "feed now should be
disabled if feeder self-shutdown and not presence", "if feeding already in progress, should disable as well", "add to
design feeder state machine and UI buttons state to be driven from it and notifications state etc". **Built
2026-11-27** (server `deviceState()` in main.go, Go test `TestDeviceState`; the app's `devState` / `devActions`;
tests/test135).

The server keeps one state per feeder, worked out from what the feeder last said and did; every device answer to the
app carries it as `"state"` and the list `"actions"`. The app works nothing out itself: the card it shows, which
buttons are there and enabled, and which notifications stay are read from these two fields at every refresh (an older
server without them: the app's own reading of the alarm, as before).

| State (the most important first) | Entered when | Left when | Card on Feeders | Actions offered | Notification |
|---|---|---|---|---|---|
| `empty` | a feeding reported `empty` | an OK feeding; Feed now accepted (back at the next failure) | Out of food | `feed` | the alarm, again with every failed try |
| `stuck` | a feeding reported `stall`, `home` or `nofood` | an OK feeding; Retry or Dismiss accepted | Feeder stuck | `feed`, `dismiss` | the alarm |
| `short` | a feeding reported `short` (less than its portion) | an OK feeding; Feed now or Dismiss accepted | Portion too small | `feed`, `dismiss` | the alarm |
| `offline` | no check-in for an hour (at least the interval + 2 min), or a planned feeding never reported (`noreport`) | its next check-in (for `noreport`: Dismiss, Feed now, or its next OK feeding) | Feeder offline | `setup`; for `noreport` also `dismiss` and, once the feeder checks in again, `feed` (the feeding it missed can be given at once: found 2026-11-27, a feeder back at the server kept Feed now greyed until Dismiss) | the offline notice; the alarm for `noreport` |
| `battery_low` | a check-in on the cell at or under the notice level | on USB power, or 100 mV higher | Battery low | `feed` | the notice, again with every serving |
| `mechanical` | the last feeding was served (`ok`) but its return never saw the home magnet (`home_err` 9999, motor.h HOME_ERR_UNSEEN): the drive slips or is blocked (user 2026-12-28, the top part loose: 6 tries, one portion served) | the next feeding whose return sees the magnet | Drive slipping | `feed` | a notice (push `mechanical`), with every such serving |
| `ok` | checking in, nothing of the above | - | none | `feed` | none |
| `new` | never checked in | its first check-in | none | none | none |

- **`feed`** is Feed now on the row and the card's Retry / Feed now. It is offered only while the feeder is present at
  the server (its check-ins not overdue) and no feeding is ordered or in progress (one told to the feeder and not
  reported yet, by the app or by the schedule). Without it the buttons are greyed.
- **`dismiss`** shows the card's Dismiss; **`setup`** is the card's Set up again (the app's own setup screen).
- **A command accepted by the server changes the state at once** (9.3): Retry / Feed now / Dismiss close the alarm, so
  the next refresh (and the answer of the command itself) has the card gone on every phone; the order then waits in
  the pending list until the feeder's report acknowledges it (section 11).
- **Notifications follow the state:** at every refresh the app cancels the alarm's notification for a feeder whose
  state is no longer `stuck` / `empty` / `short` (and has no open alarm), the battery notice when it is not
  `battery_low`, the drive notice when it is not `mechanical`, the offline notice when it is not `offline`: whoever ended the cause (another phone, the feeder's
  next OK feeding, the charger), no stale notification stays on this phone. The `online` push takes the offline
  notice away and shows nothing (user 2026-12-12: "alert on phone should clear automatically device is back and
  present"; until then an "is back online" notice replaced it and stayed until read, tests/test132).
- The states are not kept as a variable that events move: each is recomputed from the server's facts (the open
  alarm and its reason, the overdue check-in, the battery flag, the pending order), so a restart of the server or a
  lost message cannot leave it wrong (state, not events).

## 10. Motor and homing (main firmware; user, 2026-11-25)

The rules for every stepper move of the feeding firmware. Built in firmware/bl616_main/motor.c and feed.c; the moves
and the homing ran on the assembled version 1 feeder on 2026-11-26 (tests/test015); the feedings with granules at
home run since 2026-12-04. The newest ways (the one-pass homing 2026-12-14, the serving in two moves 2026-12-15) are
proved only by those feedings so far.

- **The gear train is 48.1 : 1 since 2026-12-14** (user: "50 to 1 gear installed"; motor pinion 12 -> middle gear 77
  teeth at module 1, its 12 teeth -> the disc's 90; 30 : 1 until then, README Gears). Every step count and rate in
  this section and in section 11 was measured or chosen on 30 : 1 and is written here as that number, with its
  history. The firmware keeps those numbers too and gears them (`motor.h`): `GEARED(n)` = n x 77 / 48 for positions and
  strokes (the same angle at the disc); the rates are not geared (the slow fill's 40 kept its speed at the disc, 64, until
  2026-12-15, when the opening became one move at one speed, user: "close and open use same 200"). The rates
  were geared too on 2026-12-14 (513 / 192 / 160) and taken back the same evening for the noise (user: "it is noisym
  speed is too fast"; then 320 "resonating", 240 "resonates", 180 "same noise" as 200: **one speed, 200 steps/s (170 since 2026-12-15, user: "150 steps single speed", "quiet and more conservative to not over feed", then "ok move to 160", "170 then?"), for
  the moves and the close**, user: "keep 200"). So the discs turn slower than on 30 : 1 and the Hall sensor's lag is smaller in disc angle than
  when the edges were measured (the Hall lag, below). **The values in use are scaled, not measured on the new train** (its first stage has other
  teeth and another play): tests/test015 has to measure the edges again. In use now, steps of the motor:

  | Constant | 30 : 1 | 48.1 : 1 | | Constant | 30 : 1 | 48.1 : 1 |
  |---|---|---|---|---|---|---|
  | `MOTOR_FILL_STEPS`, `MOTOR_LIMIT_FILL` | 1750 | 2807 | | `HOME_WINDOW_STEPS` | 716 | 1149 |
  | `MOTOR_EMPTY_STEPS`, `MOTOR_LIMIT_EMPTY` | 1480 | 2374 | | `HOME_CLEAR_STEPS` | 600 | 963 |
  | `HOME_OFF_STEPS` | 960 | 1540 | | | | |
  | `HOME_EDGE_IN` | -358 | -574 | | `HOME_BLIND_STEPS` | 1450 | 2326 |
  | `HOME_EDGE_BACK` | 192 | 308 | | `HOME_PEEK_STEPS` | 300 | 481 |
  | `HOME_EDGE_OFF` | 358 | 574 | | `HOME_SURE_MINUS` / `_PLUS` | 340 / 170 | 545 / 273 |
  | `HOME_REST_STEPS` | 374 | 620 (574 + the ~46 of the ramp down from 170 steps/s; 590 at 100 until 2026-12-17) | | `HOME_EDGE_TOL` | 40 | 64 |
  | `HOME_REST_BACK` / `_LIMIT` | 250 / 150 | 401 / 241 | | `HOME_TAKEUP_STEPS` | 200 | 321 |
  | `SAW_STROKES` (cut retry, saw strokes only since 2026-12-21; pushes back 150 / on 250 before) | - | 20 | | `SAW_BACK_STEPS` / `SAW_FWD_STEPS` | 80 / 100 | 128 / 160 |
  | `UNJAM_STEPS` (feed.c), `BACKOFF_STEPS` (motor.c) | 200, 100 | 321, 160 | | | | |
  | `MOTOR_RATE`: every move | 320 steps/s (the close 120, the rest edge 100, the fill's slow part 40) | 170 (not geared; 200 on 2026-12-14; the close since 2026-12-15, the rest edge since 2026-12-17) | | | | |
  | `HOME_EDGE_OUT` (one-pass homing) | 526 | 844 | | `CLOSE_EDGE_LATE` (the close through home) | 190 | 305 |

  Not geared: the ramp (40 steps/s at both ends, 300 steps/s^2: motor steps, so a ramp to 170 runs 46 steps where
  the one to 320 ran 168) and the cut retry's `CUT_RATE` 100 steps/s (user 2026-12-14: "two speeds only 200 and 100, 100 to be used ONLY for retries"; 50 before; full steps 6.70 N.cm against ~6.9 at 50, calculated). **The torque, calculated
  (`tools/motor_model.py`, mean pull-out at the motor):** the moves' drive 5.10 N.cm at 320 steps/s and 5.68 at 190-200,
  x 1.604 at the disc = 79 % more than 30 : 1 had at 320, the disc turning at 39 % of that speed; the cutting close
  6.32 at 120 and 6.02 at 190-200 = 53 % more at the disc than 30 : 1 had at 120 (the close of ~2100 steps takes 10.5 s).
  Checked so far: homing passes over Wi-Fi at 200 and 180 found the magnet (off 0 / -11 steps) and one small feeding at
  240 ended `ok`; the 07:00 feeding of 2026-12-15 ran at 200, the close too: 2 servings, 1 try. The feedings since
  2026-12-15 run at 170 (~5.77 N.cm on the moves, ~6.1 on the cut drive, calculated); user 2026-12-17: with the gears
  greased the feeder runs much better on its cells (bugs/bug-001). Lost steps at 170 are not measured (test015 to run
  again).
  **One-pass homing (2026-12-14, user: "optimize home now, to be done on speed and in one direction", "save in flash
  that we are in fare open position"):** every feeding leaves the shaft on the lower-open side past the magnet and
  stores that in flash (`motor_side` 'p' / '+'); the next fill's opening move (`motor_run_fill()`) crosses the magnet at
  speed and the step interrupt sets the move's end and slow point from the Hall OFF edge (`HOME_EDGE_OUT`), also with
  no count after a reset. The full `motor_home()` runs only when the side is unknown, the sensor is on at the start or
  the edge does not come. A big portion's first cycle stays open when the chamber is seen empty and the second starts
  there with no homing; any cycle not seen empty within 20 s of fully open ends as `nofood` (the app: "Feeder stuck:
  Nothing dropped: the chamber did not empty"). Test only: a homing order over Wi-Fi (server/README.md).
  **A serving in two moves since 2026-12-15** (user: "feeder was still not doing two simple moves, it stops, changing
  speeds", "please dont do stop, continnue without stop until magnet is met", "whay you still moving back after
  feeding done?", of the strong drive on the close: "use this only for retries"): (1) the opening, one move at
  `MOTOR_RATE` from the lower-open position across the magnet, ended by the averaged beams; the wait for the level;
  (2) the close and the emptying in ONE move across home to the lower-open position on the normal drive
  (`motor_close_through()`): the magnet's off edge sets the rest of the move, and no on edge by `CLOSE_EDGE_LATE`
  (305 steps) after its place by the count ends the move, after which the close runs as before (cut drive, cut retry
  in full steps, back-offs, reopens) and the emptying is its own move. Then the wait for the empty chamber, and the
  shaft STAYS there: no move back to the rest position (the lower disc stands open to the bowl between feedings, the
  upper one sealed); only a cycle not seen empty (`nofood`) goes to rest. Gone with the stop on the magnet: the
  settled level reading on the closed chamber; the level (`short`) is read just before the close, the disc still
  open. Not tested on granules before it went to the feeder (no bench board connected): the first feedings are the
  test. The feeding reports' positions (`steps`, `home_err`, `jam_at`) are steps of the train fitted: 1.604 x
  those before 2026-12-14 (the first granule came at 724-1064 steps on 2026-12-12/13 = 1161-1707 now).
- **Every move ramps up and ramps down:** no move starts or stops at speed, homing, short back-offs and stall recovery
  included. A trapezoid from 40 steps/s (user 2026-11-27; 20 until then: held constant it stalled the assembled feeder, 40 lost
  no step, tests/test015) up to `MOTOR_RATE` (320 steps/s from 2026-12-02; on 48.1 : 1 200 from 2026-12-14 and 170 since 2026-12-15, first bullet) and back down; a move too short to reach it is a
  triangle. **The ramp is 300 steps/s^2 since 2026-11-27** (user: "always use soft", "speed is not that important"): in the
  assembled feeder, braked by hand at 184 steps/s, 300 was harder to stop than 600 and 1500 stalled; of the speeds 100,
  184, 250, 320 steps/s (at 600) 184 was the hardest to stop (tests/test014 HISTORY). On the bench the ramp ran at 600 steps/s^2 (tools/motor_bench.py `--accel 600`; the script's default is
  300); the firmware's value is set by the tests.
- **The motor needs the cell; a low battery in a move no longer stops it** (user 2026-12-09: "simply remove this",
  "i dont want it reset that way", "notifications will come anyway if motor will be stalled"). Measured 2026-11-27 on
  the V1 feeder: with the cell present the battery line sagged from 4.2 V to 3.1-3.5 V in a move; with no working
  cell (USB-C 1 alone) it fell from 3.9 V to 0.02 V within 250 ms of the move's start, the motor stalled at a touch
  and lost steps without a sound (home errors up to 57 steps). From that day until 2026-12-09 a reading under 2.5 V
  in a move (`BAT_LOST_MV`) switched the motor off and reset the board with the fatal error "battery lost in a
  move"; on the board with the boost fed from the cell (bugs/bug-001) it reset a motor that was still turning with
  the line at 2.5-2.8 V, so it is gone. What is left: the firmware reads the battery before the first step and
  every 250 ms in a move and keeps the record (`motor bat`); a motor that really stalls shows as a failed feeding
  (the Hall check, section 11.1) and its alarm.
  **Two cells in parallel since 2026-11-27** (user: "one is clearly not enough"; soldered that day): each carries
  half the motor's current. With them the line sagged from 3.85-3.96 V to 3.79-3.80 V in a move.
  Measured 2026-11-27 on a bench supply in place of the cells (tests/test021): the motor works with 2.75 V at the
  board in the move, loses steps at 2.65 V and stalls at 2.55 V (the board then unpatched: the boost behind the
  charger's switch); with the boost fed from the cell the torque is full down to 3.5 V at the board and 90 % at 3.1 V
  (bugs/bug-001, 2026-12-13). A return home that
  never saw the magnet is reported as `home_err` 9999 (`HOME_ERR_UNSEEN`) when the full homing then found home.
- **No hold at a turn-round, measured** (user, 2026-11-27: "too fast turn around?"). A move's end switches the
  windings and the boost off within ~10 ms of the last step, and the next move gives the boost 5 ms before the
  windings draw. Compared on the two cells with the windings held before the first and after the last step (a test
  option, removed 2026-12-17): after three swings -900 / +300 (six turn-rounds) the home was off by 4 and -1 steps with
  no hold, 2 and 8 with 150 ms. No difference: the lost steps of that day came from the supply (the bullet above),
  the default stays 0.
- **The speed: 320 full steps/s on 30 : 1 (on 48.1 : 1 200 from 2026-12-14, 170 since 2026-12-15: first bullet), both windings on** (user, 2026-12-02; the choice at the end of this bullet. First: "300 is perfect, tacky geeze solved final
  noises": the gears were greased with tacky grease that day; first "200 setps is perfect now, no noise", after asking
  for double the 100 because the tests took too long). Tried from the console before the change, moves of 1400-1600
  steps out and back: at 200 four moves, home then at 0 steps (39 after the same moves at 100), 1600 steps in 8.5 s
  against 16.2 s; at 300 eight moves, every Hall edge within 7 steps of its place from move to move, home then at 2,
  1600 steps in 6.1 s, the cell 4150 mV. ~77 % of the motor's torque at 320 (README Motor, calculated: 82 % at 300, 89 % at 200, 95 % at 100; ~77 % in the earlier estimate):
  not tried with granules on the day it was chosen (the feedings with granules ran at it from 2026-12-04 to the gear
  change), a pinched granule has less force against it. The full-top unit's first calculated
  resonance is 270 Hz, the second 315 (FREQ.txt, upper limits): 300 lies between them; by ear it is quiet.
  Heard on the bench the same day (user, one move of 1200 steps out and back per speed from the console, each
  judged before the next): 200 "perfect now, no noise", 230 "no resonance", 250 / 260 / 270 resonances, 280 "lower
  resonance but still resonating", 290 resonating, 300 "also a bit resonating" "but acceptable" (called perfect an
  hour before), 310 "a bit of resonance but ok", 320 "has resonance while it crosses peak", "on acceleration and
  deceleration", "but mostly clear"; 315 not judged. The band the unit sounds in, about 250-300, lies round the
  calculated first resonance (270). **320 is the speed (user, for the speed): above the band, which every move crosses
  twice on its ramps (~0.15 s each at 300 steps/s^2).** 230, "no resonance" on the first pass, heard again right after
  320: "230 clearly worse", "320 was better".
  Not rerun at 320: tests/test015-017. Before, 100 (user, 2026-12-01: 140 was set first, the user still heard a
  resonance at it and asked for lower; 100 is among the quietest in the close microphone run of 2026-11-28 below and
  clear of the 115 / 160 tone band; ~94 % torque; by ear against 120 on the same out-and-back moves the user
  found 100 better), homing too. 140 came from
  steps/s on the assembled V1 with the full top part (8 microsteps, a move out and back of 800 steps per speed, the
  laptop microphone, the constant-speed part, room -69.4 dB): 80 -65.3, 100 -69.8, 120 -69.6, **140 -71.1**, 160 -68.3,
  184 -64.9 (the only one loud in 2-8 kHz, a 1468 Hz whine), 200 -65.5, 210 -67.2, 230 -64.1, 250 -64.8, 280 -64.2,
  300 -66.8 dB. The microphone was far off (the motor 0-5 dB over the room), too far to tell 100-160 apart. Before: 184 (user, 2026-11-24, by ear on the 30 : 1 train, tried 80-280,
  tools/motor_bench.py `FEED_RATE`). Both windings draw 2.2-2.7 A, above the charger's ~2 A battery path: solved by
  feeding the boost from the cells (section 2, bugs/bug-001, resolved 2026-12-17); open is only JB1, rated 2 A per pin
  (bugs/v2.txt item 5).
- **The motor is de-energised whenever it is not moving** (user, 2026-11-25: "need to de-energise the motor always when
  idle"): at the end of every move (after its ramp down) the driver's inputs AIN1/AIN2/BIN1/BIN2 go low (coast) and
  VMOT_EN goes low (the boost and the DRV8833 asleep) at once, also between the phases of a feeding (while the
  chamber fills or empties the disc stands unpowered), after a stall, on `motor off` and on every reset path. No
  holding current ever (the printed train's friction holds the discs; TODO.txt SAFETY: no holding force at a pinch).
  The firmware keeps the step position and the last full step's phase, so the next move starts from the same phase
  (a rotor that settled into a neighbouring detent shows as lost steps in tests/test015 step 6). tests/test013
  (VMOT and the windings off after every move), tests/test017 (between the phases), tests/test020 (the floor after a
  feeding).
- **Homing always ends moving in the direction that seals the upper (hopper-side) disc:** the last approach to the
  Hall home comes from the upper-open (fill) side towards the centre, so backlash and the sensor's hysteresis are
  always taken up on the closing side and the upper disc is surely closed at home. The step sign of that direction is
  found by tests/test015 (motor homing) and kept as a firmware constant.
- **Homing stops by decelerating after the Hall edge**, then, when it ran past, goes back to the recorded edge position
  with another ramped move.
- **The Hall lag:** the DRV5032FA samples only every 50 ms (20 Hz), so at 320 steps/s an edge is seen up to ~16 steps
  late (at 170 on 48.1 : 1 up to ~9 steps, less in disc angle) (~9 at the 184 of the homing constants' measurement, ~5 at 100). Homing from one direction only keeps that lag the same every time; tests/test015 measures its spread.
- **Clearance from home:** the number of steps that always moves the magnet off the sensor from home (with headroom) is
  measured by tests/test015 and kept as a constant (`HOME_CLEAR_STEPS`).
- **The drive: 8 microsteps per full step by PWM** (user, 2026-11-28: "try smooth drive", "super smooth", "definitely
  great improvement"; "no halfsteps please"). The DRV8833's four inputs are PWM0 channels 0..3 (IO0, IO1, IO10, IO15,
  single-ended, 25 kHz, slow decay); winding A = 1.41 x cos, B = 1.41 x sin of the electrical angle, clipped at the
  full voltage, so every full-step position has both windings fully on as before and no holding torque is given up
  ("we will not sacrifice torque"). Steps, positions, ramps and the Hall check stay in full steps; `motor micro 1` is
  the plain full-step drive (test only). Measured through the bench PC's microphone, a move out and back per speed,
  the constant-speed part (room -63 dB): **full steps 184 steps/s -39 dB, 100 steps/s -44 dB; 8 microsteps 184 steps/s
  -50 dB, 130: -56, 100: -55..-59, 80: -57, 60: -61 dB**; louder bands at 115 and 160 steps/s (-48 dB, a low tone
  near 125 Hz and its multiples) and 220-300 (-46 dB). The Hall edges came at the same counts as with full steps
  (487 / 488, 253 / 254), two servings reported ok with home_err 3 and 4. Left: a mechanical noise on the middle
  gear that a finger on its side stops (user): TODO.txt.
- **Gear grease: silicone, on the motor's pinion and the middle gear only** (user, 2026-11-27/28: the main noise is
  the pinion against the middle gear, quiet only when pressed tight into it; "i dont want to press gear harg just to
  sto noise", "we will not sacrifice torque", "no halfsteps please"). Chosen: **Silikona smēre bremžu cilindriem
  Technicqll 6 ml** (silicone grease for brake cylinders; barcode 5902051001799, made in PL), DEPO
  https://online.depo.lv/product/462310 , 1.84 EUR (2026-11-28). DEPO has no PTFE grease in a tube (only a WD-40
  PTFE spray: a solvent carrier, kept off ABS). On the printed ABS gears no petroleum, mineral-oil (lithium) or ester
  grease and no aerosol: they can stress-crack ABS. The product page names no base oil, no "plastic safe" and no
  food grade: read the pack, else a dab on a scrap ABS print overnight before the gears; a thin film on the teeth,
  spread by hand, the excess wiped off; none on the discs, the granules' path or the sensor boards. **Applied 2026-11-28 (user): a
  silicone spray instead, "seems ok"** by ear; the Technicqll grease not bought. To watch: the spray's carrier on
  the ABS teeth and the pinion's hub (cracks, softening) over the next days, and whether the oil stays on the teeth
  or the noise returns (an oil runs off sooner than a grease). **2026-12-11 (user): the silicone turns hard and
  sticky over time.** Next grease: a PAO (synthetic hydrocarbon) grease with PTFE, made for plastics and NSF H1
  (food areas): **Super Lube 21030, 85 g** (= Loctite SuperLUBE; lemona.lt / lemona.ee ~19.90 EUR, RS 1847967). Checked again 2026-12-13: the maker's
  compatibility chart rates ABS "E" (excellent) for this grease (super-lube.com, "Compatability Chart for both
  Polymers and Elastomers"); the same grease in a small tube is 21010. A PFPE grease (Krytox GPL 205 class) is the
  most inert on plastics but costs several times more and is not needed here. Shop (checked 2026-12-13): filaments.lv, Riga
  (https://filaments.lv/en/product/super-lube-multi-purpose-synthetic-grease-with-ptfe-85g/ ), 19.90 EUR, 1 in
  stock, parcel locker in Latvia 2.90 EUR; dearer landed: anodas.lt 21.00 + 5.50-6.00, super-lube.eu 13.00 + 25.
  PAO and PTFE are safe on ABS; esters dissolve it slowly, and graphite or MoS2 weaken plastic (Machine Design,
  "Lubricating Plastic Gears and Bearings"). Molykote EM-30L is the same class but sold only in 1 kg cans (~100 EUR).
  Before applying: remove all the old silicone (warm soapy water or a short IPA wipe, never acetone), because mixed
  greases can form a crust. Then a thin film on the teeth, the excess wiped off. The drive's part of the noise (full steps: 1.8 deg jerks, 184 a second): TODO.txt.
- **Backlash: hardcoded, applied on every direction change** (user, 2026-11-25). The gear train's play
  (`BACKLASH_STEPS`) is found once by tests/test016 and written into the firmware as a constant; every move whose
  direction differs from the previous move's gets `BACKLASH_STEPS` added (inside the same ramped move), so the discs reach
  the commanded angle (the open positions, the return to home) whichever way the motor last turned. The firmware keeps
  the last direction with the position. Re-measured by test016 after a gear change or reprint, and the constant
  updated. **In use now: `BACKLASH_STEPS` 0** (motor.h): test016 gave only the Hall figure (~168 steps of play and
  hysteresis together, 30 : 1), not the play alone, so nothing is added yet.
- **Backlash found on the very edge of the Hall sensor** (user, 2026-11-25: "use the very edge of the Hall sensor to
  detect motion", no hands): parked where the sensor has just switched, single steps back until it switches again
  (tests/test016). That count is the backlash plus the sensor's hysteresis in steps (h, the magnet-sensor geometry:
  constant); h is removed once with one visual reading (test016 part B), after which the board can repeat the edge
  measurement by itself to follow wear.
- **Measured (tests/test015, 2026-11-26, 30 : 1):** `+` turns the upper (plain) disc further closed: `HOME_DIR` +1. The
  sensor is on over ~720 steps (43 deg at the disc); home = the middle of that window approached in `+`. Moving `+` it
  turns on 358 steps before home and off 358 after; moving `-` it turns on 192 after home and off 541 before (the
  ~168 steps between the directions: play + the sensor's hysteresis). Edges repeat within 10-23 steps.
  `HOME_CLEAR_STEPS` 600. The end ribs (2026-11-26): `+` (lower disc open) ~1486 steps from home, `-`
  (upper disc open) ~1750 (stepped out 40 at a time until the user heard it skip, the Hall edge read on the way back):
  a swing of ~3236 steps (designed 3168) with the home ~130 steps to the `+` side of its middle. The openings:
  upper disc `MOTOR_FILL_STEPS` 1750, to its rib, since 2026-12-06 (user: "it could travel futher", "go to rib,
  1750"; 1700 before, ~50 steps short; at 1440 it was "about 50% open"; steps were lost between -1720 and -1760 when
  measured, so a few may be lost against the rib: the return's home edge then sets the count), lower disc
  `MOTOR_EMPTY_STEPS` 1480 since 2026-12-05 (1440 before; upright the user saw it "not fully opening at the end",
  then "maybe go to 1480 and make this new limit": the limit +1480, ~6 steps before the rib; fully open by +1460 on
  2026-11-26). **Travel limits hardcoded** (motor.h, user 2026-11-26): once homed no
  move steps beyond -1750 / +1480 from home (-1720 until 2026-12-06, +1460 until 2026-12-05; `motor: limit`).
- **The side of home is kept in flash** (`motor_side`: on the magnet, `+`, `-`, parked, unknown): a homing after a
  reset goes towards home from the known side and never searches towards the nearer end rib (it once pushed the
  lower disc against its rib, test015 HISTORY). Blind only with no side kept, 1450 steps at most each way.
  **A restart in the feeding's first move** (from the rest position at +374 across home to the fill start) is its
  own state, `x` (2026-11-27): until then that move was written as "unknown", and a restart in its first 220 steps
  (the disc still between the rest position and where the sensor turns on moving that way, +192) sent the blind
  search in `+` into the lower-open rib (user, twice: "bar now hit edge", after tests/test136's restart in a
  feeding). With `x`, and with no side kept, the search first looks 300 steps against `HOME_DIR` for the magnet;
  only then the long search. The search from on the magnet allows 300 steps beyond its step back (was 100: a start
  in the band where the sensor is still on, to -541, missed the edge by a few steps). Shown on the feeder by
  restarts 0.3, 2.5, 4, 5 and 6.5 s into a feeding: home found each time, no rib.
- **A feeding (user 2026-11-26: faster; close as soon as LEVEL1 is tripped; limited by the sensor, a timeout only with
  no granules):** it starts with a homing, always (user: "better home at start"; since 2026-12-14 that homing is the
  fill's opening pass across the magnet, the full homing only when the side is unknown: first bullet). While the upper disc opens only the
  stop beam is read, fast (~7 ms), at every 20 ms poll, and the disc turns back at once when it is blocked; fully open
  with the beam still free it waits `FILL_TIMEOUT_MS` and ends `empty`. The lower disc always opens fully (a part-open
  disc closing on the last granules pinches them). After the fill the return home goes by the step count in one
  move; the Hall edge comes at its count (+-40 steps) on the way: that is the stall check (since 2026-12-15 the close
  runs on through home to the emptying in one move on the normal drive, `motor_close_through()`, first bullet; what
  follows here is the close's retry path when that move misses the magnet). **The close cuts granules
  with the most torque (user 2026-12-11: steps were lost there in 8 of 25 feedings since 12-05, 5 never saw the
  magnet; "full steps on retry", "do all this"; 2026-12-13: "full steps are way too loud", "find optimal speed and
  microsteps, while having high torque"):** the close runs on the 8 microsteps at 200 % gain (`motor_cut_drive()`,
  the windings held fully on for longer round every full-step position): 95 % of the full steps' pull-out torque by
  calculation (`tools/motor_model.py`: 6.32 against 6.63 N.cm at 120 steps/s; 141 % gain 90 %, 400 % 99 %; the lowest
  torque inside a step is the same 5.2 N.cm for every drive, full steps too: the "up to 29 % less torque" of the
  microsteps written here until then was that lowest value, not the mean) and 15 dB quieter by microphone
  (`tools/sound_sweep.py` on the feeder, the close at 120: full steps -43.8 dB, 400 % -52.2, 283 % -49.8, 200 % -58.4,
  141 % -55.7, the room -56 .. -65; 16 microsteps no quieter). Plain full steps only from the first close that missed
  the magnet (the cut retry and every later try). The close at 120 steps/s on 30 : 1 (on 48.1 : 1 at `MOTOR_RATE`, 200 from 2026-12-14 and 170 since 2026-12-15, not measured there; on 30 : 1 measured the same day:
  160 and 240 ring in every drive, full steps -35.8 and -38.9 dB; 100 and 140 are 3-5 dB louder than 120), calculated (user: "dont pick by ear, calculate or estimate best
  speed"): ~94 % of the torque against ~81 % at 320 (README Motor, calculated), and its full-step harmonics 2x = 240 and 3x = 360 clear of the
  rotor's resonance (f0 = 1/2pi sqrt(T_hold Z / J) ~ 300 Hz unloaded, 250-290 heard; 100, 140 and 150 put a
  harmonic at 280-300); with no magnet seen the cut retry: full steps at 100 steps/s (50 until 2026-12-14), 5 tries of a 150-step back-off
  and a 250-step push, each followed by 3 saw strokes (back 80, on 100), the pushes stopping on the magnet (60 / 160 and
  20 / 40 until 2026-12-13: a badly jammed serving was freed by the 200-step reopen, not by the short strokes). Since 2026-12-04 (the
  first real feedings: a granule cut by the closing disc cost 48 steps, user: "it might loose steps, so if magnet is
  not sensed try longer trip"): an edge from the upper-open side that comes late or early sets the count from the
  edge and the return goes on (no back-off: that reopened the upper disc); no edge at all -> on in the same
  direction, stopping on the magnet, then a homing on it; only then a back-off and a
  full homing, 3 tries (the back-and-forth that freed a real jam the same evening). **No homing at the end (user 2026-11-26: "dont re-home at the end, leave sealed. next cycle
  will re-home"):** until 2026-12-15 the shaft went after the emptying straight to the rest position by the count (`motor_rest()`, 374 from 2026-12-02: the homing at 320 steps/s, the rest edge at 100; 413 with both at 100; 388
  steps from home), never across home: the old return ran 200 steps past home, over the upper disc's seal, and new
  granules fell. Since 2026-12-15 it stays on the lower-open position (first bullet); only `nofood` goes to rest.
  Lost steps in the emptying show at the next feeding's homing.
  **A big portion's two cycles run in one go since 2026-12-14** (user: "we can remove homing in between of big
  portion, it is enought o reach magnet in the middle of run"): the first cycle, once its chamber is seen empty, stays
  on the lower-open position (no move to rest), and the second starts there with no homing: one move across home to
  the fill, and the count is set from the magnet on the way, from the edge where the sensor turns off moving that way
  (`HOME_EDGE_OUT` 526 steps of 30 : 1 from home: `HOME_EDGE_IN` + the ~168 of play and hysteresis; derived, not
  measured as such, so the second close's `home_err` shows how far it is off; `motor_count_from_crossing()`). A first
  cycle that does not see the chamber empty within `EMPTY_TIMEOUT_MS` ends the serving as the failure `nofood`, the
  shaft at rest, no second cycle (user: "dont keep old way, if chamfer is not empty, fire error"). The same in every
  cycle since that day ("chamfer should be fully open and that cannot leave beams blocked", "do same behavior in
  both"): until then a cycle passed when every beam was free once the shaft stood at rest. Not run on the feeder yet.
  **The slow opening started too early until 2026-12-14:** the fast part's 780 steps were counted from the move's
  start, which is the rest position (+374) after the short homing, so the slow part began at -406 from home, ~9 s of
  slow opening before any gap (user 2026-12-13: "slow speed starts too early while even no single bean drops"). Now
  counted from home, as written below.
  **The fill opened slowly from 2026-11-27 to 2026-12-15 (user; since then one move at `MOTOR_RATE`, first bullet):** opened all the way at once the upper disc "would fill
  chamber fully in real granules, which we dont want". Its first gap shows between -240 and -280 steps from home and
  at -280 one granule fits (seen by the user, 20 steps at a time): the shaft went fast to 780 steps (the first gap + 2 x 15 deg at the disc: user, "change to slower speed
  15 degrees futher. otherwise too slow", "can be moved 15 degrees more"),
  slowing down to 40 steps/s by then and on at it in the same move, no stop between (since 2026-12-05,
  user: a stop only where the direction turns; 35 s to fully open), the stop beam read all the
  while, and turns back the moment it is blocked. (First built as 20-step openings with 0.5 s after each: 23 start-stop
  moves put the count 27-41 steps off, at the edge of the return's +-40 check; one flat move does not.) The numbers are for real granules to confirm at the end (tests/test017).
- **The rest position (user 2026-11-26: "leave it on the edge of homing to home faster", on "the side which will close
  the plain disc sealed maximum way"; since 2026-12-15 used only after `nofood`, a feeding with nothing to drop and
  `motor park`: a good serving leaves the shaft on the lower-open position, the lower disc open to the bowl, the upper
  sealed, first bullet):** after a feeding the shaft goes on in `HOME_DIR` from home until the sensor
  turns off and stands there, just past that edge (358 steps from home + the ramp's run-out, ~24 deg at the disc), the
  upper (plain) disc turned its furthest into closed that the sensor can mark. The next homing is short: 250 steps
  back onto the magnet and forward to the same edge, which gives the position (~3 s instead of ~11 s); the feeding's
  moves then count from there (since 2026-12-14 the fill's opening pass takes the position from the magnet instead,
  first bullet). `motor park`, `motor home`.
  **The lower disc is not closed at rest, accepted (user, 2026-11-26):** at ~24 deg past home the LOWER disc stands
  that far towards open. Its round hole seals the bore by 4.9 mm at the middle, which is used up after ~11 deg, so at
  the rest position it shows a crescent about 5 mm wide into the bore by the geometry (about 9 mm if home lies ~100
  steps to the `+` side of the mechanism's middle, as the nearer `+` rib suggests; not measured on the feeder). The
  chamber is empty at rest, so no food can fall.
- tests/test015 (homing) and tests/test016 (backlash) passed in part on 30 : 1 (2026-11-27), test015 to run again on
  48.1 : 1; tests/test017 (the cycle): simulated cycles only, the servings with granules are the feedings at home.

## 11. Feeding, driven by the server (user, 2026-11-25)

User: "same design as with leakcam, but server will drive next checkin i.e. feeding, server controls feeding after
checkin, successful feeding calls API again, failed feeding calls also API always, failed feeding produces alarm on
phone, same as with leaks". The pattern is LEAKCAM's leak check (LEAKCAM DESIGN.md 5.3.12, 5.3.13, 5.3.23, 5.3.30):
the board acts, always reports to the server, and the server's answer decides what comes next. **Built on all three
sides:** the server (2026-11-25, server/feed.go, its Go tests; deployed on the Pi), the main firmware (feed.c,
presence.c, feedlog.c) and the app (Schedule, alarm, History); the feeder feeds this way at home since 2026-12-04.

- **The schedule: four feedings a day, set on one app screen** (user, 2026-11-25: "one screen to configure feeding
  schedule, just 4 times to be set during day, with no night feeding: first feeding 7 AM, then in 5 h, then in 5 h,
  then in 5 h"). Default **07:00, 12:00, 17:00, 22:00** in the phone's local time, nothing between 22:00 and 07:00.
  The screen (Feeders -> the board -> Schedule) shows the four times, each changed with the phone's time picker and
  each with an on/off switch (a slider; user, 2026-11-25: "times can be disabled, with slider"): a time switched off
  keeps its value but is not fed. Each time also has its portion, a Small - Big switch (user 2026-12-04, big the
  default; step 2 below; a SeekBar was too hard to slide). Then Save; nothing else (no days). All four off = no scheduled feeding
  (the server answers `"feed":-1`; the 7 h fallback of section 3.3 is only for a lost server). The app writes the default schedule when a setup is Done, so a new feeder
  feeds from its first day. Kept on the server as four local times **with the phone's time zone** (an IANA name such
  as Europe/Riga), so 07:00 stays 07:00 across summer time; the server works out each next feeding in that zone (the
  board knows only seconds to the next one). This keeps a zone for the schedule alone, against LEAKCAM's "no time zone
  kept" (user 2026-11-20, which was about the device list): decided here, to confirm. One serving per feeding.
- **One serving, the feeding cycle** (user, 2026-11-25: "first we need to home first, then open until the sensor
  sees half the chamber, then close it back and move all the way until the chamber is empty (IR beams open); the
  vibration motor on during the opening and during the emptying"; the vibration motor dropped 2026-11-26, user: "it
  is vibrating pretty ok by stepper alone", "eliminate vibration from code"). Every move ramped, `MOTOR_RATE` (320 steps/s on 30 : 1, 170 on 48.1 : 1 since 2026-12-15, section 10):
  1. **Home** (section 10: the last approach seals the upper valve; since 2026-12-14 in the fill's opening pass across
     the magnet, a full homing only when the side is unknown). Home not found -> failure `home`.
  2. **Fill, the portion by the averaged beams** (user 2026-12-04, in steps the same evening: by time, 1 s / 2 s
     from the first granule: about half a spoon; "lets try not measuring by time, but instead take averaging of beam
     tripping"; "all beams return tripped at the same time with averaging"; then "average all beams and all should
     report 80%", "maybe make it at least one second minimum time", "can you raise to 100% maybe?"). LEVEL_ON on: the
     four beams 20 / 40 / 60 / 80 % of the serving (LEVEL0 the lowest, LEVEL3 the highest: found on V1, 2026-11-25), a
     beam blocked reads high. **Since 2026-12-06, the feeder mounted at 45 deg the other way round: every cycle fills
     to the third beam (LEVEL2, three beams), averaged over 0.5 s** (since 2026-12-15, the opening one move at 170 steps/s, user: "maybe average speed should also be faster", "use averaging of 0.5sec and 150 steps single speed", then 160, then 170; 1.0 s from 2026-12-11; 1.5 s until 2026-12-11, user: "fill a bit less granules") (four beams for the first feedings that day, then
     user: "change feed to 3 beams"; before that, user: "recalibrate feeding algorithm, increase
     averaging timing to be 3x more then current and need to use 4 beams not 2 to detect chamber full, otherwise too
     low portion"). Before that, 2026-12-05, standing upright: every cycle filled to the 40 % beam
     (LEVEL1, two beams); **small** is one cycle, **big** (the default) two whole cycles one after the other, each
     emptied (user: small at two beams "worked well"; big at three beams in one cycle came out "almost like small",
     "change firmware to work twice for big portion instead", "so 2 beams will be always"). The portion per feeding
     time in the app's schedule, or Feed now's (the answer's `"portion"`). At 45 deg (2026-12-04) both aimed at the
     60 % beam and big was already two cycles. (Small
     at the 40 % beam gave about a tablespoon; at the 60 % beam with the opening stopped at the first granule, about
     the same: the beams were all blocked by then, `open_ms` 480.) While the disc is open the beams also see the
     granules falling past (a few in the air must not end the fill): a falling granule blocks a beam for a moment, the
     level holds every beam below it. So the upper (hopper-side) disc opens in one move at `MOTOR_RATE` (since
     2026-12-15; until then fast to 780 steps and slowly on), and from the start of the opening the beams LEVEL0 to LEVEL2 are read every `FILL_AVG_PERIOD_MS`
     30 ms, each beam's blocked readings counted over the last `FILL_AVG_N` 17 (0.5 s since 2026-12-15: the disc opens 85 steps further in one window at 170 steps/s, 64 in the old 1.0 s at 64 steps/s; 33 = 1.0 s since 2026-12-11; 1.5 s since 2026-12-06, after 0.9 s for some feedings, user: "make window 1.5sec"; 0.3 s upright
     12-05: "make it trip faster, average should be faster in vertical position"; 1 s at 45 deg before). The opening stops and the disc closes only when
     every one of them was blocked in `FILL_AVG_PCT` 100 % of its readings of that window, at the latest
     `FILL_OPEN_MAX_MS` 20 s (10 s until 2026-12-06, then 30 s for an hour, then user: "make it 15 second timeout", and after a feeding that closed on it: "increase timeout to 20 secs") after the disc stood fully open (counted from the first granule until 2026-12-06: it ran
     out during the up to 23 s of slow opening and closed the disc the moment it was fully open, the beams not held:
     seq 138, `open_ms` 13018, then a top-up). The first granule: the first reading with a beam blocked that was free
     before the opening ( the portion's beam alone until 2026-12-06: at 45 deg the top beam may not see the falling granules, and a
     fill that sees none ends as `empty`). The report's
     `open_ms` gives the fill's time from its first granule to the close (the cap ended it when it lasted 20 s fully open; a big serving reports its second cycle; one value per fill round with `topups` until 2026-12-11); `tries` 1 + the extra attempts to get the discs home in the serving (the longer search for the magnet, each back-off with a full homing, each reopen of a jammed close), shown by the app as ", N attempts" when above 1 (user 2026-12-07: "need to report attempt count if more then one attempt was done to serve. because it was jammed last time a bit"); with more than one try also `how` (the attempts by kind: the cut retry's saw strokes (its pushes' slot first, 0 since 2026-12-21), the back-offs with a homing, the reopens; and the jams each kind ended) and `jam_at` (where the closing disc was held, steps from home, negative = still open; the board's estimate from the stroke that freed it: backed off b, the magnet's edge after e, so e - b before the edge), both since 2026-12-13 (user, after a serving of 11 tries: "get finer stats of what helped", "we need to see stats on which step jam occurs, to optimize at that location algorithm"), kept by the server with the report. Measured 2026-12-04 23:04 with granules: the beams held at 1326 steps, 1.84 s after
     the first granule, all four beams blocked after the close, **about two tablespoons in the bowl**; the
     user: with the chamber at 45 deg one cycle cannot serve more than about two tablespoons, hence big = two cycles
     until the feeder was stood upright.
     Fully open (`MOTOR_FILL_STEPS`: 1750 steps on 30 : 1, 2807 on 48.1 : 1) with no granule seen after `FILL_TIMEOUT_MS` -> the hopper is
     empty: failure `empty` (the red LED blinks, section 9.2).
  3. **Close and check** (since 2026-12-15, with granules seen: the level is read just before the close, the upper
     disc still open, and the close runs on across home to the emptying in one move, `motor_close_through()`, section
     10; what follows is the way when that move misses the magnet, and the way until then): back to home (the upper
     valve sealed), `FILL_SETTLE_MS` for the last granules, then the settled reading of the closed chamber decides: more than one beam under the portion's (one beam less is enough:
     user 2026-12-06, "i would recommend not toping up if one beam less only"; `FILL_OK_BELOW` 1, so with the third
     beam as the portion's the second must be blocked) -> what is in is dropped, `short`. **No top-ups since
     2026-12-11** (user: "remove topup from firmware, i think with retries it is not needed"; until then up to two:
     open again, fast to just before the gap found, slowly on, close by the same averaged beams, read again). A close that fails (a granule jammed in the closing disc, even after the longer
     trip and the back-offs of section 10) reopens `UNJAM_STEPS` 200 and homes fully, `UNJAM_TRIES` 5 times at most per close (user 2026-12-07: "also
     increase unjamming attempts", "to 5"; until then only while a top-up was left, two at most, counted as a top-up;
     user: "it can also unjam motor on second try"); only then `stall`. Each reopen is one of the report's `tries`. The fill ends with the settled reading
     of the closed chamber ("always verify real level after chamber is closed"). The last reading is `fill_before` of the report: still under the portion's beam ->
     the result `short` (fed less: an alarm, the app's card "Portion too small" with Feed now), else `ok`; the app
     shows it as fed with its size, small or big from `servings` (user 2026-12-05 "show big/small"). No "more than the
     portion" result: `over` (the beam above blocked, 2026-12-04) was dropped 2026-12-05: upright every normal serving
     fills all four beams (user: "it serves more or less consistent", "remove that over reporting"); old `over`
     records were turned into `ok`.
  4. **Empty:** the lower disc opened **all the way** (the lower-open end, `MOTOR_EMPTY_STEPS`: 1480 steps on 30 : 1, 2374 on 48.1 : 1), held
     there until all four beams are open (the light through: the chamber empty) + `EMPTY_MARGIN_MS`.
     Not empty `EMPTY_TIMEOUT_MS` (20 s) after fully open -> failure `nofood` (food stuck in the chamber; the app's
     "Feeder stuck: nothing dropped"), in every cycle, since 2026-12-14 (user: "chamfer should be fully open and
     that cannot leave beams blocked"). Until then only when a beam was also still blocked after the move to rest
     (the first real feeding, 2026-12-04, timed out open yet was all free at rest with the food in the bowl).
  5. **Stay:** seen empty, the shaft stays on the lower-open position (since 2026-12-15, user: "whay you still moving
     back after feeding done?"; the upper disc sealed, the lower open to the bowl, the side kept in flash for the next
     opening pass); not seen empty (`nofood`): to the rest position by the step count, no homing (until 2026-12-15
     every serving). LEVEL_ON off, the motor off (no holding current). The fill level (`fill_after`, 0 when it stayed:
     just seen empty), then the report (`POST .../feed`).
  A return home whose magnet never comes, not even on the longer trip (section 10) -> stop, ramped back off, a few
  retries, then failure `stall` (TODO.txt SAFETY). The constants (`FILL_BEAM` = the beam for both sizes, the
  averaging window, the timeouts, the margins) are firmware constants in feed.c, placeholders until tests/test017 sets
  them with real granules (the timed doses of 2026-12-04, small 1000 ms, big 2000 ms, top-up 300 ms, went with the
  averaged beams the same day); the beams and their levels by tests/test011.
- **Synchronisation of the feeder and the server: section 11.1 below** (user 2026-11-27).
- **Commands are state at the server, acknowledged by the board** (user 2026-11-27: "board should ack all commands
  and eventually consistent state should be achieved"; the rule of LEAKCAM's protocols: state, not events). A Feed now
  / Feed again is kept at the server and told in EVERY answer to the board (`"feed":0` with `"order":<n>`) until the
  board's feeding report names that order back (`order=<n>`): an answer the board never received loses nothing, and
  the app's pending list shows the order ("waiting", then "sent") until the report. A Wi-Fi change is kept the same
  way until the board's result (section 8.2); the schedule and the check-in interval are restated in every answer. A
  board that sends no order acknowledges with a feeding made after the order. The report itself is kept by the board
  until the server has it (the feeding log in flash, feedlog.c, the last 4: section 11.1).
- **Built 2026-11-27 (main firmware, presence.c):** the feeding told by the answer (kept through the HBN sleep), run by
  `feed_run()`, always followed by `POST .../feed`; no switch-off for the battery (section 3.6, gone 2026-12-09); test-only switches kept in flash for the end-to-end runs
  without granules or a bench supply: `feed mode sim <in> [out]`, `bat fake <mV>` (tools/test-runner/e2e.py).
- **The server drives the feeding.** Every check-in answer says when the next feeding is (`"feed":<s>`, seconds from
  now, or -1: none planned) and how much (`"servings":1`, 0 when none; `"portion"`: 1 small = one fill to three beams, 2 big = two such cycles, that time's, user 2026-12-04), besides the next check-in (`"checkin"`). The
  schedule (four times, each on or off, and the zone) lives on the server per device; the board keeps no schedule of its own, only the next
  feeding it was told. The board's next wake is whichever comes first, the check-in or the feeding.
- **Every feeding ends with an API call, success or failure** (user, as LEAKCAM's leak check reports every check):
  `POST /v1/devices/{id}/feed` over mTLS with the result (`ok`, `short`
  (fed less: an alarm) or the failure: `stall`, `home` (home not found after a feed), `empty` (the fill level says no food), `nofood` (the chamber did not
  empty: nothing dropped)), the servings done, the step counts and the fill level before and after. Its answer is a
  check-in answer: the next feeding and the next check-in. So a successful feeding calls the API again at once, and the
  server's answer sets what follows.
- **A failed feeding is an alarm on the phone, the same as a leak** (LEAKCAM DESIGN.md 5.3.13): the server sends a
  high-priority push (Firebase) at once, the app shows a full-screen alert over the lock screen with vibration that
  repeats until acknowledged, no sound (user 2026-12-10), through Do Not Disturb (the channel's DND bypass as
  LEAKCAM's `leak_alarm_dnd`). "I see it" stops the alarm and opens the app on that feeder: which feeder, when, what
  failed. The app offers **Feed again** (the server answers the next check-in with `"feed":0`) and **All clear**.
  This brings back what the feeder's copy of the app and server left out on 2026-11-25 (push, the alert screen); out of granules is an alarm too (`empty`), besides the red LED blinking (section 9.2).
- **A failed feeding also beeps at the feeder, every 5 minutes** (user, 2026-11-25: "on a failed feed we should not
  only send notifications but activate the buzzer every 5 minutes"): the piezo BZ1 (IO22, ~4 kHz square wave) sounds a
  short pattern at the failure and then every 5 min, so a person near the feeder hears it even with no phone: 3 x 200
  ms for a failed feeding, 1 x 800 ms for out of granules (`empty`), with the red LED's fast / slow blinking (section
  9.2). It goes on while the alarm is open: every check-in answer carries `"alarm":1` while the server has it open,
  `0` once closed (All clear, Feed again that succeeds, a later OK feeding); the board stops beeping at the first
  answer with `0` or its own next OK feeding. With the server unreachable the board beeps from its own failure until
  its next OK feeding (fallback or scheduled). On the cell each beep is an RTC wake from HBN (5 min apart: the beep
  wake joins the check-in and feeding wakes, DESIGN.md 6.2). Beeps happen day and night (open: a quiet window at
  night). tests/test126, tests/test005 (the buzzer itself).
- **While a failure is open the board checks in often** (LEAKCAM's wake mode, its back-off): every 15 s the first day,
  every minute the second, every 5 min the third, then the normal check-in; a request from the app (Feed again) or All
  clear ends it. All server driven through the answer's `checkin`.
- **The server unreachable at the feeding time:** the board feeds at the time it was last told (a cat must not go
  hungry for a Wi-Fi outage) and keeps the result (records in flash, as LEAKCAM's offline leak record, LEAKCAM
  DESIGN.md 5.3.6); they are sent at the next API contact. After three failed contacts in a row that span an hour
  (section 3.3) the board goes to setup and
  from then feeds a big portion every 7 h (the fallback feeding, user 2026-12-17, section 3.3) until out of granules or the server
  answers.
- **The server watches for silence** (user, 2026-11-25: "server should send a notification to the phone if no
  check-in at the expected time happened, or no report about an OK feeding reached it"). The board cannot report what
  it cannot send, so the server checks its own expectations:
  - **a feeding not confirmed:** a planned feeding's time + 10 min passed with no `POST .../feed` for it -> the same
    alarm as a failed feeding (reason `noreport`: push, full-screen alert, the back-off check-ins). A report arriving
    later (an offline record) closes it if OK, keeps it open with its own reason if not;
  - **a check-in missed:** the board's expected check-in time (the last check-in + the interval it was told) + 2 min
    passed with none -> one high-priority notification "Feeder <serial> has not checked in since HH:MM" (not the
    alarm screen: the board may only be out of Wi-Fi and still feeding by itself, section 3.3); one per silence, and
    one "back online" when it checks in again;
  - both are kept on the server (`GET /v1/devices/{id}`: `alarm`, `unconfirmed_feed`, `offline_since`) and survive
    a server restart (`state.json`, section 11.1; since 2026-11-27). Built in
    the server 2026-11-25 (server/watch.go, checked every 30 s; Go tests).
- **Safety stays on the board:** the stall detection (Hall not reached at the expected step count -> stop, ramped back
  off, a few retries, then the failure; no holding current when idle; TODO.txt "SAFETY") never waits for the server.

### 11.1 The feeder and the server always agree: synchronisation and reconciliation (user, 2026-11-27)

User: "board should ack all commands and eventually consistent state should be achieved", "device should sync its
state with server always if sync misses presence check should reconcile", "design that please carefully", "so maximum
reliability". The aim: no single lost message, restart or power loss on either side can leave the phone showing
something that is not true, or a feeding done twice or not at all.

**Who owns what.** The server owns what SHOULD be (the schedule and so the next feeding, an order from the app, the
check-in interval, a Wi-Fi change, whether the alarm is open). The feeder owns what IS (the feedings it made and how
they ended, its battery). Each side tells the other everything it owns at every contact,
in full, and each side reconciles at every contact. Nothing is sent only once, and nothing is "an event": a contact
that is lost is simply repeated by the next one.

**1. Every answer of the server restates the whole desired state** (built): `checkin`, `feed` + `servings`, an open
order (`"feed":0` with `"order":<n>`, again in every answer until acknowledged), `alarm`, the Wi-Fi change, the main
firmware on offer, and `"ack":<seq>`: the highest feeding number the server holds for this feeder.

**2. The feeder keeps a feeding log in flash** (built, feedlog.c): every feeding gets a number `seq`, counted up by the feeder and
kept in flash, so it survives a reset, the HBN sleep and a power loss, and needs no clock. A record is written when
the feeding STARTS (`started`) and again when it ends (the result, the order it answered, the steps, the fill levels,
the lowest battery, the wall-clock time if known). The last 4 records are kept.

**3. A report is repeated until the server acknowledges it by number** (built, presence.c `send_reports()`): after a feeding, and after every
successful check-in, the feeder sends `POST .../feed` for every record whose `seq` is above the server's `ack`, the
oldest first, each carrying its `seq`. The server stores a report once (the same `seq` again is answered and
ignored), and its next `ack` says so. A report lost on the way, a server that was down, a feeder that lost power
right after the feeding: the record is still in flash and goes at the next contact.

**4. The check-in reconciles** (built, api.c `api_poll_sync()`; "if sync misses presence check should reconcile"): every check-in's form carries
`fseq=<the newest feeding number>` and `ford=<the last order executed>`. The server compares with what it holds:
- `fseq` above its `ack`: reports are on their way (the feeder sends them in the same wake); it keeps the planned
  feeding watched instead of calling it unreported;
- `ford` equal to the open order: the order is done, whatever happened to the report: it is taken off the list.
The feeder compares the answer with its log: an `order` it already executed (it is in the log) is NOT fed again; it
sends that feeding's report again instead. So an order is executed exactly once, even when its acknowledgement is
lost several times.

**5. A feeding cut short is not lost** (built, feedlog.c): a record still `started` at the next start (a reset, a crash, a power
loss in the feeding) is closed as result `reset` and reported like any failed feeding (the phone's card "Feeder
stuck": the feeder restarted during the feeding), with the battery record of the last move (`motor bat`) as the
evidence on the board.

**6. The feeder's own condition rides on every check-in** (built): the battery and USB power, the metrics; the server derives the feeder's state (section 9.4) from these facts at every
request, never from a remembered event.

**7. The clock is not needed for any of it.** `seq`, `order` and `ack` are plain numbers; the wall-clock time in a
report is for the phone's display only (a feeder that does not know the time sends 0 and the server takes its own).

**What can still go wrong, and what happens then:**

| Fault | What happens |
|---|---|
| The server's answer never reaches the feeder | the feeder acts on what it was last told (the next feeding time kept through the sleep) and asks again at its next check-in |
| The feeding report is lost | kept in flash, sent again after the next check-in until `ack` covers it |
| The feeder resets or loses power during a feeding | the record `started` becomes `reset` at the next start and is reported |
| The order's acknowledgement is lost | the order is told again; the feeder finds it in its log, does not feed, sends the report again |
| The server restarts | everything it must not forget is on disk: the feedings, and since 2026-11-27 the alarms, the open orders, the intervals and the watch's state (`state.json`, at most the last second lost; Go test `TestStateKept`). What was due while it was down is not held against a feeder: the silence watch counts from the restart. A waiting Wi-Fi change is lost (its password is not written to disk) |
| The feeder's flash log is lost (a full erase) | `seq` starts again below the server's `ack`: the server takes a lower `fseq` with a newer time as a new count (OPEN: decided when it happens) |
| Three contacts fail in a row, spanning an hour | the setup firmware (section 3.3); the log and the next feeding time stay in flash / HBN RAM for the main firmware's return |

**Tests:** the server's Go tests (the same `seq` twice, `ack`, an order executed and told again, `reset`); on the real
feeder tools/test-runner/e2e.py: a report lost on purpose (`wifi off` for the report) arrives after the next
check-in exactly once; a reset in a feeding is reported; an order told twice is fed once (tests/test136).

## 12. Open

Built since this list was first written (2026-11-25): the feeding firmware (section 10), the feeding driven by the
server with its offline log (section 11, 11.1), the HBN sleep (section 6.2), the battery reading (section 7), presence
lost in the main firmware (section 3.3), the board's side of the remote Wi-Fi change (section 8.2), the crash record's
sending (section 6.4), the app over TLS on the public name (section 5.2), the tests (tests/, LEAKCAM's flow tests
renumbered for the feeder). Still open:

- **The motor on the 48.1 : 1 train:** the edges, the clearances and lost steps at 170 steps/s not measured
  (tests/test015, test016; section 10); `BACKLASH_STEPS` still 0.
- **The fill's constants with real granules** (tests/test017): the averaging window, the timeouts, the margins.
- **The fill level beams:** granules, ambient light and the emitter current not measured (tests/test011).
- **The fallback feedings' stop when out of granules** (`feed_empty`, section 3.3): decided, not built.
- **Faults on the red LED** with a pattern of their own (section 9.2): not decided.
- **The setup firmware is not OTA-upgradeable:** by wire only (USB-C or PR1), as LEAKCAM; a fix to it reaches only
  boards someone plugs in.
- **The bench's test port 8094** serves the app's routes without a phone key on the LAN (sections 5.2, 8.3).
- **The BLE core wedge** (section 3.5): inherited with the chip; detected and logged, no software recovery known. A
  feeder on the cell that wedges stays silent over BLE until a power loss or EN.
- What an unused feeder (no user left) does with its schedule.
- A quiet window at night for the alarm's repeats and the beeps (sections 9.3, 11).
- The V2 board: not ordered; JB1 rated 2 A per pin against the motor's 2.86 A at most (bugs/v2.txt item 5).
- Signed OTA images, flash encryption, eFuse locks, a pairing lockout (section 8.3).

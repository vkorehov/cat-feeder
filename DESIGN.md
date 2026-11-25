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

Status (2026-11-25): version 1 boards hand-soldered, version 2 (all SMD, JLCPCB) laid out. The setup firmware, the
placeholder main firmware, the server and the app are copied and adapted; none of them has run on a feeder yet, and
the server is not deployed. Where code was checked this file says "built"; "decided, not built yet" marks a decision
with no code behind it so far. The feeding firmware itself does not exist yet (section 12).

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
- **State, not events.** Every protocol keeps readable state and reconciles by reading it again (BLE STATUS by
  attempt id, the server's lists, the app's screens), so a lost message only costs a re-read.

## 2. Hardware and architecture

```
 USB-C 1 ---- VBUS ---> BQ24072 charger ---> 604050 Li-ion cell (JB1, own 10 k NTC on TS)
   |  D+/D-                  | OUT                       | BAT -> 1 M / 1 M -> BAT_SENSE (IO12, ADC)
   |                         v                           |
   |                   TPS63802 -> 3V3_SLEEP (always on) |
   v                         |
 +----------------------------------------------------+       MT3608 boost 9.4 V (VMOT) -> DRV8833 -> NEMA 16 stepper (J5)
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
| Power | BQ24072 charger (U1, the RGT variant: LEAKCAM bug-001, the T variant never charged), TPS63802 3V3_SLEEP, 604050 cell (6 x 40 x 50 mm, 3-wire with its own 10 k NTC on TS: V2 JB1.3; on the version 1 board JB1 is 2-pin GND / BAT and the NTC goes to the separate 2-pin JT, JT.1 = TS) | As LEAKCAM; a 2-wire cell does not charge (TS open) |
| Motor | NEMA 16 stepper (16HS2405L20) through a DRV8833 (no current regulation) from an MT3608 boost at 9.4 V. One winding draws 1.1-1.4 A from the cell, both 2.2-2.7 A, and the charger's battery path trips above ~2 A (TODO.txt "Firmware notes", 2026-11-20); the feed speed uses both windings (section 10) | The cell alone is too low for the stepper's torque |
| Home position | DRV5032 Hall switch (U2) under a magnet in the stop arm: low while the discs are both closed; the other positions by step count | One cheap sensor; the end stops are mechanical ribs |
| Fill level | Four IR beams across the dosing chamber at 20/40/60/80 % of a serving: IR26-21C emitters switched together by LEVEL_ON (Q5), PT26-21C phototransistors on four ADC pins (beam free = low, blocked = high) | electronics/README.md "Chamber fill" |
| Vibration motor | Q6 switch with a flyback diode, IO30 | Shakes granules loose |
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
| Runs while | no network stored, the main firmware sent it back (section 3.3), or no main firmware in slot 0 | the normal run: the feeding (to come) and the check-ins |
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
  and the mTLS identity once (host.mk: tools/provision_pin.py, tools/provision_tls.py; decided, the two tools are not in
  the repository yet).
- **One product version for both images** (from LEAKCAM, user 2026-11-02): firmware/VERSION (0.1) plus git describe;
  each image carries `feeder-build <image> <version>` (`setup` or `main`), printed at boot and by `slot`; the server
  reads the main firmware's version from that tag (section 4).
- Shared by both images: the settings in easyflash (credentials, PIN, TLS identity, `setup_why`, `main_ver`,
  `main_sha`, `main_broken`), the records in HBN RAM (crash record, metrics, wall clock, event log: `.hbn_noinit.*`
  sections sorted by name, so both firmwares put each at the same address; lost only with the battery), the
  watchdog and `isp`.

### 3.3 Switching

- **Main -> setup** (main firmware, built in the placeholder): `setup_why` stored for the setup firmware, then the
  switch, on:
  - no network stored;
  - `410 Gone` to its check-in: the board's last phone left (`unused`, section 6.3);
  - an OTA offer in its check-in answer (`ota`, section 4);
  - the **boot guard**: three starts in a row without a successful check-in (`guard`; the count `main_starts` in
    flash survives every kind of reset and is cleared by a check-in the server answered). So a main firmware that
    hangs, crashes or cannot reach the server at its start cannot strand the board (feeder, 2026-11-25).
  - **Server lost: three failed server contacts in a row -> setup** (reason `lost`; user 2026-11-25: "switch to setup
    and back, same design as with leakcam, if cannot reach server 3 times"; a contact = a check-in or a feeding
    report; LEAKCAM DESIGN.md 5.3.1). **Not built yet** in the placeholder, which keeps trying. tests/test119.
- **Setup -> main** (setup firmware, switch_to_main.c, built): with a network stored the setup firmware checks in
  itself (unlike LEAKCAM's, which had no check-in of its own) at its start, after new credentials (once the phone has
  left), on a USB plug, and again while it stays (every `checkin` s from the server on USB power, 60 s until it gave
  one; on the cell at the fallback feeding below). Then:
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
  - **until out of granules:** a fallback feeding whose fill level reads empty (before or after) is the last: the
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
  00000000000N` (1 service, 2 SSID, 3 passphrase, 4 commit, 5 STATUS; feeder 2026-11-25, so the two apps never see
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
  bit 1 USB power) and the battery in 20 mV steps (0xFF none: always none until BAT_SENSE is read, section 7).
- **No other BLE features:** no shell, no OAD, no status beyond STATUS.

### 3.4a Setup over the USB cable, as LEAKCAM (user, 2026-11-25: "same design on provisioning over USB as with LEAKCAM")

LEAKCAM DESIGN.md 5.3.4 and tests/test113: the phone (USB host, OTG) on the board's USB-C 1 by a USB-C cable sets up
the board with no Bluetooth; USB first, then BLE, then (for a set-up board's network) the server. The feeder keeps the
whole design; only the path is shorter: **USB-C 1 is the BL616's own USB**, so the setup firmware itself is the
phone's USB device (LEAKCAM: the K230's USB device relaying lines to the BL616 over the link UART). The app side is
built (2026-11-25: android/UsbLink.kt opens CDC port 1 of ffff:fee0, interfaces 2/3); the firmware side is
firmware/bl616_common/usb_console2.c, setup_port.c and firmware/bl616_setup/usb_setup.c. Not run yet.
- **Its own CDC port, never the console** (LEAKCAM's rule: no credentials on a console): the setup firmware's USB
  device is a composite of two CDC ACM ports, port 0 the shell (as now), port 1 the setup lines. USB ID ffff:fee0
  (the feeder's own, `tools/99-feeder.rules`; the app's USB filter matches it), serial number = the device ID.
- **The lines, LEAKCAM's** (its usb_setup.c, the BLE provisioning's operations without the GATT): `ID` ->
  `ID <id> <stored> <mV> <usb> setup|main`, `PIN <6 digits>` (the same PIN as BLE, from the server, wrong -> refused),
  `SSID <hex>`, `PSK <hex>`, `COMMIT <1|2> <attempt>` (1 check, 2 store unchecked), `STATUS <state> <detail>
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
at ~2.4 V; the BL616's brown-out reset (2.40 V, enabled by the SDK's startup) keeps the chip from running erratically
on the way down; the next USB plug recharges it. That the bought 604050 has a protection board is assumed as on
LEAKCAM's cell, to be confirmed on the cell. A battery-low rule of the feeder's own (stop feeding, tell the user) comes
with the BAT_SENSE reading (section 7).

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
- **The main firmware, offered one:** stores `setup_why=ota` and switches to slot 1 (built in the placeholder).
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

- On the Raspberry Pi 192.168.1.159 (systemd unit `feeder-server`, `server/deploy.sh`), Go, standard library only.
  **Boards on mTLS port 8444, the app on plain HTTP port 8093** (LAN), clear of the LEAKCAM server's 8090-8092 and
  8443 on the same Pi. Not deployed yet (2026-11-25).
- **The server is the one source of truth; clients are views** (from LEAKCAM, user 2026-11-04): users, their boards and
  every state live on the server; the app keeps no list of its own and reads `GET /v1/phones/<phone>/devices`.
- Kept in memory: presence, intervals, Wi-Fi changes, open alarms (a restart forgets them; the boards check in again).
  On disk: the users, the crash records, every check-in's metrics and every feeding report (one JSON line each), the
  schedules, the phones' FCM tokens.
- Not in the feeder's server: LEAKCAM's leak check, pictures, video, focus, thresholds, the change net and judge, the
  K230 image, and **no wake route** (feeder, 2026-11-25; LEAKCAM dropped its own on 2026-11-07). Push alerts come back
  for the failed-feeding alarm (section 11; built in the server 2026-11-25, server/fcm.go).

### 5.2 mTLS for the boards, plain HTTP for the app (from LEAKCAM, user 2026-11-10; feeder 2026-11-25)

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
- **The app on plain HTTP 8093**, as LEAKCAM's app on its plain port (decided 2026-11-25): LAN only; the app's network
  security config allows cleartext only to 192.168.1.159 and 127.0.0.1. Its TLS is open (section 12).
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
- The feeding schedule will need this clock (section 11).

## 6. The check-in

### 6.1 What it carries (from LEAKCAM DESIGN.md 5.3.10, user 2026-11-06)

`POST /v1/poll?id=<id>` over mTLS with a form: **every metric the board can give**. Built (api.c, metrics.c):

| Key | What |
|---|---|
| `ssid`, `setup` or `main`, `main` | the network, the running image and its version, the version slot 0 holds (`none` without one) |
| `chg` | USB power (BQ24072 PGOOD) |
| `tdie`, `vdd` | the BL616's die (0.1 C) and its supply (mV) |
| `up`, `boots`, `rst`, `crash` | uptime of this firmware, boots since the battery, the reset cause, the crash record's count |
| `free`, `minfree`, `blocks` | the heap: free, lowest since boot, live allocations |
| `rssi`, `ch`, `scan`, `join`, `dhcp`, `fails` | this check-in's access point, the time of each step (ms), failed check-ins before it |
| `sw`, `usbw` | since the last good check-in: firmware switches, USB plug wakes |
| `wchg` | the result of a remote Wi-Fi change (section 6.2), only after one |

- Sensors are read before the radio starts (metrics_sample()). Counters live in HBN RAM, start again after a check-in
  the server answered, and keep counting through a failed one.
- `bat` (the battery, mV) and `hbnw` (HBN wakes) are keys the server already takes; the board sends them once the
  battery reading and the main firmware's sleep exist (decided, not built yet). The feeding firmware adds its own
  (fill level, feeds done, stalls): decided with it.
- The server keeps the last check-in's metrics in `GET /v1/devices/{id}` and appends every check-in to `FEEDER_METRICS`.
  Unknown keys are dropped.

### 6.2 Intervals and the answer (from LEAKCAM DESIGN.md 5.3.12, user 2026-11-07)

- **The server drives the check-in interval:** every answer carries `"checkin":<s>` (5 s - 1 h; the server's default
  `FEEDER_CHECKIN_S` 3600, the bench deploy 60), per device through `PUT /v1/devices/<id>/intervals`. The board keeps it
  in HBN RAM across resets and firmware switches (built in both firmwares). The placeholder main firmware starts at
  60 s until it has one; the setup firmware uses it on USB power and 6 h on the cell.
- **Offline** at the server after three of the board's intervals missed.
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
  LEAKCAM: the charger runs the system from USB, staying awake costs the cell nothing). tests/test122. **Not built
  yet** (the placeholder stays awake). LEAKCAM's budget (24
  check-ins a day at ~0.036 mAh each) is a guide; the feeder's own budget comes with the stepper's measured draw.

### 6.3 A board nobody uses (from LEAKCAM DESIGN.md 5.3.5, user 2026-11-04 / 2026-11-07)

- A phone becomes a user of a board when the server issues it the board's pairing PIN (every setup asks for it). The
  app's Delete removes this phone only (`DELETE /v1/devices/<id>/phones/<phone>`); someone else may still use it.
- **No user left:** the server answers the board's check-in `410 Gone`, and the main firmware switches to the setup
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
  crash before the old one was sent overwrites it (the count tells how many were lost). The server side is built; the
  board's sending (api.c has the request) has no caller yet: **decided, not built yet.**
- Every allocation failure is fatal (from LEAKCAM, user 2026-11-19): one FATAL line, the record, the reset.

## 7. The battery level on every channel (from LEAKCAM DESIGN.md 5.3.9, user 2026-11-06; feeder BAT_SENSE)

- **Measured by the BL616 itself** on BAT_SENSE (IO12): the cell through a 1 M / 1 M divider with 100 nF (LEAKCAM had
  no BL616 battery input; its K230 measured). The divider is always on: ~2 uA from the cell at 4 V.
- Decided as on LEAKCAM, **not built yet** (ble_pairing.c sends 0xFF, the check-in has no `bat`): read before the radio
  or the motor starts, kept in HBN RAM, reported on every channel:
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
- A battery-low rule (no feeding below a voltage the stepper still turns at, tell the user) comes with the reading
  (section 12).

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
- The server side and the app are built (after a failed change the server answers `checkin` of at most 300 s for 24 h,
  so a new attempt reaches the board sooner); **the board's side is decided, not built yet** in the feeder firmwares.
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
- **Gaps:** the PIN route and every app route are open to anyone on the LAN until the server authenticates the app; a
  6-digit PIN resists only online guessing (one pairing attempt per connection, no lockout yet); anyone holding the
  server's pairing key derives every PIN; the remote Wi-Fi change passes the passphrase through the server; OTA images
  are checked by SHA-256 only, not signed; the release build's shell commands are not decided.

## 9. The phone app and the board's indicators

### 9.1 The app (from LEAKCAM DESIGN.md 5.3.4 / 5.3.20, user 2026-11-04 .. 2026-11-13; android/APP.txt)

- **Screens:** Feeders (this phone's boards as the server sees them; Change Wi-Fi, and Delete behind the three dots;
  the status text always names the next check-in in the phone's time zone; the pending list under it); Feeder setup
  (new boards only, over BLE, the nearest new one offered); Change Wi-Fi (through the server).
  **Schedule** (user, 2026-11-25; section 11): the four feeding times of the picked feeder, default 07:00 / 12:00 /
  17:00 / 22:00, each with an on/off switch, Save. Built in the app (2026-11-25, android/APP.txt 6; JSON
  `{"times":[{"at","on"} x4],"zone"}`); not run on a phone yet (tests/test123).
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
- **Notifications** (built in the app 2026-11-25, android/APP.txt 7; not run yet: tests/test125, test127): the
  failed-feeding alarm (section 11) brings back LEAKCAM's push and full-screen alert (FeedAlarm, AlertActivity, the
  alarm panel with Feed again / All clear); `offline` / `online` are normal notifications. The push needs the Firebase
  project's google-services.json, not made yet. A failed Wi-Fi change still shows only as the board keeping its old
  network.

### 9.2 The red LED: blinking = out of granules (user, 2026-11-25)

- **The red LED D10 (IO21) blinking means the feeder is out of granules:** the fill level sensors say the hopper /
  dosing chamber is empty. It is the main firmware's signal (the feeding firmware's, to come).
- The placeholder main firmware already blinks it at 1 Hz, but only as a sign of life until the feeding firmware
  exists (built); the setup firmware keeps it off.
- **Two rhythms, the LED and the buzzer alike** (user, 2026-11-25: "if end of granules also a different rhythm,
  buzzer and blinking LED: fast blinking on failed and slow blinking on empty granules"):

  | State | Red LED D10 | Buzzer BZ1 (every 5 min, section 11) |
  |---|---|---|
  | **failed feeding** (`stall`, `home`, `nofood`, `battery`, `noreport`) | **fast**: 100 ms on / 150 ms off (4 Hz) | 3 x 200 ms short beeps |
  | **out of granules** (`empty`) | **slow**: 200 ms on / 1800 ms off (0.5 Hz) | 1 x 800 ms long beep |

  Failed wins when both hold. On USB power the LED blinks all the time; on the cell the board sleeps in HBN between
  events (the LED pin is not held in HBN), so the LED blinks in a 10 s burst at each 5 min beep wake (decided here to
  keep the sleep current, section 6.2; to confirm). Both stop when the state ends (section 11). tests/test004 (the LED),
  test005 (the buzzer), test126 (both rhythms in the product flow).
- **Faults show on the red LED too** (user, 2026-11-25), e.g. a stall the firmware gives up on (TODO.txt "SAFETY"),
  with a pattern of their own, not yet decided. This replaces the earlier rule "red D10 = faults only" (2026-11-17).
- The yellow D1 is the charger's (on while charging, no firmware).

## 10. Motor and homing (main firmware; user, 2026-11-25)

The rules for every stepper move of the feeding firmware. Decided, not built yet (the placeholder main firmware never
drives the motor; both firmwares park its pins, section 2).

- **Every move ramps up and ramps down:** no move starts or stops at speed, homing, short back-offs and stall recovery
  included. A trapezoid from 20 steps/s up to 184 steps/s and back down; a move too short to reach 184 steps/s is a
  triangle. On the bench the ramp ran at 600 steps/s^2 (tools/motor_bench.py `--accel 600`; the script's default is
  300); the firmware's value is set by the tests.
- **The speed: 184 full steps/s, both windings on** (user, 2026-11-24: chosen by ear on the version 1 30 : 1 gear train,
  tried 80-280, tools/motor_bench.py `FEED_RATE`), homing too. Open: both windings draw 2.2-2.7 A, above the charger's
  ~2 A battery path (section 2), so a move on the cell must be checked against it.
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
- **The Hall lag:** the DRV5032FA samples only every 50 ms (20 Hz), so at 184 steps/s an edge is seen up to ~9 steps
  late. Homing from one direction only keeps that lag the same every time; tests/test015 measures its spread.
- **Clearance from home:** the number of steps that always moves the magnet off the sensor from home (with headroom) is
  measured by tests/test015 and kept as a constant (`HOME_CLEAR_STEPS`).
- **Backlash: hardcoded, applied on every direction change** (user, 2026-11-25). The gear train's play
  (`BACKLASH_STEPS`) is found once by tests/test016 and written into the firmware as a constant; every move whose
  direction differs from the previous move's gets `BACKLASH_STEPS` added (inside the same ramped move), so the discs reach
  the commanded angle (the open positions, the return to home) whichever way the motor last turned. The firmware keeps
  the last direction with the position. Re-measured by test016 after a gear change or reprint, and the constant
  updated.
- **Backlash found on the very edge of the Hall sensor** (user, 2026-11-25: "use the very edge of the Hall sensor to
  detect motion", no hands): parked where the sensor has just switched, single steps back until it switches again
  (tests/test016). That count is the backlash plus the sensor's hysteresis in steps (h, the magnet-sensor geometry:
  constant); h is removed once with one visual reading (test016 part B), after which the board can repeat the edge
  measurement by itself to follow wear.
- tests/test015 (homing) and tests/test016 (backlash) are written, not run (2026-11-25).

## 11. Feeding, driven by the server (user, 2026-11-25)

User: "same design as with leakcam, but server will drive next checkin i.e. feeding, server controls feeding after
checkin, successful feeding calls API again, failed feeding calls also API always, failed feeding produces alarm on
phone, same as with leaks". The pattern is LEAKCAM's leak check (LEAKCAM DESIGN.md 5.3.12, 5.3.13, 5.3.23, 5.3.30):
the board acts, always reports to the server, and the server's answer decides what comes next. **The server's side is
built** (2026-11-25, server/feed.go, its Go tests; not deployed); the firmware's and the app's are not yet.

- **The schedule: four feedings a day, set on one app screen** (user, 2026-11-25: "one screen to configure feeding
  schedule, just 4 times to be set during day, with no night feeding: first feeding 7 AM, then in 5 h, then in 5 h,
  then in 5 h"). Default **07:00, 12:00, 17:00, 22:00** in the phone's local time, nothing between 22:00 and 07:00.
  The screen (Feeders -> the board -> Schedule) shows the four times, each changed with the phone's time picker and
  each with an on/off switch (a slider; user, 2026-11-25: "times can be disabled, with slider"): a time switched off
  keeps its value but is not fed. Then Save; nothing else (no servings, no days). All four off = no scheduled feeding
  (the server answers `"feed":-1`; the 7 h fallback of section 3.3 is only for a lost server). The app writes the default schedule when a setup is Done, so a new feeder
  feeds from its first day. Kept on the server as four local times **with the phone's time zone** (an IANA name such
  as Europe/Riga), so 07:00 stays 07:00 across summer time; the server works out each next feeding in that zone (the
  board knows only seconds to the next one). This keeps a zone for the schedule alone, against LEAKCAM's "no time zone
  kept" (user 2026-11-20, which was about the device list): decided here, to confirm. One serving per feeding.
- **One serving, the feeding cycle** (user, 2026-11-25: "first we need to home first, then open until the sensor
  sees half the chamber, then close it back and move all the way until the chamber is empty (IR beams open); the
  vibration motor on during the opening and during the emptying"). Every move ramped, 184 steps/s (section 10):
  1. **Home** (section 10: the last approach seals the upper valve). Home not found -> failure `home`.
  2. **Fill:** the vibration motor on (VIBRATOR_ON, IO30), the upper (hopper-side) disc opened towards the upper-open
     end while the fill level is read (LEVEL_ON on, the four beams 20 / 40 / 60 / 80 % of the serving; a beam blocked
     reads high). It stops as soon as the chamber is **half full**: the beam `FILL_STOP_BEAM` blocked (default the
     40 % beam, LEVEL1 (LEVEL0 is the lowest beam, 20 %; LEVEL3 the highest, 80 %: found on V1, 2026-11-25); granules still fall while the disc closes, so the stop beam is set by tests/test017 for a
     chamber about half full at the end). Fully open (1584 steps) with the stop beam not blocked after
     `FILL_TIMEOUT_MS` -> the hopper is empty: failure `empty` (the red LED blinks, section 9.2).
  3. **Close:** back to home (the upper valve sealed), vibration off. The fill level read again (`fill_before` of the
     report).
  4. **Empty:** the vibration motor on, the lower disc opened **all the way** (the lower-open end, 1584 steps), held
     there until all four beams are open (the light through: the chamber empty) + `EMPTY_MARGIN_MS`, vibration off.
     Not empty after `EMPTY_TIMEOUT_MS` -> failure `nofood` (granules stuck).
  5. **Back home** (sealing direction last), LEVEL_ON off, the motor off (no holding current). The fill level read
     (`fill_after`, all beams open), then the report (`POST .../feed`).
  Any move whose Hall check fails (home not at the expected count +- the spread) -> stop, ramped back off, a few
  retries, then failure `stall` (TODO.txt SAFETY). The constants (`FILL_STOP_BEAM`, the timeouts, the margin) are
  firmware constants set by tests/test017; the beams and their levels by tests/test011.
- **The server drives the feeding.** Every check-in answer says when the next feeding is (`"feed":<s>`, seconds from
  now, or -1: none planned) and how much (`"servings":1`, 0 when none), besides the next check-in (`"checkin"`). The
  schedule (four times, each on or off, and the zone) lives on the server per device; the board keeps no schedule of its own, only the next
  feeding it was told. The board's next wake is whichever comes first, the check-in or the feeding.
- **Every feeding ends with an API call, success or failure** (user, as LEAKCAM's leak check reports every check):
  `POST /v1/devices/{id}/feed` over mTLS with the result (`ok` or the failure: `stall`, `home` (home not found after a
  feed), `empty` (the fill level says no food), `battery` (too low to run the motor), `nofood` (the chamber did not
  empty: nothing dropped)), the servings done, the step counts and the fill level before and after. Its answer is a
  check-in answer: the next feeding and the next check-in. So a successful feeding calls the API again at once, and the
  server's answer sets what follows.
- **A failed feeding is an alarm on the phone, the same as a leak** (LEAKCAM DESIGN.md 5.3.13): the server sends a
  high-priority push (Firebase) at once, the app shows a full-screen alert over the lock screen with an alarm sound
  that repeats until acknowledged, vibration, through silent mode and Do Not Disturb (the channel's DND bypass as
  LEAKCAM's `leak_alarm_dnd`). "I see it" stops the alarm and opens the app on that feeder: which feeder, when, what
  failed. The app offers **Feed again** (the server answers the next check-in with `"feed":0`) and **All clear**.
  This brings back what the feeder's copy of the app and server left out on 2026-11-25 (push, the alert screen and
  sound); out of granules is an alarm too (`empty`), besides the red LED blinking (section 9.2).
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
  DESIGN.md 5.3.6); they are sent at the next API contact. After three failed contacts the board goes to setup and
  from then feeds one serving every 7 h (the fallback feeding, section 3.3) until out of granules or the server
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
    nothing: a server restart re-arms them from the devices' next check-in (as the open alarms, in memory). Built in
    the server 2026-11-25 (server/watch.go, checked every 30 s; Go tests).
- **Safety stays on the board:** the stall detection (Hall not reached at the expected step count -> stop, ramped back
  off, a few retries, then the failure; no holding current when idle; TODO.txt "SAFETY") never waits for the server.

## 12. Open

- **The feeding firmware itself:** the stepper moves (section 10: ramps, speed, homing; stall detection with back-off
  and a few retries, no holding current when idle: TODO.txt "Firmware notes" and "SAFETY"), the vibration motor, the
  beeper, all in the main firmware.
- **Feeding driven by the server** (section 11): built in the server (2026-11-25); the board's side (`feed` from the
  answers, `POST .../feed`, the offline records), the schedule screen, push + the alert screen back in the app; HBN sleep between feeds and check-ins.
- **Fill level -> the red LED:** reading the four beams (LEVEL_ON, LEVEL0..3), the light budget not yet measured on a
  printed seat; an empty reading blinks D10 (section 9.2) and goes to the server with the check-in.
- **The battery reading on BAT_SENSE (IO12)**, which LEAKCAM lacked: the reading, its reporting (section 7) and a
  battery-low rule.
- **Presence lost in the main firmware** (three failed check-ins -> setup), the board's side of the remote Wi-Fi change
  and the crash record's sending: decided, not built yet.
- **The setup firmware is not OTA-upgradeable:** by wire only (USB-C or PR1), as LEAKCAM; a fix to it reaches only
  boards someone plugs in.
- **The app over TLS:** the app's routes are plain HTTP on the LAN with no authentication; the server cannot leave the
  LAN before that.
- **The BLE core wedge** (section 3.5): inherited with the chip; detected and logged, no software recovery known. A
  feeder on the cell that wedges stays silent over BLE until a power loss or EN.
- What an unused feeder (no user left) does with its schedule.
- Signed OTA images, flash encryption, eFuse locks, a pairing lockout (section 8.3).
- tests/: the setup, presence, slot, OTA, crash and clock tests copied from LEAKCAM keep LEAKCAM's numbers; not in the
  repository yet (2026-11-25).

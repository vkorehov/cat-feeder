# bug-002: rare crashes where the processor ran an instruction that is not the one in the firmware file

Status: **open (found 2026-12-22, recorded 2026-12-27). Cause not proven.** Each time the board restarted by itself
and no feeding was missed.

## Problem

The BL616 stops on an illegal-instruction exception in code that is correct in the firmware file: the instruction it
reports (mtval) differs from the word at that address (mepc) in the flashed image by 1 to 3 bits. The code runs
straight from the flash chip, so the word reached the processor wrong. Both V1 boards show it, in different places
each time, at start and after hours of running.

## Evidence (server's crashes.jsonl; compare with `compare_flash.py`, times UTC)

| When | Board | Build | Task, running for | Where | Ran | File holds | Bits | Battery, USB, chip |
|---|---|---|---|---|---|---|---|---|
| 12-03 19:54 | 7C3E8262BA4F (feeder) | setup 0.1+gdbb6bc5-dirty-202612030617 | IDLE, 0.0 s | txl_cntrl_init+0x15c | 0xd127f7b3 | 0x0127f7b3 | 3 | 4189 mV, on USB, 25.6 C |
| 12-22 00:46 | 7C3E8262B1E9 (bench) | main 0.1+gb7c4fa6-dirty-202612202014 | wifi fw, 0.7 s | rf_pri_txcal_w2reg+0x47c | 0x41056533 | 0x01056533 | 1 | 4033 mV, on battery, 18.7 C |
| 12-25 11:21 | 7C3E8262BA4F (feeder) | main 0.1+gb7c4fa6-dirty-202612202020 | wifi fw, 54876 s (15.2 h) | macif_rx_desc_upload+0x7a | 0x0089b6a3 | 0x0089a223 | 3 | 4178 mV, on USB, 34.0 C |

- The bench board's build (…2014) has no kept ELF: its row is read against the feeder's ELF (…2020), the same commit
  built 6 minutes later. The function and the 1-bit difference fit, but it is not that build's own file.
- 12-25: backtrace macif_rx_desc_upload <- net_buf_tx_info <- rxl_dma_evt <- ke_evt_schedule <- wifi_main (a received
  frame). The feeder had started 15.2 h before (the flat-battery restart of 12-24 22:07 Riga), was on USB the whole
  time and does not sleep there (`hbnw` 0). The 13:00 Riga feeding was served 21 minutes before, the 17:00 one after.
- Same bench board, same build, same two days, cause not shown by the record (may be the same thing reaching data or
  an address, not proven): 12-21 00:58 load address misaligned in ke_evt_schedule+0x3c (mtval 0x59), 1.0 s after
  start; 12-21 22:33 load access fault in tcp_input+0x37a (mtval 0x7e3ad18c), 1.5 s after start.
- Rate when found (2026-12-22): 3 crashes in about 1996 wakes on the bench board, none in 3208 wakes on the feeder
  with the same commit; the feeder's 12-25 crash came later.
- **Not this bug:** 12-07 05:00, feeder, `pwm_drive+0xa`, mtval 0xf622 = the file's own instruction (an FPU store run
  with the FPU off). Fixed in 12efde3; tests/test017-feeding-cycle/HISTORY.md.

## Suspected cause (not proven)

1. **Flash read timing.** Both firmwares use the SDK's fast flash clock (bouffalo_sdk bsp/board/bl616dk/board.c:
   `board_set_flash_80m()` unless `CONFIG_BOARD_FLASH_LOW_SPEED`), with a read delay picked from a table at every
   start (board_flash_psram.c). A margin too small would give rare wrong bits anywhere in the code, at any time.
2. **A dip of the 3.3 V supply.** Weakened by 12-25: a full battery (4178 mV) on USB, `vdd` 3340 mV at the check-ins
   round it, no motor running. The reading is once a minute, so a short dip would not show.
3. Not looked at: the flash chip itself, the processor's instruction cache.

A weak battery is ruled out as the only cause (12-03 and 12-25 on USB at 4.18 V).

## Measurements to take

1. A bench build of the main firmware with `CONFIG_BOARD_FLASH_LOW_SPEED=y` on 7C3E8262B1E9, left to wake as before
   (about 2000 wakes, the count that gave 3 crashes): none = cause 1 very likely. Read `flash` on its console first,
   to record the clock and delay the fast build picked on this board.
2. Keep the ELF of every bench build (`make flash` does; the …2014 build's is missing), so a record is read against
   its own file.
3. If the slow clock still crashes: the 3.3 V at the BL616 on the scope during a Wi-Fi start (cause 2).

## Fixes

None yet. Not to be tried on the feeder before the bench run (memory rule: no tests on the prod feeder). The crash
recorder and the restart already keep a crash from costing a feeding, as long as it does not fall inside one.

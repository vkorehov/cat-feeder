# test017-feeding-cycle: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

- 2026-11-26, board 7C3E8262BA4F (V1), feeder assembled, USB power + the cell, first cycles for the user's video.
  MOTOR_FEED_STEPS provisional 1440 (the + rib ~1486 from home, test015 HISTORY).
  - `feed` (firmware ...0741): `feed: home`, home at -7, `feed: vibration on`, then the board reset (USB
    re-enumerated, boots 12, rst=01 where every earlier boot shows 30 / 00 / 75, no crash record). Nothing moved.
  - `feed novib`: home at 0, fill move -1440, the 40 % beam never blocked in 20 s, `feed: close`, `feed: empty,
    servings 0`, 40.3 s; no reset. All four beams free after. Whether granules were in the hopper: not confirmed.
  - The reset not reproduced by hand: `vib pulse 2000`; `vib on` + `level`; `vib on` + `motor move 300`; `vib on` +
    `level on` + `motor move -1440` (8126 ms) and back: boots stayed 12. `bat` 4197 -> 4058 mV during vibration + motor
    (the cell helping the USB supply), 3V3 3342-3344 mV after each.
  - User: "no need in vibration motor for now, disable it", "it is vibrating pretty ok by stepper alone":
    FEED_VIBRATION 0 in feed.c (firmware ...0750).
- 2026-11-26 (no run: the board not on USB): the cycle changed for speed and a quick close (user: "feeding cycle
  should happen faster, and should quickly close as level1 sensor is tripped, so no granules create big friction",
  "limited by sensor, with timeout only in case no granules"): the stop beam alone read fast at every 20 ms poll of the
  opening move; returns by the step count with the Hall edge checked at its count
  (HOME_EDGE_IN -358, HOME_EDGE_BACK +192, +-40; 200 steps past home from the lower-open side). Expected for a serving:
  ~40 s of moves instead of ~60 (the homing at the start stays, user: "better home at start"; the homing inside each
  return gone, the return from the lower-open side 4 s shorter).
  Compiled only. To check first on the feeder: the edge counts with granules, the 200-step overshoot against the
  upper disc's first opening (no granules may fall), the fast read's levels.

## Obstacles

- 2026-12-07: **the board crashed and reset in the 05:00 UTC feeding (seq 142, report `reset`, no serving given)**,
  on USB power with Wi-Fi up, firmware 57201bc. Crash record: `exception in task 'wifi fw'`, mcause 2 (illegal
  instruction), mepc `pwm_drive()` motor.c:261, mtval 0xf622 = `fsw fs0`, the function's first FPU instruction, run
  in the step interrupt. Cause: the step interrupt computes in floating point; the FreeRTOS port neither turns the
  FPU on for an interrupt nor keeps its registers across one, and the interrupted code ran with the FPU off (mstatus
  FS 0). Fix: `step_isr()` turns the FPU on, saves all its registers and fcsr, does the work (`step_work()`) and
  restores all (motor.c). Open: which code leaves the Wi-Fi task with FS 0 (the port starts every task with FS
  clean; three feedings before on the same build and power did not hit it), and the case forced on the bench (a
  task with FS 0 spinning during a move): the mounted feeder has no console.
- 2026-11-26: **the board reset when the first `feed` switched the vibration on** (rst=01, no crash record: taken
  as a supply dip, not proven; no scope). Not reproduced in four tries by hand with the same loads. Open: what differs
  in `feed` (the emitters held on, the beam reads every 20 ms during the move, the homing just before), a brown-out
  on VBAT or 3V3 at the vibration motor's start (its inrush; C on IO30's switch), rst=01's meaning in bl616_glb.h.
  The vibration is off in the serving meanwhile (user).
- 2026-11-26: the console showed nothing for 150 s after the reset (the port's descriptor stayed open on the gone
  device, no error): the runner must watch `boots` / the port, not only wait for the result line.
- 2026-11-26 evening, `feed sim` on the feeder (no granules; the beams from the simulated chamber, 50 %/s):
  - Upper disc opening 1440 -> 1700 steps (user: at 1440 "about 50% open"; - rib ~1750, test015 HISTORY), lower disc
    stays 1440 (user: "already fully open" by +1460). Travel limits -1720 / +1460 hardcoded in motor.h and checked on
    the feeder: `motor goto -1800` and `motor goto 1600` were cut (`motor: limit, to -1720 instead of -1800`).
  - No homing at the end (user: the return past home opened the upper disc again and new granules fall): `feed: rest`,
    straight to the rest position by the count. Two cycles in a row: `ok`, fill stopped at -1220 both times (the
    simulated 40 % beam, after 6.9 s / 9.0 s), empty after 8.1-8.2 s, 40.4 s (full homing first) and 34.5 s (short
    homing, `home (short) at 386` against the count's 388), home err -7 / 2, bat min 3889 / 3862 mV on USB power.
  - Obstacles: (1) `make usb` hung at "waiting for BL616 ROM": the VM's xHCI hub errors (hub_ext_port_status), cleared
    by the controller reset. (2) `motor goto` set the position to the asked value also when the move was cut at a
    limit: the next move then went ~80 steps past the + limit (to ~+1540; the homing after it found 1532, ~8 steps
    lost: the + rib is near +1530). Fixed: the count stays the steps made. (3) Two `feed sim` commands right after a
    flash gave no console output for 120 s each with the shaft still at home afterwards; the third ran normally.
    Not explained.
- 2026-11-26 23:14-23:17: three more `feed sim` cycles in a row after ~13 min of motor tests: `ok` 3 of 3, fill stopped
  at -1220 / -1218 / -1221, empty after 8.1 s each, 40.3 s (full homing) then 34.5 and 34.4 s (short homing at 388,
  389 against the count's 388), home err 3 / -7 / 7, bat min 3801-3805 mV (USB power). Heap free 244800 -> 244812, no
  crash record.
- 2026-11-27 08:43-08:45, main 0.1+gc049ebf-dirty-202611270638 (ramp 40 -> 184 at 300 steps/s^2, rest position 413,
  the battery logged per move), `feed sim` x 3, USB power: **`ok` 3 of 3**, 35.6-35.7 s each, the short homing at
  414-415 (count 413), fill stopped at -1244 .. -1246 (the simulated 40 % beam, 9.5 s), empty after 8.3 s, home err
  -2 / 4 / 7, bat min 3765 / 3569 / 3724 mV (the return move's own record: lowest 3612-3772 mV), heap free 244752
  before and after, no crash record. User 2026-11-27: the real serving with granules "at very end", until then the
  simulated chamber stands in for the granules (filling and emptying both come from the faked beams).
- 2026-11-27 08:40, OPEN (second time, first 2026-11-26 22:45): **the first `feed sim` right after a `make usb` gave no
  output for 120 s, the motor did not move** (the flash record of the last move unchanged, Hall as before), and the
  second write to the console failed with EIO; three short commands (`crash`, `bat`, `metrics`) had answered at 13 s
  uptime just before. No USB disconnect in the kernel log, no crash record, no reset (uptime ran on). Two minutes
  later the same command ran normally. Common to both times: within ~20 s of the boot after a flash. Not understood.
  **Found 2026-11-27 09:00 (third time, 52 s after the boot): a crash.** motor_home() read the Hall pin through a NULL
  gpio: it did not call the motor driver's init(), which every console `motor ...` command does first. So a feeding
  as the FIRST motor action after a start crashed (load fault in bflb_gpio_read <- hall_on <- motor_home <-
  feed_once), which is what the product does. "No crash record" on the board because the recorder had sent each
  record to the server at the first check-in after the restart and cleared it (three records there: 06:40:35Z,
  06:57:42Z, and 2026-11-26's); the EIO was the console's port gone in the restart. Fixed: init() in motor_home()
  and motor_return_home(). Proven: `feed sim` as the first command after a boot runs (below).
- 2026-11-27 09:03, main 0.1+gc049ebf-dirty-202611270701, **the fill in small openings** (user: opened all the way at
  once "that would fill chamber fully in real granules, which we dont want"; the first gap of the upper disc seen
  between -240 and -280 steps, at -280 "one granula can fit"; "need slower speed opening from here till led"): fast
  to -280, then 20 steps more open at a time with 500 ms after each, the 40 % beam read all the while. `feed sim` as
  the first command after the boot: `ok`, the fill stopped at **-740** after 21.1 s (23 small openings; -1244 at once
  before), the simulated level peaked at **53 %** (100 % before), beams before the emptying 3 (LEVEL0 + LEVEL1),
  empty after 8.3 s, 54.5 s in all (35.6 s before), home err -27 (inside the +-40 allowed, the largest so far: 23
  short moves), bat min 3789 mV, no crash record.

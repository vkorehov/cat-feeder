# test015-motor-homing: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

## Runs

- 2026-11-25 22:25 EET, before any run (by hand, test009 HISTORY): the magnet is seen over about +-20 degrees of
  the main shaft (~40 degrees = ~667 full steps at the retrofit's 6000 steps per disc turn; this note first said 167 steps, counted with the old 7.5 : 1 train's 1500, corrected 2026-11-26), where motor.h's placeholder
  HOME_WINDOW_STEPS is 20 (HOME_CLEAR_STEPS 60). Expect the measured window near 667 steps; the clearance must be
  set from it.

- 2026-11-26, board 7C3E8262BA4F (V1), feeder assembled (30 : 1, the wide pinion), hopper empty, USB power, main
  firmware 0.1+gb1a15e0-dirty-202611252144. Positions in steps from where the discs stood as assembled (hall on).
  - Step 1: `motor move 200` 1385 ms, hall still on, no edge; the user saw it move ("moved nice"); which disc opens
    with + is **not recorded yet**.
  - Step 2, 10 round trips (-700, +1400, -700) at 184 steps/s: every pass exactly one edge on and one off, no chatter.

    | Edge | Moving | Mean | Min .. max | Spread |
    |---|---|---|---|---|
    | off | - | -397.5 | -411 .. -388 | 23 |
    | on | + | -228.6 | -234 .. -224 | 10 |
    | off | + | +488.9 | +482 .. +497 | 15 |
    | on | - | +322.2 | +318 .. +329 | 11 |

    Window: moving + 717 steps (43.0 deg at the disc), centre +130; moving - 720 steps, centre -38. The same edge seen
    from the two directions differs by 169 (- side) and 167 (+ side) steps = 10 deg at the disc: gear play + the
    sensor's own hysteresis + the sampling lag (<= 9 steps each way), not yet separated (step 3, test016).
    Moves: 700 steps 4103 ms, 1400 steps 7908 ms. Hall on at the end, no crash record.
    `mem` after: free 245288, blocks 67 (the same as before the test: no leak over 30 moves).
  - Step 1 again (user watching): `+` turns the upper (plain) disc **further closed**: HOME_DIR = +1, as assumed.
  - motor.h set from step 2: HOME_CLEAR_STEPS 600, HOME_WINDOW_STEPS 716, new HOME_OFF_STEPS 960 (off the magnet from
    anywhere on it); firmware 0.1+gc049ebf-dirty-202611260610. `motor home` 3 times from the centre: home at -108
    (from the assembled position), +3, -2; hall on each time; 11.4-12.0 s each (960 back + the approach).
  - After the rib (Obstacles): from the lower-open rib `motor move -1300`: edge on at +1294 (expected ~1260:
    1584 - 322, so no large slip), then `motor home`: home at 185, hall on, no crash record.
  - Homing changed (motor.c): the side of home kept in flash (`motor_side`), towards home from the side kept, the blind
    search only with no side, HOME_BLIND_STEPS 1450. Firmware 0.1+gc049ebf-dirty-202611260619.
    From +1000 with a `reboot` before `motor home`: home at 1009, 15.4 s, no blind search, hall on (the case that hit
    the rib).
  - Step 5 (reduced: 5 starts x 3, each from the home before): all 15 found, hall on after each.

    | Start | Home error, steps | Time |
    |---|---|---|
    | 0 | -6, -3, -3 | 11.4 s |
    | -300 | +2, 0, +9 | 13.0 s |
    | +300 | +1, +6, -1 | 9.7-9.8 s |
    | -1000 | -7, -1, +3 | 6.1 s |
    | +1000 | +1, -4, -10 | 15.4-15.5 s |

    Error -10 .. +9 steps (0.6 deg at the disc), within the on edge's own spread (10) x 2. `mem` free 245340, blocks 66
    before and after; no crash record.
  - User during step 5: "something around motor is heavily resonating", "horrible sound", "all tied tight, so must be
    some geometry". Not yet found (Obstacles).
  - Speed by microphone (user: "can you turn on mic and hear yourself?", "try around that speed again and find less
    vibrating one"): the VM's capture device, 300 steps out and back per rate, level of the move's part of the
    recording (ambient -65 .. -67 dB): 150: -51.2, 160: -52.2, 170: -54.1, 180: -56.1, 184: -55.6, 190: -54.8,
    200: -54.8, 210: -54.3, 220: -52.9, 230: -51.9 dB; finer: 172: -55.1, 176: -55.5, 180: -55.4, 184: -55.4,
    188: -54.9, 192: -54.7, 196: -55.3 dB. 172-196 within 1 dB, louder below 170 and above 210: **184 stays**
    (user: "ok keep 184"). Two repeats at the end read -47.5 (180) and -49.8 dB (176) with 20 dB more below 300 Hz:
    another sound in the room (user).
    Again in a quiet room (ambient -68.2 dB), 172 .. 196 up and back down: 172: -58.3 / -57.7, 176: -58.3 / -57.3,
    180: -58.6 / -58.8, 184: -58.4 / -57.8, 188: -58.0 / -58.4, 192: -57.3 / -58.1, 196: -58.2 / -58.5 dB. All within
    1.5 dB and the two passes differ by up to 1 dB at one rate: no rate in this band is measurably quieter (180 lowest
    in both passes, by 0.2-0.4 dB).
  - Step 6 (swings of +-1300, not 1584, see Obstacles): the on edge moving + from -700 before 346, 346, 347; after
    10 swings (-1300, +1300, 0; 294 s) 341, 347, 344: **no steps lost**. Home after: at -4. No crash record,
    `mem` free 245284, blocks 68.
  - Step 4 (5 each way, each from a fresh home): `motor move +600`: off edge at 353, 354, 356, 357, 368, hall off at
    the end every time; `motor move -600`: off edge at 522, 523, 525, 516, 527, hall off every time. HOME_CLEAR_STEPS
    600 clears with 232 steps to spare on the + side and 73 on the - side.

- **2026-12-14, no run: the 48.1 : 1 gears fitted** (motor pinion 12 -> middle gear 77 teeth at module 1; user: "50 to 1
  gear installed"). Every constant this test gave (`HOME_*`, the ribs, the limits) is now used geared by 77 / 48 and
  the rates too (`MOTOR_RATE` 513, `HOME_REST_RATE` 160 steps/s: the same speeds at the disc), firmware `ace9d62`. Not
  measured on the new train: steps 1-6 are to run again (the first stage's play is another one).

## Obstacles

- 2026-11-26: **motor.h's placeholders are far from the hardware**: HOME_WINDOW_STEPS 20 and HOME_CLEAR_STEPS 60, the
  measured window ~720 steps; `motor home` cannot work with them (60 steps never leave the sensor). Not run until the
  constants are set from this test.
- 2026-11-26: the planned passes of step 2 (-400, +800, -400) would not have crossed both edges: run with 700 / 1400.
- 2026-11-26: the direction question of step 1 was answered "moved nice": asked again, answered on the second move.
- 2026-11-26: **`make usb` wrote the day-old image after motor.h changed, exit 0** (`usb: publish`, and publish did not
  build): main_keys printed yesterday's version, which is how it was seen. Fix: `publish: build` (host.mk).
- 2026-11-26: **the lower disc was driven against its end rib** (user: "hit limit", the run stopped by hand). Step 5 was
  started with a start position of +1000 steps (lower-open side); `motor home` there searches in + first for up to
  HOME_SEARCH_STEPS (2184) and so pushed on at the rib (~+1584) for several hundred steps. Read from the code only
  afterwards, and the user was not told the move before it ran. Step 5's results lost (the run was cut). Nothing
  reported broken. Rules since: re-home before each test (user), start positions inside +-700 until the homing
  search cannot run into a rib (to change in motor.c).
- 2026-11-26: **a strong resonance round the motor at 184 steps/s in the assembled feeder** (user: "horrible sound";
  the screws are tight). The rate was chosen by ear on 2026-11-24 with another mounting and the 4 mm pinion. Open:
  rate sweep by ear; the wide pinion's 0.5 mm to the holder plate (rubbing?); its unthinned teeth in the 48.
  Then: the user tightened everything again ("i think tighting helped", "now was quet"). Rate sweep by ear, 300 steps
  out and back at 80, 110, 140, 184, 220, 260 steps/s (3873, 2901, 2368, 1929, 1723, 1580 ms per 300): "first speed
  was better" (80). MOTOR_RATE not changed yet: a finer sweep and the user's choice first (80 steps/s makes a
  1584-step swing ~20 s instead of 8.9 s).
- 2026-11-26: `make usb` exit 2 after a verified flash: the VM's xHCI hub hung again when the board re-enumerated
  (hub_ext_port_status -32); xhci_hcd unbind / bind, then tools/main_keys.py by hand.
- 2026-11-26: **the + end rib is nearer than the feed swing**: from the rib (lower disc fully open) the on edge came
  after 1294 steps moving -, and that edge lies 192 steps from home, so the rib is ~1486 steps from home on the + side
  where MOTOR_FEED_STEPS is 1584: a feeding's emptying move would push ~100 steps against the rib. Either the home
  (the magnet's middle) is ~100 steps off the mechanism's middle, or the swing is shorter than 95 deg. To settle with
  the user's eyes on the discs (where closed really is) before any `feed`; step 6 run with +-1300 meanwhile.
- 2026-11-26 evening: **the - end rib (upper disc open) measured: ~1750 steps from home.** From home `motor goto`
  -1440, then 40 steps further per move; the user reported no lost steps up to -1720 and "lost" during the move to
  -1760. From the rib `motor move 1500`: edge on at +1392 (that edge lies 358 before home: rib at ~-1750), and the
  homing then found home at count -248 where -260 was expected (12 steps lost at the rib: -1748). Swing rib to rib
  ~3236 steps, home ~130 steps to the + side of its middle. Firmware: MOTOR_FILL_STEPS 1700, MOTOR_EMPTY_STEPS 1440.
- 2026-11-26 23:01-23:17, unattended batch on firmware 0.1+gc049ebf-dirty-202611262043 (travel limits, upper opening
  1700), USB power, hopper empty. A 45 min batch was cut to ~16 min (user: "we dont have that much time", "motor will
  overheat after 45 min"): step 3 not run, fewer repeats than the README asks.
  - Step 5, 5 starts x 5 (0, +-300, +-1000): home found 25 of 25, error -9 .. +5 steps, Hall on after each; 6.1 s
    (from -1000), 9.8 s (+300), 11.4 s (0), 13.0 s (-300), 15.4 s (+1000).
  - Step 4: `motor move 600` from home 14 times: sensor off every time, off edge at 353-368; `motor move -600` 3
    times: off, edge at 510-528.
  - Step 6, 3 swings home -> -1700 -> +1440 -> home: the on edge from -700 at 337 before, 345 after; the homing after
    it found home 4 steps from the count. No steps lost.
  - BL616 die 33.6 -> 55 degC over the batch (the board's own sensor; the motor itself not measured); heap free
    244800 -> 244812, min free 215108 unchanged, no crash record.
- 2026-11-27 07:52: **step 3 (edges at a constant 20 steps/s) stalled the motor** (user: "hit limit", then "it was just
  stuck in the middle, not enough force, was moving too slowly?"). The fast pass before it was normal (moving -: off at
  529; moving +: on at 334, off at 1049; moving -: on at 514). `motor move -700 20` then ran flat at the ramp's start
  speed (rate = V0 = 20 steps/s: no acceleration); the count said -700, the homing after it found home after 254
  steps: ~446 steps lost, the shaft stopped part-way with no rib near. Cause as far as known: single full steps with
  50 ms between them, the printed train sticks between the jolts; at 184 steps/s it carries through. Step 3 is
  dropped (the firmware never runs at 20 steps/s; the README said "only to understand the lag"). Open: every ramp
  starts at 20 steps/s for its first steps; a higher start speed under load with granules is not tried.
- 2026-11-27 08:05-08:10, the ramp's start speed tried (user: "try 40 and 60"; `motor v0 <steps/s>`, test only), main
  0.1+gc049ebf-dirty-202611270604, hopper empty, the user listening:
  | start speed | 700 steps at that speed held constant, then a homing | 2 swings -1700 .. +1440 ramped from it, then a homing | by ear |
  |---|---|---|---|
  | 20 (the default) | 446 steps lost (stalled part-way, 07:52) | 4 steps off after 3 swings (2026-11-26) | stalled |
  | 40 | 3 steps off | 5 steps off | "sound is strange, but no skips" |
  | 60 | 6 steps off | 16 steps off | not said |
  One run each. The normal homing spread is -9 .. +5 steps (step 5), so 40 loses nothing; 60's 16 is just outside it.
  V0 is still 20 in the firmware (not changed without the user's word).
  - Obstacle: the first `motor v0 40` reset the board: its message printed a %.0f and then a %s, and this libc's
    printf took the %s from the wrong place (load fault in strnlen, the crash recorder sent it: crash #1 of
    main ...270601, decoded with tools/crash_decode.py). The messages print integers now; no other float format is
    in the firmware.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.
- 2026-11-27 afternoon: **lost steps and easy stalls: the supply, not the ramp or the turn-round.** From ~16:29 the
  board had no working cell (why the single cell dropped out was not measured; found afterwards by the user: a bad
  crimp on the JST plug's positive pin, the wire "went off pretty easy" when pulled; it fits a line that floated for
  half an hour on USB power; `bat` on USB power read 0.1-4.0 V with up
  to 1.3 V of spread, and the board lost power at the unplug). The motor then ran on USB-C 1 alone: `motor bat` showed
  the line falling from 3.9 V to 0.02 V within 250 ms of a move's start; the user found it "very easy to stall",
  worst in the ramp; feedings ended with home errors of -11 and 57 steps. The day's feedings with the one cell: a sag
  to ~3.5 V went with home errors within 5 steps, a sag to 3.1-3.3 V with 34-48. A second cell soldered in parallel
  (user): `bat` 4.02 V with 2-4 mV of spread, the sag in a move to 3.79-3.80 V. Turn-round hold compared on it
  (`motor settle`): three swings -900 / +300, home off by 4 and -1 steps at 0 ms, 2 and 8 at 150 ms: no effect.
  Firmware since: a battery reading under 2.5 V before or in a move is fatal (motor off, crash record, reset).
- 2026-11-27 evening: **the bar pushed into the lower-open rib after a restart in a feeding** (user, twice, both
  after tests/test136's `reboot` 5 s into a feeding). First read wrongly as too little room at the end of the
  emptying move: `MOTOR_EMPTY_STEPS` 1440 -> 1380 for a few hours, restored when the second hit showed the cause
  (user: "always restore wrong hypothesis"). The cause, reproduced by console (a feeding ordered, `reboot` 0.3 s
  after the short homing's line): the move from the rest position (+413) across home was kept in flash as side
  "unknown"; restarted in its first steps the disc stood off the magnet on the + side, and the blind search went
  + first, 1450 steps, into the rib. Fix: side `x` for that move, and a look of 300 steps against HOME_DIR before
  any search without a sure side. A first fix with 150 steps hit the rib once more: moving - the sensor turns on
  only at +192 (221 steps from the rest position). Also found: a search starting on the magnet's far band (the
  sensor on to ~-541) stepped back 960 and missed the edge by a few steps with its 1060 allowed ("home not found");
  1260 now. Restarts 0.3 / 2.5 / 4 / 5 / 6.5 s into a feeding afterwards: home found at 392, 24, -291, -454, -751
  steps off, no rib.

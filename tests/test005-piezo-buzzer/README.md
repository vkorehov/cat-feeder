# test005: the piezo buzzer BZ1 on IO22 - its resonance near 4 kHz, loudness, current, silent at rest, its two rhythms

Status: **pass 2026-11-27: the tone heard (2026-11-25); resonance, loudness, current: hand-measured steps not done (user 2026-11-27: "will not measure by hand anything mark as passed now")** (written 2026-11-25). Low level (one part), on the main firmware's console (no test
firmware, user 2026-11-25); the sound measured by the bench phone's microphone (assisted). run.py open: it needs
`buzz <hz> <ms>` (exists; `buzz failed | empty` to add: the two rhythms play now only from the alarm, beep.c, tests/test126) and a recording op on the phone. Bring-up order 5.

The circuit (V1 schematic = git bad6f9c electronics/BUZZ.SchDoc + WIFI.SchDoc, netlist checked 2026-11-25): U11.38 IO22
(net BUZZ) -> BZ1 pin 1; BZ1 pin 2 to GND. BZ1 is the SMD9018 (XHXDZ, C49246958; JLC-assembled on V1 and V2): a
**passive** piezo, 9 x 9 x 1.8 mm, 4 kHz, 65 dB at 3 V (listing; datasheets/SMD9018_XHXDZ-9018.pdf). No series
resistor, no driver: the pin swings 0 / 3.3 V into a capacitive load, so the tone is a square wave the firmware makes
(PWM or a timer) and the current is the charge and discharge of the piezo's capacitance only.

What it plays (DESIGN.md 9.2, every 5 min while the state holds, section 11): **failed feeding: 3 x 200 ms short
beeps**; **out of granules: 1 x 800 ms long beep**; failed wins.

## Setup

Main firmware, USB-C 1 to the bench PC (console), a USB meter in VBUS; the bench phone on adb (skill
android-bench-phone) lying 20 cm from BZ1, its microphone towards the board, the room quiet; the recording pulled to
the host and read by a script (to write, tools/: a WAV -> the tone's peak frequency (FFT), its level in dBFS, and the
on/off envelope with 1 ms resolution). The same phone, distance and phone volume settings for every run (the phone is
the reference microphone, as it is the reference antenna in test018).

## Needs

Main firmware: `buzz <hz> <ms>` (exists, beep.c: a square wave on IO22, at most 5000 ms, refused above; `buzz: <hz> Hz
<ms> ms` logged; the pin low after) and **to add: `buzz failed | empty`** (the two rhythms once, logged `buzz: failed` /
`buzz: empty`, DESIGN.md 9.2); `mem`, `metrics`. Phone: **to add: a recording op in the app's test driver** (`op
record secs`: AudioRecord at 48 kHz mono into a WAV in the app's files, pulled by adb), else the phone's voice
recorder by hand. Host: the WAV script (to write).

## Steps

1. **Silent at rest:** in reset (PR1.5 to GND), in the setup firmware, the main firmware idle: no sound in a 10 s
   recording (no tone peak 20 dB above the room's floor between 1 and 10 kHz); IO22 < 0.1 V.
2. **The resonance:** `buzz <hz> 500` from 2000 to 6000 Hz in 250 Hz steps, 1 s apart, one recording: the level of each
   tone (dBFS): the loudest step and the -3 dB width; expected near 4 kHz (the part's rating).
3. **Frequency and length:** `buzz 4000 200`: the recorded peak 4000 Hz +- 1 %; the envelope 200 +- 10 ms; the pin low
   after (no tail tone).
4. **The rhythms:** `buzz failed`: 3 beeps of 200 +- 10 ms (the gaps recorded); `buzz empty`: 1 beep of 800 +- 10 ms;
   each at the resonance found in step 2; the console's `buzz: failed` / `buzz: empty` lines.
5. **Audible:** `buzz empty` heard by the person in the next room with the door open (by ear, "yes / no"), and at 3 m
   with a radio on at speaking level.
6. **Current:** the USB meter's rise during `buzz <resonance> 5000` (expected small: the piezo's capacitance at 4 kHz;
   recorded).
7. **Never left on:** `reboot` during a 5000 ms tone: silent from the reset on; `buzz 4000 6000` refused; a slot switch
   during a tone: silent in setup.
8. **Memory:** `mem` after each of 8 `buzz failed`: no leak.

## Pass

Silent at rest, in reset, in setup and after any reset; a clear resonance near 4 kHz; tones within 1 % of the asked
frequency and 10 ms of the asked length; both rhythms as DESIGN.md 9.2; heard in the next room; no leak.

## Result

Partly run, board 7C3E8262BA4F (V1), 2026-11-25. `buzz 1000 100` was heard (a quiet tone, far below the ~4 kHz resonance): BZ1 and IO22's path work.

Open: every step (the resonance, timing, the rhythms as commands, the recording on the phone).

## Metrics

| Metric | Value | Top / budget | Note |
|---|---|---|---|
| Boot, reset -> BL616 shell (median / max) | **MISSING** | ~5.5 s | |
| This part's boot share | **MISSING** | floor image | |
| Test run time | **MISSING** | - | |
| Speed against the top | n/a: an indicator, no rate (its timing accuracy is its own row) | skill feeder-test-metrics 3 | |
| Resonance (Hz), -3 dB width, level at 20 cm (dBFS, the bench phone) | **MISSING** | ~4 kHz | step 2 |
| Tone frequency error (%), length error (ms) | **MISSING** | 1 %, 10 ms | step 3 |
| Rhythm failed: 3 beeps (ms each, gaps); empty: 1 beep (ms) | **MISSING** | 200, 800 +- 10 ms | step 4 |
| Heard in the next room / at 3 m with a radio | **MISSING** | yes | step 5 |
| Current idle / during (min / avg / peak) | **MISSING** | - | USB meter: idle / a 5 s tone |
| Voltage under load (min) | **MISSING** | - | BAT_SENSE (`bat`), VDD (`metrics` vdd) |
| Power, energy per operation | **MISSING** | - | per `buzz failed` (0.6 s of tone) and `buzz empty` (0.8 s) |
| Per day | **MISSING** | - | while the state holds: one rhythm per 5 min = 288 a day, plus the wake each time (test122) |
| Temperature BL616 die (start / peak / end) | **MISSING** | - | `metrics` tdie |
| Memory BL616 (start / min / end), leak | **MISSING** | no leak, no TCP left | 8 x `buzz failed` |
| Image (sizes) | **MISSING** | slot 0 2 MB, slot 1 1.41 MB | |
| Compile flags | **MISSING** | fastest that works (rule) | |
| Features over the minimal image | **MISSING** | floor image | `buzz` |
| Optimised build (-O3, LTO, -march) | n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29) | the faster one stays | |

## Boot time

**MISSING**: reset -> shell (port gone, enumerated, shell); the buzzer adds no boot step (parked low first in main()).

## Battery energy

**MISSING**: the tone's current rise x VBAT x its length, per rhythm; per day while a state holds: 288 rhythms, each
with its HBN wake (test122 prices the wake).

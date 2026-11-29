# test001-power-and-charging: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Written 2026-11-25 for the feeder.

## Runs

- 2026-11-25 ~21:00 EET, board 7C3E8262BA4F (V1), before the steps (the board on USB-C 1 from the Mac, cell fitted):
  BAT 4.18 V on the meter while charging (D1 on: the cell near full, the charger in its CV phase); the firmware's
  `bat` read 4128 mV a few minutes earlier (52 mV / 1.2 % lower than the meter, not at the same moment: test007
  compares them at one time). Earlier in the USB fault-finding: 3V3_SLEEP 3.3 V on PR1.6, VDD11 1.1 V. The cell
  is too full for steps 3-4 (needs 3.7-3.9 V).
  - Step 3 (USB from the Mac, cell fitted): VUSB 5.02 V (C2): in 4.75-5.25 V, pass.
    VBAT 4.36 V (C15) = BAT 4.18 V + 0.18 V while charging: in BAT + 0.15-0.27 V, pass.
    3V3_SLEEP 3.30 V (C14): in 3.20-3.40 V (nominal 3.30), pass.
    TS 0.559 V (JT.1): in the charge window 0.30-2.1 V, pass. = 7.45 kOhm at 75 uA: ~32-33 C for a 10 k NTC
    (B 3435-3950), warmer than a room: the cell warm from charging, or the TS current not exactly 75 uA (to check
    with the cell's NTC measured unpowered, step 1).
    Step 7 in part (the Mac as source, C-to-C cable): CC1 1.67 V, CC2 0.5 V. CC1 = the connected CC: Rp into R4 5.1k
    at 1.67 V = the 3.0 A advertisement (vRd-3.0 1.31-2.04 V). CC2 0.5 V unexplained (an unconnected CC should read
    ~0 V through R9): to check with the plug flipped (do the values swap?) and unpowered (R9 5.1k).
    Re-measured: CC2 0.2 V (the 0.5 V was a misreading), CC1 1.67 V; after a flip at the board end CC1 still 1.67 V,
    CC2 0.2 V (the active CC should move to CC2: the reading does not match the flip; probe point to recheck). By
    function both CC paths work: the Mac turned VBUS on and the ROM enumerated in both plug orientations at both
    cable ends (test002 HISTORY), which a source does only after it sees Rd on the CC in use.
    VMOT 4.30 V (C6) = VBAT 4.36 - 0.06 V: the boost off (no 9.4 V), pass. D8's drop 0.06 V at ~40 uA (R19 + R20
    107 k) is under the README's 0.1-0.4 V estimate: a Schottky at tens of uA can drop that little; the band to fix
    from D8's datasheet curve (README band corrected to VBAT - 0.03..0.4 V).
    D1 on while charging, pass. PGOOD: the firmware's `bat` read "PGOOD low (USB power)" at 20:51 and again at 21:10;
    the setup firmware reads IO3 as a Schmitt input, VIH ~2.3 V, so "low" proves little.
    PGOOD on the meter (superseded below, not a fault): R23 pad 1 3.3 V, pad 2 (PGOOD, IO3) 2.3-2.4 V on USB (want < 0.2 V): U1's open-drain PGOOD
    does not pull the line low (pad 2 sits as if ~230 k to GND against R23 100 k). Suspect U1.7 (QFN) not soldered.
    USB out: pad 2 3.3 V (PGOOD switches, but weakly). R23 measured 100 kOhm unpowered (right part), so the weak pull-down
    is on U1's side: U1.7 (QFN) joint suspected. Not reworked (user, 2026-11-25). Setup firmware still reads it
    low; the main firmware's ACOMP0 at 1.65 V would read 2.4 V as no USB (test006 to show).
    The joint looks solid (user). BL616 held in reset (EN to GND): no change, so the BL616 does not drive IO3. Over a
    longer reading it drifts down to ~2.0 V. TI SLUS810N: PGOOD VOL <= 0.4 V at 5 mA sink, we ask ~10-13 uA: U1's
    PGOOD output is far out of spec on this board (weak or damaged FET, or the output toggling and the meter averaging).
    LEAKCAM (same U1, pin, R23) saw the plug at 1.65 V. Software fix (user): main firmware ACOMP0 at 2.85 V.
    Design checked (V1 = bad6f9c): schematic PGOOD = U1.7, R23.2, U11.7 only; the layout's netlist (ODB++) the same;
    the V1 DRC 0 violations (no short, no unrouted net); the JLC placement check 63/63 ok (U1 C140288 BQ24072RGTR
    QFN-16 rot 0, worst pad 0.10 mm; R23 C25741 0402WGF1003TCE = 100 k, 0.054 mm). So the design and the fab files are
    right.
    **Resolved, no fault**: the chip's own ADC on IO3 (new `pgood` command, 2000 samples over 0.82 s, three runs):
    min 0 mV, max 0 mV, mean 0 mV, all below VIL, with USB in. PGOOD is a clean low where it counts; the meter's
    2.0-2.4 V on R23 pad 2 is a measurement artefact (probe point or meter reference not found). The 2.85 V
    comparator workaround was reverted: ACOMP0 stays at 1.65 V as LEAKCAM. Lesson: ask the chip (ADC) before
    blaming a part from one meter reading. Self-check: `pgood 6` (BAT_SENSE) 2096 mV = BAT 4194 / 2, the ADC path
    is right. The user's meter read ~2 V on the IC pin too (no crack). Functional proof: USB out 5 s and back in on
    the cell: the setup firmware saw `usb: ... edges 2 (plugged 1, unplugged 1)`, `evlog` "usb unplugged", PDS sleep,
    then "usb plugged" and "wake usb" (the plug's falling edge on IO3 woke PDS). PGOOD works; the meter's 2 V stays
    unexplained (meter or probe).
  - Step 6 (TS fault by pulling the NTC wire): skipped (user, 2026-11-25: will not pull the NTC wire; it is soldered).
  - Step 1 (unpowered resistances): skipped (user: no point; the board is powered and working, the rails measured).
  - Step 2 (cell only, USB out): BAT 4.10 V (C11; 4.18 V while charging, the cell relaxed).
    VBAT 4.1 V (C15) = BAT within the meter's digit: in BAT +- 50 mV, pass (U1's battery FET on).
    VUSB close to 0 V (C2): < 0.1 V, pass (no back-feed from the cell into USB-C 1).
    VMOT 4.0 V (C6) = VBAT 4.1 - 0.1 V: in VBAT - 0.03..0.4 V, the boost off, pass.
    D1 off on the cell, pass.
    3V3_SLEEP 3.32 V (C14) on the cell (3.30 V on USB): in 3.20-3.40 V, pass.
    Step 2 done except: PGOOD by meter (unreliable on this node: `pgood` and the unplug edge prove it, above),
    BAT_SENSE by meter (the firmware's `pgood 6` read 2096 mV = BAT / 2 on USB), the cell-lead current (no OK asked).
  - Step 4/5 (USB back in at BAT 4.10 V, 21:52 EET): charging restarted (D1 on): the cell sat at the recharge
    threshold (VBAT(REG) - 100 mV = 4.10 V). `bat` every minute: 4189 mV at 21:52, 4193-4195 mV from 21:53 on
    (constant voltage), with gaps at the evening's flashes and USB out / in cycles (each a new plug-in).
    **D1 off ~22:50 (user): the charge terminated.** `bat` right after: 4167 mV on USB (in 4.16-4.23 V), pass.
    Not measured: the taper current and the exact time (no USB meter in the line; the top-up was interrupted
    several times), so the 89 mA termination current and the charge time stay open for a run from a half-full cell.
- 2026-11-26: the charge and termination currents will not be measured on the feeder (user: "charge current will be same
  as for leakcam, no need to test it"); LEAKCAM's values for the same R7 / R5 are cited in the README.

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **PGOOD read 2.0-2.4 V on the meter with USB in (want < 0.2 V), chased for about an hour as a fault.**
  Wrong causes named one after another, each from the same meter reading: U1.7's QFN joint, a cracked joint, a damaged
  PGOOD output; a "fix in software" (the comparator at 2.85 V) was built and written into four documents. Cause of
  the chase: nobody asked the chip. The new `pgood` command (IO3's ADC, 2000 samples) read 0 mV, and an unplug / replug
  gave both edges and a wake. Fix: the workaround and its documents reverted (1.65 V as LEAKCAM); rule: read the node
  with the chip's ADC before blaming a part from one meter reading. The meter's 2 V stays unexplained.
- 2026-11-25, board 7C3E8262BA4F (V1): **CC2 0.5 V, then 0.2 V, and no change after a flip at the board's end.** The first value was a misreading
  (user); the unchanged reading after the flip is not explained (probe point). Not followed further: both plug
  orientations enumerate, which needs Rd on the CC in use.
- 2026-11-25, board 7C3E8262BA4F (V1): **the README's VMOT band was wrong** (VBAT - 0.1..0.4 V; measured 0.06 V below VBAT): D8 drops less at ~40 uA.
  Fix: the band VBAT - 0.03..0.4 V.
- 2026-11-25, board 7C3E8262BA4F (V1): **steps skipped by the user:** 1 (unpowered resistances: "no point", the board works), 6 (the NTC wire is
  soldered), 8. The charge and termination currents could not be taken: no USB meter in the line, the cell nearly full.
- 2026-11-25, board 7C3E8262BA4F (V1): **the run notes got out of order**: lines were inserted into this file piece by piece with sed as the
  readings came. Fix: re-ordered by hand into the sequence measured.
- 2026-11-27: status set to pass on the user's word ("measure what you can yourself will not measure by hand anything mark as passed now"): what was run and seen is in the Status line and above; the steps that need a meter, a mark or an eye are not done.

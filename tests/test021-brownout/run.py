#!/usr/bin/env python3
"""test021 (README.md): brown-out on a bench supply in place of the cells, read over Wi-Fi (no USB on the supply, so no
console: tools/test-runner/supply.py). The console's part runs before the swap and after the cells are back: the slot
table, the stored settings' CRCs, the crash record, a check-in. A person sets the supply; every hand step is one line
and is detected from the board's next check-in (its `bat`, a start seen in `up` / `hbnw`), bounded.

Kept from the partial run of 2026-11-27 (README Result): 3V3 steady at 3.334-3.340 V from 3.4 V down to 2.55 V at
the board with no reset; so the sweep goes 3.70 -> 3.00 -> 2.70 V in two steps and in 0.10 V steps only from there.
The firmware's own switch-off is moved to its lowest (`presence batoff 2000`) so the supply can go under 2.55 V;
`presence batoff` takes nothing under 2000 mV: a stop below that cannot be found by this run (it says so).
The motor does not move. Hands: the swap to the supply, 9 levels, the brown-outs and cuts, the cells back.
    tests/test021-brownout/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log   # noqa: E402
from phone import board_id, firmware, intervals, to_firmware   # noqa: E402
import supply   # noqa: E402
from supply import checkin_now, con, reference   # noqa: E402

START_V = 3.70
DOWN_V = [3.00, 2.70, 2.60, 2.50, 2.40, 2.30, 2.20, 2.10, 2.00]    # the supply's display; the board reads ~35 mV less
BATOFF_MV = 2000        # the lowest `presence batoff` takes (presence.c: 2000..5000)
VDD_MV = (3200, 3400)   # 3V3_SLEEP in band (README Pass)
CYCLES = 10             # brown-outs at the edge, and fast cuts (README steps 4, 5)
ASK_MA = (3.70, 3.00, 2.50, 2.00)   # the Metrics row's supply currents (typed by the person, a terminal only)
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def volts(s):
    return f"bat {s['bat']} mV, vdd {s['vdd']} mV, boots {s['boots']}, rst {s['rst']}, crash {s['crash']}, up {s['up']} s"


r = Run(__file__)
dev = board_id()
fw = firmware()
if fw != "main" or not dev:
    r.finish(f"not run: the board runs {fw or 'nothing'} on the console, not the main firmware (USB-C 1 in, on the cells)", False)
    sys.exit(1)
rows, ma, starts = [], {}, []
v_stop = v_start = fw_off = None
edge_done = cut_done = 0
on_supply = asked_back = False
ref = ref2 = None
try:
    # 1. before, on USB and the cells: the reference
    ref = reference()
    check("1: the slot table and the stored settings read as the reference", ref["slot"] and len(ref["prov"]) >= 2,
          f"{ref['slot']}; {len(ref['prov'])} settings")
    d = checkin_now()
    check("1: a check-in passes before the test", d is not None, f"{d:.1f} s" if d else "no [WIFI_CHK] line")
    r.tcp_check("the reference check-in")
    r.sample("start")
    off = con(f"presence batoff {BATOFF_MV}", r"battery off at \d+ mV")
    check(f"1: the firmware's own switch-off moved to its lowest, {BATOFF_MV} mV", str(BATOFF_MV) in off, off)
    intervals(dev, checkin=supply.IV)

    # 2. the supply in place of the cells, then down
    s = supply.to_supply(r, dev, START_V, 1) if str(BATOFF_MV) in off else None
    check(f"2: the supply in place of the cells at {START_V:.2f} V, the board checks in from it", s is not None,
          volts(s) if s else "see the obstacle")
    if s:
        on_supply = True
        rows.append((START_V, s))
        ma[START_V] = supply.ask(f"the supply's current at {START_V:.2f} V, mA")
        for v in DOWN_V:
            got = supply.level(r, dev, v)
            if got is None:
                check(f"2: the supply set to {v:.2f} V", False, "not seen in a check-in, and the board not silent either")
                break
            kind, s = got
            if kind == "down":
                v_stop = v
                log(f"down at {v:.2f} V: no check-in for {supply.DOWN_S} s, the last one {volts(s)}")
                break
            rows.append((v, s))
            log(f"{v:.2f} V: {volts(s)}")
            if v in ASK_MA:
                ma[v] = supply.ask(f"the supply's current at {v:.2f} V, mA")
            if s["alarm"].get("reason") == "shutdown":
                fw_off = v      # its last check-in (alert=battery): the firmware's own switch-off, not a brown-out
                break
        vdd = [s["vdd"] for _, s in rows if s["vdd"] is not None]
        low = min(rows, key=lambda x: x[0])
        check("2: 3V3 (`vdd`) within 3.20-3.40 V at every level the board answered", len(vdd) == len(rows) and
              all(VDD_MV[0] <= x <= VDD_MV[1] for x in vdd), f"{min(vdd)}-{max(vdd)} mV over {len(rows)} levels down to "
              f"{low[0]:.2f} V (bat {low[1]['bat']} mV)" if vdd else "no vdd in the check-ins")
        check("2: no reset and no crash record on the way down", len({s["boots"] for _, s in rows}) == 1 and
              len({s["crash"] for _, s in rows}) == 1, [(v, s["boots"], s["crash"]) for v, s in rows])
        check("2: the input where the BL616 stops is found", v_stop is not None,
              f"silent at {v_stop:.2f} V on the supply, the last answer at {low[0]:.2f} V (bat {low[1]['bat']} mV)"
              if v_stop else f"not found: the board answered down to bat {low[1]['bat']} mV" +
              (f", there the firmware's own switch-off ended the sweep (batoff {BATOFF_MV} mV is the lowest `presence "
               f"batoff` takes): the stop lies lower" if fw_off else ""))

        # 3. back up slowly: where it starts again, once or in a loop
        if v_stop is not None:
            n = int(round((START_V - v_stop) / 0.1)) + 2
            t0 = time.time()
            s = r.hand(f"now raise the supply by 0.10 V every 20 s from {v_stop:.2f} V and stop when this line says the "
                       f"board is back (at most {START_V:.2f} V)", lambda: supply.next_checkin(dev, t0, 0.5), n * 20 * 1.5)
            if s:
                v_start = (s["bat"] + supply.LEAD_MV) / 1000
                for _ in range(3):      # the next three check-ins: it started once, no loop
                    nxt = supply.next_checkin(dev, s["at"], supply.DOWN_S)
                    if nxt is None:
                        break
                    starts.append(supply.restarted(nxt, s["at"] + 2))
                    s = nxt
            check("3: the BL616 starts again as the supply rises", v_start is not None,
                  f"first check-in at about {v_start:.2f} V on the supply" if v_start else "no check-in")
            check("3: it starts once, no restart loop (three check-ins on)", len(starts) == 3 and not any(starts), starts)
        else:
            check("3: where the BL616 starts again", False, "not run: no stop was reached (step 2); a board switched off "
                  "by its firmware sleeps until the USB plug and does not start by the voltage")

        # 4. brown-outs at the edge: 0.05 V above the last level that answered, 0.2 V dips
        if v_stop is not None:
            edge = round(v_stop + 0.15, 2)
            if supply.level(r, dev, edge) is not None:
                for k in range(CYCLES):
                    s = supply.power_cycle(r, dev, f"brown-out {k + 1} of {CYCLES}: turn the supply down to "
                                                   f"{edge - 0.2:.2f} V for 2 s, then back to {edge:.2f} V", edge)
                    if s is None:
                        break
                    edge_done += 1
                    log(f"brown-out {k + 1}: {volts(s)}, free {s['free']}")
            check(f"4: {CYCLES} brown-outs at the edge, the board back and checking in after each", edge_done == CYCLES,
                  f"{edge_done} of {CYCLES} at {edge:.2f} V")
        else:
            check(f"4: {CYCLES} brown-outs at the edge", False, "not run: no stop was reached (step 2), so no edge to dip under")

        # 5. the fast cut at 3.70 V (the first one also starts a board its firmware switched off)
        for k in range(CYCLES):
            s = supply.power_cycle(r, dev, (f"set the supply to {START_V:.2f} V, then " if k == 0 else "") +
                                   f"fast cut {k + 1} of {CYCLES}: switch the supply's output off and on again "
                                   f"({START_V:.2f} V)", START_V)
            if s is None:
                break
            cut_done += 1
            log(f"cut {k + 1}: {volts(s)}, free {s['free']}")
        check(f"5: {CYCLES} fast cuts at {START_V:.2f} V, the board back and checking in after each", cut_done == CYCLES,
              f"{cut_done} of {CYCLES}")

        # 6. the cells back, USB-C 1 in: the console's checks
        asked_back = True
        fw = supply.to_cells(r, dev)
        check("the cells back, USB-C 1 in (relay box), the console answers", fw is not None, fw or "see the obstacle")
        if fw:
            on_supply = False
            if fw == "setup":       # three starts without a check-in: the boot guard switched; recorded, then back
                r.notes.append("the board came back on the setup firmware (the boot guard's switch): sent to main again")
                to_firmware("main", "switch_to_main now", 60)
            ref2 = reference()
            check("6: the slot table as before", ref2["slot"] == ref["slot"], f"{ref['slot']} -> {ref2['slot']}")
            check("6: every stored setting's length and CRC as before", ref2["prov"] == ref["prov"],
                  [x for x in ref["prov"] if x not in ref2["prov"]] or f"{len(ref2['prov'])} settings")
            crash = con("crash", r"crash: no record|crash #[^\n]*")
            check("6: no crash record (a brown-out is a reset, not a crash)", "no record" in crash, crash)
            d = checkin_now()
            check("6: `presence now` passes: the network is intact", d is not None, f"{d:.1f} s" if d else "no [WIFI_CHK] line")
            r.tcp_check("the check-in after the brown-outs")
            ev = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty[^\n]*|\d+ events[\s\S]*?/>)|not found"))
            r.notes.append(f"evlog after the run: {len(re.findall(r' boot +main firmware', ev))} main boots listed "
                           "(HBN RAM: emptied by every power loss, so not the count of the brown-outs)")
            r.sample("end")
finally:
    if on_supply and not asked_back:
        supply.to_cells(r, dev)         # a stopped run: the cells back before USB-C 1 returns
    if os.path.exists(BL_PORT):
        con("presence batoff off", r"battery off at \d+ mV")
        intervals(dev, checkin=0)
    else:
        r.obstacle(f"no console at the end: the board keeps `presence batoff {BATOFF_MV}` and the {supply.IV} s check-in "
                   "until `presence batoff off` and PUT .../intervals 0 are sent with USB-C 1 back")
if len(rows) >= 3:
    vdd = [s["vdd"] for _, s in rows if s["vdd"] is not None]
    low = min(rows, key=lambda x: x[0])
    out = [v for v, s in rows if s["vdd"] is not None and not VDD_MV[0] <= s["vdd"] <= VDD_MV[1]]
    r.set(r"^Input where 3V3_SLEEP", (f"leaves the band at {max(out):.2f} V on the supply" if out else
          f"not above {low[1]['bat'] / 1000:.2f} V at the board: `vdd` {min(vdd)}-{max(vdd)} mV at {len(rows)} levels "
          f"from {START_V:.2f} V down (2026-11-27: 3.334-3.340 V down to 2.55 V)") +
          f"; below 2.5 V: n/a, no reading once the BL616 stops (a meter on C14.1) ({r.date}, run.py)")
    r.set(r"^Input where the BL616 stops", (f"stops between {low[0]:.2f} and {v_stop:.2f} V on the supply (last `bat` "
          f"{low[1]['bat']} mV)" if v_stop else f"stops under {low[1]['bat'] / 1000:.2f} V at the board (not reached: "
          f"`presence batoff` takes no value under {BATOFF_MV} mV)") + " / " +
          (f"starts again at about {v_start:.2f} V" if v_start else "n/a: no start by the voltage seen (step 3 not run)") +
          f" ({r.date}, run.py)")
    got = {v: x for v, x in ma.items() if x is not None}
    r.set(r"^Supply current", (", ".join(f"{x:g} mA at {v:.2f} V" for v, x in sorted(got.items(), reverse=True)) +
          f" (the supply's meter, typed; {r.date})") if got else
          f"50 awake at 4.0 V (user, 2026-11-27); per voltage n/a: no reading typed on the run of {r.date} (run.py asks "
          "for the supply's meter only in a terminal)")
if ref2 is not None:
    r.set(r"^After 20 brown-outs", f"{edge_done} at the edge + {cut_done} fast cuts: slot table "
          f"{'same' if ref2['slot'] == ref['slot'] else 'CHANGED'}, {len(ref2['prov'])} settings' CRCs "
          f"{'same' if ref2['prov'] == ref['prov'] else 'CHANGED'}, the check-in after them in the checks ({r.date}, run.py)")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

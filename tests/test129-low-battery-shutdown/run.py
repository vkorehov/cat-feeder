#!/usr/bin/env python3
"""test129 (README.md): low battery - the last check-in with the battery alert, then the board off until the USB plug.
Two parts:
  hands-free, on the cells: step 7 (the server away: it still shuts down) with the faked battery reading (`bat fake`)
      and the relay box;
  on a bench supply in place of the cells, read over Wi-Fi (tools/test-runner/supply.py: no USB, no console): steps
      2-6, 8, 9 with a person setting the supply - each hand step one line, detected from the board's next check-in
      (its `bat`, a start, the server's alarm), bounded; then the cells back and the console's checks (steps 10, 11).

Kept from the partial run of 2026-11-27 (README Result): step 1's sweep is not repeated (the motor works to 2.75 V in
the move, stalls at 2.55 V; the product's voltage comes from a run with real granules). Under 3.6 V on the supply's
leads the motor loses steps, so the rule is tested at a test threshold where it still turns: `presence batoff 3900`,
the supply at 4.00 V (above), 3.85 V (under) and 4.15 V (the recovery). Servings on the simulated chamber
(`feed mode sim 50`): the motor runs three of them, re-homed first.
    tests/test129-low-battery-shutdown/run.py
"""
import os
import re
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import Run, bl, checks_summary   # noqa: E402
from bench import BL_PORT, log   # noqa: E402
from cable import hand   # noqa: E402
from phone import (PKG, adb, board_id, device, firmware, history, intervals, ready, server_start, server_stop,   # noqa: E402
                   to_firmware, utc)
import appui as ui   # noqa: E402
import e2e   # noqa: E402
import supply   # noqa: E402
from supply import checkin_now, con, reference   # noqa: E402

TH_MV = 3900            # the test's switch-off voltage (`presence batoff`): the motor still turns just above it
FAKE_MV = 3850          # step 7's faked reading, under it
ABOVE_V, UNDER_V, RECOVER_V = 4.00, 3.85, 4.15     # the supply's display; the board reads ~35 mV less
LOW_READS = 3           # README: BAT_LOW_READS, the readings in a row the rule may take
FEED_S = 150            # a simulated serving ordered at the server -> its report (e2e.py: ~1 min on the cell)
checks, steps = [], {}


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    log("CHECK", "pass" if ok else "FAIL", name, str(detail)[:300])


def wait(pred, secs, step=0.5):
    t0 = time.time()
    while time.time() - t0 < secs:
        if pred():
            return time.time() - t0
        time.sleep(step)
    return None


def console(secs=40):
    """the console's firmware once USB-C 1 is back (the plug's wake or the enumeration: ~6 s through the VM)"""
    t0 = time.time()
    while time.time() - t0 < secs:
        if os.path.exists(BL_PORT):
            fw = firmware()
            if fw:
                return fw
        time.sleep(0.3)
    return None


def alarm(dev):
    return device(dev)["alarm"]


def orders(dev):
    return [p.get("state") for p in device(dev).get("pending", []) if p.get("kind") == "feed"]


r = Run(__file__)
why = ready(r.notes)
if why:
    r.obstacle(why)
    r.finish(f"not run: {why.split(' (')[0]}.", False)
    sys.exit(1)
dev = board_id()
fw = firmware()
if fw != "main" or not dev:
    r.finish(f"not run: the board runs {fw or 'nothing'} on the console, not the main firmware (USB-C 1 in, on the cells)", False)
    sys.exit(1)
mode0 = con("feed mode", r"feed: mode[^\n]*")
built = re.search(r"\d+", con("presence", r"battery off at \d+ mV") or "0").group(0)
stopped = on_supply = asked_back = False
ref = ref2 = None
false_alerts = alerts9 = t_alert = n_low = ua = None
free = []
try:
    # before, on USB and the cells
    ui.http("POST", f"/v1/devices/{dev}/clear")
    con("bat fake off", r"bat: \d+ mV[^\n]*")
    check("the motor homed before the test (`motor home`)", r.home() is not None)
    sim = con("feed mode sim 50", r"feed: mode[^\n]*")
    check("servings on the simulated chamber", "in 50 %/s" in sim, sim)
    ref = reference()
    check("10: the slot table and the stored settings read as the reference", ref["slot"] and len(ref["prov"]) >= 2,
          f"{ref['slot']}; {len(ref['prov'])} settings")
    off = con(f"presence batoff {TH_MV}", r"battery off at \d+ mV")
    check(f"the switch-off voltage moved to the test's {TH_MV} mV (the firmware's: {built} mV)", str(TH_MV) in off, off)
    intervals(dev, checkin=supply.IV)
    d = checkin_now()
    check("a check-in passes before the test", d is not None, f"{d:.1f} s" if d else "no [WIFI_CHK] line")
    r.tcp_check("the check-in before the test")
    r.sample("start")

    # 7. the server unreachable (hands-free): on the cells with the reading faked under the threshold
    fake = con(f"bat fake {FAKE_MV}", r"bat: FAKED \d+ mV")
    check(f"7: the battery reading faked at {FAKE_MV} mV", str(FAKE_MV) in fake, fake)
    server_stop()
    stopped = True
    t_out = hand("unplug USB-C 1 (the cell stays in)", "unplugged")
    check("7: USB-C 1 out (relay box), the server stopped", t_out is not None)
    if t_out is not None:
        # held on purpose: with the server stopped and no console on the cell nothing can tell when the board made
        # its one try and slept; one check-in interval + the failed connect, then the server comes back
        time.sleep(supply.IV + 15)
    server_start()
    stopped = False
    if t_out is not None:
        s = supply.next_checkin(dev, time.time(), supply.DOWN_S)
        check("7: with the server away it still shut down: no check-in for three intervals once the server is back",
              s is None, f"a check-in came: bat {s['bat']} mV, alarm {s['alarm']}" if s else f"silent {supply.DOWN_S} s")
        t_plug = time.time()
        check("7: USB-C 1 back in (relay box), the console answers", hand("plug USB-C 1 back in", "plugged") is not None
              and console() == "main", firmware())
        hbn = con("hbn", r"hbn: this boot [^\n]*")
        check("7: the USB plug woke it from its sleep", "a wake by USB" in hbn, hbn)
        got = wait(lambda: device(dev)["last_seen_s"] < time.time() - t_plug - 1, 30)
        a = alarm(dev)              # read right after that check-in: an alert in it stays open until the next one
        check("7: it checks in again on USB power", got is not None, f"{got:.0f} s after the plug" if got else "no check-in in 30 s")
        check("7: the alert that could not be sent goes out with the first check-in after the plug",
              a.get("reason") == "shutdown", f"the server's alarm after it: {a} (presence.c sends alert=battery only in "
              "the last check-in before the switch-off; nothing is kept for later)")
    back = con("bat fake off", r"bat: \d+ mV[^\n]*")
    check("7: the faked reading off again", "FAKED" not in back and back, back)
    r.tcp_check("the check-in after step 7")

    # the supply in place of the cells, above the threshold
    e2e.app()                      # the phone as the board's own user: the card is read from it in step 4
    s = supply.to_supply(r, dev, ABOVE_V, 3)
    check(f"the supply in place of the cells at {ABOVE_V:.2f} V, the board checks in from it", s is not None,
          f"bat {s['bat']} mV, vdd {s['vdd']} mV" if s else "see the obstacle")
    if s:
        on_supply = True
        # 2. no false alarm above the threshold: three more check-ins
        ins = [s]
        for _ in range(3):
            nxt = supply.next_checkin(dev, ins[-1]["at"], supply.DOWN_S)
            if nxt is None:
                break
            ins.append(nxt)
        free.append(ins[0]["free"])
        check("2: four check-ins above the threshold, none an alert", len(ins) == 4 and
              all(x["bat"] > TH_MV and not x["alarm"].get("open") for x in ins), [(x["bat"], x["alarm"]) for x in ins])
        # 3. a serving: the reading dips under the threshold in the move, the reading at rest decides
        after = int(time.time()) - 1
        ui.http("POST", f"/v1/devices/{dev}/feed-again")
        f, t = e2e.report(dev, after, FEED_S)
        check("2: a serving above the threshold: fed and reported ok", f and f["result"] == "ok" and f["servings"] == 1,
              f"{t:.0f} s, home_err {f.get('home_err')}, bat_min {f.get('bat_min')}" if f else "no report")
        check("3: the reading dipped under the threshold in the move (the report's bat_min)", f and
              f.get("bat_min") is not None and f["bat_min"] < TH_MV, f.get("bat_min") if f else "no report")
        nxt = [supply.next_checkin(dev, time.time(), supply.DOWN_S)]
        nxt.append(supply.next_checkin(dev, nxt[0]["at"], supply.DOWN_S) if nxt[0] else None)
        a = alarm(dev)
        false_alerts = int(a.get("reason") == "shutdown") + sum(1 for x in ins if x["alarm"].get("reason") == "shutdown")
        check("3: not fooled by the motor's sag: it checks in on, no battery alert", all(nxt) and false_alerts == 0, a)
        if a.get("open"):           # a serving that failed must not hide the battery alarm of the next step
            ui.http("POST", f"/v1/devices/{dev}/clear")

        # 4. under the threshold: the alert, the phone, then silence
        lows, t_ask, ordered = [], time.time(), False
        got = supply.level(r, dev, UNDER_V)
        if got and got[0] == "up":
            lows.append(got[1]["at"])

            def alerted():
                x = supply.snap(dev)
                if x and x["bat"] <= TH_MV and x["at"] > lows[-1] + 3:      # another check-in (`at` is +- 1 s)
                    lows.append(x["at"])
                return x and x["alarm"].get("reason") == "shutdown"
            t = wait(alerted, LOW_READS * supply.IV + 5)
            t_seen = time.time()
            n_low = len(lows)
            t_alert = t_seen - t_ask if t is not None else None
            check("4: under the threshold the last check-in carries the battery alert: the server's alarm `shutdown`",
                  t is not None, f"{t_alert:.0f} s after the supply was asked down" if t is not None else alarm(dev))
            check(f"4: within BAT_LOW_READS ({LOW_READS}) readings", t is not None and n_low <= LOW_READS,
                  f"{n_low} check-in(s) at or under {TH_MV} mV until the alert")
            c = e2e.card(lambda c: c.get("title", "").startswith("Feeder switched off"), 15)
            steps["the alert's check-in -> the app's card"] = time.time() - t_seen if c else None
            check("4: the app's card Feeder switched off: battery empty", c.get("title") == f"Feeder switched off: battery empty — {dev}", c)
            ua = supply.ask("the supply's current now that the board has switched itself off, uA")

            # 5. it stays down: a feeding ordered inside the window, three intervals of silence
            n1 = e2e.nfeeds(dev)
            ui.http("POST", f"/v1/devices/{dev}/feed-again")
            ordered = True
            quiet = supply.next_checkin(dev, time.time(), supply.DOWN_S)
            d = device(dev)
            check("5: it stays down: no check-in for three intervals", quiet is None, f"last seen {d['last_seen_s']} s ago")
            check("5: no feeding though one is ordered", e2e.nfeeds(dev) == n1 and "sent" not in orders(dev), orders(dev))
            check("5: the server shows the battery shutdown, not a plain offline", d["state"] == "shutdown" and
                  d["offline_since"] == 0, (d["state"], d["offline_since"]))

            # 6. a power-on reset under the threshold does not undo it
            s = supply.power_cycle(r, dev, f"switch the supply's output off, count to 3, and on again (still {UNDER_V:.2f} V)",
                                   UNDER_V)
            check("6: started again under the threshold it says so once more (the alarm stays `shutdown`)", s is not None
                  and alarm(dev).get("reason") == "shutdown", alarm(dev))
            quiet = supply.next_checkin(dev, s["at"], supply.DOWN_S) if s else "no start seen"
            check("6: and is down again after that one check-in, nothing fed", quiet is None and e2e.nfeeds(dev) == n1, quiet)
        else:
            check(f"4: the supply at {UNDER_V:.2f} V read by the board", False, got)

        # 8. recovery by the voltage: a start above the threshold checks in, closes the alarm, feeds what was ordered
        after = int(time.time()) - 1
        if not ordered:
            ui.http("POST", f"/v1/devices/{dev}/feed-again")
        s = supply.power_cycle(r, dev, f"set the supply to {RECOVER_V:.2f} V, then switch its output off and on again",
                               RECOVER_V, 2 * supply.HAND_S)
        t = wait(lambda: not alarm(dev).get("open"), supply.IV + 5) if s else None
        check("8: started above the threshold: it checks in and the battery alarm closes", t is not None, alarm(dev))
        f, t = e2e.report(dev, after, FEED_S) if s else (None, None)
        check("8: the feeding ordered while it was off is given now, ok", f and f["result"] == "ok",
              f"{t:.0f} s, bat_min {f.get('bat_min')}" if f else "no report")
        check("8: no feeding between the threshold and BAT_RESUME_MV", False, "not run: the firmware has one voltage "
              "(presence.c BAT_OFF_MV, `presence batoff`), no BAT_RESUME_MV: nothing to block a feeding just above it")

        # 9. a slow fall: one alert, the shutdown before any reset, nothing fed under the threshold
        if s:
            wait(lambda: not orders(dev), 30)       # the order of step 8 off the server's list
            t9, iso, n9 = time.time(), utc(), e2e.nfeeds(dev)

            def fell():
                x = supply.snap(dev)
                return x if x and x["at"] > t9 and x["alarm"].get("reason") == "shutdown" else None
            x = r.hand(f"now turn the supply down slowly, 0.05 V every 20 s, from {RECOVER_V:.2f} V; stop when this line "
                       f"says the step is done (near {UNDER_V:.2f} V)", fell, 300)
            h = history(dev, iso)
            low = [k for k in h if 0 <= k.get("bat", -1) <= TH_MV and not k.get("chg")]
            alerts9 = len(low)
            check("9: the slow fall ends in the battery alert", x is not None, alarm(dev))
            check("9: exactly one check-in at or under the threshold: the alert", alerts9 == 1, [k.get("bat") for k in h])
            check("9: the shutdown before any reset: boots and the crash count the same in every check-in of the fall",
                  h and len({(k.get("metrics") or {}).get("boots") for k in h}) == 1 and
                  len({(k.get("metrics") or {}).get("crash") for k in h}) == 1,
                  [((k.get("metrics") or {}).get("boots"), (k.get("metrics") or {}).get("crash")) for k in h])
            check("9: no feeding started under the threshold", e2e.nfeeds(dev) == n9, e2e.nfeeds(dev) - n9)
            if x:
                free.append(x["free"])

        # the cells back, USB-C 1 in: step 8's USB plug and the console's checks
        asked_back = True
        fw = supply.to_cells(r, dev)
        check("the cells back, USB-C 1 in (relay box), the console answers", fw is not None, fw or "see the obstacle")
        if fw:
            on_supply = False
            if fw == "setup":
                r.notes.append("the board came back on the setup firmware: sent to main again")
                to_firmware("main", "switch_to_main now", 60)
            t = wait(lambda: not alarm(dev).get("open") and device(dev)["charging"], 30)
            check("8: on the USB plug it checks in and the battery alarm closes", t is not None, alarm(dev))
            t0 = time.time()
            c = e2e.card(lambda c: not c, 15)
            steps["the check-in on USB -> the card gone"] = time.time() - t0 if not c else None
            check("8: the card gone in the app", not c, c)
            # 10. flash unharmed, the log
            ref2 = reference()
            check("10: the slot table as before", ref2["slot"] == ref["slot"], f"{ref['slot']} -> {ref2['slot']}")
            check("10: every stored setting's length and CRC as before", ref2["prov"] == ref["prov"],
                  [k for k in ref["prov"] if k not in ref2["prov"]] or f"{len(ref2['prov'])} settings")
            ev = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty[^\n]*|\d+ events[\s\S]*?/>)|not found"))
            check("10: `evlog` shows the low battery and the shutdown", re.search(r"\bbat\b[^\n]*(low|shutdown)", ev),
                  "no battery event in the evlog (evlog.c knows boot, usb, sleep, adv, switch, ota, mark, WEDGE, reg)")
            crash = con("crash", r"crash: no record|crash #[^\n]*")
            check("10: no crash record", "no record" in crash, crash)
            # 11. memory: the check-ins' free heap at the start of the supply part and at its end (every start a fresh heap)
            check("11: the check-ins' free heap kept (within 2 KB)", len(free) == 2 and None not in free and
                  free[1] >= free[0] - 2048, free)
            r.tcp_check("the check-in after the supply part")
            r.sample("end")
finally:
    if stopped:
        server_start()
    if on_supply and not asked_back:
        supply.to_cells(r, dev)         # a stopped run: the cells back before USB-C 1 returns
    if os.path.exists(BL_PORT):
        con("bat fake off", r"bat: \d+ mV[^\n]*")
        con("presence batoff off", r"battery off at \d+ mV")
        m = re.search(r"mode sim, in (\d+) %/s, out x (\d+)", mode0)
        if mode0:                       # the chamber mode as it was found (read at the start)
            con(f"feed mode sim {m.group(1)} {m.group(2)}" if m else "feed mode real", r"feed: mode[^\n]*")
        ui.http("POST", f"/v1/devices/{dev}/clear")
        intervals(dev, checkin=0)
    else:
        r.obstacle(f"no console at the end: the board keeps `presence batoff {TH_MV}`, `feed mode sim 50` and the "
                   f"{supply.IV} s check-in until they are set back with USB-C 1 in")
    ui.ack_all()
    adb("shell", "am", "force-stop", PKG)
for k, v in steps.items():
    r.user_step(k, v)
r.set(r"BAT_SHUTDOWN_MV", f"n/a: not chosen yet (user 2026-11-27: from a run with real granules; the firmware's BAT_OFF_MV "
      f"is {built} mV); this run moved the switch-off to {TH_MV} mV (`presence batoff`); no BAT_RESUME_MV in the firmware "
      f"({r.date})")
if t_alert is not None:
    r.set(r"^Below the threshold", f"{t_alert:.0f} s from the supply asked down to the server's alarm, {n_low} check-in(s) "
          f"at or under {TH_MV} mV (the firmware acts on one reading) ({r.date}, run.py)")
t_card = steps.get("the alert's check-in -> the app's card")
if t_card is not None:
    r.set(r"^Alert check-in", f"the app's card {t_card:.1f} s after the server's alarm was seen (the app's own poll of "
          f"the server; the push itself: tests/test125, test127) ({r.date}, run.py)")
    r.set("speed", f"the alert at the server -> the app's card {t_card:.1f} s = {t_card / 15 * 100:.0f} % of the 15 s "
          f"budget ({r.date})")
if t_alert is not None:
    r.set(r"^Current after the shutdown", f"{ua:g} uA (the supply's meter, typed; {r.date})" if ua is not None else
          f"n/a: no reading typed on the run of {r.date} (run.py asks for the supply's meter only in a terminal)")
if false_alerts is not None:
    r.set(r"^False alerts", f"{false_alerts} false above the threshold (4 check-ins and a serving that dipped under it) / "
          f"{'-' if alerts9 is None else alerts9} alert(s) in the slow fall ({r.date}, run.py)")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""bug-001: a cycle-by-cycle model of the motor's boost (U3 MT3608, L1, D8, C6) on the cell, to see how far down the
cell's voltage it can hold VMOT, and what the V1 board's path through the charger (U1 BQ24072 BAT -> OUT) costs.
A model, not a measurement: it tells which limit comes first, the oscilloscope tells whether it is so.

    bugs/bug-001/boost_sim.py            the table: cell voltage x source resistance, patched and through the charger
    bugs/bug-001/boost_sim.py 3.6 0.20   one case in detail (open-circuit cell voltage, source resistance in ohms)

The parts (electronics/POWER.SchDoc, read 2026-12-09) and where each figure comes from:
  U3  MT3608 (Aerosemi datasheet): 1.2 MHz, peak current mode, switch 80 mOhm typ (150 max), switch current limit
      4 A typ at 50 % duty (it falls at higher duty by the slope compensation: the datasheet gives a curve, no table,
      so the table below is run at 4 A and at 3 A), maximum duty 90 %, UVLO 1.98 V, FB 0.6 V.
      2026-12-11 correction: the 4 A is the datasheet's figure at VIN 5 V and 50 % duty; ours runs at 60-75 %, and a
      vendor guide (LCSC) gives 2.0 A typical. The bench sweep of 2026-12-09 (README) found the board's input current
      ending at about 1.4 A (node ~2.7 V), and the user: "it could not reach even 1.5A at lower voltages". The tables
      now run at 3, 2 and 1.5 A; the real limit at our duty is to be measured (VMOT during `motor hold`).
  R19 100 k / R20 6.8 k: VMOT = 0.6 * (1 + 100 / 6.8) = 9.42 V.
  L1  APH0630T100M: 10 uH, 68 mOhm, 4.5 A rated, 5.5 A saturation (LCSC C5349698).
  D8  SS34: taken as 0.35 V + 40 mOhm.
  C7  10 uF at the boost's input, C6 10 uF on VMOT: 0603 ceramics, far less under DC bias; taken as 6 uF and 3 uF.
  Motor: two 25 Ohm windings. The load here is both windings fully on (12.5 Ohm, `motor hold`): the worst case, a
      turning motor takes less (the windings' 22 mH).
  Source resistance: the cell, its protection board, the plug JB1 and the copper together. NOT known: the columns.
  Through the charger (V1 as made): + the BAT-OUT switch, 50 mOhm typ / 100 max (VDO 50 / 100 mV at 1 A), which
      switches OUT off when BAT - OUT stays above 250 mV typ (200 min) for 250 us (SLUS810K): reported as "trip".
The control loop is a plain integrator on the peak current, clamped at the limit: right for the steady state and the
limits, not for the loop's real transient response.
"""
import sys

F = 1.2e6
T = 1 / F
L, RL = 10e-6, 0.068
RDS = 0.080
VD, RD = 0.35, 0.040
CIN, COUT = 6e-6, 3e-6
VREF_OUT = 0.6 * (1 + 100 / 6.8)
DMAX = 0.90
UVLO = 1.98
RLOAD = 12.5


def run(voc, rsrc, ilim=4.0, rsw=0.0, ms=30.0, load=RLOAD):
    """the boost from enable (VMOT at the cell's voltage less the diode) for `ms`; the mean of the last 5 ms"""
    vin, vout, il, ipk_cmd = voc, max(voc - VD, 0.0), 0.0, 0.2
    n = int(ms * 1e-3 / T)
    tail = int(5e-3 / T)
    acc = dict(vout=0.0, vin=0.0, iin=0.0, ipk=0.0, limit=0, vin_min=9.9, drop=0.0)
    rs = rsrc + rsw
    for k in range(n):
        i0 = il
        if vin < UVLO:
            ton, ipk = 0.0, il
        else:
            # on: the inductor across vin through the switch, up to the commanded peak or the maximum duty
            slope = (vin - il * (RL + RDS)) / L
            ton = DMAX * T if slope <= 0 else min(max((ipk_cmd - il) / slope, 0.0), DMAX * T)
            ipk = il + slope * ton
        # off: into VMOT through the diode, until the cycle ends or the current is gone
        toff = T - ton
        down = (vout + VD + ipk * (RL + RD) - vin) / L
        if down > 0 and ipk / down < toff:
            tcond, iend = ipk / down, 0.0
        else:
            tcond, iend = toff, ipk - down * toff
        q_out = 0.5 * (ipk + iend) * tcond
        q_in = 0.5 * (i0 + ipk) * ton + q_out
        il = max(iend, 0.0)
        vout += (q_out - vout / load * T) / COUT
        iavg = q_in / T
        vin = (vin * CIN / T + voc / rs - iavg) / (CIN / T + 1 / rs)      # implicit: rs * CIN is shorter than T
        # the error amplifier: an integrator on the peak current
        ipk_cmd = min(max(ipk_cmd + 0.02 * (VREF_OUT - vout), 0.05), ilim)
        if k >= n - tail:
            acc["vout"] += vout
            acc["vin"] += vin
            acc["iin"] += iavg
            acc["ipk"] = max(acc["ipk"], ipk)
            acc["limit"] += ipk_cmd >= ilim
            acc["vin_min"] = min(acc["vin_min"], vin)
    for key in ("vout", "vin", "iin"):
        acc[key] /= tail
    acc["limit"] = acc["limit"] / tail
    acc["drop"] = acc["iin"] * rsw                  # across the charger's switch
    return acc


def cell(voc, rsrc, ilim, rsw):
    r = run(voc, rsrc, ilim, rsw)
    mark = "ok  " if r["vout"] > 0.97 * VREF_OUT else "LOW "
    if rsw and r["drop"] > 0.20:
        mark = "trip"
    return "%s%4.1fV %3.1fA" % (mark, r["vout"], r["iin"])


def table(ilim, rsw, title):
    print("\n%s, switch current limit %.1f A: VMOT and the cell's current, both windings on" % (title, ilim))
    rs = (0.05, 0.10, 0.15, 0.20, 0.30)
    print("cell (open)  " + "".join("%-17s" % ("Rsource %.2f" % r) for r in rs))
    for voc in (4.2, 4.0, 3.8, 3.6, 3.4, 3.2, 3.0):
        print("  %.1f V      " % voc + "".join("%-17s" % cell(voc, r, ilim, rsw) for r in rs))


if len(sys.argv) == 3:
    voc, rsrc = float(sys.argv[1]), float(sys.argv[2])
    for name, rsw in (("patched (boost on the cell)", 0.0), ("through the charger's switch, 100 mOhm", 0.100)):
        for ilim in (3.0, 2.0, 1.5):
            r = run(voc, rsrc, ilim, rsw)
            print("%-40s limit %.1f A: VMOT %.2f V, boost input %.2f V (min %.2f), cell %.2f A, inductor peak %.2f A,"
                  " at the limit %.0f %% of cycles, switch drop %.0f mV"
                  % (name, ilim, r["vout"], r["vin"], r["vin_min"], r["iin"], r["ipk"], 100 * r["limit"],
                     1000 * r["drop"]))
else:
    print("VMOT set %.2f V, load %.1f Ohm = %.2f A, %.1f W" % (VREF_OUT, RLOAD, VREF_OUT / RLOAD,
                                                              VREF_OUT ** 2 / RLOAD))
    for ilim in (3.0, 2.0, 1.5):
        table(ilim, 0.0, "Patched: boost on the cell")
    for ilim in (3.0, 2.0, 1.5):
        table(ilim, 0.100, "V1 as made: through the charger's switch at 100 mOhm (trip = BAT - OUT above 200 mV)")

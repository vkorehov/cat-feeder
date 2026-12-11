# TLV61048 PSpice transient model (TI)

From TI's product page (https://www.ti.com/product/tlv61048, Simulation models: SLVMD52.ZIP, PSpice transient model,
WEBENCH 2019-03-18, "Final 1.0"), downloaded 2026-12-11. Kept here: the library, its symbol and TI's test circuit.

- `TLV61048.lib`: `.SUBCKT TLV61048 Vin EN Freq SW FB GND`. **Encrypted** (`$ENCRYPTED_LIB`): it runs only in
  PSpice for TI (free, Windows, myTI login), not in ngspice or LTspice.
- `TLV61048.OLB`: the OrCAD symbol.
- `SCHEMATIC1.net`: TI's test circuit (3.3 V in, 4.7 uH, 1.5 M / 107 k = 12 V out, 60 ohm load, 4 ms transient).
- TI's E2E forum reports that the encrypted PSpice model and the TINA model disagree on some setups: check a result
  against the datasheet before relying on it.

For the feeder (bugs/v2.txt item 3, bugs/bug-001): replace the test circuit's parts with ours: 10 uH APH0630T100M,
SS34, R19 100 k / R20 9.31 k (9.39 V), FREQ to GND (1 MHz), the cell as a source with ~0.1 ohm, and the load
12.5 ohm (both windings on).

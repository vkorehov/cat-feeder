#!/usr/bin/env python3
"""The feeder's test README standard (skills feeder-test-metrics and feeder-test-speed): check it, bring READMEs up to
it, and refuse a run that leaves gaps.

  check_tests.py            every tests/test*/README.md: sections, metric rows, MISSING count per test
  check_tests.py --fix      add missing sections and metric rows as **MISSING** (a two-column Metrics table widened
                            to four columns), turn the old placeholders ("to fill", "not measured yet", ...) into
                            **MISSING**, start a HISTORY.md where there is none
  check_tests.py testNNN    after a run of that test: exit 1 while its Metrics still hold a **MISSING**
  check_tests.py --index    rewrite the test table of tests/README.md from every README's title and Status line

One standard for every test, low level (001-099) and high level (100+) alike (user, 2026-11-25: "measure all metrics
always"; user rules 2026-10-24: all tests the same, missing metrics marked, none left after the next run;
2026-10-29: the README holds only what is current, history apart):
- README.md, sections in order: Setup, Needs, Steps, Pass, Result, Metrics, Boot time, Battery energy (other
  sections, e.g. "Why", stay where they are). A "Status:" line under the title says the current verdict and its date.
  Result holds only the findings that hold now (and what is still open); Metrics only current values.
- The Metrics table (`| Metric | Value | Top / budget | Note |`) carries every row of REQUIRED (the row name starts
  as the pattern says) plus the test's own rows. A value is measured, or `n/a: <reason>` when the metric cannot apply
  to that test or run, or **MISSING**. No short form: the low-level tests carry the same 14 rows.
- A run of a test fills every **MISSING** of its Metrics (harness.py fills what it can by itself);
  `check_tests.py testNNN` says which are left.
- HISTORY.md: earlier runs, superseded findings and every obstacle, newest first, under "## Runs" and "## Obstacles".
"""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests")
MISSING = "**MISSING**"
SECTIONS = ["Setup", "Needs", "Steps", "Pass", "Result", "Metrics", "Boot time", "Battery energy"]
SECTION_HINT = {
    "Setup": "hookup, firmware, the bench (relay box, phone, server), and the probes named in Metrics",
    "Needs": "the console commands, firmware modules, app and server parts this test uses",
    "Steps": "the steps of the test, each with its measurable pass criterion and bound",
    "Pass": "the pass criterion",
    "Result": "the current findings only (history: HISTORY.md)",
    "Metrics": "the 14 rows of skill feeder-test-metrics (REQUIRED below) and the test's own",
    "Boot time": "the BL616's start (reset -> shell: port gone, enumerated, shell) in this test, and this part's share",
    "Battery energy": "current -> power -> energy per operation and per day (skill feeder-test-metrics 4)",
}
FLOOR_NA = "n/a: no BL616 floor image built yet (tests/README.md Open)"
# (canonical row name, pattern the row name must match, top / budget, note): the standard's 14 rows
REQUIRED = [
    ("Boot, reset -> BL616 shell (median / max)", r"^Boot\b", "-", "port gone / enumerated / shell; longest step"),
    ("This part's boot share", r"^This part's boot share", "floor image", "what this test's part adds to the boot"),
    ("Test run time", r"^Test run time", "-", "setup separately"),
    ("Speed against the top", r"^Speed against the top", "skill feeder-test-metrics 3", "% of the top"),
    ("Current idle / during (min / avg / peak)", r"^Current", "-", "USB-C 1 VBUS meter; the motor's from the cell"),
    ("Voltage under load (min)", r"^Voltage under load", "-", "BAT_SENSE (`bat`), VDD (`metrics` vdd)"),
    ("Power, energy per operation", r"^Power, energy", "-", "per feeding for the motor"),
    ("Per day", r"^Per day", "-", "n per day"),
    ("Temperature BL616 die (start / peak / end)", r"^Temperature", "-", "`metrics` tdie"),
    ("Memory BL616 (start / min / end), leak", r"^Memory", "no leak, no TCP left",
     "BL616 `mem` + lwip lines; mem_leak.py over >= 8 cycles"),
    ("Image (sizes)", r"^Image", "slot 0 2 MB, slot 1 1.41 MB", "the images this run used"),
    ("Compile flags", r"^Compile flags", "fastest that works (rule)", ""),
    ("Features over the minimal image", r"^Features over the minimal image", "floor image", "bytes, boot ms, RAM, current"),
    ("Optimised build (-O3, LTO, -march)", r"^Optimised build", "the faster one stays", ""),
]
# test builds use the default flags (user, 2026-10-29): only an optimisation test fills this row
DEFAULT = {REQUIRED[-1][0]: "n/a: not an optimisation test (test builds use the default flags: user, 2026-10-29)"}
HEADER = "| Metric | Value | Top / budget | Note |\n|---|---|---|---|"

# old placeholders -> MISSING (case-insensitive, at the start of a table cell or a line)
OLD = re.compile(r"(?i)\b(to fill|not measured yet|not measured: run before the metrics rule|not recorded yet|"
                 r"not written at the time|to measure)\b")


def sections(text):
    return [h.strip() for h in re.findall(r"^## ([^\n(]+)", text, re.M)]


def metrics_block(text):
    m = re.search(r"^## Metrics[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m


def metric_rows(block):
    rows = []
    for l in block.splitlines():
        if l.startswith("| ") and not l.startswith("| Metric") and not l.startswith("|---"):
            cells = [c.strip() for c in l.strip().strip("|").split("|")]
            rows.append((l, cells))
    return rows


def missing_rows(rows):
    names = [c[0] for _, c in rows]
    return [canon for canon, pat, _, _ in REQUIRED if not any(re.search(pat, n) for n in names)]


def widen(text):
    """a two-column Metrics table (`| Metric | Value |`) to the standard four columns, every row kept"""
    m = metrics_block(text)
    if not m or not re.search(r"^\| Metric \| Value \|\s*$", m.group(1), re.M):
        return text
    out = []
    for line in m.group(1).split("\n"):
        if re.match(r"^\| Metric \| Value \|\s*$", line):
            out.append(HEADER.split("\n")[0])
        elif re.match(r"^\|-+\|-+\|\s*$", line):
            out.append(HEADER.split("\n")[1])
        elif line.startswith("| "):
            out.append(line.rstrip().rstrip("|").rstrip() + " | - |  |")
        else:
            out.append(line)
    return text[:m.start(1)] + "\n".join(out) + text[m.end(1):]


def order_rows(text):
    """the Metrics rows in the standard order, the test's own rows right after "Speed against the top";
    lines that are not rows stay where they are"""
    m = metrics_block(text)
    if not m:
        return text
    lines = m.group(1).split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("| ") and not l.startswith("| Metric")]
    if not idx:
        return text
    rows = [lines[i] for i in idx]
    name = lambda l: l.strip().strip("|").split("|")[0].strip()
    std = {k: None for k in range(len(REQUIRED))}
    own = []
    for l in rows:
        k = next((k for k, (_, pat, _, _) in enumerate(REQUIRED) if re.search(pat, name(l))), None)
        if k is None or std[k] is not None:
            own.append(l)
        else:
            std[k] = l
    speed = next(k for k, r in enumerate(REQUIRED) if r[0].startswith("Speed"))
    out = []
    for k in range(len(REQUIRED)):
        if std[k] is not None:
            out.append(std[k])
        if k == speed:
            out += own
    for i, l in zip(idx, out):
        lines[i] = l
    return text[:m.start(1)] + "\n".join(lines) + text[m.end(1):]


def fix_text(text):
    changed = []
    wide = widen(text)
    if wide != text:
        text, changed = wide, ["Metrics widened to four columns"]
    have = sections(text)
    for sec in SECTIONS:
        if sec not in have:
            text = text.rstrip("\n") + f"\n\n## {sec}\n\n{MISSING}: {SECTION_HINT[sec]}.\n"
            changed.append(f"section {sec}")
    m = metrics_block(text)
    rows = metric_rows(m.group(1))
    absent = missing_rows(rows)
    if absent:
        add = "\n".join(f"| {name} | {DEFAULT.get(name, MISSING)} | {top} | {note} |" for name, _, top, note in
                        REQUIRED if name in absent)
        last = rows[-1][0] if rows else None
        if last:
            text = text.replace(last, last + "\n" + add, 1)
        elif "|---|---|---|---|" in m.group(1):     # a header without rows: the rows under it, not a second table
            body = m.group(1)
            text = text.replace(body, body.replace("|---|---|---|---|\n", "|---|---|---|---|\n" + add + "\n", 1), 1)
        else:
            body = m.group(1)
            table = HEADER + "\n" + add + "\n"
            text = text.replace(body, body.rstrip("\n") + "\n\n" + table + "\n", 1)
        changed += [f"row {a}" for a in absent]
    # old placeholders only in the Metrics block: elsewhere "not measured yet" is prose (it rewrote test016's Result,
    # 2026-10-30)
    m = metrics_block(text)
    head, block, tail = text[:m.start(1)], m.group(1), text[m.end(1):]
    new = []
    for line in block.split("\n"):
        if OLD.search(line) and MISSING not in line:
            if line.startswith("|"):
                cells = line.split("|")
                cells = [OLD.sub(MISSING, c, count=1) if OLD.search(c) else c for c in cells]
                line = "|".join(cells)
            else:
                line = OLD.sub(MISSING, line, count=1)
            changed.append("placeholder")
        new.append(line)
    text = head + "\n".join(new) + tail
    rows_ordered = order_rows(text)
    if rows_ordered != text:
        text = rows_ordered
        changed.append("row order")
    ordered = reorder(text)
    if ordered != text:
        changed.append("section order")
    return ordered, changed


def reorder(text):
    """sections in the standard order; any other section stays after the one it followed"""
    parts = re.split(r"(?m)^(?=## )", text)
    head, body = parts[0], parts[1:]
    name = lambda part: re.match(r"## ([^\n(]+)", part).group(1).strip()
    known = {name(p): p for p in body if name(p) in SECTIONS}
    out, extras_after = [], {}
    prev = None
    for p in body:
        if name(p) in SECTIONS:
            prev = name(p)
        else:
            extras_after.setdefault(prev, []).append(p)
    for sec in [None] + SECTIONS:
        if sec is not None and sec in known:
            out.append(known[sec])
        out += extras_after.get(sec, [])
    out = [p if p.endswith("\n\n") else p.rstrip("\n") + "\n\n" for p in out]
    return head + "".join(out).rstrip("\n") + "\n"


def metrics_missing(text):
    m = metrics_block(text)
    if not m:
        return ["the Metrics section"]
    out = [c[0] for _, c in metric_rows(m.group(1)) if any(MISSING in x or OLD.search(x) for x in c[1:2])]
    return out + missing_rows(metric_rows(m.group(1)))


def history_ok(readme):
    """HISTORY.md next to the README, with its Runs and Obstacles sections"""
    p = os.path.join(os.path.dirname(readme), "HISTORY.md")
    if not os.path.exists(p):
        return False
    h = open(p).read()
    return "## Runs" in h and "## Obstacles" in h


def start_history(readme):
    """an empty HISTORY.md (Runs, Obstacles) next to a README that has none"""
    p = os.path.join(os.path.dirname(readme), "HISTORY.md")
    if os.path.exists(p):
        return
    name = os.path.basename(os.path.dirname(readme))
    open(p, "w").write(f"# {name}: history\n\nEarlier runs, superseded findings and obstacles, newest first. Current "
                       "state: README.md.\n\n## Runs\n\nNone yet.\n\n## Obstacles\n\nNone yet.\n")


def index():
    """the table between "| Test | Date | Result |" and the blank line after it, from each README's Status line"""
    rows, high = [], []
    for f in sorted(glob.glob(os.path.join(ROOT, "test*", "README.md"))):
        t = open(f).read()
        d = os.path.basename(os.path.dirname(f))
        title = re.match(r"# (test(\d+))[:\s]*(.*)", t)
        st = re.search(r"^Status:\s*(.*)$", t, re.M)
        s = st.group(1).strip() if st else f"{MISSING}: no Status line"
        m = re.match(r"(\*\*[^*]+\*\*)\s*\(([^)]*)\)\s*:?\s*(.*)", s)
        rest = m.group(3).lstrip(". ") if m else ""   # "(date). Next sentence": no ": ." in the table
        date, res = (m.group(2), m.group(1) + (": " + rest if rest else "")) if m else ("", s)
        (high if int(title.group(2)) >= 100 else rows).append(
            f"| [{title.group(1)} {title.group(3)}]({d}/README.md) | {date} | {res} |")
    table = ("| Test | Date | Result |\n|---|---|---|\n" + "\n".join(rows) +
             "\n| **High level (100+): the product's whole flow** | | |\n" + "\n".join(high) + "\n")
    p = os.path.join(ROOT, "README.md")
    text = open(p).read()
    text = re.sub(r"(?ms)^\| Test \| Date \| Result \|\n.*?\n\n", lambda _: table + "\n", text, count=1)
    open(p, "w").write(text)
    print(f"tests/README.md: {len(rows) + len(high)} tests indexed")


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "test*", "README.md")))
    args = sys.argv[1:]
    if args == ["--index"]:
        return index()
    if args and args[0] not in ("--fix",):
        want = [f for f in files if os.path.basename(os.path.dirname(f)).startswith(args[0])]
        if not want:
            sys.exit(f"no test {args[0]}")
        text = open(want[0]).read()
        left = metrics_missing(text)
        name = os.path.basename(os.path.dirname(want[0]))
        bad = False
        if left:
            print(f"{name}: {len(left)} metric(s) still MISSING after this run - fill them or write `n/a: <reason>`:")
            for r in left:
                print(f"  - {r}")
            bad = True
        if not history_ok(want[0]):
            print(f"{name}: HISTORY.md missing or without its Runs / Obstacles sections")
            bad = True
        if bad:
            sys.exit(1)
        print(f"{name}: every metric filled, history kept")
        return
    total = 0
    for f in files:
        text = open(f).read()
        if args == ["--fix"]:
            text, changed = fix_text(text)
            if changed:
                open(f, "w").write(text)
            start_history(f)
        secs = [s for s in SECTIONS if s not in sections(text)]
        left = metrics_missing(text)
        total += len(left)
        name = os.path.basename(os.path.dirname(f))
        hist = "ok" if history_ok(f) else "MISSING"
        print(f"{name:45s} sections missing {len(secs)}  metrics MISSING {len(left):2d}  history {hist}")
    print(f"{len(files)} tests, {total} metric values MISSING")


if __name__ == "__main__":
    main()

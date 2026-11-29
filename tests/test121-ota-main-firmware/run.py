#!/usr/bin/env python3
"""test121 (SOFTWARE.md "Check-in and OTA of the main
firmware"): a main firmware published on the server is offered at the next check-in; the main firmware, offered one,
goes to the setup firmware (`setup_why=ota`); the setup firmware downloads it straight into slot 0, checks its
SHA-256 by read-back and switches to it. Refused as meant: an image whose bytes are not the offered ones (the file
changed under the server: a half-copied publish), a download cut (the server stopped mid-way): the setup firmware
stays, the next check-in tries again. The boot guard: three starts in a row without a check-in send the main firmware
to setup, which keeps that version out of slot 0 until another one is offered. USB-C 1 on the bench, no phone.

Needs two main firmware builds with different versions (the version is firmware/VERSION + git describe: any two
commits, or a dirty build): NEW = firmware/bl616_main/build/build_out/*_bl616.bin (what `make publish` copies), OTHER
given with --other <bin>, else the build kept aside in firmware/bl616_main/build/other_bl616.bin; when there is none
the test keeps the present build there and makes a new one (the version carries the build time). The test publishes them itself (as `make publish`: a temporary
name, then renamed) and leaves the board on one of them, published.
    tests/test121-ota-main-firmware/run.py [--other <bin>]
"""
import glob
import os
import re
import subprocess
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "test-runner"))
from harness import REPO, Run, bl, checks_summary   # noqa: E402
from bench import Console, bl_back, log   # noqa: E402
from phone import (PI, SERVER_DATA, as_board, board_id, firmware, intervals, pi, release_setup,   # noqa: E402
                   server_start, server_stop, to_firmware, version)

IMG = f"{SERVER_DATA}/images/bl616_main.bin"
# bounds 2-3x the expected (skill feeder-test-speed 6): ~1 MB at a few Mbit/s into flash plus the read-back ~10-20 s;
# a switch ~5.5 s; a check-in ~5-10 s
DOWNLOAD_S = 60
SWITCH_S = 40
TOP_MBIT = 26           # TCP down measured on the same BL616 radio and home router
checks, times, rates = [], {}, []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    log("CHECK", "pass" if ok else "FAIL", name, detail)


def tag(path):
    """the image's version from its own build tag (feeder-build main <version>), as the server reads it"""
    m = re.search(rb"feeder-build main ([0-9A-Za-z.+-]+)", open(path, "rb").read())
    return m.group(1).decode() if m else None


def publish(path):
    """the image onto the server as `make publish` does it (a temporary name, then renamed: never half a file)"""
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", path, f"{PI}:{IMG}.tmp"], check=True, timeout=60)
    pi(f"mv {IMG}.tmp {IMG}")
    log("published", os.path.basename(path), tag(path))


def corrupt_keep_stamp():
    """one byte in the middle of the published image flipped, its time stamp and size kept: the server, which rereads
    the file only when those change, still offers the good SHA-256 but serves other bytes (what a board meets when it
    reads a file while it is copied over)"""
    pi("python3 -c \"import os; p='" + IMG + "'; st=os.stat(p); f=open(p,'r+b'); f.seek(st.st_size // 2); "
       "b=f.read(1); f.seek(st.st_size // 2); f.write(bytes([b[0] ^ 0xff])); f.close(); "
       "os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))\"")


def server_read():
    """the server reads the published image now (its meta: version, SHA-256, size), by fetching it as the board"""
    st, body = as_board(dev, "/v1/images/bl616_main", method="GET")
    return st, len(body)


def evlog_ota():
    """the OTA events of the retained evlog: begins / failed / checked"""
    text = re.sub(r"\x1b\[[0-9;]*m", "", bl("evlog", 3, r"evlog: (?:empty|\d+ events[\s\S]*?/>)|not found"))
    return re.findall(r"main firmware download (begins|failed|checked)", text)


def ota_state():
    m = re.search(r"ota: main [^\n]*", re.sub(r"\x1b\[[0-9;]*m", "", bl("ota", 2, r"ota: main [^\n]*\n|not found")))
    return m.group(0).strip() if m else ""


def watch_upgrade(want, trigger, what, secs=DOWNLOAD_S):
    """trigger (a console command) and the upgrade followed on the console: the offer, the switch to setup, the
    download into slot 0, its SHA-256 read-back, the switch to the main firmware `want`; True when it runs want"""
    bl("evlog clear", 1)
    t0 = time.time()
    bl(trigger, 1)
    con = Console()
    con.start()
    try:
        dl = con.wait(r"ota: (\d+) B in (\d+) ms, SHA-256 read back in (\d+) ms", secs)
        t = None
        if dl:
            times[f"{what}: download"] = f"{int(dl.group(1))} B in {int(dl.group(2))} ms, SHA-256 {dl.group(3)} ms"
            rates.append(int(dl.group(1)) * 8 / 1000 / max(1, int(dl.group(2))))       # Mbit/s
            con.wait(r"switch_to_main: to the main firmware", 30)
    finally:
        con.stop = True
        con.join()
    t = to_firmware("main", secs=SWITCH_S)
    v = version()
    took = time.time() - t0
    if t is not None:
        r.tcp_check(f"{what} (the main firmware's check-in after it)")
    check(f"{what}: offered, downloaded into slot 0, checked, running {want}", t is not None and v == ("main", want),
          f"{took:.0f} s from the check-in; {v}; evlog {evlog_ota()}")
    times[f"{what}: offer -> running"] = f"{took:.0f} s"
    return t is not None and v == ("main", want)


r = Run(__file__)
dev = board_id()
new = (glob.glob(os.path.join(REPO, "firmware/bl616_main/build/build_out/*_bl616.bin")) or [None])[0]
other = sys.argv[sys.argv.index("--other") + 1] if "--other" in sys.argv else None
KEPT = os.path.join(REPO, "firmware/bl616_main/build/other_bl616.bin")
if not other and new and tag(new):
    # no second build given: the one kept aside by an earlier run, else this build is kept and a new one made (the
    # version carries the build time, so a rebuild of the same tree is another version)
    if not (os.path.exists(KEPT) and tag(KEPT) and tag(KEPT) != tag(new)):
        import shutil
        shutil.copyfile(new, KEPT)
        log("no second main firmware: the present build kept aside, building another (firmware/bl616_main: make)")
        mk = subprocess.run(["make"], cwd=os.path.join(REPO, "firmware/bl616_main"), capture_output=True, text=True)
        if mk.returncode:
            log("the build failed:", (mk.stdout + mk.stderr)[-400:])
    other = KEPT
if not new or not other or not os.path.exists(other) or not tag(new) or not tag(other) or tag(new) == tag(other):
    r.obstacle("two tagged main firmware builds with different versions are needed: the build in firmware/bl616_main "
               "and --other <bin>")
    r.finish("not run: no second main firmware image (--other).", False)
    sys.exit(1)
if firmware() == "setup":
    release_setup(dev)
running = version()
if not running or running[0] != "main":
    r.finish(f"not run: the board runs {running}, not the main firmware", False)
    sys.exit(1)
imgs = {tag(new): new, tag(other): other}
first = tag(new) if tag(new) != running[1] else tag(other)       # a version the board does not run
second = tag(other) if first == tag(new) else tag(new)
log(f"running {running[1]}; first offer {first}, then {second}")
intervals(dev, checkin=5)
try:
    # 1. the offer to the running main firmware: to setup (ota), the download, the SHA-256, the switch back
    publish(imgs[first])
    watch_upgrade(first, "presence now", "offer to the main firmware")
    r.sample("after the first upgrade")

    # 2. the bytes are not the offered ones (the file changed under the server, its stamp and size kept): the SHA-256
    #    read-back refuses it, the setup firmware stays, slot 0 marked broken (no switch)
    publish(imgs[second])
    check("the server reads the published image", server_read()[0] == 200)
    corrupt_keep_stamp()
    bl("presence now", 1, r"check-in now|not found")
    t = to_firmware("setup", secs=SWITCH_S)
    t0, st = time.time(), ""
    while time.time() - t0 < DOWNLOAD_S and "download failed" not in st:
        st = bl("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found")
        time.sleep(0.5)
    check("other bytes than offered: the SHA-256 check refuses them, the setup firmware stays",
          t is not None and "download failed" in st and firmware() == "setup", st.strip()[-100:])
    o = ota_state()
    check("... slot 0 not switched to (ota: broken or none)", "broken" in o or "none" in o, o)
    check("... the evlog says failed", "failed" in evlog_ota(), str(evlog_ota()))

    # 3. the download cut: the good image again (a new stamp), the server stopped 2 s into the download
    publish(imgs[second])
    bl("switch_to_main now", 1)
    con = Console()
    con.start()
    try:
        began = con.wait(r"ota: main firmware \S+ \(\d+ B\) into slot 0", SWITCH_S)
        if began:
            time.sleep(2)       # deliberate: the cut lands 2 s into the download (no progress line to wait for)
            server_stop()
        cut = con.wait(r"ota: download state 0x[0-9a-f]+ detail \d+, (\d+) of (\d+) B", DOWNLOAD_S)
    finally:
        con.stop = True
        con.join()
        server_start()
        intervals(dev, checkin=5)
    check("download cut (the server stopped mid-way): refused, the setup firmware stays",
          began is not None and cut is not None and int(cut.group(1)) < int(cut.group(2)) and firmware() == "setup",
          f"{cut.group(1)} of {cut.group(2)} B" if cut else "no download line")

    # 4. the next check-in downloads it again and upgrades
    watch_upgrade(second, "switch_to_main now", "after the refusals: the next check-in")

    # 5. the boot guard's action: the main firmware sent to setup as its guard does at the fourth start in a row
    #    without a check-in (`switch_to_setup guard`); the setup firmware keeps this version out of slot 0. The
    #    counting itself is not reached on the bench: with the server down every start counts a failed contact before
    #    the console is back (Wi-Fi is joined by then), and three of those are the other rule, "the server lost",
    #    which keeps nothing out (found 2026-11-27, two ways of resetting tried)
    bl("switch_to_setup guard", 0.5)
    bl_back(25)
    guard = firmware() == "setup"
    intervals(dev, checkin=5)
    o = ota_state()
    check("boot guard: sent to setup as by the guard, slot 0 kept out", guard and "broken" in o, o)
    bl("switch_to_main now", 1)
    t0, st = time.time(), ""
    while time.time() - t0 < SWITCH_S and not re.search(
            r"switch_to_main: (no main|main firmware download|check-in failed|410)", st):
        st = bl("switch_to_main", 2, r"switch_to_main: [^\n]*\n|not found")
        time.sleep(0.5)
    check("boot guard: the same version is not offered again, the setup firmware stays", firmware() == "setup",
          st.strip()[-100:])
    publish(imgs[first])
    watch_upgrade(first, "switch_to_main now", "boot guard: another version offered")
finally:
    # the bench as found: a good image published (step 2 left a flipped byte, a stopped run may leave it), the
    # product interval, the main firmware (the setup one took the good image at its check-in)
    intervals(dev)
    if firmware() != "main" or not all(c[1] for c in checks):
        publish(imgs[first])
        bl("switch_to_main now", 1)
        log("restore: main firmware", to_firmware("main", secs=DOWNLOAD_S + SWITCH_S))
r.set("^Download, read-back", "; ".join(f"{k} {v}" for k, v in times.items()) or None)
if rates:
    best = max(rates)
    r.set("speed", f"download {best:.2f} Mbit/s into slot 0 against TCP down {TOP_MBIT} Mbit/s on the same radio "
                   f"= {100 * best / TOP_MBIT:.0f} %")
summary, ok = checks_summary(checks)
r.finish(summary, ok)
sys.exit(0 if ok else 1)

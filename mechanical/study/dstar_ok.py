"""Press OK on the solver's own message box (dstar.exe, title 'Simulation'; windows of the stress step stres.exe and of
star.exe / dpost.exe are only written down): SolidWorks' API call waits on it for ever and the
solidworks-mcp status tool cannot see it (another process). Must run in the user's desktop session (scheduled task /it).
Writes what the box said to dstar_ok.txt."""
import ctypes, ctypes.wintypes as w, subprocess, time
u = ctypes.windll.user32
names = {}
for l in subprocess.run("tasklist /FO CSV /NH", capture_output=True, text=True, shell=True).stdout.splitlines():
    p = l.split('","')
    if len(p) > 1: names[int(p[1])] = p[0].strip('"')
def txt(h):
    n = u.SendMessageW(h, 0x000E, 0, 0); b = ctypes.create_unicode_buffer(n + 2); u.SendMessageW(h, 0x000D, n + 1, b); return b.value
def cls(h):
    b = ctypes.create_unicode_buffer(200); u.GetClassNameW(h, b, 200); return b.value
OTHER = ("stres.exe", "star.exe", "dpost.exe")   # the other solver steps: their windows are only written down, never pressed
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)
out = []
def top(h, l):
    pid = w.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    who = names.get(pid.value, "").lower()
    if who in OTHER and u.IsWindowVisible(h):
        kids = []
        u.EnumChildWindows(h, CB(lambda c, l2: kids.append(c) or True), 0)
        out.append(time.strftime("%H:%M:%S ") + "SEEN %s [%s] '%s': " % (who, cls(h), txt(h)) + " | ".join("%s=%s" % (cls(c), txt(c)) for c in kids if txt(c)))
    if who == "stres.exe" and u.IsWindowVisible(h) and cls(h) == "#32770" and txt(h) == "Simulation":
        # "Approximate disk space required is 24 GB ... add approximately 4 GB and press OK": the stress step waits for ever
        # (6 h on 2026-11-30). Free the space first (old *-shake.CWR whose curves are copied), then this presses OK.
        kids = []
        u.EnumChildWindows(h, CB(lambda c, l2: kids.append(c) or True), 0)
        if any("disk space" in txt(c) for c in kids):
            for c in kids:
                if cls(c) == "Button" and txt(c).replace("&", "") == "OK" and u.IsWindowVisible(c):
                    u.PostMessageW(c, 0x00F5, 0, 0); out.append("pressed OK on the stress step's disk space box")
    if who == "dstar.exe" and u.IsWindowVisible(h) and cls(h) == "#32770" and txt(h) == "Simulation":
        kids = []
        u.EnumChildWindows(h, CB(lambda c, l2: kids.append(c) or True), 0)
        out.append(time.strftime("%H:%M:%S ") + " | ".join(txt(c) for c in kids if txt(c)))
        for c in kids:
            if cls(c) == "Button" and txt(c).replace("&", "") == "OK" and u.IsWindowVisible(c):
                u.PostMessageW(c, 0x00F5, 0, 0); out.append("pressed OK")
    return True
u.EnumWindows(CB(top), 0)
open(r"C:\hw\feeder_try\dstar_ok.txt", "a").write("\n".join(out or [time.strftime("%H:%M:%S ") + "no box"]) + "\n")

"""noise + Hall edges per drive and rate on the feeder over USB: per trial one move -S and back +S from home
(towards the upper disc open and back: the close that cuts), recorded by this machine's microphone.
sweep.py S "n:gain,..." rate ..."""
import subprocess, sys, time, wave, re
import numpy as np
sys.path.insert(0, '/home/vkorehovs/cat-feeder/tools')
from board import bl
D = __import__('os').environ.get('SOUND_DIR', '/tmp') + '/'
def rec(name, secs, cmd=None):
    f = D + name + '.wav'
    p = subprocess.Popen(['arecord', '-q', '-D', 'plughw:0,0', '-f', 'S16_LE', '-r', '44100', '-c', '1', '-d', str(int(secs + 1.5)), f])
    time.sleep(0.6)
    out = bl(cmd, secs + 1, 'motor: moved') if cmd else ''
    p.wait()
    w = wave.open(f); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768; w.close()
    return x, out
def judge(x, a, b):
    s = x[int(a * 44100):int(b * 44100)]; s = s - s.mean()
    sp = np.abs(np.fft.rfft(s * np.hanning(len(s)))); fr = np.fft.rfftfreq(len(s), 1 / 44100)
    q = sp.copy(); q[fr < 60] = 0; pk = []
    for _ in range(3):
        i = int(q.argmax()); pk.append(int(round(fr[i]))); q[max(0, i - 40):i + 40] = 0
    return 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9), pk
S = int(sys.argv[1]); drives = [tuple(map(int, d.split(':'))) for d in sys.argv[2].split(',')]; rates = list(map(int, sys.argv[3:]))
x, _ = rec('ambient', 2); print("ambient %.1f dB" % judge(x, 0.5, 2.0)[0], flush=True)
for n, g in drives:
    bl(f'motor micro {n} {g}', 1.5)
    for r in rates:
        T = S / r + 1.0; row = []; edges = []
        for sgn in (-S, S):
            x, out = rec(f'n{n}g{g}r{r}{"o" if sgn < 0 else "b"}', T + 1, f'motor move {sgn} {r}')
            row.append(judge(x, 0.6 + 0.3 * T, 0.6 + 0.7 * T))
            edges += re.findall(r'edge (on|off) \+(\d+)', out)
            m = re.search(r'moved (-?\d+) in (\d+) ms, hall (\w+)', out)
            edges.append(('end', m.group(3) if m else '?'))
        print(f"n {n:2} gain {g:3} rate {r:3}: open {row[0][0]:6.1f} dB  close {row[1][0]:6.1f} dB  tones {row[1][1]}  edges {' '.join(a + ':' + b for a, b in edges)}", flush=True)
bl('motor micro 8 141', 1.5)

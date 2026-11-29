"""the motor's sound per speed through this machine's microphone: for each rate one move out and back (800 steps), a
recording over it, the level and the strongest tones of the constant-speed part. listen.py <micro n> <rate> ..."""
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
    s = x[int(a * 44100):int(b * 44100)]
    s = s - s.mean()
    sp = np.abs(np.fft.rfft(s * np.hanning(len(s)))); fr = np.fft.rfftfreq(len(s), 1 / 44100)
    band = lambda lo, hi: float(np.sqrt((sp[(fr >= lo) & (fr < hi)] ** 2).sum()) / len(s) * 1e4)
    pk = []
    q = sp.copy(); q[fr < 60] = 0
    for _ in range(4):
        i = int(q.argmax()); pk.append(int(round(fr[i]))); q[max(0, i - 40):i + 40] = 0
    return 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9), band(60, 500), band(500, 2000), band(2000, 8000), pk
n = sys.argv[1]
x, _ = rec('ambient', 2)
db, lo, mid, hi, pk = judge(x, 0.5, 2.0)
print(f"ambient              {db:6.1f} dB  bands {lo:5.1f} {mid:5.1f} {hi:5.1f}  tones {pk}")
print(re.sub(r'.*(motor: \d+ micro[^\r\n]*).*', r'\1', bl(f'motor micro {n}', 2), flags=re.S)[:80])
for r in sys.argv[2:]:
    r = int(r); T = 800 / r + 1.2
    res = []
    for sgn in (-800, 800):
        x, out = rec(f'm{n}_r{r}_{"o" if sgn < 0 else "b"}', T + 1, f'motor move {sgn} {r}')
        res.append(judge(x, 0.6 + 0.35 * T, 0.6 + 0.65 * T))
    db = np.mean([a[0] for a in res]); lo, mid, hi = (np.mean([a[i] for a in res]) for i in (1, 2, 3))
    print(f"micro {n:>2} {r:4d} steps/s {db:6.1f} dB  bands {lo:5.1f} {mid:5.1f} {hi:5.1f}  tones {res[0][4]} {res[1][4]}")

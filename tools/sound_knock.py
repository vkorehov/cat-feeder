"""a knock test by microphone: record, find the knocks, the tones that ring after each (knock.py <name> [secs])"""
import subprocess, sys, wave
import numpy as np
D = __import__('os').environ.get('SOUND_DIR', '/tmp') + '/'
name, secs = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
f = D + 'knock_' + name + '.wav'
subprocess.run(['arecord', '-q', '-D', 'plughw:0,0', '-f', 'S16_LE', '-r', '44100', '-c', '1', '-d', str(secs), f], check=True)
w = wave.open(f); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768; w.close()
x -= x.mean(); R = 44100
env = np.sqrt(np.convolve(x ** 2, np.ones(220) / 220, 'same'))
floor = np.median(env); thr = max(floor * 8, env.max() * 0.25)
on, i = [], 0
while i < len(env):
    if env[i] > thr:
        on.append(i); i += int(0.35 * R)
    else:
        i += 1
print(f"{name}: {len(on)} knocks, peak {env.max():.3f}, floor {floor:.4f}")
acc = None
for o in on:
    s = x[o + int(0.004 * R):o + int(0.204 * R)]          # the ring after the hit itself (4 ms), 200 ms
    if len(s) < int(0.2 * R): continue
    sp = np.abs(np.fft.rfft(s * np.hanning(len(s)))); acc = sp if acc is None else acc + sp
    e = env[o:o + int(0.3 * R)]; pk = e.max(); below = np.where(e < pk / 10)[0]
    print(f"  knock at {o / R:5.2f} s: falls to 1/10 in {below[below > e.argmax()][0] / R * 1000 - e.argmax() / R * 1000 if len(below[below > e.argmax()]) else 300:4.0f} ms")
if acc is not None:
    fr = np.fft.rfftfreq(int(0.2 * R), 1 / R); q = acc.copy(); q[fr < 50] = 0; top = q.max(); pk = []
    for _ in range(8):
        j = int(q.argmax())
        if q[j] < top * 0.15: break
        pk.append((int(round(fr[j])), round(float(q[j] / top), 2))); q[max(0, j - 6):j + 7] = 0
    print("  tones (Hz, strength):", sorted(pk))
    bands = [(50, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 5000)]
    tot = (acc ** 2).sum()
    print("  energy:", ", ".join(f"{a}-{b} Hz {100 * (acc[(fr >= a) & (fr < b)] ** 2).sum() / tot:.0f} %" for a, b in bands))

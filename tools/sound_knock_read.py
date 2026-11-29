"""the tones after each knock in a recording made by knock.py, the hum under 150 Hz left out, against the quiet
stretches of the same recording (knock_read.py <name> ...)"""
import sys, wave
import numpy as np
D = __import__('os').environ.get('SOUND_DIR', '/tmp') + '/'
R = 44100; N = int(0.12 * R); fr = np.fft.rfftfreq(N, 1 / R)
for name in sys.argv[1:]:
    w = wave.open(D + 'knock_' + name + '.wav'); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768; w.close()
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / R); X[f < 150] = 0; y = np.fft.irfft(X, len(x))
    env = np.sqrt(np.convolve(y ** 2, np.ones(110) / 110, 'same')); floor = np.median(env); thr = max(floor * 6, env.max() * 0.2)
    on, i = [], 0
    while i < len(env) - N - 500:
        if env[i] > thr: on.append(i); i += int(0.3 * R)
        else: i += 1
    spec = lambda o: np.abs(np.fft.rfft(y[o:o + N] * np.hanning(N))) ** 2
    quiet = [o for o in range(0, len(y) - N, N) if env[o:o + N].max() < floor * 3]
    q = np.mean([spec(o) for o in quiet], axis=0) if quiet else np.ones(len(fr)) * 1e-12
    k = np.mean([spec(o + int(0.003 * R)) for o in on], axis=0) if on else q
    ratio = k / (q + 1e-15); ratio[fr < 150] = 0; ratio[fr > 6000] = 0
    pk, r2 = [], k.copy(); r2[(fr < 150) | (fr > 6000)] = 0; top = r2.max()
    for _ in range(7):
        j = int(r2.argmax())
        if r2[j] < top * 0.08: break
        pk.append((int(round(fr[j])), int(round(10 * np.log10(r2[j] / top))), int(round(10 * np.log10(ratio[j] + 1e-9))))); r2[max(0, j - 4):j + 5] = 0
    dec = []
    for o in on:
        e = env[o:o + int(0.25 * R)]; a = int(e.argmax()); b = np.where(e[a:] < e[a] / 10)[0]
        dec.append(int(b[0] / R * 1000) if len(b) else 250)
    print(f"{name}: {len(on)} knocks, level {20 * np.log10(env.max() + 1e-9):.0f} dB, ring falls to 1/10 in {sorted(dec)} ms")
    print("   tones Hz (dB under the strongest, dB over the quiet room):", sorted(pk))

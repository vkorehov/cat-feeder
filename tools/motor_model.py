"""pull-out torque of the 16HS2405L20 on the DRV8833 (no current regulation) for a drive waveform, by time simulation:
winding voltage = V x shape(electrical angle), current through R + L against the back EMF of a rotor turning at constant
speed with load angle d; torque = Kt (iB cos - iA sin); pull-out = the best d's MEAN torque; also the minimum of the
instantaneous torque at that d (ripple). Slow limit checked against the static figures."""
import numpy as np, sys
R, L, Kt, V, P = 25.0, 0.022, 0.147, 9.4, 50          # ohm, H, N.m/A per phase (= V.s/rad el... Ke per mech rad/P), V, pole pairs
def shape(th, kind, g):
    c, s = np.cos(th), np.sin(th)
    if kind == 'full':  # two-phase-on full steps: the vector at 45 deg + 90 k
        k = np.floor(th / (np.pi / 2)); a = np.pi / 4 + k * np.pi / 2
        return np.sign(np.cos(a)), np.sign(np.sin(a))
    return np.clip(g * c, -1, 1), np.clip(g * s, -1, 1)
def quant(th, n):       # n microsteps per full step: the angle held within each microstep
    q = np.pi / 2 / n
    return (np.floor(th / q) + 0.5) * q
def run(rate, kind, g=1.41, n=8):
    we = 2 * np.pi * rate / 4                          # electrical rad/s (4 full steps per el. turn)
    wm = we / P
    dt = 1 / (rate * 400.0); N = int(round(6 * 4 / rate / dt)); t = np.arange(N) * dt
    th = we * t
    thd = th if kind == 'full' else quant(th, n)
    ua, ub = shape(thd, kind, g)
    best = (-1, 0, 0)
    for d in np.radians(np.arange(0, 180, 3)):
        rot = th - d                                   # rotor electrical angle (lags the field by d)
        ea, eb = -Kt * wm * np.sin(rot), Kt * wm * np.cos(rot)
        ia = ib = 0.0; T = np.empty(N)
        for k in range(N):
            ia += (V * ua[k] - ea[k] - R * ia) / L * dt
            ib += (V * ub[k] - eb[k] - R * ib) / L * dt
            T[k] = Kt * (ib * np.cos(rot[k]) - ia * np.sin(rot[k]))
        m = T[N // 3:].mean()
        if m > best[0]: best = (m, T[N // 3:].min(), np.degrees(d))
    return best
if __name__ == '__main__':
    rates = [40, 80, 100, 120, 150, 200, 250, 320]
    drives = [('full', 0, 1), ('micro', 1.0, 8), ('micro', 1.41, 8), ('micro', 2.0, 8), ('micro', 4.0, 8), ('micro', 1.41, 4), ('micro', 1.41, 16), ('micro', 1.41, 2)]
    print('mean pull-out N.cm (min instantaneous at that load angle)')
    print(f"{'drive':22}" + ''.join(f"{r:>13}" for r in rates))
    for kind, g, n in drives:
        name = 'full steps' if kind == 'full' else f"micro {n} gain {int(g*100)} %"
        print(f"{name:22}" + ''.join("%7.2f(%5.2f)" % (lambda b: (b[0] * 100, b[1] * 100))(run(r, kind, g, n)) for r in rates))

#!/usr/bin/env python3
"""Drive the feeder's stepper from the bench: FT2232H channel A as GPIO -> TB6612FNG dual H-bridge -> motor.

The TB6612FNG, like the DRV8833 on the feeder board (its ISEN pins go straight to GND), does not regulate current: each
winding draws VM / its resistance. With VM = 9.4 V (the board's MT3608 output) the motor sees the same current, so the
torque measured here is the feeder's. Full steps, both windings on, as the board drives it.

Wiring: ADBUS0 AIN1, ADBUS1 AIN2, ADBUS2 BIN1, ADBUS3 BIN2; FTDI 3.3 V -> VCC, STBY, PWMA, PWMB; GNDs together;
VM = 9.4 V bench supply (limit 1 A); AO1/AO2 = coil A, BO1/BO2 = coil B.

Run with ~/.local/opt/ftdi-venv/bin/python (pyftdi):
    motor_bench.py hold [SECONDS]          both windings on at one step (holding torque), then off
    motor_bench.py run STEPS [RATE]        STEPS full steps (negative = backwards) at RATE steps/s, then off
    motor_bench.py swing STEPS [RATE]      STEPS forward, 0.5 s pause, STEPS back: the shaft ends where it started
    default RATE 100 steps/s with a 300 steps/s^2 ramp from 20 (the 16HS2405's optimum, 94 % torque);
    --accel A changes the ramp, --accel 0 = none
    --wave (one winding at a time) or --half (half steps, 400 per turn) after any of hold/run/swing
 motor_bench.py feed [STEPS] [PAUSE]  one serving from the centre (Hall home, both discs closed): STEPS one way,
                                         PAUSE s, 2 x STEPS the other way, PAUSE s, STEPS back to the centre.
                                         Default 1584 steps = 95 deg at the disc (30 : 1, V1 retrofit), pause 2 s;
                                         --rate R sets the step rate (default 184)
    motor_bench.py off                     all outputs low (windings free)
The outputs are always switched off at the end, also on Ctrl-C.
"""
import sys, time
from pyftdi.gpio import GpioMpsseController

URL = 'ftdi://ftdi:2232/1'                      # channel A
MASK = 0x0F                                     # ADBUS0..3
# AIN1 AIN2 BIN1 BIN2 as bits 0..3; two-phase full steps: A+B+, A-B+, A-B-, A+B-
STEPS = [0b0101, 0b0110, 0b1010, 0b1001]
# one winding at a time (wave drive, the feeder's normal battery mode: half the current, ~70 % of the torque): A+ B+ A- B-
WAVE = [0b0001, 0b0100, 0b0010, 0b1000]
# half steps (both, A, both, B ...): quieter and smoother, the one-winding half steps ~70 % torque
RATE, ACCEL = 100.0, 300.0                      # optimum for the 16HS2405 at 9.6 V: 94 % torque, ramped
FEED_STEPS = 1584                               # 95 deg at the disc x 30 / 1.8 deg (V1 + second axle 30 : 1, 2026-11-22; was 396 at 7.5 : 1)
FEED_RATE = 184.0                               # feed swing: full steps; 184 chosen by ear on the V1 30 : 1 train (user 2026-11-24; tried 80-280, 183, 366)
V0 = 20.0                                       # ramp start rate, steps/s
HALF = [0b0101, 0b0100, 0b0110, 0b0010, 0b1010, 0b1000, 0b1001, 0b0001]


def main():
    global STEPS
    accel = ACCEL
    if '--accel' in sys.argv:
        k = sys.argv.index('--accel')
        accel = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    rate_opt = None
    if '--rate' in sys.argv:                    # feed: step rate, steps/s
        k = sys.argv.index('--rate')
        rate_opt = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    if '--wave' in sys.argv:
        sys.argv.remove('--wave')
        STEPS = WAVE
    if '--half' in sys.argv:
        sys.argv.remove('--half')
        STEPS = HALF
    if len(sys.argv) < 2 or sys.argv[1] not in ('hold', 'run', 'swing', 'feed', 'off'):
        sys.exit(__doc__)
    g = GpioMpsseController()
    g.configure(URL, direction=MASK, frequency=1e6)
    try:
        if sys.argv[1] == 'hold':
            secs = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
            g.write(STEPS[0])
            print('holding at step 0 for %.0f s (Ctrl-C ends)' % secs, flush=True)
            time.sleep(secs)
        elif sys.argv[1] in ('run', 'swing', 'feed'):
            rate, pause = rate_opt or FEED_RATE, 0.5
            if sys.argv[1] == 'feed':
                a = int(sys.argv[2]) if len(sys.argv) > 2 else FEED_STEPS
                b = int(sys.argv[3]) if len(sys.argv) > 3 else a
                pause = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
                moves = [a, -(a + b), b]
            else:
                n = int(sys.argv[2])
                rate = float(sys.argv[3]) if len(sys.argv) > 3 else RATE
                moves = [n, -n] if sys.argv[1] == 'swing' else [n]
            step = 0                            # every run starts and (swing, feed) ends on STEPS[0]
            for k, m in enumerate(moves):
                if k:
                    print('pause %.1f s' % pause, flush=True)
                    g.write(STEPS[step % len(STEPS)])   # hold position during the pause
                    time.sleep(pause)
                d = 1 if m > 0 else -1
                t0 = t = time.monotonic()
                for i in range(abs(m)):
                    step += d
                    g.write(STEPS[step % len(STEPS)])
                    v = rate
                    if accel:                   # trapezoid: v = sqrt(v0^2 + 2 a s), s = steps to the nearer end
                        v = min(rate, (V0 * V0 + 2 * accel * min(i, abs(m) - 1 - i)) ** 0.5)
                    t += 1.0 / v
                    time.sleep(max(0.0, t - time.monotonic()))
                dt = time.monotonic() - t0
                print('%+d steps in %.2f s (%.0f steps/s, %.2f turns)' % (m, dt, abs(m) / dt, abs(m) / (50 * len(STEPS))), flush=True)
    except KeyboardInterrupt:
        print('stopped', flush=True)
    finally:
        g.write(0)
        g.close()
        print('outputs off', flush=True)


if __name__ == '__main__':
    main()

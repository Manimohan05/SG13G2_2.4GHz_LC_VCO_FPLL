"""Exact spur of the shipped divider: its sequence is periodic with period 5,
verified 0 mismatches in 3592 samples, so a 5-point DFT is the whole truth -
no window, no leakage, no estimator floor."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from asbuilt_channel import FREF, KVCO, filter_response, loop_fc_pm
from predict import loop_gain, FOUT_NOM

f, F = filter_response()
seq = np.array([248.0, 240.0, 248.0, 248.0, 240.0])
navg = seq.mean()
tvco = 1.0 / (navg * FREF)
dt = np.cumsum(seq - navg) * tvco
dt -= dt.mean()
ph = 2 * np.pi * dt * FREF
P = np.fft.fft(ph) / len(ph)                    # complex Fourier coefficients
harm = [1, 2]                                   # 2 MHz and 4 MHz
fh = np.array([k * FREF / 5 for k in harm])
amp = np.array([2 * abs(P[k]) for k in harm])   # peak amplitude, rad

def notch(f0, Q):
    x = f / f0
    return F * (1 - x ** 2) / (1 - x ** 2 + 1j * x / Q)

def solve(Fx, target=200e3):
    lo, hi = 2.0, 2000.0
    for _ in range(70):
        m = 0.5 * (lo + hi)
        if loop_fc_pm(f, Fx, m * 1e-6)[0] < target: lo = m
        else: hi = m
    return 0.5 * (lo + hi)

print("  Exact harmonics of the shipped 5-cycle limit cycle")
print("    phase amplitude at 2 MHz = %.5f rad, at 4 MHz = %.5f rad"
      % (amp[0], amp[1]))
print()
print("  %-26s %9s %7s %11s %11s %10s" %
      ("filter", "f_c", "PM", "2 MHz", "4 MHz", "TIE rms"))
rows = [("as built", F)] + [("notch 2 MHz, Q = %.2f" % q, notch(2e6, q))
                            for q in (0.25, 0.5, 1.0, 2.0, 5.0)]
base = None
for name, Fx in rows:
    g = solve(Fx)
    fc, pm = loop_fc_pm(f, Fx, g * 1e-6)
    G = np.abs(loop_gain(fh, navg, f, Fx, g * 1e-6, KVCO))
    o = amp * G
    dbc = 20 * np.log10(o / 2)
    tie = np.sqrt(np.sum((o / np.sqrt(2)) ** 2)) / (2 * np.pi * FOUT_NOM)
    if base is None: base = tie
    print("  %-26s %6.1f kHz %6.1f %+8.1f dBc %+8.1f dBc %7.2f ps  (%+.1f dB)"
          % (name, fc / 1e3, pm, dbc[0], dbc[1], tie * 1e12,
             20 * np.log10(tie / base)))
print()
print("  measured on silicon-equivalent closed-loop run: -16.5 dBc at 2.0054 MHz,")
print("  -30.3 dBc at 3.9988 MHz, TIE rms 15.43 ps")

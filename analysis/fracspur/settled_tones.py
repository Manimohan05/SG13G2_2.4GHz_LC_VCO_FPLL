#!/usr/bin/env python3
"""Tone spectrum of a PLL run over an explicit, genuinely settled window.

plot_pll_results.py locates its own window and on the rev-3 run chose
30-100 us while reporting lock at 72.21 us, so its tone list carries the
acquisition transient.  This takes the window as an argument.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "xschem", "top-pll", "plots"))
from plot_pll_results import read_raw, column, rising_edges, tones, phase_noise

raw, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
names, d = read_raw(raw)
t = d[:, 0]
clk = column(names, d, "clk_out", "xpll.clk_out", "v(clk_out)")
vc  = column(names, d, "xpll.vctrl", "vctrl", "v(xpll.vctrl)")

m = (t >= t0) & (t <= t1)
print("window        : %.1f - %.1f us  (%d points)" % (t0*1e6, t1*1e6, m.sum()))

# ---- V_CTRL spectrum, on the window's own grid (never resample coarse) ----
tw, vw = t[m], vc[m]
ng = m.sum()
tu = np.linspace(tw[0], tw[-1], ng)
vu = np.interp(tu, tw, vw)
vu = vu - vu.mean()
# remove a straight line: residual settling drift is not a tone
A = np.vstack([tu - tu.mean(), np.ones_like(tu)]).T
vu = vu - A @ np.linalg.lstsq(A, vu, rcond=None)[0]
w = np.hanning(ng)
V = np.abs(np.fft.rfft(vu * w) / (w.sum() / 2))
fv = np.fft.rfftfreq(ng, tu[1] - tu[0])
print("vctrl bin     : %.1f kHz   (detrended, %.3f mV rms after detrend)"
      % (fv[1]/1e3, vu.std()*1e3))
print()
print("  V_CTRL discrete tones (detrended, settled window)")
print("     frequency        amplitude")
sel = (fv > 50e3) & (fv < 12e6)
idx = np.argsort(-V[sel])[:400]
fs, Vs = fv[sel][idx], V[sel][idx]
keep = []
for f_, v_ in zip(fs, Vs):
    if all(abs(f_ - k) > 60e3 for k, _ in keep):
        keep.append((f_, v_))
    if len(keep) == 8:
        break
for f_, v_ in keep:
    print("     %8.4f MHz   %9.4f mV" % (f_/1e6, v_*1e3))

# ---- output phase tones from CLK_OUT edges in the same window ----
te = rising_edges(tw, clk[m])
print()
print("  CLK_OUT edges : %d" % len(te))
f, L, f0, tie, binw = phase_noise(te)
print("  carrier       : %.6f GHz, TIE rms %.2f ps, bin %.1f kHz"
      % (f0/1e9, tie*1e12, binw/1e3))
print()
print("  output discrete tones (integrated)")
print("     frequency        level")
for fq, lv in tones(te, n=8):
    print("     %8.4f MHz   %+8.1f dBc" % (fq/1e6, lv))

#!/usr/bin/env python3
"""Measure the ripple left on the VCO control line after lock.

The loop filter's job is to turn the charge pump's 10 MHz pulse train into a
quiet DC level. Whatever ripple survives lands straight on the varactor and
comes back out of the VCO as sidebands, at

    L_sideband = 20*log10( K_VCO * V_ripple_pk / (2 * f_ripple) )   [dBc]

so the ripple amplitude at the reference rate IS the reference spur, by a
different route than counting it in the output spectrum. Quoting both is a
useful cross-check: they are computed from different signals.

Two ripple components matter here:

    10 MHz   reference feedthrough - charge injected every reference cycle
             even when the loop is locked, from UP/DN mismatch and from the
             fixed switching charge of the pump.

     2 MHz   fractional. With N = 244.8 the first-order modulator's pattern
             repeats every 5 reference cycles (gcd(102, 255) = 51), so the
             quantisation error is periodic at 10 MHz / 5 = 2 MHz.

Earlier revisions showed a slow periodic disturbance on VCTRL on top of
these. That was traced to the reference and modulator cycles not closing,
and fixed; this script reports the low-frequency content too, so the fix
stays verified rather than remembered.

    python3 vctrl_ripple.py                              # the current run
    python3 vctrl_ripple.py --raw <file> --from 80u      # any raw, any window
    python3 vctrl_ripple.py --compare <older.raw>        # two runs side by side

Run inside the container, from anywhere.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")
sys.path.insert(0, os.path.join(ROOT, "analysis", "pll"))
from rawread import read_raw                      # noqa: E402

DEFAULT = os.path.join(
    SIMS, "tb_LC_VCO_FPLL_100u_v1_244p8_rev2_view.raw")
KVCO = 130.8e6
FREF = 10e6


def si(x):
    return float(str(x).replace("u", "e-6").replace("n", "e-9")
                 .replace("m", "e-3").replace("p", "e-12"))


def vctrl(path):
    names, d = read_raw(path)
    t = d[:, 0]
    hit = [i for i, n in enumerate(names)
           if n.lower().strip(")").endswith("vctrl")]
    if not hit:
        sys.exit("no vctrl column in %s\n  columns: %s" % (path, names))
    return t, d[:, hit[0]]


def tone(f, mag, f0, bw):
    """Peak magnitude within +-bw of f0."""
    k = np.flatnonzero(np.abs(f - f0) <= bw)
    return mag[k].max() if len(k) else 0.0


def report(path, t0, t1):
    t, v = vctrl(path)
    k = (t >= t0) & (t <= t1)
    if k.sum() < 1000:
        sys.exit("window %.1f-%.1f us holds only %d points"
                 % (t0 * 1e6, t1 * 1e6, k.sum()))
    t, v = t[k], v[k]

    # the transient is non-uniformly stepped; resample before the FFT
    n = len(t)
    tu = np.linspace(t[0], t[-1], n)
    vu = np.interp(tu, t, v)
    dt = tu[1] - tu[0]
    ac = vu - vu.mean()
    w = np.hanning(n)
    sp = np.fft.rfft(ac * w)
    f = np.fft.rfftfreq(n, dt)
    mag = np.abs(sp) / (w.sum() / 2.0)          # amplitude, volts peak

    bw = 4.0 / (tu[-1] - tu[0])                 # a few bins either side
    a_ref = tone(f, mag, FREF, bw)
    a_frac = tone(f, mag, 2e6, bw)
    lo = (f > 0) & (f < 500e3)
    a_lo = mag[lo].max() if lo.any() else 0.0
    f_lo = f[lo][np.argmax(mag[lo])] if lo.any() else 0.0

    print("  window        : %.1f - %.1f us  (%d points, %.0f ps steps)"
          % (t0 * 1e6, t1 * 1e6, n, dt * 1e12))
    print("  mean V_CTRL   : %.5f V" % vu.mean())
    print("  drift         : %+.3f mV  (last - first, 1 us averages)"
          % ((vu[-n // 50:].mean() - vu[:n // 50].mean()) * 1e3))
    print("  peak-to-peak  : %.3f mV      rms %.3f mV"
          % ((vu.max() - vu.min()) * 1e3, ac.std() * 1e3))
    print()
    print("  %-22s %12s %12s" % ("ripple component", "amplitude", "-> spur"))
    print("  " + "-" * 48)
    for tag, amp, fr in (("10 MHz reference", a_ref, FREF),
                         ("2 MHz fractional", a_frac, 2e6),
                         ("< 500 kHz (%.0f kHz)" % (f_lo / 1e3), a_lo,
                          max(f_lo, 1.0))):
        dbc = (20 * np.log10(KVCO * amp / (2 * fr))
               if amp > 0 else float("-inf"))
        print("  %-22s %9.4f mV %9.1f dBc" % (tag, amp * 1e3, dbc))
    return dict(mean=vu.mean(), pp=vu.max() - vu.min(), ref=a_ref,
                frac=a_frac, lo=a_lo, f_lo=f_lo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=DEFAULT)
    ap.add_argument("--compare", default=None,
                    help="a second raw to report alongside")
    ap.add_argument("--from", dest="t0", default="80u")
    ap.add_argument("--to", dest="t1", default="100u")
    a = ap.parse_args()
    t0, t1 = si(a.t0), si(a.t1)

    print("=" * 68)
    print("  CONTROL-VOLTAGE RIPPLE AFTER LOCK   (K_VCO = %.1f MHz/V)"
          % (KVCO / 1e6))
    print("=" * 68)
    print("\n  %s" % os.path.basename(a.raw))
    cur = report(a.raw, t0, t1)

    if a.compare:
        print("\n  %s" % os.path.basename(a.compare))
        old = report(a.compare, t0, t1)
        print("\n  change")
        print("  " + "-" * 48)
        for tag, k in (("10 MHz reference", "ref"), ("2 MHz fractional",
                                                     "frac"),
                       ("low-frequency", "lo")):
            if old[k] > 0 and cur[k] > 0:
                print("  %-22s %+9.1f dB" % (tag,
                                             20 * np.log10(cur[k] / old[k])))
    print("=" * 68)


if __name__ == "__main__":
    main()

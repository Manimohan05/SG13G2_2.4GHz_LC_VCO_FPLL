#!/usr/bin/env python3
"""Compare the three revisions' output phase spectra on ONE consistent basis.

The phase-noise figures quoted for this design across revisions - -100.8,
-104.6, -104.7, -109.0, -111.4, -114.6, -117.9 dBc/Hz - span 17 dB, and most
of that spread is method, not design. Each was read off the spectrum of a
transient's timing error, and that spectrum is a LINE spectrum: an ngspice
transient integrates no device noise, so what is being measured is
deterministic content, and its level per hertz falls as the FFT bin gets
narrower. Quote two runs analysed over different windows and you are
comparing bin widths.

This script removes that variable the way compare_designs.py removed the
K_VCO variable from the loop comparison: every run is analysed over the SAME
settled window with the SAME FFT length, so differences in the output are
differences in the design.

    window   30 - 100 us   (all three revisions lock by ~13 us)
    method   CLK_OUT rising-edge times -> phase error -> Hann-windowed FFT

Two outputs per run:

    L(f)          the per-hertz level at each offset. Bin-width dependent -
                  comparable BETWEEN these runs because the bin is now
                  identical, but NOT comparable with measured hardware or
                  with a PSS/pnoise result.

    tones         integrated power of the discrete spurs. Resolution
                  independent, and the honest number for a spur.

For the real noise floor, which this cannot give, use pll_phase_noise.py -
it computes the budget from ngspice .noise on the actual netlists.

    python3 compare_phase_noise.py
    python3 compare_phase_noise.py --from 40u --to 100u

Run inside the container, from anywhere. Reads ~1.3 GB per raw, one at a
time.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")
sys.path.insert(0, os.path.join(ROOT, "analysis", "pll"))
from rawread import read_raw                              # noqa: E402

RUNS = [
    ("published (Sep 27 run)", "tb_LC_VCO_FPLL_100u.raw"),
    ("committed ad831ea", "tb_LC_VCO_FPLL_100u_v1_244p8.raw"),
    ("this revision", "tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw"),
]
OFFSETS = [1e4, 1e5, 3e5, 1e6, 3e6]
FREF = 10e6


def si(x):
    return float(str(x).replace("u", "e-6").replace("n", "e-9")
                 .replace("m", "e-3").replace("k", "e3"))


def edges(path, t0, t1):
    """Interpolated CLK_OUT rising-edge times inside [t0, t1]."""
    names, d = read_raw(path)
    hit = [i for i, n in enumerate(names) if n.lower().strip(")") .endswith("clk_out")]
    if not hit:
        sys.exit("no clk_out in %s\n  columns: %s" % (path, names))
    t, v = d[:, 0], d[:, hit[0]]
    k = (t >= t0) & (t <= t1)
    t, v = t[k], v[k]
    thr = 0.5 * (v.min() + v.max())
    i = np.flatnonzero(np.diff((v > thr).astype(np.int8)) == 1)
    return t[i] + (thr - v[i]) * (t[i+1] - t[i]) / (v[i+1] - v[i])


def spectrum(te, nfft):
    """Phase error spectrum from edge times, on a fixed FFT length."""
    k = np.arange(len(te))
    # least-squares carrier: removes frequency offset and constant delay
    p = np.polyfit(k, te, 1)
    T0 = p[0]
    phi = 2 * np.pi * (te - np.polyval(p, k)) / T0      # radians
    n = min(len(phi), nfft)
    phi = phi[:n]
    w = np.hanning(n)
    sp = np.fft.rfft(phi * w)
    f = np.fft.rfftfreq(n, T0)
    # single-sideband phase noise, per hertz
    psd = (np.abs(sp) / (w.sum() / 2.0)) ** 2 / 2.0
    enbw = 1.0 / (n * T0) * (np.sum(w ** 2) * n / w.sum() ** 2)
    return f, psd / enbw, 1.0 / (n * T0), 1.0 / T0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="t0", default="30u")
    ap.add_argument("--to", dest="t1", default="100u")
    a = ap.parse_args()
    t0, t1 = si(a.t0), si(a.t1)

    print("=" * 78)
    print("  OUTPUT PHASE SPECTRUM - three revisions, one window, one bin")
    print("=" * 78)
    print("  window %.0f - %.0f us, identical for every run" % (t0*1e6, t1*1e6))
    print()

    # one pass to find the shortest edge count, so every FFT is the same length
    sets = []
    for tag, fn in RUNS:
        p = os.path.join(SIMS, fn)
        if not os.path.exists(p):
            print("  SKIP %-26s missing %s" % (tag, fn))
            continue
        te = edges(p, t0, t1)
        sets.append((tag, fn, te))
        print("  %-26s %7d edges" % (tag, len(te)))
    if not sets:
        sys.exit("no raw files found")
    nfft = min(len(te) for _, _, te in sets)
    print("\n  common FFT length: %d edges" % nfft)

    rows = []
    for tag, fn, te in sets:
        f, psd, binw, fc = spectrum(te, nfft)
        vals = []
        for off in OFFSETS:
            i = np.argmin(np.abs(f - off))
            vals.append(10 * np.log10(psd[i]))
        # strongest tone between 100 kHz and 5 MHz, integrated
        k = (f > 1e5) & (f < 5e6)
        j = np.argmax(psd[k] * binw)
        rows.append((tag, fc, binw, vals, f[k][j], 10*np.log10(psd[k][j]*binw)))

    print("\n  L(f), dBc/Hz   - bin %.1f kHz, identical for all three"
          % (rows[0][2] / 1e3))
    print("  " + "-" * 74)
    print("  %-26s %9s %9s %9s %9s %9s"
          % ("revision", "10 kHz", "100 kHz", "300 kHz", "1 MHz", "3 MHz"))
    for tag, fc, bw, vals, _, _ in rows:
        print("  %-26s %9.1f %9.1f %9.1f %9.1f %9.1f" % (tag, *vals))

    print("\n  carrier and strongest in-band tone (integrated, "
          "resolution independent)")
    print("  " + "-" * 74)
    print("  %-26s %14s %12s %10s" % ("revision", "carrier", "tone at", "level"))
    for tag, fc, bw, vals, ft, lt in rows:
        print("  %-26s %11.6f GHz %9.3f MHz %7.1f dBc"
              % (tag, fc / 1e9, ft / 1e6, lt))

    print()
    print("  These L(f) columns are comparable WITH EACH OTHER and with")
    print("  nothing else: the transient has no device noise, so they are a")
    print("  line spectrum measured at a fixed bin, not phase noise. For the")
    print("  noise floor use pll_phase_noise.py, which computes the budget")
    print("  from ngspice .noise on the real netlists.")
    print("=" * 78)


if __name__ == "__main__":
    main()

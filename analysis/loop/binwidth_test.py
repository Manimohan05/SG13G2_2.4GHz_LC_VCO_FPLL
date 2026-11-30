#!/usr/bin/env python3
"""Is the transient's output spectrum real phase noise, or a bin-width artefact?

This settles an argument that matters for how the results are reported, and
it settles it by measurement rather than assertion.

The test. Analyse ONE run over ONE window, and compute the spectrum of the
output timing error several times with different FFT lengths. Then look at
how the level at each offset moves:

    genuine noise PSD        level per hertz is INDEPENDENT of bin width.
                             Halve the bin and each bin holds half the
                             power, so W/Hz is unchanged.

    a discrete tone          level per hertz RISES as the bin narrows,
                             by 3 dB per halving, because all of the tone's
                             power stays in one bin while that bin covers
                             half the bandwidth.

So an offset whose L(f) holds still across a 4x change in bin width is
carrying real noise power. An offset that climbs 3 dB per halving is a tone
being misreported as noise.

Why this is not a quibble. An ngspice transient integrates no device noise -
no thermal noise in the filter resistors, no flicker in the charge pump, no
tank loss noise in the VCO. What it DOES contain is the delta-sigma
modulator's quantisation noise, which is deterministic in the simulator but
is a genuine, dominant phase-noise mechanism in a fractional-N PLL, shaped
by the loop exactly as it would be in silicon. So the transient spectrum is
not "not phase noise" - it is the delta-sigma contribution to phase noise,
measured correctly, plus spurs, with the device-noise contribution missing.

This script says which offsets are which.

    python3 binwidth_test.py
    python3 binwidth_test.py --raw <file> --from 30u --to 100u

Run inside the container. Reads ~1.3 GB.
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

DEFAULT = "tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw"
OFFSETS = [1e4, 3e4, 1e5, 3e5, 1e6, 2e6, 3e6]


def si(x):
    return float(str(x).replace("u", "e-6").replace("n", "e-9")
                 .replace("m", "e-3").replace("k", "e3"))


def edge_times(path, t0, t1):
    names, d = read_raw(path)
    hit = [i for i, n in enumerate(names)
           if n.lower().strip(")").endswith("clk_out")]
    if not hit:
        sys.exit("no clk_out column in " + path)
    t, v = d[:, 0], d[:, hit[0]]
    k = (t >= t0) & (t <= t1)
    t, v = t[k], v[k]
    thr = 0.5 * (v.min() + v.max())
    i = np.flatnonzero(np.diff((v > thr).astype(np.int8)) == 1)
    return t[i] + (thr - v[i]) * (t[i+1] - t[i]) / (v[i+1] - v[i])


def psd(te, n):
    """Single-sideband phase PSD over the first n edges."""
    te = te[:n]
    k = np.arange(n)
    p = np.polyfit(k, te, 1)
    T0 = p[0]
    phi = 2 * np.pi * (te - np.polyval(p, k)) / T0
    w = np.hanning(n)
    sp = np.abs(np.fft.rfft(phi * w)) / (w.sum() / 2.0)
    f = np.fft.rfftfreq(n, T0)
    enbw = (1.0 / (n * T0)) * (np.sum(w ** 2) * n / w.sum() ** 2)
    return f, (sp ** 2 / 2.0) / enbw, 1.0 / (n * T0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=DEFAULT)
    ap.add_argument("--from", dest="t0", default="30u")
    ap.add_argument("--to", dest="t1", default="100u")
    a = ap.parse_args()
    path = a.raw if os.path.isabs(a.raw) else os.path.join(SIMS, a.raw)
    t0, t1 = si(a.t0), si(a.t1)

    print("=" * 76)
    print("  BIN-WIDTH TEST - is the transient spectrum noise or tones?")
    print("=" * 76)
    print("  %s" % os.path.basename(path))
    print("  window %.0f - %.0f us" % (t0 * 1e6, t1 * 1e6))

    te = edge_times(path, t0, t1)
    print("  %d output edges\n" % len(te))

    lens = [len(te) // 8, len(te) // 4, len(te) // 2, len(te)]
    cols = []
    for n in lens:
        f, p, bw = psd(te, n)
        cols.append((bw, f, p))

    print("  L(f) in dBc/Hz at four FFT lengths")
    print("  " + "-" * 72)
    hdr = "  %-10s" % "offset"
    for bw, _, _ in cols:
        hdr += "%12s" % ("%.1f kHz" % (bw / 1e3))
    print(hdr + "%11s" % "verdict")
    print("  " + "-" * 72)

    for off in OFFSETS:
        vals = []
        for bw, f, p in cols:
            i = np.argmin(np.abs(f - off))
            vals.append(10 * np.log10(p[i]))
        # Bin width changes 8x across the sweep. Genuine noise power does
        # not move at all, so judge on the FULL spread, not first-vs-last -
        # a column that dips and recovers is still unstable.
        span = max(vals) - min(vals)
        if span < 2.0:
            v = "NOISE"
        elif vals[-1] - vals[0] > 6.0:
            v = "TONE"
        else:
            v = "UNSTABLE"
        line = "  %-10s" % ("%.0f kHz" % (off / 1e3) if off < 1e6
                            else "%.0f MHz" % (off / 1e6))
        for x in vals:
            line += "%12.1f" % x
        print(line + "%11s" % v)

    print("  " + "-" * 72)
    print("  bin width changes 8x left to right. A pure tone misreported as")
    print("  noise would climb about 9 dB across that; real noise power does")
    print("  not move at all.")
    print("=" * 76)


if __name__ == "__main__":
    main()

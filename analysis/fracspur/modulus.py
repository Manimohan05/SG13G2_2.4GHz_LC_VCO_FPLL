#!/usr/bin/env python3
"""Recover the per-reference-cycle divide ratio from an open-loop divider run."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "xschem", "top-pll", "plots"))
from plot_pll_results import read_raw, column

def edges(t, v, lo, hi):
    """Rising-edge times by linear interpolation through the midpoint."""
    th = 0.5 * (lo + hi)
    s = v > th
    idx = np.flatnonzero((~s[:-1]) & s[1:])
    t0, t1, v0, v1 = t[idx], t[idx + 1], v[idx], v[idx + 1]
    return t0 + (th - v0) * (t1 - t0) / (v1 - v0)

def modulus(raw, skip_frac=0.10, tvco=None):
    names, d = read_raw(raw)
    t = d[:, 0]
    fo = column(names, d, "freq_out", "v(freq_out)")
    eo = edges(t, fo, 0.0, 1.2)
    if tvco is None:
        try:
            fi = column(names, d, "freq_in", "v(freq_in)")
            ei = edges(t, fi, 0.0, 1.2)
            tvco = float(np.median(np.diff(ei)))
        except Exception:
            tvco = 408.827e-12
    per = np.diff(eo)
    n = per / tvco
    k = int(len(n) * skip_frac)          # drop serial-config load
    return eo, n[k:], tvco, len(eo)

if __name__ == "__main__":
    raw = sys.argv[1]
    eo, n, tvco, ne = modulus(raw)
    print("%s" % os.path.basename(raw))
    print("  freq_out edges : %d   (using %d after config skip)" % (ne, len(n)))
    print("  T_vco          : %.4f ps" % (tvco * 1e12))
    print("  mean N         : %.6f      std %.4f VCO cycles" % (n.mean(), n.std()))
    r = np.rint(n).astype(int)
    vals, cnt = np.unique(r, return_counts=True)
    print("  moduli         : %s" % {int(a): int(b) for a, b in zip(vals, cnt)})
    print("  max |n - round| : %.4f  (quantisation health)" % np.abs(n - r).max())
    err = np.cumsum(n - n.mean())
    print("  accumulated phase error : %.3f VCO cycles rms, %.3f peak"
          % (err.std(), np.abs(err).max()))

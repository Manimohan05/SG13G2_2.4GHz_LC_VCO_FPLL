#!/usr/bin/env python3
"""Compare the divider's pre- and post-layout 1 us runs at the shipped channel.

Reproduces the two tables in RESULTS.md, "The functional run at the shipped
channel".  Run from this directory:

    python divratio.py

Why the windows are forced equal: a fractional-N divider only averages to its
nominal N over a whole modulator cycle.  The pre run spans 1.6 us (15 output
periods, a full cycle) and the post run 1 us (9 periods, a partial one), so
their raw mean ratios differ - 244.80 against 245.33 - for a divider whose
per-period behaviour is identical.  Comparing raw averages across unequal
windows would report a parasitic effect that does not exist.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "analysis", "pll"))
from rawread import read_raw                                    # noqa: E402

SIM = os.path.join(REPO, "simulations")
T_IN = 408.827e-12      # freq_in period, from the PULSE line in both decks
V_THR = 0.6             # VDD/2 at 1.2 V
PRE = "tb_DSM_N_FREQ_DIV_gate.raw"
POST = "tb_DSM_N_FREQ_DIV_gate_PEX.raw"


def crossings(t, v, thr=V_THR, rising=True):
    """Linearly interpolated threshold crossings of v(t)."""
    want = 1 if rising else -1
    idx = np.nonzero(np.diff((v > thr).astype(np.int8)) == want)[0]
    return np.array([t[i] + (thr - v[i]) * (t[i + 1] - t[i]) / (v[i + 1] - v[i])
                     for i in idx if v[i + 1] != v[i]])


def out_edges(fname):
    names, d = read_raw(os.path.join(SIM, fname))
    t = d[:, names.index("time")]
    # ngspice can repeat a timepoint across an internal restart; keep the
    # strictly forward run so diff() stays positive.
    keep = np.concatenate(([True], np.diff(t) > 0))
    t, d = t[keep], d[keep]
    return t, crossings(t, d[:, names.index("v(freq_out)")])


def main():
    t_pre, pre = out_edges(PRE)
    t_post, post = out_edges(POST)
    n = min(len(pre), len(post))
    if n < 2:
        sys.exit("not enough output edges to compare")

    print(f"pre : {PRE}  t_end {t_pre[-1] * 1e9:.1f} ns, "
          f"{len(pre)} output edges")
    print(f"post: {POST}  t_end {t_post[-1] * 1e9:.1f} ns, "
          f"{len(post)} output edges")
    print(f"\nCompared over the same first {n - 1} output periods.\n")

    print("  cycle |       pre |      post |    delta")
    for i in range(n - 1):
        a = (pre[i + 1] - pre[i]) / T_IN
        b = (post[i + 1] - post[i]) / T_IN
        print(f"  {i:5d} | {a:9.5f} | {b:9.5f} | {b - a:+8.1e}")

    n_pre = (pre[n - 1] - pre[0]) / (n - 1) / T_IN
    n_post = (post[n - 1] - post[0]) / (n - 1) / T_IN
    print(f"\n  mean over those {n - 1} periods: "
          f"pre {n_pre:.6f}, post {n_post:.6f}")
    print(f"  difference {n_post - n_pre:+.2e}  "
          f"({(n_post - n_pre) / n_pre * 1e6:+.2f} ppm)")

    print("\n  edge |        pre |       post |    delta")
    for i in range(n):
        print(f"  {i:5d} | {pre[i] * 1e9:9.4f} ns | {post[i] * 1e9:9.4f} ns | "
              f"{(post[i] - pre[i]) * 1e12:+7.1f} ps")
    lat = (post[:n] - pre[:n]) * 1e12
    print(f"\n  latency: mean {lat.mean():+.1f} ps, "
          f"spread {lat.max() - lat.min():.1f} ps")

    # Only the pre run spans a full modulator cycle, so only it can state N.
    full = (pre[-1] - pre[0]) / (len(pre) - 1) / T_IN
    print(f"\n  pre, all {len(pre) - 1} periods (full modulator cycle): "
          f"N = {full:.6f}")
    print(f"  target 244.800000 -> {(full - 244.8) / 244.8 * 1e6:+.2f} ppm")
    print("  (the post run is 9 periods and cannot state N; what it shows is "
          "that\n   the per-period sequence is identical, so the average must "
          "be too)")


if __name__ == "__main__":
    main()

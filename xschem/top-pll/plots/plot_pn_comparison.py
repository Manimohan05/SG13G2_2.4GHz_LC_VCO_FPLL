#!/usr/bin/env python3
"""Published vs current output spectrum, computed identically and on shared axes.

Why this exists
---------------
The paper-era figure (images/results/prelayout_phase_noise_with_tone_1.png, Sep 2026) and
the current one (figures/pll_phase_noise.png, Nov 2026) were made by different
scripts, and neither pins its axes - matplotlib autoscaled each to its own data.
The September plot starts at ~400 kHz and bottoms at -160 dBc/Hz; the November
one starts at 10 kHz and bottoms at -200. Put side by side they look like two
different measurements of different things, and the one real difference between
them - the dominant tone moving from 5 MHz to 2 MHz - is lost in the axis change.

This script reads both raws, runs them through the *same* settled-window finder,
the same edge extraction and the same Welch estimator, and draws them on one set
of pinned axes so the comparison is honest.

    python3 plot_pn_comparison.py                      # uses the default pair
    python3 plot_pn_comparison.py --published A.raw --current B.raw

What the curve is, and is not
-----------------------------
It is the spectrum of CLK_OUT's timing error: edge times -> timing error ->
phase -> Welch PSD. An ngspice transient integrates NO device noise, so the
continuum between the tones is leakage, not a noise density, and its level
moves with FFT bin width. Only the discrete tones - printed as a table by this
script - are resolution independent. For an actual noise density see
analysis/loop/pll_phase_noise.py, and for the VCO term that dominates it see
analysis/loop/vco_leeson.py.
"""
import argparse
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plot_pll_results import (read_raw, column, find_settled, rising_edges,
                              phase_noise, tones, at)          # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SIMS = os.path.join(REPO, "simulations")

C_PUB = "#0E7490"     # teal    - published
C_CUR = "#BE123C"     # crimson - current


def analyse(path, label, cache_dir=None):
    """Edge-timing spectrum of one raw, with the same treatment for every file.

    Reading a 1.5 GB rawfile takes minutes, so the derived spectrum is cached
    next to the figure; delete the .npz to force a re-read.
    """
    cache = None
    if cache_dir:
        cache = os.path.join(cache_dir, os.path.basename(path) + ".pn.npz")
        if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(path):
            z = np.load(cache, allow_pickle=True)
            print("  %-22s %s  (cached)" % (label, os.path.basename(path)))
            return dict(label=label, f=z["f"], L=z["L"], f0=float(z["f0"]),
                        binw=float(z["binw"]), tones=z["tones"])
    names, d = read_raw(path)
    t = d[:, 0]
    vctrl = column(names, d, "v(xpll.vctrl)", "v(vctrl)")
    clk = column(names, d, "v(clk_out)", "v(fout)")
    t_lock, settled = find_settled(t, vctrl)
    t0 = min(t_lock * 1.3, t[0] + 0.3 * (t[-1] - t[0]))
    m = t >= t0
    te = rising_edges(t[m], clk[m])
    f, L, f0, jit, binw = phase_noise(te)
    tn = tones(te)
    del names, d, t, vctrl, clk
    print("  %-22s %s" % (label, os.path.basename(path)))
    print("    lock %.2f us, settled %.5f V, carrier %.6f GHz, %d edges"
          % (t_lock * 1e6, settled, f0 / 1e9, len(te)))
    print("    analysed %.1f us to end, bin width %.1f kHz"
          % (t0 * 1e6, binw / 1e3))
    if cache:
        np.savez_compressed(cache, f=f, L=L, f0=f0, binw=binw,
                            tones=np.asarray(tn, dtype=float))
    return dict(label=label, f=f, L=L, f0=f0, binw=binw, tones=tn)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--published",
                    default=os.path.join(SIMS, "tb_LC_VCO_FPLL_100u.raw"))
    # The finalised integrated run: as-fabricated pump + 5th-order filter +
    # rev-1 divider (analysis/loop/RESULTS_100u_asbuilt_pump.txt).  The old
    # default named the superseded rev2 raw, which is no longer in the tree,
    # so the documented no-argument invocation could not run.
    ap.add_argument("--current", default=os.path.join(
        SIMS, "tb_LC_VCO_FPLL_100u_v1pump_5thLF.raw"))
    ap.add_argument("-o", "--out", default=os.path.join(
        REPO, "images", "results",
        "phase_noise_published_vs_current.png"))
    a = ap.parse_args()

    print("=" * 74)
    print("  OUTPUT TIMING-ERROR SPECTRUM  -  published vs current, same method")
    print("=" * 74)
    cache_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(cache_dir, exist_ok=True)
    runs = [analyse(a.published, "published (SMACD 2026)", cache_dir),
            analyse(a.current, "this revision", cache_dir)]

    print("\n  dominant discrete tones - resolution independent, unlike the curve")
    print("  %-26s %14s %14s" % ("", runs[0]["label"], runs[1]["label"]))
    for i in range(6):
        row = []
        for r in runs:
            row.append("%.4f MHz %6.1f dBc" % (r["tones"][i][0] / 1e6,
                                               r["tones"][i][1])
                       if i < len(r["tones"]) else "")
        print("  %-26s %14s %14s" % ("", row[0], row[1]))

    fig, ax = plt.subplots(figsize=(9.5, 5.6), dpi=200)
    for r, c in zip(runs, (C_PUB, C_CUR)):
        ax.semilogx(r["f"], r["L"], color=c, lw=1.1, label=r["label"], zorder=3)
    for r, c, dy in zip(runs, (C_PUB, C_CUR), (34, -34)):
        v = at(r["f"], r["L"], 1e6)
        print("  L(1 MHz), same estimator : %-26s %+.1f dBc/Hz"
              % (r["label"], v))
        ax.plot([1e6], [v], "o", color=c, ms=6, zorder=6)
        # NOT labelled dBc/Hz on purpose.  README section 9.4 lists the
        # continuum of this spectrum as "not a valid quantity": an ngspice
        # transient integrates no device noise, so the level between the
        # tones is deterministic leakage spread over whatever bin width was
        # chosen, and it moves ~17 dB with window and estimator.  The two
        # curves are comparable to EACH OTHER because the estimator is
        # identical; neither is comparable to the -107.2 dBc/Hz device-noise
        # budget in the same section.  Writing "dBc/Hz" here invited exactly
        # that comparison.
        ax.annotate("%.1f @ 1 MHz\nsame estimator, not a density" % v,
                    (1e6, v),
                    textcoords="offset points", xytext=(-46, dy), color=c,
                    fontsize=8.5, ha="center", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white",
                              ec=c, lw=0.6, alpha=0.9),
                    arrowprops=dict(arrowstyle="-", lw=0.7, color=c))

    # pinned, so the two runs are directly comparable
    ax.set_xlim(1e4, 1.5e9)
    ax.set_ylim(-200, -30)
    ax.xaxis.set_major_formatter(ticker.EngFormatter(sep="\u2009"))
    ax.set_xlabel("offset frequency (Hz)")
    ax.set_ylabel(r"$\mathcal{L}(f)$ (dBc/Hz)")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    ax.set_title("Output timing-error spectrum, identical analysis, pinned axes\n"
                 "the continuum is leakage, not a noise floor - only the tones "
                 "are resolution independent", fontsize=9)
    fig.tight_layout()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    fig.savefig(a.out)
    fig.savefig(os.path.splitext(a.out)[0] + ".pdf")
    print("\n  wrote %s" % a.out)
    print("=" * 74)


if __name__ == "__main__":
    main()

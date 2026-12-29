#!/usr/bin/env python3
"""Plot the measured VCO phase noise against its numerical floor and Leeson.

Reads pn_curves.npz, written by pn_extract.py.

Four things are drawn, and the figure only makes its point with all four:

    measured        the transient-noise run - the result
    numerical floor the noiseless control run - how far below the result the
                    simulator's own truncation error sits
    1/f^2 fit       the least-squares asymptote L(1 MHz) is actually read from
    Leeson F=1      the hard thermal floor of this tank, for scale

    python3 plot_pn.py
"""
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

HERE = os.path.dirname(os.path.abspath(__file__))

# validated with the dataviz palette checker (light surface, categorical):
# all six checks pass, worst adjacent dE 30.0 normal / 24.0 protan
C_MEAS = "#1A6FBF"      # measured - the hero series
C_FIT = "#C25608"       # the fitted asymptote
C_CTX = "#8A8F98"       # context: floors and references, deliberately recessive

NFFT_MAIN = 2048        # 22 Welch segments - the smoothest of the three
FIT_LO, FIT_HI = 1e6, 1e8
F0, Q, RP, VD = 2.4334e9, 16.91, 989.0, 0.7785
K_B = 1.380649e-23


def leeson(df, f_factor):
    p_sig = VD ** 2 / (2 * RP)
    return 10 * np.log10((2 * f_factor * K_B * 300.15 / p_sig)
                         * (F0 / (2 * Q * df)) ** 2)


def main():
    d = np.load(os.path.join(HERE, "pn_curves.npz"))
    fn, ln = d[f"noisy_{NFFT_MAIN}"]
    fq, lq = d[f"quiet_{NFFT_MAIN}"]

    # refit here so the drawn line is the one the number comes from
    j = np.arange(len(fn))
    m = (j >= 3) & (fn >= FIT_LO) & (fn <= FIT_HI)
    slope, icept = np.linalg.lstsq(
        np.vstack([np.log10(fn[m]), np.ones(m.sum())]).T, ln[m], rcond=None)[0]
    l1 = slope * 6.0 + icept

    band = (fn > 0)
    fig, ax = plt.subplots(figsize=(7, 4.6))
    plt.rcParams.update({"figure.dpi": 300})

    # ---- context first, so the measured curve sits on top
    ax.semilogx(fq[band], lq[band], color=C_CTX, lw=1.1, ls=":", zorder=2,
                label="numerical floor (noise sources off)")

    ff = np.logspace(5, 8.1, 200)
    ax.semilogx(ff, leeson(ff, 1.0), color=C_CTX, lw=1.1, ls="-.", zorder=2,
                label="Leeson thermal floor, $F$ = 1")

    # ---- the measurement
    ax.semilogx(fn[band], ln[band], color=C_MEAS, lw=1.3, zorder=4,
                label="measured (VACASK transient noise)")

    # ---- the asymptote the number is read from
    ffit = np.logspace(np.log10(FIT_LO), np.log10(FIT_HI), 50)
    ax.semilogx(ffit, slope * np.log10(ffit) + icept, color=C_FIT, lw=2.0,
                ls="--", zorder=5,
                label=f"$1/f^2$ fit, {slope:.1f} dB/decade")

    # ---- the headline point, direct-labelled.  Kept hard left: the legend
    # ---- occupies the lower left and the curves fill the upper right.
    ax.plot([1e6], [l1], "o", color=C_FIT, ms=7, zorder=6,
            markeredgecolor="white", markeredgewidth=1.2)
    ax.annotate(f"$\\mathcal{{L}}$(1 MHz) = {l1:.1f} dBc/Hz",
                xy=(1e6, l1), xytext=(1.18e5, -99),
                fontsize=9.5, color=C_FIT, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=C_FIT, lw=1.3,
                                connectionstyle="arc3,rad=-0.18"))

    # ---- the margin, drawn rather than asserted: this is what the control run
    # ---- bought, and it is the reason the measured curve can be quoted at all
    fm = 6e6
    y_hi = float(np.interp(np.log10(fm), np.log10(fn[band]), ln[band]))
    y_lo = float(np.interp(np.log10(fm), np.log10(fq[band]), lq[band]))
    ax.annotate("", xy=(fm, y_hi), xytext=(fm, y_lo),
                arrowprops=dict(arrowstyle="<->", color=C_CTX, lw=1.2))
    ax.text(fm * 1.16, (y_hi + y_lo) / 2,
            f"{y_hi - y_lo:.0f} dB of margin\nover the numerical floor",
            fontsize=8.3, color="#5b6069", va="center")

    ax.set_xlim(1e5, 1.2e8)
    ax.set_ylim(-278, -88)
    ax.set_xlabel("Offset frequency from carrier (Hz)", fontsize=10)
    ax.set_ylabel(r"$\mathcal{L}(f)$   (dBc/Hz)", fontsize=10)
    ax.set_title(f"LC-VCO phase noise, $f_0$ = {F0/1e9:.4f} GHz   "
                 "|   10 $\\mu$s VACASK transient noise", fontsize=10, pad=9)
    ax.xaxis.set_major_formatter(ticker.EngFormatter())
    ax.grid(True, which="major", alpha=0.3, lw=0.6)
    ax.grid(True, which="minor", alpha=0.13, lw=0.4)
    ax.legend(fontsize=8.2, loc="lower left", framealpha=0.94)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    fig.tight_layout(pad=0.6)
    for ext in ("png", "pdf"):
        p = os.path.normpath(os.path.join(
            HERE, "..", "..", "..", "images", "results",
            f"vco_phase_noise_vacask.{ext}"))
        fig.savefig(p, dpi=300, bbox_inches="tight")
        print(f"  wrote {p}")
    plt.close(fig)


if __name__ == "__main__":
    main()

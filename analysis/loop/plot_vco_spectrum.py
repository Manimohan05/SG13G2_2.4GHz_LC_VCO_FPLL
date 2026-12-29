#!/usr/bin/env python3
"""Plot the LC-VCO output spectrum from the standalone testbench FFT.

Input: simulations/fft_output_standalone.txt, written by
simulations/LC_VCO_tb.spice (blackman window, 500 ns transient with the
first 100 ns discarded). ngspice's wrdata writes one x column per vector,
so the columns are  f, f, f, power_out_db  and only the first and last
are used.

    cd simulations && ngspice -b LC_VCO_tb.spice

Writes images/vco/vco_output_spectrum.png.

READ docs/measurement_methods.md section 5 BEFORE quoting anything off
the skirts of this plot. A .tran integrates no device noise, so the level
*between* the tones is not a noise density - it is deterministic and
numerical power divided among the bins, and it moves when you change the
FFT length. The carrier frequency and the harmonic levels are real; the
floor is not phase noise.
"""
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(ROOT, "simulations", "fft_output_standalone.txt")
OUT = os.path.join(ROOT, "docs", "img", "vco_output_spectrum.png")


def main() -> None:
    d = np.loadtxt(SRC)
    f = d[:, 0]
    db = d[:, -1]

    bin_hz = f[1] - f[0]

    band = (f >= 2.30e9) & (f <= 2.60e9)
    pk = np.argmax(db[band])
    f_pk = f[band][pk]
    db_pk = db[band][pk]

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12.5, 5.0), gridspec_kw={"width_ratios": [1.15, 1]})

    # wide view: carrier and harmonics
    wide = f <= 12e9
    ax1.plot(f[wide] / 1e9, db[wide], lw=0.7, color="#1f77b4")
    ax1.set_xlabel("Frequency (GHz)")
    ax1.set_ylabel("Output power (dB, relative to full scale)")
    ax1.set_title("Full spectrum - carrier and harmonics")
    ax1.grid(True, ls=":", alpha=0.6)
    ax1.set_ylim(-200, 10)
    for n in (1, 2, 3, 4):
        fh = n * f_pk / 1e9
        if fh <= 12:
            ax1.axvline(fh, color="#d62728", ls="--", lw=0.8, alpha=0.5)
            ax1.annotate(f"{n}f$_0$" if n > 1 else "f$_0$",
                         xy=(fh, 2), ha="center", fontsize=8, color="#d62728")

    # zoom: the carrier
    z = (f >= 2.34e9) & (f <= 2.54e9)
    ax2.plot(f[z] / 1e9, db[z], lw=1.1, color="#1f77b4")
    ax2.set_xlabel("Frequency (GHz)")
    ax2.set_title("Carrier, 2.34 - 2.54 GHz")
    ax2.grid(True, ls=":", alpha=0.6)
    ax2.set_ylim(-200, 10)
    ax2.axvline(f_pk / 1e9, color="#d62728", ls="--", lw=1.0)
    ax2.annotate(f"{f_pk/1e9:.4f} GHz\n{db_pk:.1f} dB",
                 xy=(f_pk / 1e9, db_pk), xytext=(10, -30),
                 textcoords="offset points", fontsize=9, color="#d62728",
                 arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9))

    fig.suptitle("LC-VCO output spectrum, pre-layout "
                 f"(LC_VCO_tb.spice, {bin_hz/1e6:.2f} MHz bins)",
                 fontsize=12)
    fig.text(0.5, 0.005,
             "The level between tones is not a noise density - a .tran "
             "integrates no device noise. See docs/measurement_methods.md section 5.",
             ha="center", fontsize=8.5, style="italic", color="#555")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(OUT, dpi=160)
    print(f"carrier {f_pk/1e9:.4f} GHz at {db_pk:.2f} dB, bin {bin_hz/1e6:.3f} MHz")
    print(f"wrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

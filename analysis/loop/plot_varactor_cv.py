#!/usr/bin/env python3
"""Plot the measured differential varactor C-V against the published curve.

Reads simulations/varactor_cv.csv, which is produced by
simulations/LC_VCO_varactor_tb.spice (see docs/measurement_methods.md 7a):
the pair XC2 || XC3 driven by a differential AC current at 2.44 GHz with
VCTRL as the AC virtual ground, exactly as the pair sits inside LC_VCO.

The published figure (paper Fig. 6, reproduced as
xschem/lc-vco/images/Varicap_Range.png) gives 200 fF at 0 V falling to
70 fF at 1.2 V. This run gives 281.8 fF falling to 177.7 fF. Both are
plotted so the disagreement is visible rather than buried in a table.

Writes docs/img/varactor_cv_measured_vs_published.png.
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CSV = os.path.join(ROOT, "simulations", "varactor_cv.csv")
OUT = os.path.join(ROOT, "docs", "img", "varactor_cv_measured_vs_published.png")

# Published endpoints, paper Sec. III.C: "two parallel varicaps ... a
# capacitance change of 70-200 fF". Only the two endpoints are quoted in
# the text, so the published trace is drawn as the endpoints alone.
PUB_V = [0.0, 1.2]
PUB_C = [200.0, 70.0]


def main() -> None:
    v, c = [], []
    with open(CSV, newline="") as fh:
        for row in csv.reader(fh):
            if not row or not row[0] or row[0].lstrip().startswith("V_CTRL"):
                continue
            # header line is space-separated, data lines comma-separated
            if len(row) < 2:
                continue
            try:
                v.append(float(row[0]))
                c.append(float(row[1]) * 1e15)  # F -> fF
            except ValueError:
                continue

    if not v:
        raise SystemExit(f"no data parsed from {CSV}")

    fig, ax = plt.subplots(figsize=(8.5, 5.0))

    ax.plot(v, c, "o-", color="#1f77b4", lw=2, ms=5,
            label=f"measured, differential pair at 2.44 GHz "
                  f"({c[0]:.1f} to {c[-1]:.1f} fF)")
    ax.plot(PUB_V, PUB_C, "s--", color="#d62728", lw=2, ms=7,
            label="published, paper Sec. III.C (200 to 70 fF)")

    ax.set_xlabel("V$_{CTRL}$  (V)")
    ax.set_ylabel("Differential varactor capacitance  (fF)")
    ax.set_title("Varactor C-V: this netlist versus the published figure")
    ax.grid(True, ls=":", alpha=0.6)
    ax.set_xlim(-0.02, 1.22)
    ax.legend(loc="upper right", fontsize=9)

    swing_m = c[0] - c[-1]
    swing_p = PUB_C[0] - PUB_C[1]
    ax.annotate(
        f"swing  {swing_m:.1f} fF measured  vs  {swing_p:.1f} fF published\n"
        f"absolute level differs by ~{c[0] - PUB_C[0]:+.0f} fF at 0 V",
        xy=(0.03, 0.04), xycoords="axes fraction", fontsize=9,
        bbox=dict(boxstyle="round,pad=0.4", fc="#fff8dc", ec="#999"))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.tight_layout()
    fig.savefig(OUT, dpi=160)
    print(f"measured {c[0]:.1f} -> {c[-1]:.1f} fF  (swing {swing_m:.1f} fF)")
    print(f"published {PUB_C[0]:.0f} -> {PUB_C[1]:.0f} fF  (swing {swing_p:.0f} fF)")
    print(f"wrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

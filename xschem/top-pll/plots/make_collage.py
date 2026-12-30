#!/usr/bin/env python3
"""Build the combined results figure (README Figure 16a).

Places the three result panels side by side:

    phase noise  |  reference spur  |  LC-VCO tuning, pre- vs post-layout

The first two come from ``plot_pll_results.py`` (run that first), the third
is produced by ``plot_vco_paper.py``.

    python make_collage.py
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

HERE = os.path.dirname(os.path.abspath(__file__))
FIG  = os.path.normpath(os.path.join(HERE, "..", "..", "..",
                                     "images", "results"))

PANELS = [
    # NOT pll_phase_noise.png, and not captioned "closed-loop phase noise".
    # That figure is the continuum of a transient's timing-error spectrum,
    # which README section 9.4 lists as not a valid quantity - a transient
    # integrates no device noise, so no level on it is a noise density. The
    # published-vs-current comparison is the honest panel: one estimator for
    # both runs, so the difference between the curves is a real result.
    (os.path.join(FIG, "phase_noise_published_vs_current.png"),
     "(a) output timing-error spectrum, published vs this revision"),
    (os.path.join(FIG, "pll_reference_spur.png"),
     "(b) output spectrum and reference spur"),
    (os.path.join(FIG, "vco_tuning_pre_vs_post.png"),
     "(c) LC-VCO tuning, pre- vs post-layout"),
]

OUT = os.path.normpath(
    os.path.join(FIG, "results_summary_collage.png"))


def main():
    missing = [p for p, _ in PANELS if not os.path.exists(p)]
    if missing:
        sys.exit("missing panel(s):\n  " + "\n  ".join(missing) +
                 "\n\nrun plot_pll_results.py (and plot_vco_paper.py) first")

    fig, axes = plt.subplots(1, len(PANELS), figsize=(16.5, 4.2))
    for ax, (path, caption) in zip(axes, PANELS):
        ax.imshow(mpimg.imread(path))
        ax.set_axis_off()
        ax.set_title(caption, fontsize=10, pad=6)

    fig.tight_layout()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT, dpi=200, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    print("  wrote " + OUT)


if __name__ == "__main__":
    main()

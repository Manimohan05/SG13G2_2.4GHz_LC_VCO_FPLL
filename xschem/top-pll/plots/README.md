# Top-level PLL plots

## Current

Everything quoted in §9.2 - §9.5 of the top-level README comes from **one** script.

```bash
cd xschem/top-pll/plots
python plot_pll_results.py ../../../simulations/tb_LC_VCO_FPLL_100u_v1_244p8.raw
python make_collage.py          # rebuilds images/results/results_summary_collage.png
```

| Script | Produces | README figure |
|---|---|---|
| `plot_pll_results.py` | `figures/pll_vctrl_transient.{png,pdf}` | Figure 14 |
| | `figures/pll_phase_noise.{png,pdf}` | Figure 15 |
| | `figures/pll_reference_spur.{png,pdf}` | Figure 16 |
| `make_collage.py` | `../../../images/results/results_summary_collage.png` | Figure 16a |

`plot_pll_results.py` reads the raw file once and derives the lock point, the settled
window, the carrier, the phase-noise spectrum and the spur levels from that single pass,
so the three figures are guaranteed to describe the same window. Useful options:

```
--outdir DIR        where the figures go          (default: ./figures)
--fref HZ           reference frequency           (default: 10e6)
--offsets LIST      phase-noise offsets to report (default: 1e5,3e5,1e6,3e6,1e7)
--published-spur DB dotted comparison line        (default: -40.2)
```

Offsets narrower than three FFT bins are reported as unresolvable rather than printed,
which is why 100 kHz is skipped on the 100 µs run.

Requires `numpy`, `scipy`, `matplotlib` and `scienceplots`.

## Archived

`prelayout/` holds an earlier analysis round with its own README. The scripts that
produced it - `plot_vctrl_transient.py`, `plot_phase_noise_settled.py`,
`plot_reference_spur.py`, `verify_reference_spur.py` - are **superseded by
`plot_pll_results.py`** and are kept only because `PRELAYOUT_100us.md` cites them as the
provenance of its numbers. Do not use them for new results: they each re-implemented the
raw reader and the edge detector, and `plot_phase_noise_settled.py` defaulted to a 55-75 µs
window whose FFT bins are 400 kHz wide, which is too coarse to read a 1 MHz offset. That is
the origin of the −104.7 dBc/Hz figure an earlier README revision quoted; see §9.4.

The remaining scripts here (`plot_vco_paper.py`, `plot_lock_time.py`, `Visualiser.py`,
`plot_paper_*.py`) cover the VCO and the paper figures and are unaffected.

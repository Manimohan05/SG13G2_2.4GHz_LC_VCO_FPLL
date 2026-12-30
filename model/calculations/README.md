# Sizing notebooks

| Notebook | What it derives |
|---|---|
| [`LC_VCO/sizing.ipynb`](LC_VCO/sizing.ipynb) | Cross-coupled pair and tail sizing from the tank's negative-resistance requirement |
| [`LC_VCO/analysis.ipynb`](LC_VCO/analysis.ipynb) | Tank Q, swing and start-up margin against bias |
| [`CP/sizing.ipynb`](CP/sizing.ipynb) | Charge-pump output devices for matching and output impedance |
| [`PLL/pll_loop_filter.ipynb`](PLL/pll_loop_filter.ipynb) | Loop-filter component values from the target f<sub>c</sub> and phase margin |
| [`ihp-sg13g2_lookup/`](ihp-sg13g2_lookup/) | gm/I<sub>D</sub> lookup tables for the SG13G2 low-voltage devices, and the sweeps that build them |

The high-voltage lookup tables are gitignored: no hv MOS appears in this design,
so the 140 MB would never be read. Regenerate them with
`techsweep_sg13_hv_*.spice` followed by `techsweep_txt_to_mat.ipynb` if ever
needed. See [`ihp-sg13g2_lookup/README.md`](ihp-sg13g2_lookup/README.md).

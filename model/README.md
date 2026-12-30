# Analytical models and hand calculations

The sizing work that preceded the schematics, kept so the numbers in the design
can be traced back to where they came from. Nothing here is in the simulation or
verification path.

| Folder | Contents |
|---|---|
| [`calculations/`](calculations/) | Jupyter notebooks: per-block sizing, loop-filter design, and the gm/I<sub>D</sub> lookup tables they draw on |
| [`qucs_ind/`](qucs_ind/) | Qucs-S schematic that drives the extracted inductor model as a 2-port, for cross-checking `em/` against the S-parameters |
| [`qucs_freq_divider/`](qucs_freq_divider/) | Qucs-S models of the divider chain: ÷4/÷5 prescaler, mod-7 counter and the 240/248 divider |

The loop bandwidth and phase margin in [`calculations/PLL/`](calculations/PLL/)
are design targets. The values the README reports are measured instead, by
sweeping the real netlists in ngspice - see
[`analysis/loop/`](../analysis/loop/).

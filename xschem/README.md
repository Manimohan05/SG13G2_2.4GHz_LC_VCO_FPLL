# Schematics

Every schematic and symbol in this design, grouped one folder per block. These
are the authority: `spice/` and `simulations/` are netlisted from here, and
`lvs/` compares the layouts in `gds/` against the result.

| Folder | Cell | Notes |
|---|---|---|
| [`lc-vco/`](lc-vco/) | `LC_VCO` | Cross-coupled oscillator, varactor pair and the 4 nH spiral |
| [`phase-freq-detector/`](phase-freq-detector/) | `PHASE_FREQ_DET` | Two `sg13g2_dfrbp_2` flip-flops with a NAND reset |
| [`charge-pump/`](charge-pump/) | `CHARGE_PUMP` | Current-steering pump, as fabricated |
| [`loop-filter/`](loop-filter/) | `LOOP_FILTER` | Fifth-order revision; the chip carries the third-order one |
| [`bgr/`](bgr/) | `BANDGAP_REF` | All-CMOS reference, ≈ 0.6 V |
| [`dsm/`](dsm/) | `DSM_N_FREQ_DIV` | ΔΣ modulator and divider; the only synthesised block |
| [`freq_divider/`](freq_divider/) | - | Divider RTL kept separately from the hardened macro |
| [`top-pll/`](top-pll/) | `LC_VCO_FPLL` | Top level and the closed-loop testbench |
| [`pdk_custom_SYM/`](pdk_custom_SYM/) | - | Symbols this design adds to the PDK set |
| [`sg13g2_stdcells/`](sg13g2_stdcells/) | - | Standard-cell symbols used by the PFD |

**Launch Xschem from the repository root.** Schematics reference symbols by
repo-relative paths (`xschem/lc-vco/LC_VCO.sym`); starting anywhere else leaves
them unresolved, and Xschem draws a placeholder box rather than reporting an
error.

```bash
xschem xschem/lc-vco/LC_VCO.sch        # from the repository root
make schematics                        # re-export every figure
```

Each block folder holds its cell, its symbol and a `tb_<CELL>.sch` testbench.
Rendered figures are in [`images/schematics/`](../images/schematics/), the
testbenches with waveforms loaded in [`images/waveforms/`](../images/waveforms/).

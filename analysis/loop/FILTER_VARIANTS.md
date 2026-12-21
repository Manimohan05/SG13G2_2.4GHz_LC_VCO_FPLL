# Is the 5th-order loop filter worth what it costs?

**Short answer: no, and there is a candidate that is better on every axis that
matters except one.** Produced by `filter_variants.py`; all rows use the as-built
pump (I_CP = 50.79 µA) and the measured K_VCO = 130.8 MHz/V, so differences are
differences in the filter.

## The question

The 5th order was built to fix the reference spur. But
`analysis/refspur/FINDINGS.md` found the spur is caused by **one missing
component** — C_p, a shunt capacitor on the charge-pump output, absent from the
published filter. Without it a current pulse has nothing to charge and develops
467 mV across R1∥R2, driving both current sources out of saturation.

**R5 and C3 are what make the filter 5th order. Neither was asked for by that
study.** And they are not free:

- With VCO phase noise now measured at −116.8 dBc/Hz (`analysis/pn/vacask/`),
  filter resistance is **79 % of the noise budget at 1 MHz**, and R5 is the
  resistor the revision added.
- The cell grew from 258.27 × 212.11 µm to **746.72 × 215.55 µm** and stopped
  fitting the 219.11 × 260.29 µm `PFD_CP_LF` slot, which is what blocks
  integration.

**Also: the built C_p is m=4 (2.09 pF). The refspur study recommends m=8
(4.19 pF). The built filter is half its own design study.**

## Where the area actually went — not R5

This corrects an assumption worth recording, because it was wrong:

| | published | as built | growth |
|---|---:|---:|---:|
| cap_cmim area | 38 776 µm² | 114 594 µm² | **+75 818** |
| rppd poly | 814.4 µm (≈1 629 µm²) | 1 775.2 µm (≈3 550 µm²) | +1 922 |
| cell | 54 782 µm² | 160 955 µm² | +106 174 |

**C1 going m=16 → m=48 is what broke the floorplan** — 71 % of the growth.
Removing R5 saves about 1 900 µm² of 106 000. R5 is the *noise* problem; C1 is
the *area* problem. They need fixing together, not interchangeably.

## Variants, same basis

| design | f_c kHz | PM ° | \|F(10M)\| Ω | ΔV_CP mV | Vn@1MHz nV/√Hz | poly µm | cap µm² |
|---|---:|---:|---:|---:|---:|---:|---:|
| published (fabricated) | 216.5 | 59.2 | 3621.7 | **1341** | 23.6 | 814 | 38 776 |
| as built, 5th order | 194.6 | 59.4 | 314.4 | 4.2 | **39.5** | 1775 | **114 594** |
| 4th, built R/C + Cp=8 | 194.0 | 63.7 | 1057.7 | 2.1 | 26.5 | 741 | 115 635 |
| 4th, pub R/C + Cp=8 | 194.7 | 47.0 | 507.9 | 2.1 | 20.9 | 814 | 41 553 |
| refspur study's own | 189.2 | 42.7 | 250.6 | 2.1 | 21.0 | 1222 | 50 900 |

ΔV_CP is the first-order excursion on the pump output per reference edge —
`I_CP·t_on/C_p` with a shunt cap, `I_CP·(R1∥R2)` without one. t_on = 348 ps is
the UP pulse width measured from the real PFD.

Note the refspur study's own recommendation lands at **PM 42.7°**, below the 45°
floor. It was never checked for stability.

## The candidate

A grid over C1 ∈ {16,20,24,32}, R1=R2 ∈ {407,500,600,700} µm, C2 ∈ {2,4} with
Cp=8 and no R5 produced exactly one design meeting PM ≥ 55°, f_c in
175–215 kHz, and cap area ≤ 56 000 µm²:

```
Cp=8  C1=20  R1=R2=407.2 um  C2=2
   f_c 203.8 kHz    PM 55.4 deg    |F(10M)| 961 ohm
   Vn@1MHz 26.9 nV/rtHz    dV_CP 2.1 mV    cap area 50 206 um2
```

Against the as-built 5th order:

| | as built | candidate | |
|---|---:|---:|---|
| f_c | 194.6 kHz | 203.8 kHz | +4.7 %, closer to published |
| PM | 59.4° | 55.4° | −4.0°, still well clear of 45° |
| ΔV_CP | 4.2 mV | 2.1 mV | **half** — better on the actual spur mechanism |
| Vn @ 1 MHz | 39.5 | 26.9 nV/√Hz | **−3.3 dB**, R5 gone |
| cap area | 114 594 µm² | 50 206 µm² | **−56 %** — plausibly fits the die again |
| \|F(10 MHz)\| | 314 Ω | 961 Ω | **−9.7 dB rejection — the risk** |

## The one thing that must be checked before trusting this

**\|F(10 MHz)\| is 9.7 dB worse than the as-built filter.** The reference spur has
two paths: the compliance excursion (which this candidate halves) and residual
ripple passing through F at the reference frequency (which this candidate makes
worse). Once the excursion is down in the few-mV range, the second path becomes
the limit — so the trade is not obviously favourable.

`verify_netlists.py` estimates the as-built spur at −60.9 dBc from AC alone;
9.7 dB on top of that would miss the −60 dBc target. Against that, the measured
transient puts the as-built filter at −68.2 dBc, 7 dB better than its own AC
estimate, so the margin may absorb it.

**This cannot be settled by AC analysis. It needs a transient** — the
`tb_CP_LF.spice` deck with this filter substituted, 2 µs, about 7 minutes.
Until that is run, the candidate is a promising lead, not a recommendation.

## Status

Nothing in the design has been changed. `filter_variants.py` builds its filters
as throwaway netlists in `simulations/_fv_*.spice`; the schematics, the committed
netlists and the layouts are untouched.

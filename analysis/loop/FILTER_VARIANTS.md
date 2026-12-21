# Is the 5th-order loop filter worth what it costs?

**Short answer: the 5th order is JUSTIFIED - see "Settled by transient" below. The
first conclusion in this file was wrong.** Produced by `filter_variants.py`; all rows use the as-built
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

## The candidate, on AC alone (overturned below)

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

## Settled by transient: the 4th order loses

The candidate was run against the as-built 5th order and the published filter
with an **identical** charge pump and identical PFD pulse emulation
(UP 348 ps / DN 331 ps), reusing `analysis/refspur/cp_tran_F.spice` verbatim for
everything except the filter block. The spur is read from the 10 MHz ripple on
V_CTRL through narrowband FM, the method that reproduced −67.4 dBc from the real
100 µs run.

| filter | spur | V_CP swing | V_CTRL rms |
|---|---:|---:|---:|
| published (fabricated) | −32.0 dBc | 467.6 mV | 4.512 mV |
| **as built, 5th order** | **−62.7 dBc** | 64.4 mV | 0.144 mV |
| candidate, 4th order Cp=8 | −43.2 dBc | **33.1 mV** | 2.710 mV |

**The candidate is 19.5 dB worse and misses −60 dBc by 17 dB. Keep the 5th
order.**

The reason is the opposite of what the component count suggests. The candidate
has the *smallest* V_CP excursion of the three — 33.1 mV against the 5th order's
64.4 mV — so doubling C_p does fix the compliance mechanism better, as predicted.
But once the excursion is down in the tens of mV the limit becomes residual
ripple passing through the filter at the reference frequency, and there the
candidate has 961 Ω against 314 Ω.

**R5 and C3 are not fixing the compliance problem. They are providing the 10 MHz
rejection, and one pole cannot do what two poles do.** R5 costs 3.3 dB of noise
and buys 19.5 dB of spur. That is a good trade, and the conclusion at the top of
this file — that the 5th order is not worth it — was wrong.

**Validation of the mechanism:** this deck puts the published filter's V_CP swing
at 467.6 mV. `analysis/refspur/FINDINGS.md` reports 467 mV from independent work.
Agreement to 0.6 mV.

## What is still open

R5 is vindicated on the spur, but **C1 at m=48 remains unexplained and is still
71 % of why the cell does not fit.** C1 sets the loop's integrating pole, not the
10 MHz rejection, so there is no obvious reason the spur needs m=48. That is
being swept with the 5th order held intact.

## Status

Nothing in the design has been changed. `filter_variants.py` builds its filters
as throwaway netlists in `simulations/_fv_*.spice`; the schematics, the committed
netlists and the layouts are untouched.

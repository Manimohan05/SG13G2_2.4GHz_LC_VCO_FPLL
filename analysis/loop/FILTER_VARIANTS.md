# Is the 5th-order loop filter worth what it costs?

**Short answer: the 5th order is JUSTIFIED - see "Settled by transient" below. The
first conclusion in this file was wrong.** Produced by `filter_variants.py`; all rows use the as-built
pump (I_CP = 51.08 µA) and the measured K_VCO = 130.8 MHz/V, so differences are
differences in the filter.

## The question

The 5th order was built to fix the reference spur. But
`analysis/refspur/FINDINGS.md` found the spur is caused by **one missing
component** — C_p, a shunt capacitor on the charge-pump output, absent from the
published filter. Without it a current pulse has nothing to charge and develops
467 mV across R1∥R2, driving both current sources out of saturation.

**R5 and C3 are what make the filter 5th order. Neither was asked for by that
study.** And they are not free:

- With VCO phase noise now measured at −120.6 dBc/Hz (`analysis/pn/vacask/`),
  filter resistance is **85 % of the noise budget at 1 MHz**, and R5 is the
  resistor the revision added. (The −116.8 dBc/Hz this line used to quote is
  the same data read by an older method and is superseded there.)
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
| published (fabricated) | 217.6 | 59.2 | 3621.7 | **1349** | 23.6 | 814 | 38 776 |
| as built, 5th order | 195.6 | 59.3 | 314.4 | 4.2 | **39.5** | 1775 | **114 594** |
| 4th, built R/C + Cp=8 | 195.0 | 63.6 | 1057.7 | 2.1 | 26.5 | 741 | 115 635 |
| 4th, pub R/C + Cp=8 | 195.6 | 46.9 | 507.9 | 2.1 | 20.9 | 814 | 41 553 |
| refspur study's own | 190.1 | 42.6 | 250.6 | 2.1 | 21.0 | 1222 | 50 900 |

> The two sweeps further down this file (the 4th-order candidate and the C1
> sweep) were computed at the previous I_CP of 50.79 µA. Loop bandwidth scales
> linearly with I_CP, so every f_c in them reads about 0.5 % low and the phase
> margins are within 0.1°. Both are comparisons between rows at one I_CP, so
> the conclusions are unaffected; re-run `filter_variants.py` if absolute
> numbers are needed.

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

---

# Can the 5th order be made to fit? C1 swept, R5 kept

The 5th order stays. The remaining question was whether **C1 = 48** is needed,
since it is 71 % of why the cell grew and it sets the integrating pole rather
than the 10 MHz rejection.

## The spur does not need C1 = 48

Five transients, same pump and PFD stimulus as above:

| filter | spur | V_CP swing | cap area |
|---|---:|---:|---:|
| as built, Cp=4 C1=48 | −62.7 dBc | 64.4 mV | 114 594 µm² |
| Cp=8 C1=48 | −61.9 | 41.1 | 115 982 |
| Cp=8 C1=32 | −61.9 | 47.7 | 78 594 |
| Cp=8 C1=24 | −61.9 | 53.8 | 59 900 |
| Cp=8 C1=20 | −62.0 | 58.4 | 50 553 |

**Flat within 0.8 dB while cap area falls 56 %.** C1 is irrelevant to the
reference spur, as the topology predicts.

## But phase margin does need it

AC on the same netlists, at Cp=4 with R1 unchanged. The worst-corner column
applies the 6.4° typ→ff/wcs spread measured in `corners_asbuilt.py`:

| C1 | f_c kHz | PM | spur | cap µm² | worst corner |
|---:|---:|---:|---:|---:|---:|
| 48 (built) | 194.6 | 59.4° | −62.7 | 114 594 | 53.0° (measured) |
| 32 | 193.9 | 56.8° | −61.9 | 77 206 | ~50.4° |
| **24** | **193.5** | **54.3°** | **−61.9** | **58 512** | **~47.9°** |
| 20 | 193.5 | 52.2° | −62.0 | 49 165 | ~45.8° |

**C1 is buying stability margin, not wasting area.** That is the honest reading.

## Raising R1 to compensate does not work

The loop zero sits at 1/(R1·C1), so raising R1 as C1 falls ought to hold it in
place. It backfires — R1 also raises loop gain, and f_c moves up faster than the
zero moves down:

| at C1 = 20 | R1 = 373.9 µm | ×1.5 | ×2.0 |
|---|---:|---:|---:|
| f_c | 193.5 kHz | 258.6 | 302.1 |
| PM | 52.2° | **44.1°** | **34.2°** |

Every R1 multiplier above 1.0 is worse at every C1. The lever does not exist.

## C_p = 8 is not an improvement

The refspur study recommends m=8 over the built m=4. On the full 5th order it is
roughly neutral and slightly negative:

- spur −61.9 vs −62.7 dBc — **0.8 dB worse**
- V_CP swing 41.1 vs 64.4 mV — better, but the spur no longer cares
- |F(10 MHz)| 167.7 vs 314.4 Ω — better
- **PM 54.1° vs 59.4° — 5.3° worse**, because C_p adds a pole

With R5+C3 already providing the rejection, doubling C_p buys nothing the
5th order needs and costs margin. **Leave C_p at m=4.**

## Conclusion

Nothing meets PM ≥ 55° typical *and* cap area ≤ 57 000 µm² simultaneously. The
closest viable option is **Cp=4, C1=24, R1/R2/R5 unchanged**: −49 % cap area and
the same spur, for 5.1° of phase margin, landing near 47.9° at the worst corner —
still above the 45° floor but with less room.

Whether that trade is worth taking is an area-vs-margin judgement, not a
measurement. It is not recommended here either way. What is settled:

- **R5 and C3 stay** — they provide the 10 MHz rejection, worth 19.5 dB of spur.
- **C_p stays at m=4** — m=8 costs 5.3° of PM for nothing.
- **C1 = 48 is a phase-margin choice, not a spur requirement.** If the die
  forces a smaller cell, C1 = 24 is where to spend it.
- The only untested lever is **I_CP**: f_c scales with it, so a smaller pump
  would restore margin at smaller C1 and would also help the fractional spur
  (≈6 dB per halving of f_c, per `analysis/fracspur/FINDINGS.md`). That is a
  pump redesign and was not attempted.

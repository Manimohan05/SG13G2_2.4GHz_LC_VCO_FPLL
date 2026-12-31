# Phase noise of the PLL: the calculation

How L(f) for this PLL is obtained, with every transfer function derived, every
input traced to its source, and one offset worked through in full so the
arithmetic can be checked by hand.

**Result: L(1 MHz) = −107.2 dBc/Hz**, set by the loop-filter resistors.

Produced by [`analysis/loop/pll_phase_noise.py`](../analysis/loop/pll_phase_noise.py).

```bash
python3 analysis/loop/pll_phase_noise.py --lvco -120.6
```

---

## 1. Why this is a calculation and not a measurement

Phase noise here is a **budget**: each source is characterised on its own, then
propagated to the output through the loop. It is not read off a transient. Two
independent reasons force that, and both are properties of the tools and the
design rather than of effort spent.

**An ngspice transient integrates no device noise.** There is no thermal noise
in the filter resistors, no flicker in the pump, no tank-loss noise in the VCO.
Whatever a transient's spectrum shows, it is not device noise.

**ngspice `.noise` cannot analyse an oscillator.** It linearises about a DC
operating point, and an oscillator's DC point is an unstable equilibrium. So the
VCO term cannot come from ngspice at all.

There is a third reason specific to this design. The divider is a first-order
modulator at **N = 244.8 = 1224/5**, a rational ratio with denominator 5, so the
quantisation error is *periodic over 5 reference cycles*. A periodic error has a
**line spectrum** — discrete tones at multiples of 2 MHz — with no noise floor
between them. Reading "the level between the tones" reads window leakage plus
periodogram variance. Measured directly, that reading moves **17 dB** across
revisions and **16 dB** across FFT bin widths *on one rawfile*. See
[`RESULTS_PRELAYOUT.md`](RESULTS_PRELAYOUT.md) §5.

So the transient gives spurs, lock time and carrier frequency. It does not give
phase noise. This document is how phase noise is obtained instead.

---

## 2. The model

Four sources, each entering at a different point and therefore shaped
differently.

```
   φ_ref ──►(+)──► PFD/CP ──► F(s) ──► VCO ──┬──► φ_out
             ▲      i_n        v_n    φ_vco  │
             │                                │
             └──────────── ÷N ◄───────────────┘
```

### 2.1 Open-loop gain

The phase detector delivers I_CP/2π amperes per radian; the filter converts
current to volts with transimpedance F(s) [Ω]; the VCO converts volts to phase
with 2πK_VCO/s [rad/V]; the divider scales by 1/N:

```
          I_CP          2π·K_VCO     1        I_CP · K_VCO · F(s)
T(s)  =  ────── · F(s) · ────────  · ─  =  ─────────────────────
           2π               s        N            N · s
```

**The two factors of 2π cancel.** This is the usual place to go wrong: with
K_VCO in Hz/V there is no leftover 2π. Units: A · (V/A) · (Hz/V) · s = 1. ✓

### 2.2 How each source reaches the output

| source | path to φ_out | shape |
|---|---|---|
| VCO phase φ_vco | `1/(1+T)` | **high**-pass — loop corrects slow drift |
| filter noise voltage v_n | `(2πK_VCO/s) · 1/(1+T)` | band-pass |
| pump noise current i_n | `F(s) · (2πK_VCO/s) · 1/(1+T)` | band-pass |
| reference / divider φ_in | `N · T/(1+T)` | **low**-pass, **amplified by N** |

In power, with S_φ in rad²/Hz:

```
S_vco(f) = S_φ,vco(f) · |1/(1+T)|²
S_fil(f) = v_n(f)²    · |2πK_VCO/s · 1/(1+T)|²
S_cp (f) = i_n(f)²·D  · |F(s) · 2πK_VCO/s · 1/(1+T)|²
S_ref(f) = S_φ,ref(f) · N² · |T/(1+T)|²

S_total  = S_vco + S_fil + S_cp + S_ref
L(f)     = 10·log₁₀( S_total / 2 )        [dBc/Hz, single sideband]
```

**D is the pump duty factor**, t_on/T_ref ≈ 1 ns / 100 ns = 0.01. The pump only
conducts during the correction pulse; its noise is gated with it, so its
contribution scales by D. This is a first-order treatment — it ignores the
noise folding that gating also produces — and it is the least rigorous step in
the chain. It affects only the pump column, which is not dominant anywhere
above 10 kHz.

**The factor of 2** in L = S_φ/2 is the small-angle single-sideband convention.
It is applied once, at the end.

---

## 3. Inputs, and what each one rests on

| quantity | value | where it comes from | status |
|---|---:|---|---|
| I_CP | 51.08 µA | `verify_netlists.py`, DC op on the netlist | **simulated** |
| K_VCO | 130.8 MHz/V | `measure_kvco.py`, local slope at 0.8387 V | **simulated** |
| N | 244.8 | commanded | exact |
| V_CTRL | 0.8387 V | settled value, 100 µs closed-loop run | **measured** |
| F(jω) | see §4 | ngspice `ac` on `LOOP_FILTER`, real `rppd`/`cmim` | **simulated** |
| v_n(f) | 39.5 nV/√Hz @ 1 MHz | ngspice `.noise` on the same netlist | **simulated** |
| i_n(f) | 6.02 pA/√Hz @ 1 MHz | ngspice `.noise` on `CHARGE_PUMP` at V_CTRL | **simulated** |
| L_vco(1 MHz) | −120.6 dBc/Hz | VACASK transient noise, §6 | **measured** |
| D | 0.01 | ~1 ns pulses at 100 ns period | estimated |
| S_φ,ref | **omitted** | no crystal chosen — §7 | **not included** |

Filter and pump noise are `.noise` analyses on netlists extracted from
`simulations/LC_VCO_FPLL_tb.spice`, the same deck the closed-loop run uses, so
they describe the as-fabricated pump and the fifth-order filter as built.

---

## 4. Worked at 1 MHz

Everything needed to check the result by hand, at the offset that gets quoted.

| quantity | value |
|---|---:|
| \|F(j2π·1 MHz)\| | 21 910 Ω |
| v_n | 3.9539 × 10⁻⁸ V/√Hz |
| i_n | 6.0158 × 10⁻¹² A/√Hz |
| \|T\| | 0.095172 |
| \|1/(1+T)\| | 1.1049 |
| \|2πK_VCO/s\| | 130.8 rad/V |

**VCO.** L_vco(1 MHz) = −120.6 dBc/Hz, so S_φ,vco = 2 × 10^(−120.6/10) = 1.742 × 10⁻¹² rad²/Hz.

```
S_vco = 1.742e-12 × (1.1049)² = 2.127e-12      →  10·log₁₀(2.127e-12/2) = −119.7 dBc/Hz
```

**Filter.**

```
|2πK/s · 1/(1+T)| = 130.8 × 1.1049 = 144.52 rad/V
S_fil = (3.9539e-8)² × (144.52)² = 1.563e-15 × 2.089e4
      = 3.265e-11                              →  −107.9 dBc/Hz
```

**Pump.**

```
|F · 2πK/s · 1/(1+T)| = 21910 × 130.8 × 1.1049 = 3.166e6 rad/A
S_cp = (6.0158e-12)² × 0.01 × (3.166e6)²
     = 3.619e-23 × 0.01 × 1.003e13 = 3.629e-12 →  −117.4 dBc/Hz
```

**Total.**

```
S_tot = 2.127e-12 + 3.265e-11 + 3.629e-12 = 3.841e-11 rad²/Hz
L(1 MHz) = 10·log₁₀(3.841e-11 / 2) = −107.2 dBc/Hz
```

The filter term is **85 %** of that power. Note it is larger than the VCO term
by 12 dB: this PLL is not VCO-limited at 1 MHz.

---

## 5. Result

With the VCO at its measured −120.6 dBc/Hz:

| offset | **TOTAL** | VCO | filter R | pump |
|---:|---:|---:|---:|---:|
| 1 kHz | **−81.1** | −132.7 | −117.0 | **−81.1** |
| 10 kHz | **−89.5** | −113.5 | −97.8 | **−90.2** |
| 100 kHz | **−89.3** | −106.1 | **−90.6** | −95.6 |
| 200 kHz | **−90.0** | −106.4 | **−91.1** | −97.1 |
| 1 MHz | **−107.2** | −119.7 | **−107.9** | −117.4 |
| 3 MHz | **−123.1** | −130.6 | −124.1 | −142.1 |
| 10 MHz | **−138.3** | −140.6 | −142.3 | −175.3 |

dBc/Hz. Loop: f_c ≈ 196 kHz, phase margin 59.3°, unity gain confirmed at
199.5 kHz / 59.0° on this script's own coarser grid.

**Reading it.** Filter resistance dominates from ~30 kHz to ~3 MHz — 74 % of the
power at 100 kHz, 85 % at 1 MHz. Below ~10 kHz the charge pump takes over. The
VCO is never dominant anywhere.

That is the real design conclusion: **R5, the resistor the fifth-order revision
added, is what limits this PLL's phase noise.** The revision bought 26.5 dB of
reference spur and gave this back. See
[`analysis/loop/FILTER_VARIANTS.md`](../analysis/loop/FILTER_VARIANTS.md).

### 5.1 Integrated RMS phase jitter

[`docs/Targets.md`](Targets.md) states the jitter target as an integral from
10 kHz to 10 MHz, so the same budget is integrated over exactly that band:

```
sigma_phi = sqrt( 2 * integral L(f) df )        rad RMS
sigma_t   = sigma_phi / (2 pi f_out)            seconds RMS
```

with f_out = N x f_ref = 244.8 x 10 MHz = 2.4480 GHz. The script carries
S_phi(f) = 2 L(f) internally, so the integrand is S_phi and the factor of two
is already present — applying it twice is the easy mistake here.

At the measured −120.6 dBc/Hz VCO anchor:

| term | rad² | rad RMS | deg RMS | jitter |
|---|---:|---:|---:|---:|
| **TOTAL** | 8.3048e-04 | 2.8818e-02 | 1.6512 | **1.874 ps** |
| VCO | 2.0996e-05 | 4.5821e-03 | 0.2625 | 0.298 ps |
| filter R | 6.2344e-04 | 2.4969e-02 | 1.4306 | 1.623 ps |
| pump | 1.8597e-04 | 1.3637e-02 | 0.7814 | 0.887 ps |

**1.874 ps meets the < 2 ps Bluetooth target and misses the < 1 ps Wi-Fi
target**, and the margin against Bluetooth is only 6 %. The ranking is the same
one §5 gives: the loop-filter resistors contribute 1.623 ps of the 1.874 ps and
the VCO only 0.298 ps.

**Anchor sensitivity: the same insensitivity as §6 holds, but the margin is
thin at the pessimistic end.** The VCO term scales exactly with the anchor and
the other two terms do not, so the sweep is closed-form from the table above:

| VCO anchor at 1 MHz | VCO term | TOTAL | < 2 ps BT | < 1 ps Wi-Fi |
|---|---:|---:|:--:|:--:|
| −113 (pessimistic direct read) | 0.715 ps | 1.983 ps | met, 0.9 % | not met |
| −116.8 (older extraction) | 0.461 ps | 1.906 ps | met | not met |
| **−120.6 (measured, VACASK)** | 0.298 ps | **1.874 ps** | met | not met |
| −123.6 | 0.211 ps | 1.862 ps | met | not met |
| −130 | 0.101 ps | 1.853 ps | met | not met |
| −100 (paper placeholder) | 3.192 ps | 3.689 ps | **not met** | not met |

Across the 17 dB credible range of §6 the total moves **0.130 ps, 7 %**, and
every one of those anchors still meets the Bluetooth target — so the VCO is not
what decides this, just as it is not what decides L(1 MHz). Two caveats
nonetheless:

- At −113, the pessimistic *direct* read, the total is 1.983 ps — **0.9 %
  margin**. "Met" is true across the credible range, but only just at its
  pessimistic end.
- The paper's −100 dBc/Hz placeholder gives **3.689 ps** and meets neither
  target. That anchor sits 13 dB below even the pessimistic direct read, so it
  is a conservative placeholder rather than an estimate of this VCO — but any
  jitter figure quoted from this budget must name the anchor it used.

**Numerically converged.** The grid is 20 points per decade and the integration
is piecewise power-law rather than trapezoidal, because a straight trapezoid on
a log grid over-reads a −20 dB/dec segment by ~0.7 %. Re-running at 200 points
per decade moves the total from 1.874 ps to 1.875 ps:

```bash
python3 analysis/loop/pll_phase_noise.py --lvco -120.6 --ptsdec 200
```

**What this number is not.** It is a noise-density integral, so the ΔΣ tones and
the −66.7 dBc reference spur are absent by construction — a spur contributes
jitter as its own power, not as an area under L(f). It is also not the 0.10 ps
cycle-to-cycle period jitter or the 198.41 ps absolute TIE that the 100 µs
transient reports; those are deterministic measurements of a noiseless
simulation and are different quantities, not cheaper estimates of this one.

The reference-noise exclusion of §7 applies here too, but it is nearly harmless
for this particular integral, because the reference term dies away above
~10 kHz — the very bottom of the band. Adding the representative −140 dBc/Hz
crystal of §7 contributes 0.211 ps and moves the total from 1.874 ps to
**1.885 ps**, 0.6 %:

```bash
python3 analysis/loop/pll_phase_noise.py --lvco -120.6 --lref -140
```

So unlike the close-in L(f) rows, the jitter figure does not depend much on the
crystal that has yet to be chosen.

---

## 6. The VCO term, and why it barely matters

It is the only input not computed from a netlist, so it gets the most scrutiny.

It comes from **VACASK transient noise analysis** — a 10 µs transient carrying
real device noise, with a noiseless control run of the same length to establish
the numerical floor. Re-extracted from the saved raw:

| check | result |
|---|---|
| L(1 MHz) | **−120.6 dBc/Hz** |
| fitted slope, 1–100 MHz | −20.0 dB/dec — pure 1/f², as thermal noise must be |
| spread over three FFT lengths | 1.1 dB |
| margin over the numerical floor | 93–119 dB at every offset |
| implied Leeson noise factor F | 6.3 — cross-coupled pairs run 2…8 |
| FOM | −189.8 dBc/Hz — 130 nm LC-VCOs run −178…−190 |

**One caveat.** −120.6 is a 1/f² asymptote *fit* over 1–100 MHz extrapolated
back to 1 MHz, not a direct bin read. Read directly at 1 MHz the same data gives
−112.6 to −115.9 dBc/Hz and moves 3.3 dB with window length, because the FFT
bins there are 0.3–1.2 MHz wide — comparable to the offset itself. The fit is
the sounder estimator, since the asymptote is physically −20 dB/dec, but it is
an extrapolation and should be described as one.

**It does not matter much.** Sweeping the anchor across a 17 dB range:

| VCO anchor | **TOTAL L(1 MHz)** | filter R |
|---:|---:|---:|
| −113 (pessimistic direct read) | −106.2 | −107.9 |
| −116.8 (older extraction) | −106.8 | −107.9 |
| **−120.6 (measured)** | **−107.2** | −107.9 |
| −123.6 | −107.3 | −107.9 |
| −130 | −107.4 | −107.9 |

**17 dB of VCO uncertainty moves the answer 1.2 dB**, because the filter sets
it. Quote −107.2 dBc/Hz; even the worst case is −106.2.

---

## 7. What is excluded

**Reference and divider noise.** The 10 MHz reference is an ideal source in
simulation, and no crystal has been chosen, so this term is **left out of every
number above**. That is a real omission, not a negligible one: in-band it is
multiplied by **N² = +47.8 dB**.

The term is implemented and can be switched on once a reference is picked:

```bash
python3 analysis/loop/pll_phase_noise.py --lvco -120.6 --lref -140
```

For a representative crystal at −140 dBc/Hz at 10 kHz with a −30 dB/dec
flicker slope and a −160 dBc/Hz floor:

| offset | without reference | with reference | change |
|---:|---:|---:|---:|
| 1 kHz | −81.1 | **−62.2** | **+18.9 dB** |
| 10 kHz | −89.5 | −87.6 | +1.9 dB |
| 100 kHz | −89.3 | −89.3 | none |
| 1 MHz | −107.2 | −107.2 | none |

So the **close-in numbers below ~10 kHz in §5 are not trustworthy** as a system
figure — they describe the IC in isolation, driven by a perfect reference. From
100 kHz outward the choice of crystal is irrelevant and the table stands.

Also excluded: PFD dead-zone and reset-path noise, supply and substrate coupling
(no PSRR term), and noise folding from pump gating beyond the first-order duty
factor D of §2.2.

---

## 8. Reproducing

```bash
# the budget, with the measured VCO anchor
python3 analysis/loop/pll_phase_noise.py --lvco -120.6

# the VCO term it rests on, re-extracted from the saved VACASK raws
cd analysis/pn/vacask && python3 pn_extract.py

# the loop constants the budget uses
python3 analysis/loop/verify_netlists.py
```

The first takes about a second; the second about two minutes against 4.5 GB of
memory-mapped rawfile. Run all three inside the container, from the repository
root unless noted.

---

## 9. One-paragraph version

> Phase noise is computed as a budget rather than read from a transient, because
> ngspice integrates no device noise in a transient and cannot run `.noise` on an
> oscillator. Charge-pump and loop-filter noise are obtained from ngspice
> `.noise` analyses on the extracted netlists with PDK device models, and the
> VCO's own phase noise is measured separately with VACASK transient-noise
> analysis, validated against a noiseless control run (−120.6 dBc/Hz at 1 MHz,
> −20.0 dB/dec, 93–119 dB above the numerical floor). The three are propagated
> to the output through the loop transfer functions — 1/(1+T) for the VCO,
> 2πK_VCO/s·1/(1+T) for filter noise, and F(s)·2πK_VCO/s·1/(1+T) for pump
> noise, with T(s) = I_CP·K_VCO·F(s)/(N·s) — and summed in power. The result is
> L(1 MHz) = −107.2 dBc/Hz, dominated by the loop-filter resistors at 85 % of
> the noise power; it moves only 1.2 dB across a 17 dB range of VCO assumption.
> Reference and divider noise are excluded, so figures below about 10 kHz
> describe the IC driven by an ideal reference.

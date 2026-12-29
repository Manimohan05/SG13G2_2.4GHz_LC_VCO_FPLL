# First-order ΔΣ vs MASH 1-1-1 - what each change is worth

Behavioural study only. **No RTL, schematic, netlist or layout was modified.**
Run with `python dsm_compare.py`.

## The structural problem with a first-order modulator here

The divider's instantaneous ratio error is *integrated* on its way to the PFD -
the feedback edge position is the running sum of all previous period errors:

```
t_err[n] = T_vco · cumsum(N[n] − N_avg)
```

That integration cancels one order of the modulator's own `(1−z⁻¹)^m` shaping. So:

| Modulator | Shaping at the PFD | Consequence |
|---|---|---|
| 1st order | `(1−z⁻¹)⁰` = **flat** | White phase-noise floor - no shaping benefit at all |
| MASH 1-1-1 | `(1−z⁻¹)²` | +40 dB/decade, pushed where the loop filter kills it |

A first-order ΔΣ in a fractional-N divider gets you **none** of the noise-shaping
you are paying for. That is the headline.

## Results

Averaged over fractional words α ∈ {0.5, 0.25, 0.125, 0.3, 0.1}, divider
quantisation noise referred to the PLL output:

| Configuration | @100 kHz | @1 MHz | @3 MHz | worst tone |
|---|---|---|---|---|
| **A** 1st-order, modulus step 8 - *as built* | −218.5 | −249.3 | −264.1 | −19.0 |
| **B** 1st-order, modulus step 1 | −236.6 | −267.3 | −276.3 | −37.0 |
| **C** MASH 1-1-1, modulus step 1 | **−275.9** | **−271.3** | −273.3 | **−43.5** |

Improvement over as-built:

| Change | @1 MHz | worst tone | @100 kHz |
|---|---|---|---|
| Modulus step 8 → 1 *only* | **18.0 dB** | 18.1 dB | 18.1 dB |
| + MASH 1-1-1 | 22.0 dB | 24.5 dB | **57.4 dB** |

The 18.0 dB matches 20·log₁₀(8) = 18.06 dB exactly, which is the expected scaling
and a good check that the model is behaving.

## Reading the result

**Most of the win is the divider, not the modulator.** Going from a ÷8 modulus step
to ÷1 buys 18 dB on its own, because the quantisation error is simply 8× smaller.
MASH adds ~4-6 dB more on the discrete tones, but a very large amount **in band**
(57 dB at 100 kHz) where the loop cannot filter it.

**And the two are not independent.** MASH 1-1-1 produces an output in the range
−3 … +4, so it *requires* a divider that steps by 1 across eight consecutive ratios.
With the present {240, 248} divider a MASH output would demand ratios spanning
240−24 … 240+32, which is not realisable. **The divider granularity fix is a
prerequisite for MASH, not an alternative to it.**

## What that means for the divider

The current chain is

```
÷4 fixed → ÷4/÷5 prescaler + mod-7 counter → ÷2 duty corrector     = 240 or 248
```

The pulse-swallow gives ±1 *in its own domain*, but it sits between a ×4 and a ×2,
so that ±1 becomes **±8** at the output. To get a step of 1 the programmable stage
has to act at the output rate - in practice a cascade of 2/3 divider cells
(Vaucher architecture), which gives step-1 coverage natively and is standard for
fractional-N.

That is a real divider redesign, but it is **synthesised RTL** (`rtl/`), so it
touches no analog layout.

## Does raising the order alone help? No - it makes it worse

The tempting cheap fix is to keep the {240, 248} divider and just use a
higher-order **single-bit** modulator, which needs no divider change at all.
Measured:

| Configuration | @100 kHz | @1 MHz | worst tone | divider |
|---|---|---|---|---|
| **A** 1st-order, step 8 - *as built* | −218.5 | −249.3 | −19.0 | unchanged |
| **D** 2nd-order 1-bit, step 8 | −243.4 | **−177.4** | **−12.6** | unchanged |
| **E** 3rd-order 1-bit, step 8 | **−151.5** | **−152.3** | **+1.7** | unchanged |
| **B** 1st-order, step 1 | −236.6 | −267.3 | −37.0 | needs step-1 MMD |
| **C** MASH 1-1-1, step 1 | −275.9 | −271.3 | −43.5 | needs step-1 MMD |

- **2nd order, 1-bit**: 25 dB better in band, but **6 dB worse** on the worst tone
  and **72 dB worse at 1 MHz**. Net loss.
- **3rd order, 1-bit**: catastrophic - worst tone at **+1.7 dBc**, i.e. a spur
  larger than the carrier.

The reason is that a single-bit quantiser forced to higher order produces much
larger instantaneous excursions. Higher-order shaping pushes noise *up* in
frequency, but with only two modulus levels the per-cycle phase error is already
8 VCO periods, and the bigger excursions multiply it further. The loop filter
cannot remove what is injected that far out of band.

This is exactly why production fractional-N synthesisers pair a **multi-bit**
modulator with a **multi-modulus** divider. Order and granularity have to move
together.

## Suggested order for the next revision

1. **Multi-modulus divider, step 1** - 18 dB, and unlocks everything else.
2. **MASH 1-1-1** - the in-band improvement, only possible after step 1.
3. Add **dither** to the LSB to break up residual idle tones.
4. Charge-pump active matching - worth doing for loop-gain linearity, but see
   `../cp_matching/FINDINGS.md`: it is worth ≈0 dB on the spur.

## Caveats - read before quoting numbers

- These are **relative** figures. The model predicts −19.0 dBc worst tone for the
  as-built design while the paper reports −40.2 dBc, so the absolute levels are
  pessimistic by roughly 20 dB. Causes: no dithering modelled, spectral leakage from
  the window inflating tone estimates, and - importantly - the model searches
  30 kHz-5 MHz for *fractional* spurs whereas the −40.2 dBc figure is the
  **reference** spur at 10 MHz offset. They are different quantities.
- Trust the **differences between rows**, not the absolute dBc.
- Only divider quantisation noise is modelled. VCO, reference, charge-pump and
  thermal contributions are excluded, so these are not total phase-noise figures.
- No closed-loop transistor-level simulation has been run on any of this.

![comparison](../../images/results/dsm_mash_compare.png)

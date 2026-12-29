# Fractional spurs

A different mechanism from the reference spur in `analysis/refspur/`. The reference
spur is a 10 MHz tone caused by charge-pump behaviour into the loop filter. Fractional
spurs are tones caused by the delta-sigma modulator periodically dithering the divider
ratio. Both land on the same control node, but the cures are different.

Behavioural model, 65536 reference cycles per channel, f_ref = 10 MHz, K_VCO = 120 MHz/V.
The modulators are reimplemented in Python with the same integer arithmetic as the RTL
(`xschem/dsm/src/mash111.v` and the v1 first-order modulator).

## Method

The divider output edge *n* lands at `t[n] = sum(N[k]) * T_vco`, so the timing error
against an ideal divider is `dt[n] = cumsum(N[k] - N_avg) * T_vco`. As a phase at the
PFD input that is `phi[n] = 2*pi*dt[n]*f_ref`. Divider phase noise reaches the output
through `N * T/(1+T)`, so the spur level is `20*log10(phi_out_peak / 2)`.

**Model validation:** at frac=256 the model puts the worst v1 tone at exactly 5.000 MHz.
That matches the README's description of Figure 15 - *"The peak at 5 MHz, and the smaller
peaks at its multiples, come from the divider alternating between 240 and 248"*.

## Result 1: the new loop filter also improves the fractional spur

At the channel the paper shows (frac=256, N alternating 240/248 every cycle, tone at
5 MHz offset):

| filter | fractional spur |
|---|---|
| as-built | −22.7 dBc |
| new (C_p = 8, C1 = 20, R2 = 2x) | **−39.9 dBc** |

**17.2 dB of fractional-spur improvement comes free with the reference-spur fix.** The
added shunt C_p is a new high-frequency pole, and 5 MHz is far above the loop bandwidth,
so the tone gets the full benefit of it.

## Result 2: the v1 divider only works at the half-integer channel

This is the significant finding, and it is not a filter problem.

The shipped divider is a dual-modulus 240/248 - **a step of 8** - dithered by a
*first-order* modulator. One modulus decision therefore moves the feedback edge by up
to 8 VCO periods (3.26 ns against a 100 ns reference period). Worst tone per channel:

| frac | v1 as-built | v1 new filter | MASH 1-1-1 as-built | MASH 1-1-1 new filter |
|---|---|---|---|---|
| 1 | +12.9 | +13.1 | −34.5 | −43.2 |
| 16 | +15.0 | +15.2 | −29.5 | −34.2 |
| 64 | −2.9 | −10.9 | −22.1 | −30.1 |
| 128 | −13.8 | −25.8 | −25.0 | −33.0 |
| 171 | +3.4 | +3.5 | −35.6 | −43.1 |
| **256** | **−22.7** | **−39.9** | −22.9 | −34.9 |
| 299 | −1.8 | −1.5 | −33.4 | −42.6 |
| 384 | −13.9 | −25.9 | −25.1 | −33.0 |
| 448 | −3.1 | −11.1 | −22.2 | −30.1 |
| 511 | +12.9 | +13.1 | −34.5 | −43.3 |
| **worst** | **+15.0** | **+15.2** | **−22.1** | **−30.1** |

frac=256 is a special case: N alternates 240/248 on every single reference cycle, so
the dither tone sits at f_ref/2 = 5 MHz, far outside the ~180 kHz loop bandwidth, and
the filter removes most of it. **Every other channel puts tones inside the loop
bandwidth, where the loop passes them with the full N = 244 gain.**

At frac=299 the worst tone is at 78 kHz with a peak phase deviation of 1.6 rad. Above
about 0.3 rad the narrowband-FM formula understates the spur, so the exact numbers in
those rows are not trustworthy - but the conclusion is: those channels are unusable,
and no loop filter fixes it (compare the v1 as-built and v1 new-filter columns, which
barely differ for in-band tones).

See `images/results/fracspur.png`: the left panel is the benign frac=256 case, two clean tones; the
right panel is frac=299, where v1 produces a dense forest of in-band tones approaching
0 dBc while MASH stays far below.

## Result 3: this justifies keeping the revision-2 divider

The rev-2 divider (MASH 1-1-1 driving a step-2 phase-switching divider) does **not**
improve the reference spur - that was the right conclusion earlier. But it is what
makes fractional operation possible at all:

| | worst spur over channels |
|---|---|
| v1 + as-built filter (shipped) | +15.0 dBc |
| v1 + new filter | +15.2 dBc |
| MASH 1-1-1 + as-built filter | −22.1 dBc |
| **MASH 1-1-1 + new filter** | **−30.1 dBc** |

Two reasons rev-2 helps where the filter cannot:
- **step 8 to step 2** cuts the per-decision edge movement by 4x (12 dB), at every offset.
- **MASH 1-1-1** shapes the quantisation noise as (1-z^-1)^2 after the divider's own
  integration cancels one order, pushing energy out of the loop bandwidth. A
  first-order modulator is left with (1-z^-1)^0 - a flat floor and no shaping benefit.

## Result 4: the loop bandwidth is the remaining lever

−30.1 dBc worst-case is still short of a −60 dBc target. The loop bandwidth is
f_c = 177 kHz against f_ref = 10 MHz, i.e. f_ref/56, which is wide for a fractional-N
synthesiser (f_ref/200 to f_ref/500 is typical). Scaling I_CP to narrow the loop:

| I_CP scale | f_c | MASH worst spur over channels |
|---|---|---|
| 1.000 | 177 kHz | −30.1 dBc |
| 0.500 | 88 kHz | −36.2 dBc |
| 0.250 | 44 kHz | −42.3 dBc |
| 0.125 | 22 kHz | −48.4 dBc |

Roughly 6 dB per halving of f_c. Narrowing the loop costs settling time and lets more
VCO phase noise through in-band, so this is a real trade, not a free win - and it
interacts with the reference-spur fix, which also wants loop bandwidth. Reaching
−60 dBc on fractional spurs needs either a much narrower loop, a higher-order or
larger-word modulator, or spur cancellation. **Not solved here.**

## Summary

| | shipped | with the new filter only | with new filter + rev-2 divider |
|---|---|---|---|
| reference spur (worst corner) | −40.2 dBc | **−61.2 dBc** | −61.2 dBc |
| fractional spur at frac=256 | −22.7 dBc | **−39.9 dBc** | −34.9 dBc |
| fractional spur, worst channel | +15.0 dBc | +15.2 dBc | **−30.1 dBc** |

The filter fix solves the reference spur and helps the fractional spur at the measured
channel. The divider fix is what makes the other channels usable. They address
different mechanisms and are both needed if the part is to be operated as a genuine
fractional-N synthesiser across the band.

## Result 5: the same question asked at the channel the chip actually runs

Results 1-4 use an analytical filter whose multipliers are the *intermediate*
third-order revision, and encode the channel as `frac/512`, which cannot express
the ratio the part is commanded to. `asbuilt_channel.py` redoes the calculation
with the fifth-order filter **swept in ngspice** from `LOOP_FILTER` as netlisted
into `simulations/LC_VCO_FPLL_tb.spice`, at N = 244.800 - the one channel every
transient in this repository uses.

The revision-1 sequence is not modelled. The shipped modulator at word `0x01e6`
has gcd(102, 255) = 51, so it runs a five-reference-cycle limit cycle, and
`simulations/tb_DSM_N_FREQ_DIV_gate.spice` measured that cycle on the real
standard cells as `248 240 248 248 240`. That measured sequence is the input.

| divider at N = 244.800 | moduli | worst spur | peak phase |
|---|---|---|---|
| revision 1, shipped (step 8) | 240, 248 | **−19.0 dBc at 2.000 MHz** | 0.2232 rad |
| revision 3, MASH 1-1 (RTL default) | 242 … 248 | **−43.8 dBc at 0.497 MHz** | 0.0129 rad |
| revision 3, MASH 1-1-1 | 238 … 252 | −52.9 dBc at 0.808 MHz | 0.0045 rad |

The rev-1 row is a check on the whole method: the 100 µs closed-loop transient
measures −16.4 dBc at 2 MHz, so the model is 2.6 dB optimistic against a real
simulation of the real netlist. The order-3 row is **not achievable as drawn** -
`mash111.v` records that spanning N = 238…252 is a ±3.02 ns phase step per
reference cycle against the detector's ~340 ps reset delay, which takes the PFD
out of its linear range and puts phase noise 45 dB above prediction. ORDER 2 is
the RTL default for that reason.

**The usable improvement at this channel is 24.8 dB, and all of it comes from the
divider.** The filter is already final in both rows; changing it cannot move this
tone, which is why the reference spur went from −40.2 to −68.2 dBc while the
fractional spur stayed at −16.4.

### What the loop-bandwidth lever costs, measured rather than assumed

I_CP scaled with the filter left as built, so f<sub>c</sub> and phase margin move with it:

| I_CP scale | I_CP | f_c | PM | worst spur (rev 3, order 2) |
|---:|---:|---:|---:|---:|
| 1.000 | 50.79 µA | 194.6 kHz | 59.4° | −43.8 dBc |
| 0.500 | 25.39 µA | 102.5 kHz | 65.9° | −50.2 dBc |
| 0.250 | 12.70 µA | 54.1 kHz | 63.1° | −55.9 dBc |
| 0.125 | 6.35 µA | 30.3 kHz | 53.4° | −55.0 dBc |

Phase margin is **not** what breaks - it improves before it degrades. Loop
bandwidth is: the targets are f_c ≥ 150 kHz and PM ≥ 55°, and only the unscaled
row keeps both. The lever also stalls near −56 dBc, because the worst tone walks
down to 22 kHz and back inside the loop, where narrowing no longer helps.

Reaching −60 dBc therefore needs the divider **and** something further: a wider
detector linear range so order 3 becomes usable, or spur cancellation. The
f_c = 194.6 kHz / PM = 59.4° row reproduces `analysis/loop/verify_netlists.py`
exactly, which is what makes the other three rows comparable.

## Result 6: which parameter actually sets the spur

Results 1-5 compare revision 1 against revision 3, which changes three things
at once. `isolate.py` varies them one at a time, all at N = 244.8 through the
same ngspice-swept fifth-order filter:

| variant | worst spur | at | phase step | accum rms |
|---|---:|---:|---:|---:|
| revision 1, as shipped (measured cycle) | −19.2 dBc | 2.000 MHz | 1961 ps | 2.44 cyc |
| order 1, step 8, 12-bit dithered | **−2.2 dBc** | 0.022 MHz | 1961 ps | 2.31 cyc |
| order 1, step 2, 12-bit dithered | −33.5 dBc | 2.000 MHz | 490 ps | 0.58 cyc |
| MASH 1-1, step 8, dithered | −31.3 dBc | 0.282 MHz | 5229 ps | 3.28 cyc |
| MASH 1-1, step 2, **no** dither | −34.3 dBc | 0.349 MHz | 1307 ps | 0.81 cyc |
| **MASH 1-1, step 2, dithered — revision 3** | **−43.8 dBc** | 0.497 MHz | 1307 ps | 0.81 cyc |
| MASH 1-1-1, step 2, dithered | −52.9 dBc | 0.808 MHz | 2941 ps | 1.41 cyc |

**No single parameter does it. The three interact, and one of them is a trap.**

- **Modulus step 8 → 2 is the largest single lever: 14.3 dB.** One modulus
  decision moves the feedback edge by 8 VCO periods in revision 1 and by 2 in
  revision 3.
- **Shaping adds 10.3 dB** on top of that (order 1 → MASH 1-1 at step 2).
  A first-order modulator gets *no* shaping benefit, because the divider's own
  integration cancels one order and leaves (1−z⁻¹)⁰.
- **Dither adds a further 9.4 dB**, and only matters once the step is small.

**The trap: dithering revision 1 as it stands makes the spur 17 dB WORSE.**
Row two is the shipped divider with nothing changed but a 12-bit dithered word:
−19.2 → −2.2 dBc. The shipped five-cycle limit cycle parks all the quantisation
energy at f_REF/5 = 2 MHz, an order of magnitude outside the 196 kHz loop
bandwidth, where the filter removes most of it. Dither breaks that limit cycle
and spreads the energy down to 22 kHz — *inside* the loop, where it is passed
with the full N = 244.8 gain. The shipped design's behaviour at this channel is
partly luck, and "add dither" is the wrong first move.

That is also why the step must come down first: at step 8 the MASH row needs a
5.2 ns phase step, 2.7× what the fabricated part already demands.

### On the phase-step numbers

The per-cycle step on its own proves nothing. Revision 1 moves the edge
**1961 ps** and works on silicon, so it — not a fixed threshold — is the
yardstick. MASH 1-1 at 1307 ps is **gentler than what already ships**.
MASH 1-1-1 at 2941 ps is not, and was measured to cycle-slip in a closed-loop
run (UP high for ~195 ns of a 100 ns period, phase noise 45 dB above
prediction; see `xschem/dsm/src/mash111.v`). The accumulated phase error is the
metric that separates them — 0.81 VCO cycles rms for order 2 against 1.41 here,
reproducing the 0.81 that `mash111.v` quotes.

An earlier version of that header explained the order-3 failure as a ±3.02 ns
step against the PFD's ~340 ps reset delay. That reasoning does not survive the
table: it would condemn the shipped part too. The *observation* stands; the
explanation should be the accumulated phase error, not the reset delay.

## Result 7: the closed-loop run refutes result 6 — rev 3 is a regression

Revision 3 was simulated in the full loop: `_int_rev3.spice`, 100 us, as-
fabricated pump + fifth-order filter + the compiled `ORDER(2)` cosim object,
completing to 1.00000e-04 with 12 302 095 rows and no convergence errors.
Both runs below are measured the same way, over 80-100 us, which is settled in
both (rev 1 locks at 13.25 us, rev 3 at 72.21 us); V_CTRL is detrended first so
residual settling cannot masquerade as a tone.

| | revision 1 (shipped) | revision 3 |
|---|---:|---:|
| worst output tone | **-16.5 dBc** at 2.000 MHz | **+1.1 dBc** at 0.500 MHz |
| second tone | -22.6 dBc at 0.350 MHz | -2.6 dBc at 0.250 MHz |
| tone near 2 MHz | -16.5 dBc at 2.000 MHz | -25.5 dBc at 2.200 MHz |
| TIE rms, 80-100 us | 15.43 ps | 118.49 ps |
| V_CTRL rms, detrended | 6.089 mV | 8.019 mV |
| lock | 13.25 us | 72.21 us |
| reference spur | -66.7 dBc | -66.7 dBc |
| carrier | 2.448000 GHz | 2.448000 GHz |

**Revision 3 is 17.6 dB worse, not 27 dB better.** It does exactly what result 6
predicted in the 2 MHz region — the tone there drops about 9 dB — and then puts
a far larger comb at 250 and 500 kHz, on the shoulder of the 196 kHz loop where
the divider's quantisation is still passed with most of the N = 244.8 gain. The
carrier and the reference spur are untouched, so the loop is locked and the
pump is innocent.

> **Superseded by result 9.** The last clause of this paragraph originally read
> "this is the divider's own spectrum". It is not. Result 9 measures the phase
> detector directly and shows the comb is the *loop* peaking at PM = 11.4°,
> driven by a 5.6 × rise in detector gain near lock. Revision 3's modulus
> sequence is the cleaner of the two.

This is the same mechanism that result 6 recorded as the dither trap, and the
mistake was failing to apply it to revision 3 itself. Energy moved out of
2 MHz, where the filter kills it, has to land somewhere, and it landed inside
the loop.

### The Python model of the RTL is not trustworthy for this

`isolate.py` predicted -43.8 dBc at 0.497 MHz. The frequency is right to 0.6 %
and the level is wrong by 45 dB. The model reproduces the shipped divider well
(-19.2 predicted against -16.5 measured), so the loop maths and the swept filter
are not the problem: the Python `mash111()` does not reproduce what the compiled
RTL actually emits. The measured comb at 250/400/500/600/700/900 kHz is a short
limit cycle that the model's accumulator and LFSR do not produce.

Treat `isolate.py` as an attribution tool for *relative* effects only. Any
absolute number has to come from the compiled object in a closed-loop run.

### Standing conclusion

The shipped revision-1 divider remains the best configuration measured. Do not
integrate revision 3 as it stands. The modulus step is still the largest lever
result 6 found, but a step-2 modulator only helps if its own output spectrum is
clean inside the loop bandwidth, and this one is not.

## Result 8: a matched charge pump does not rescue revision 3

Result 7 left one way out. The revision-3 comb sits at 250-500 kHz, inside the
loop bandwidth, and the as-fabricated charge pump has -10.9 % DC current
mismatch. A mismatched pump is a nonlinear phase detector, so the hypothesis was
that it intermodulates the modulator's broadband shaped noise down to baseband:
revision 1 emits a single 2 MHz tone whose folding products stay out of band,
while revision 3 emits energy spread over 1-5 MHz whose products land at
250-500 kHz. If that were true, the revised (matched) pump would clear the comb
and revision 3 would become usable.

It was tested directly. `simulations/_int_rev3_revpump.spice` is the committed
`LC_VCO_FPLL_tb.spice` with exactly five substitutions - the revision-3 stimulus
file, the revision-3 cosim object, the output raw name, and the two pump devices
restored to the revised sizes (`XM9` 179.96 um/ng22, `XM5` 35.50 um/ng4). 100 us,
12 302 539 rows, finished 2026-12-25 with zero errors. Settled window 80-100 us,
V_CTRL detrended.

| | rev 1, as-fab pump | rev 3, as-fab pump | rev 3, **revised pump** |
|---|---:|---:|---:|
| worst output tone | **-16.5 dBc** @ 2.000 MHz | +1.1 dBc @ 0.500 MHz | **+1.3 dBc** @ 0.500 MHz |
| second tone | -22.6 @ 0.350 MHz | -2.6 @ 0.250 MHz | -2.3 @ 0.250 MHz |
| tone near 2 MHz | -16.5 | -25.5 @ 2.2 MHz | -25.7 @ 2.2 MHz |
| TIE rms | 15.43 ps | 118.49 ps | 120.51 ps |
| V_CTRL rms, detrended | 6.089 mV | 8.019 mV | 8.049 mV |
| V_CTRL pk-pk | 29 mV | - | 45.795 mV |
| reference spur (ripple) | -66.7 dBc | -66.7 dBc | -66.7 dBc |
| 2 MHz ripple component | - | -27.1 dBc | -27.3 dBc |
| < 500 kHz ripple | - | -1.0 dBc | -0.8 dBc |
| carrier | 2.448000 GHz | 2.448000 GHz | 2.448000 GHz |
| settled V_CTRL | 0.83870 V | - | 0.83922 V |

**The hypothesis is refuted.** Matching the pump moved the worst tone by
**+0.2 dB** - the wrong way, and inside the run-to-run noise - and left the
reference spur unchanged to 0.1 dB. Charge-pump mismatch is not what creates the
250-500 kHz comb. Revision 3 is 17.8 dB worse than the shipped divider with a
matched pump and 17.6 dB worse without one; the pump is not a variable here.

### This also re-confirms that pump matching is not worth 10 dB

Two independent closed-loop runs now say so. The pump revert cost +1.5 dB by
output spectrum and -0.8 dB by ripple on the revision-1 loop (see
`analysis/loop/RESULTS.md` section 3), and +0.2 dB on the revision-3 loop here.
The retracted "matching is worth roughly 10 dB" claim stays retracted.

### The comb is a dither floor, not a spur - and the RTL header says so

Revision 3 is dithered: `lfsr16` injects one pseudorandom LSB at the reference
rate. `mash111.v`'s own header warns what that does to a dBc figure - "dither
replaces the coherent tones with a noise floor, and a floor's apparent spur level
drops 3 dB every time the analysis window doubles, so the number would describe
the FFT, not the circuit." The evidence here matches a floor, not a line: V_CTRL
carries 45.8 mV pk-pk against a largest single bin of 6.96 mV, and the "tones"
appear at 0.25, 0.40, 0.50, 0.60, 0.70 and 0.90 MHz - every multiple of the
50 kHz bin, which is what a continuum looks like when a peak-picker is run over
it. **The +1.1 and +1.3 dBc figures are therefore floor readings in a 50 kHz bin,
not spur levels, and they are not directly comparable with revision 1's -16.5 dBc
discrete tone.**

The conclusion survives this, because the window-independent metric says the same
thing. TIE rms is 15.43 ps for revision 1 and 120.51 ps here - a factor of 7.81,
or **17.9 dB**, against the 17.8 dB the dBc columns give. Revision 3 really does
put about 18 dB more in-band phase error on the output; only the *name* for the
mechanism changes, from "a worse spur" to "a worse floor".

### A configuration discrepancy worth checking before any further attempt

`dsm_and_freq_divider.v` describes itself as a "dithered 12-bit MASH **1-1-1**"
and quotes `rev-3, dither at accumulator 3 ... 0.0279 rad (1.8 ps)` as the
as-built figure. The instantiation at line 102 is `mash111 #(.W(12), .ORDER(2))`
- MASH **1-1**, two accumulators, which is what the compiled cosim object runs.
`mash111.v` is explicit that this was deliberate ("gives up 20 dB/decade of
shaping to stay inside the detector"), so the parameter is not a mistake, but two
things follow that the header does not reflect:

1. With `ORDER == 2` the dither enters accumulator **2**, and the cancellation
   network applies `(1-z^-1)` to it - **first-order** shaping. The header's
   derivation of `(1-z^-1)^2` is for the `ORDER == 3` stage-3 injection. At
   500 kHz against a 10 MHz reference the difference is about 10 dB of extra
   in-band dither.
2. The `0.0279 rad / 1.8 ps` figure marked "as built" belongs to the
   accumulator-3, order-3 configuration - not to the object that produced the two
   closed-loop runs recorded here, which measured 120.51 ps.

So the fair statement is that revision 3 **as compiled** is 18 dB worse, and that
the configuration its header characterises has never been simulated in closed
loop.

> **Result 9 withdrew the recommendation that stood here.** This section used to
> end by calling `ORDER = 3` "the one thing still worth trying". It is not. The
> discrepancy above is real and worth recording - the header does describe a
> configuration the compiled object does not run - but it is not the explanation
> for the regression and not a route to fixing it. See result 9.

Note also that `modspec.py` cannot be used to settle this: it ran on the 60 us
standalone cosim, 552 samples at one per reference cycle, so its 18.1 kHz bin and
~540-cycle record are far too short to resolve a dither floor at all.

### Standing conclusion, unchanged

Revision 1 ships. Two closed-loop experiments, with and without a matched pump,
both put revision 3 as compiled roughly 18 dB worse on the window-independent
metric. Do not spend another 7-hour run on it as instantiated.

## Result 9: the phase detector sets the spur, and everything else is exhausted

> Read with result 11: "phase detector" here means the detector **and** pump
> together. The detector's own timing is linear, so the nonlinearity named
> below is the pump's switching charge alone.

2026-12-25. `pfd_curve.py`, `pfd_curve.csv`, `predict.py`, `modulus.py`,
`notch_exact.py`, and the filter study in `FILTER_FINAL.md`.

Results 7 and 8 kept attributing the revision-3 regression to the modulator. A
cheap oracle built to avoid further 7-hour runs is what broke that.

### The oracle, and the gate it failed

`predict.py` takes a divider's measured modulus sequence, pushes it through the
ngspice-swept filter and `|N·T/(1+T)|`, and returns band-limited TIE in minutes
instead of hours. Validated against revision 1:

| | measured | predicted |
|---|---:|---:|
| rev 1 TIE rms | 15.43 ps | **11.09 ps** |
| rev 1 worst tone | −16.5 dBc at 2.0 MHz | **−19.0 dBc at 2.0 MHz** |
| rev 3 TIE rms | 120.51 ps | **12.31 ps** |

It reproduces revision 1 and misses revision 3 by 19.8 dB. Since the only input
is the modulus sequence, **the regression is not in the divider sequence** -
and in fact revision 3's sequence is the *cleaner* of the two, standard
deviation 1.45 against 3.92 VCO cycles over 3597 reference cycles.

> One bug worth remembering, found here. An unwindowed `rfft` over 3597 samples
> (= 5 × 719 + 2) leaked the 2 MHz line across an axis where loop gain
> N = 244.8 amplified it, putting 81.5 % of revision 1's in-band power below
> 100 kHz and inflating TIE to 57.00 ps. Revision 1 is exactly periodic with
> period 5 (0 mismatches in 3592 samples), so it has *no* content below 2 MHz.
> Welch with noise-power normalisation (`sum(w²)`, not `sum(w)/2`) gives 11.09 ps.

### The measured phase detector

`pfd_curve.py` sweeps the real `PHASE_FREQ_DET` + `CHARGE_PUMP` subcircuits,
extracted verbatim from `simulations/LC_VCO_FPLL_tb.spice`, over ±3 ns of input
phase error, holding VCP at the settled 0.83922 V and integrating the charge per
reference cycle. 35 points, 0 errors.

| | |
|---|---:|
| lock point, where Q = 0 | **+179.8 ps** |
| small-signal gain there | **286.0 µA** = 5.60 × nominal |
| asymptotic gain at ±3 ns | 49.2 µA = 0.96 × nominal |
| gain variation across the range | **5.8 ×** |

The asymptotic value recovers the independently measured I_CP = 51.08 µA to 4 %,
which validates the sweep. The shape is **compressive, not a dead zone** - gain
is *highest* near lock, which is the opposite of the hypothesis that was being
tested. The cause is already on record at `analysis/loop/verify_netlists.py:41`:
a fixed switching charge, 0.23 pC up and 0.07 pC down, that dominates
I_CP·t_on at small phase errors.

> The deck guards its own source. `tb_CP_LF.spice`'s charge pump drops `XR1`/`XR2`
> (`ntap1`), leaving the PMOS bulk floating, so `pfd_curve.py` refuses to run if
> `ntap1` is absent from the extracted subcircuit. Honest outcome: using the
> correct one changed the answer by 1.4 % (90.8 vs 89.6 fC).

### What that explains

Fitting the effective gain that reproduces each measured TIE:

| | effective gain | chord | f_c | PM | TIE |
|---|---:|---:|---:|---:|---:|
| revision 1, as it ships | 72 µA | 100.6 ps | 264 kHz | 52.7° | 15.37 ps |
| **revision 3, as run** | **318 µA** | 146.7 ps | **751 kHz** | **11.4°** | 115.05 ps |

A factor of **4.4**. Revision 3 presents smaller phase errors, which lands it in
the high-gain region, which retunes the loop to 751 kHz and 11.4° of margin. The
250-500 kHz comb is that peaking. The 72.21 µs lock time against revision 1's
13.25 µs is the same fact in the time domain.

Held at the co-author constraint - f_c = 200.0 kHz, PM = 58.9°, effective gain
52.4 µA - the two dividers nearly converge, and revision 3 is still the worse:

| | TIE at f_c = 200 kHz, PM = 58.9° |
|---|---:|
| revision 1 | **11.34 ps** |
| revision 3 | 12.62 ps |

**Revision 3 is not the answer even after re-tuning.** Drop it.

> **Design rule.** The detector gain varies 5.8 × with phase error, so *any*
> modulator change silently retunes the loop. I_CP must be rescaled whenever the
> modulator changes, or f_c and PM move with nobody having touched the filter.

### And the filter is exhausted too

Re-proportioning the five existing filter components under f_c = 200 kHz and
PM ≥ 58°, 2400 candidates plus six refinement passes, each swept for real in
ngspice: **0.6 dB**. At fixed f_c and PM the fractional tone of a fixed-order
loop is an invariant - the leading candidates all had *higher* |F(2 MHz)| and
*lower* gain, and the product barely moved. Full record and the reason a lumped
model cannot be used for this in `FILTER_FINAL.md`.

### Where that leaves the spur

Every lever that does not need new silicon is now closed: the divider sequence
(result 9), the charge pump (result 8), and the filter proportions
(`FILTER_FINAL.md`). **−16.5 dBc is what this die does.** The two remaining
levers both need a second tapeout:

| lever | worth | cost |
|---|---:|---|
| active 2 MHz notch in the filter | ~13 dB | new analog + a buffer; the filter already does not fit |
| f_ref 10 → 20 MHz | ~22.7 dB | divider redesign (16.7 dB from moving the tone, 6.0 dB from halving N) |


## Result 10: lowering the loop bandwidth is a net regression

Run 2026-12-25/26.  Result 4 named loop bandwidth as "the remaining lever" and
`lf_optimise.py` never tested it — every filter search held f_c at 200 kHz, which
is where the "at fixed f_c and PM the fractional tone of a fixed-order loop is an
invariant" conclusion came from.  The invariance is real but it is an invariance
*at fixed f_c*.  f_c itself is free: the spec allows 80–300 kHz, the design sits
at 195.6 kHz, and the 2 MHz tone is far outside the loop.

`fc_tradeoff.py` predicted +6.4 dB at f_c ≈ 100 kHz, with phase margin *rising*
to 66° and the reference tone improving 6.3 dB as a bonus.  It was tested
properly: `simulations/_int_lowbw.spice`, a 100 µs transient differing from the
committed top-level deck by exactly three lines — pump mirror widths XM9
163.6→58.896 µm and XM5 40.7→14.652 µm, plus the rawfile name.  I_CP measured by
DC at the settled V_CP: **24.546 µA**, against 51.072 µA as-built.  6 h 38 m,
exit 0, zero convergence errors.

**Both runs are genuinely locked**, which makes the comparison clean: carrier
2.448000 vs 2.448002 GHz, and a **zero** reference-to-feedback edge deficit over
40 µs in both.  The loops settle at the same place — mean V_CTRL 0.83870 vs
0.83875 V — so K_VCO is identical and nothing else moved.

Same script, same 60–100 µs window:

| component | as-built, 51.07 µA | low-BW, 24.55 µA | change |
|---|---:|---:|---:|
| 10 MHz reference | −67.6 dBc | −70.4 dBc | +2.8 dB |
| 2 MHz fractional | −16.9 dBc | −19.6 dBc | +2.7 dB |
| **350 kHz** | −27.2 dBc | **−12.7 dBc** | **−14.5 dB** |

**The worst spur goes from −16.9 dBc to −12.7 dBc: a 4.2 dB regression.**  The
2 MHz tone did improve, but by **+2.7 dB against the +6.4 dB predicted** — the
analytic channel model overestimated the benefit by more than half, and should
not be trusted for this trade without that correction.

The 350 kHz component is a **real tone, not a noise floor.**  Checked the way
this project learned to check, by varying the window:

| window | as-built A(350 kHz) | low-BW A(350 kHz) |
|---|---:|---:|
| 10 µs | 0.0622 mV | 1.1166 mV |
| 20 µs | 0.2813 mV | 1.2464 mV |
| 40 µs | 0.2332 mV | 1.2451 mV |

The low-bandwidth amplitude is flat across a 4× window change, which is what a
tone does; noise-like content would fall ~3 dB per doubling.  The 2 MHz tone is
flat in both runs too (4.39/4.35/4.36 mV and 3.21/3.19/3.20 mV), so the +2.7 dB
is equally real.  In the as-built run the 350 kHz content is an order of
magnitude smaller and not a stable tone at all.

### Two things this result does NOT establish

**The mechanism is unknown.**  The obvious guess — that cutting pump current
makes the loop lean on the detector's nonlinear near-lock region, the result-7
mechanism — is **refuted by measurement**.  The detector barely moves: UP
asserted 646→547 ps and DN 902→984 ps out of a 100 ns reference period, narrow
pulses in both cases.  It does not change regime.  Why a 350 kHz tone appears
when loop gain is halved, at an offset *above* the new f_c where a well-behaved
loop should attenuate it *more*, is not explained.  Sampled-loop instability is
an unlikely candidate at f_c/f_ref = 1/100.  This is the open question.

**There is still no trustworthy lock-time comparison.**  A ±2 mV cycle-mean
criterion returns 27.39 µs as-built and 24.92 µs low-BW — i.e. the lower
bandwidth locking *faster*, which is backwards.  That is the criterion failing,
not a result: 29 mV of 2 MHz ripple means a ±2 mV band on a 1 µs mean barely
closes, the same trap as `analyse_pll.py`.  The as-built design locks at
13.25 µs by `plot_pll_results.py`.  So the `1/f_c` extrapolation used to argue
the 100 kHz point was inside the 40 µs limit remains **unverified in both
directions**.

### Standing

This is the fourth measured attempt on the fractional spur and the fourth
failure: dithered higher-order modulator −17.9 dB (result 7), matched pump
+0.2 dB the wrong way (result 8), filter re-proportioning +0.6 dB
(`FILTER_FINAL.md`), loop bandwidth −4.2 dB net (here).  Unlike the first three,
this one has no explanation attached, so it is the one worth reopening if the
spur is ever revisited.  **Do not reinstate the claim that lowering f_c helps.**


## Result 11: the detector's own timing is linear - the compression is all pump

2026-12-27.  `pfd_timing.sh`, `pfd_timing.csv`.

Result 9 measured `PHASE_FREQ_DET` **and** `CHARGE_PUMP` together and found a
5.8x gain variation, attributing it to a fixed switching charge.  This sweeps
the detector *alone* over the same ±2 ns, so the attribution can be checked
rather than argued.  13 points, UP and DN pulse widths recovered from their DC
averages over exactly three reference periods.

| | measured |
|---|---:|
| gain, -2.0 to -0.5 ns | **1.0003** |
| gain, +0.5 to +2.0 ns | **1.0002** |
| gain, -0.2 to +0.2 ns | 1.0144 |
| gain, -0.05 to +0.05 ns | 1.0280 |
| offset at zero phase error | +17.4 ps |
| offset range across ±2 ns | +14.2 to +22.0 ps |

**The detector converts phase error to pulse-width difference with unity gain to
within 3 %, everywhere.**  Against the 5.8x of detector + pump, that settles it:
the compressive near-lock gain of result 9 is produced entirely by the charge
pump's switching charge.  No part of it is detector timing.  There is no dead
zone - the narrowest pulse measured is 329 ps, far above any reset-loop limit -
and the characteristic is monotonic across the whole range.

What the detector does contribute is a **12.3 ps asymmetry between the two reset
pulses**: with only one input leading, UP's pulse is 341.8 ps and DN's is
329.5 ps.  That is architectural and visible in the netlist.  `x1` takes UP from
the flop's `Q_N`, one inverter from the internal node; `x2` takes DN from `Q`,
which is two.  Both NAND reset inputs come off `Q`, so the reset path itself is
symmetric - only the outputs are not.  UP is active low because it drives a PMOS
gate in the pump and DN is active high because it drives an NMOS, so this
asymmetry is forced by the pump's input convention and cannot be removed without
an extra inverter in one path.  At 12.3 ps against the +179.8 ps lock point of
result 9 it is not worth the attempt.

### The post-layout numbers are a small-denominator artifact

`analysis/blocks_post/RESULTS.md` records extraction moving `up_avg` by
-14.2 mV and `dn_avg` by **+34.1 %**, which reads as the detector getting much
worse.  Converted to pulse widths it is one effect, not two:

| | pre-layout | post-layout | change |
|---|---:|---:|---:|
| t_UP (low) | 2.3648 ns | 2.4834 ns | **+118.5 ps** |
| t_DN (high) | 0.3312 ns | 0.4441 ns | **+112.9 ps** |
| net, t_UP - t_DN | 2.0336 ns | 2.0393 ns | **+5.6 ps** |

Both pulses widen by the same 115 ps - the extracted reset loop is that much
slower - and the **difference**, which is what the pump integrates, moves
0.28 %.  The +34.1 % is the same 113 ps expressed against DN's small baseline;
on UP the identical shift reads as +1.2 %.  The +22.1 % supply current is
likewise the extracted interconnect being charged at the testbench's 100 MHz,
ten times the real reference rate.

**There is no post-layout detector defect to fix.**


## Files

| file | what it is |
|---|---|
| `fracspur.py` | first comparison, two dividers x two filters |
| `fracsweep.py` | worst spur vs channel, the main table |
| `fracdetail.py` | phase-deviation validity check and the loop-bandwidth sweep |
| `plot_frac.py`, `images/results/fracspur.png` | the figure |
| `asbuilt_channel.py` | result 5: N = 244.800 through the ngspice-swept final filter |
| `isolate.py` | result 6: which of the three divider changes does the work |
| `simulations/tb_LC_VCO_FPLL_100u_rev3_5thLF.raw` | result 7: the rev-3 closed-loop run (not committed, 1.4 GB) |
| `simulations/tb_LC_VCO_FPLL_100u_rev3_revpump.raw` | result 8: rev 3 with the matched pump (not committed, 1.4 GB) |
| `settled_tones.py` | tone spectrum over an explicit settled window; used for results 7 and 8 |
| `modulus.py` | result 9: recovers the per-reference-cycle divide ratio from an open-loop divider run |
| `predict.py` | result 9: the minutes-long oracle - modulus sequence to band-limited TIE |
| `pfd_curve.py`, `pfd_curve.csv` | result 9: the measured PFD + CP charge-transfer curve, 35 points |
| `notch_exact.py` | result 9: exact 5-point DFT of the shipped limit cycle, and the notch trade |
| `fit_gain.py` | result 9: fits the effective detector gain that reproduces each measured TIE |
| `retune.py` | result 9: f_c / PM / TIE against effective gain, the re-tune table |
| `at_constraint.py` | result 9: both dividers held at f_c = 200 kHz, PM = 58.9° |
| `lf_model.py` | lumped filter model - kept to document that it is 21 % wrong at 2 MHz |
| `lf_sweep.py` | many filter variants stamped into one ngspice AC sweep |
| `lf_optimise.py`, `FILTER_FINAL.md` | the constrained filter search and its negative result |
| `fc_tradeoff.py` | result 10: loop bandwidth vs the fractional tone, and the pump current each f_c needs |
| `simulations/_int_lowbw.spice` | result 10: the reduced-pump 100 µs deck (scratch, gitignored) |
| `pfd_timing.sh`, `pfd_timing.csv` | result 11: the detector alone over ±2 ns, 13 points - separates detector timing from pump charge |

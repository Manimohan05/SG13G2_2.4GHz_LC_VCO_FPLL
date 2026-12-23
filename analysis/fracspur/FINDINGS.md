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

See `fracspur.png`: the left panel is the benign frac=256 case, two clean tones; the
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
pump is innocent; this is the divider's own spectrum.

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

## Files

| file | what it is |
|---|---|
| `fracspur.py` | first comparison, two dividers x two filters |
| `fracsweep.py` | worst spur vs channel, the main table |
| `fracdetail.py` | phase-deviation validity check and the loop-bandwidth sweep |
| `plot_frac.py`, `fracspur.png` | the figure |
| `asbuilt_channel.py` | result 5: N = 244.800 through the ngspice-swept final filter |
| `isolate.py` | result 6: which of the three divider changes does the work |
| `simulations/tb_LC_VCO_FPLL_100u_rev3_5thLF.raw` | result 7: the rev-3 closed-loop run (not committed, 1.4 GB) |

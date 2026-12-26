# Pre-layout simulation results - final

2.4 GHz type-II ΔΣ fractional-N PLL with a cross-coupled LC-VCO, IHP SG13G2
130 nm BiCMOS. Every number below is **schematic-level**, from ngspice on
netlists exported from Xschem. Typical corner, V<sub>DD</sub> = 1.2 V, 27 °C,
f<sub>REF</sub> = 10 MHz, N = 244.8.

**These are not the paper's numbers.** The SMACD 2026 results are post-layout
with parasitic extraction and are unchanged; see `README.md` §3.1 for the two
side by side. The layout has not been re-extracted since the loop filter gained
R5 and C3, so `gds/`, `pex/`, `drc/` and `lvs/` are stale against this revision.

Reproduce any of it with [`REPRODUCING.md`](REPRODUCING.md).

---

## 1. Headline

| Parameter | Result | Target | |
|---|---:|---:|---|
| Charge-pump current | **51.08 µA** | ≥ 50 µA | pass |
| UP/DN DC mismatch | **−10.92 %** | - | as fabricated; published design: −5.8 % |
| Loop bandwidth f<sub>c</sub> | **195.6 kHz** | near published | −8.7 % vs published |
| Phase margin | **59.3°** | near published | +0.1° vs published |
| Reference spur (10 MHz) | **−66.7 dBc** | −60 dBc | pass |
| Carrier | **2.448000 GHz** | 2.4480 GHz | exact, see note |
| Lock time | **13.25 µs** | - | |
| Settled V<sub>CTRL</sub> | **0.839 V** | - | published run: 0.780 V |
| Worst fractional spur | −16.5 dBc at 2 MHz | - | published: −17.7 dBc at 5 MHz |
| L(1 MHz), device noise | **−107.3 dBc/Hz** | - | simulated budget, VCO assumed - see §5 |
| L(100 kHz), device noise | −89.3 dBc/Hz | - | filter resistors dominate (76 %) |

The two co-author constraints - keep loop bandwidth and phase margin near the
published values - are met: **PM +0.1°, f<sub>c</sub> −8.7 %**, against the
committed November revision's −10.6° and −31.7 %.

> **Which charge pump these numbers belong to.** The pump was reverted to its
> as-fabricated sizes on 2026-12-22, so schematic, netlist and layout now agree
> and the −10.92 % DC mismatch above is the fabricated one. The revision that
> cut the mismatch to +0.36 % was measured against this one in the same deck and
> in the same 100 µs run, and is worth **under 1 dB** of reference spur - the
> ripple at 10 MHz is set by the pump's switching-charge asymmetry and by
> |F(10 MHz)|, which both versions share. See
> `analysis/loop/RESULTS_100u_asbuilt_pump.txt`.

> **On the phase-noise rows.** They come from the computed device-noise budget,
> not from the transient. Reading a noise floor off this transient is not
> possible for this design - the divider is a first-order modulator at
> N = 244.8 = 1224/5, so its quantisation error is periodic over 5 reference
> cycles and produces a line spectrum with no floor between the tones. §5 shows
> the measurement that establishes this, and explains why the figures quoted
> across revisions span 17 dB.

---

## 2. Loop

`analysis/loop/verify_netlists.py`, `compare_designs.py` - ngspice AC on the
real netlist with PDK `rppd` and `cap_cmim` models.

```
T(s) = I_CP · K_VCO · F(s) / (N · s)
```

| | I_CP | f<sub>c</sub> | PM | \|F(2 MHz)\| | \|F(10 MHz)\| |
|---|---:|---:|---:|---:|---:|
| published, SMACD 2026 | 50.22 µA | 214.4 kHz | 59.3° | 17 309 Ω | 3621.7 Ω |
| committed `ad831ea` | 36.93 µA | 146.5 kHz | 48.7° | 5 121 Ω | 250.6 Ω |
| **this revision** | **51.08 µA** | **195.6 kHz** | **59.3°** | **9 664 Ω** | **314.4 Ω** |

All three measured on **one basis** - same AC sweep, same measured
K<sub>VCO</sub> = 130.8 MHz/V - so differences are differences in the design,
not in the assumption. Feeding the paper's own 120 MHz/V back in returns
198.7 kHz / 59.4° against its stated 199.7 kHz / 60.0°, which validates the
chain.

**Filter**, 5th order, 2 µm `rppd` at 129.65 Ω/µm and `cap_cmim` units:

| | value | geometry |
|---|---:|---|
| C_CP at IN | 2.094 pF | 4 × 18.63 µm |
| R1 | 48.49 kΩ | 373.9 µm |
| C1 | 168.6 pF | 48 × 48.34 µm |
| R2 | 47.58 kΩ | 367.0 µm |
| C2 | 1.047 pF | 2 × 18.63 µm |
| R5 | 134.1 kΩ | 1034.3 µm |
| C3 | 0.524 pF | 1 × 18.63 µm |

---

## 3. Closed loop, 100 µs transient

`simulations/LC_VCO_FPLL_tb.spice`, `tran 10p 100u`, 12 283 793 points,
1312 MB. Analysed over 17.2-100 µs. Raw file
`simulations/tb_LC_VCO_FPLL_100u_v1pump_5thLF.raw`, 6 h 18 min single-threaded.

| | |
|---|---:|
| Carrier | 2.448019 GHz (202 636 edges, 17.2-100 µs) |
| Carrier, settled window only | **2.448000 GHz** (97 920 edges, 60-100 µs) |
| Lock | 13.25 µs |
| Settled V<sub>CTRL</sub> | 0.83870 V |
| **Reference spur** | **−66.7 dBc at 9.9909 MHz** |
| Period jitter (cycle-to-cycle) | 0.10 ps rms |
| TIE rms, 17.2-100 µs | 198.41 ps |
| TIE rms, settled window | 15.44 ps |
| Static phase offset, settled | **−0.63 ns** |

#### Note on the carrier: 2.448019 GHz was a window artifact

A locked type-II PLL produces exactly N x f_ref, and this one does. The
2.448019 GHz figure averages in the acquisition tail, because its window
starts at 17.2 µs. Measured from successive start times on the same raw:

| window | carrier | vs 2.448 GHz |
|---|---:|---:|
| 13.25-100 µs | 2.448066 GHz | +26.9 ppm |
| 17.2-100 µs | 2.448041 GHz | +16.7 ppm |
| 40-100 µs | 2.448003 GHz | +1.1 ppm |
| 60-100 µs | **2.448000 GHz** | **−0.1 ppm** |

So the "+7.8 ppm carrier deviation" recorded here previously does not exist.
Lock was verified directly rather than inferred from V_CTRL: the reference-to-
feedback timing error decays monotonically from +45.8 ns to a constant
**−0.63 ns** and then holds (−0.628 / −0.631 / −0.632 / −0.619 ns at
60 / 70 / 80 / 90 µs), with a residual drift of 0.0327 ps per reference cycle.
There are no cycle slips anywhere in the run - every CLK_FB period over the
full 100 µs lies between 96.81 and 103.75 ns, in the repeating five-cycle
pattern the modulator demands.

That −0.63 ns floor is the **static phase offset**, and it is the first direct
measurement of it. It is what the −10.92 % charge-pump mismatch turns into in
a locked loop: the pump has to sit at a non-zero phase error for the up and
down charge per cycle to balance. `verify_netlists.py` has always asserted the
mismatch "shows up as static phase offset, which no spur sees" - this is the
number behind that claim.

The same window effect inflates the TIE figure: 198.41 ps over 17.2-100 µs
against 15.44 ps over the settled window. Both are above; neither is wrong,
but only the second describes the locked loop.

**Dominant discrete tones** - integrated, resolution independent:

| offset | level | origin |
|---:|---:|---|
| 2.0054 MHz | **−16.5 dBc** | ΔΣ limit cycle, f<sub>REF</sub>/5 |
| 0.3987 MHz | −26.3 dBc | loop-bandwidth edge |
| 0.3262 MHz | −29.2 dBc | |
| 3.9988 MHz | −30.3 dBc | 2nd harmonic of the 2 MHz tone |
| 9.9909 MHz | −66.7 dBc | reference |

The 2 MHz tone is the first-order modulator driving the 240/248 dual-modulus
divider - the published configuration. It is not a regression: the published
design had the same mechanism one octave up at −17.7 dBc. Removing it needs a
higher-order or dithered modulator. Revision 3 exists and is selectable, but it has
never been through place-and-route so it cannot be LVS-checked - and it has now been
run in the full loop, where it moves the worst tone to **+1.1 dBc at 500 kHz**, a
17.6 dB regression. It is not the fix.

---

## 4. Control-line ripple

`analysis/loop/vctrl_ripple.py`, settled window 80-100 µs. Ripple on
V<sub>CTRL</sub> is frequency-modulating the VCO, so it gives the spur a second
way: `L = 20·log₁₀(K_VCO·V_pk / 2f_m)`.

| component | published run | **this revision** |
|---|---:|---:|
| mean level | 0.780 V | **0.839 V** |
| 10 MHz reference | 1.626 mV → −39.5 dBc | **0.064 mV → −67.6 dBc** |
| 2 MHz fractional | 0.001 mV → −87.4 dBc | 4.348 mV → −16.9 dBc |
| below 500 kHz | 0.083 mV @ 50 kHz → −19.3 dBc | **0.281 mV @ 350 kHz → −25.6 dBc** |
| drift over the window | −0.64 mV | −1.61 mV |
| peak-to-peak | 27.3 mV | 28.9 mV |

Three readings:

- **Reference ripple is down 27 dB** - the loop filter doing its job.
- **The periodic slip fix holds.** The published run still shows the
  first-order limit cycle at 50 kHz, *inside* the loop bandwidth, which the loop
  tracked as a slip every 25.5 µs. Here it has moved out to 350 kHz and dropped
  12 dB.
- The 29 mV peak-to-peak is almost entirely the 2 MHz tone. The 10 MHz
  component within it is 0.064 mV.

**Cross-check:** ripple→sideband gives −67.6 dBc where the output spectrum gives
−66.7 dBc, and −39.5 dBc for the published run against the paper's −40.2 dBc.
Two different signals, two methods, agreeing inside 1 dB.

> **Read the two reference-spur numbers as one.** The two methods bracket the
> same quantity and are known to disagree by up to ~1.4 dB on the same rawfile,
> so the result to quote is **about −67 dBc** against a −60 dBc target, not
> either figure to the decimal. They also disagree on the *sign* of the change
> from the revised pump to the as-fabricated one (−0.8 dB by ripple, +1.5 dB by
> output spectrum), which is the clearest statement that the revert changed
> nothing measurable.

---

## 5. Phase noise

> The full derivation - transfer functions, every input traced to its source,
> 1 MHz worked by hand, and the sensitivity to the one assumed term - is
> [`phase_noise_calculation.md`](phase_noise_calculation.md). This section is
> the evidence for *why* it has to be a budget.

### Why the transient cannot give a noise floor for this design

The figures quoted for this PLL across revisions - −100.8, −104.6, −104.7,
−109.0, −111.4, −114.6, −117.9 dBc/Hz - span **17 dB**. That spread is method,
not design, and it has a measurable cause.

`analysis/loop/binwidth_test.py` analyses one run over one window at four FFT
bin widths. Genuine noise power is **independent** of bin width; a tone
misreported as noise climbs ~3 dB per halving. Current revision, 30-100 µs:

| offset | 114.3 kHz bin | 57.1 kHz | 28.6 kHz | 14.3 kHz | spread |
|---:|---:|---:|---:|---:|---:|
| 10 kHz | −73.5 | −60.8 | −52.7 | −50.5 | **23.0 dB** |
| 30 kHz | −73.5 | −62.1 | −53.8 | −60.5 | 19.7 dB |
| 100 kHz | −74.8 | −73.4 | −74.3 | −85.0 | 11.6 dB |
| 300 kHz | −80.9 | −83.4 | −83.0 | −88.7 | 7.8 dB |
| 1 MHz | −107.0 | −108.3 | −105.2 | −101.4 | 6.9 dB |
| 2 MHz | −67.2 | −62.8 | −59.7 | −56.7 | 10.5 dB |
| 3 MHz | −115.0 | −129.3 | −119.3 | −127.2 | 14.3 dB |

**Not one offset holds still.** The published run is worse - its 300 kHz
column reads −98.2, −117.6, −44.5, −50.2, a 73 dB spread, because the periodic
phase slip produces excursions beyond a radian that defeat detrending.

The reason is a property of the design, not of ngspice. The divider is a
**first-order modulator** at **N = 244.8 = 1224/5**: a rational ratio with
denominator 5, so the quantisation error sequence is **periodic over 5
reference cycles**. A periodic error has a **line spectrum** - discrete tones
at multiples of 2 MHz - and there is no ΔΣ noise floor between them to
measure. Reading "the level away from the tones" reads Hann-window leakage
from the 2 MHz tone plus single-periodogram estimator variance, which has
100 % variance. That is the 17 dB.

A transient also integrates no device noise - no thermal noise in the filter
resistors, no flicker in the pump, no tank-loss noise in the VCO - so there is
no device-noise floor in the data either.

The method itself (edge times → TIE → excess phase → PSD) is standard and
correct. It simply has nothing between the tones to find here. Note that a
**dithered MASH would break the periodicity** and create a genuine shaped
noise floor that this same analysis could then measure. Revision 3 was run in the
full loop to test that: the periodicity does break and a real floor does appear,
but in-band phase error ends up 17.9 dB higher (TIE rms 15.43 → 120.51 ps).
Repeating the run with a current-matched charge pump changed it by +0.2 dB, so
mismatch is not the cause either. The cause is the **phase detector**: its gain
rises 5.6× near lock, so revision 3's smaller phase errors retune the loop to
f<sub>c</sub> = 751 kHz and PM = 11.4°, and the 250 - 500 kHz "floor" is that
peaking. Re-tuned back to f<sub>c</sub> = 200 kHz and PM = 58.9° the two dividers
nearly converge and revision 3 is still the worse of them, 12.62 against
11.34 ps. Breaking the limit cycle is necessary but not sufficient - the loop
the modulator is dropped into decides the outcome. See
[`../analysis/fracspur/FINDINGS.md`](../analysis/fracspur/FINDINGS.md) result 9.

### What is legitimately measurable

**1. Discrete spurs - resolution independent, trustworthy.**

| offset | level |
|---:|---:|
| 2.0054 MHz | **−16.5 dBc** |
| 0.3987 MHz | −26.3 dBc |
| 3.9988 MHz | −30.3 dBc |
| 9.9909 MHz | **−66.7 dBc** (reference) |

**2. The device-noise budget - ngspice `.noise` on the real netlists.**

| offset | total | VCO | filter R | pump |
|---:|---:|---:|---:|---:|
| 1 kHz | −81.1 | −135.6 | −117.0 | **−81.1** |
| 10 kHz | −89.5 | −116.4 | −97.8 | −90.3 |
| 100 kHz | −89.3 | −109.1 | **−90.5** | −95.7 |
| 200 kHz | −90.0 | −109.3 | **−91.0** | −97.2 |
| 1 MHz | **−107.3** | −122.7 | **−107.9** | −117.6 |
| 3 MHz | −123.5 | −133.6 | −124.1 | −142.3 |
| 10 MHz | −139.9 | −143.6 | −142.3 | −175.5 |

dBc/Hz, VCO anchored at −123.6 dBc/Hz at 1 MHz. **The VCO row is the only
assumed input**; filter and pump are simulated from the netlist with PDK
device models. Filter resistors dominate above 100 kHz - 76 % of the noise
power at 100 kHz - which is R5's 134 kΩ on the control line. Below ~10 kHz the
pump's flicker noise sets the floor regardless of the VCO.

So the defensible statement is:

```
L(1 MHz) = -107.3 dBc/Hz   from simulated device noise
                           + discrete spurs listed above
                           + VCO intrinsic noise (assumed, not simulated)
```

### On the published figure

The paper's −100.8 dBc/Hz is a reading of this same bin-dependent quantity.
`README.md` §9.4 already states that it is "not a true phase-noise simulation"
and should be treated as an upper bound on deterministic content, so the
paper's framing is defensible - but the number is not a noise floor and should
not be compared against measured hardware or a PSS/pnoise result.

**Closing this properly** needs the VCO's intrinsic noise, which requires
Hajimiri ISF extraction or a PSS + pnoise tool. The container ships `vacask`,
which supports autonomous-oscillator PSS and pnoise, and the PDK is already
converted for it. That is the route to a publishable total L(f).

---

## 6. Blocks

`analysis/sweep/plot_all.py` → `analysis/sweep/plots/`

| Block | Result |
|---|---|
| **BANDGAP_REF** | 602.35 mV settled; 600.32-602.51 mV over temperature (2.20 mV spread, **24.4 ppm/°C**) |
| **CHARGE_PUMP** | VCP stays inside the rails at −0.0006 … 1.2078 V |
| **CP + LOOP_FILTER** | VCP −0.0071 … +1.2087 V; V_CTRL +0.0040 … +1.1235 V (baseline 1.283 V) |
| **PHASE_FREQ_DET** | UP −0.0220 … +1.2228 V, DN −0.0328 … +1.2856 V |
| **DSM_N_FREQ_DIV** | mean period 101.919 ns → **mean N = 244.6047**, instantaneous N 242 … 248 |
| **LC_VCO** | 2.43797 GHz at V_CTRL 0.800 V, OUTp swing 778.5 mVpp |

The VCP range matters: in the published filter there was no capacitor on the
pump output, and VCP swung 83 mV above VDD and 55 mV below ground every
reference cycle, pushing the current sources out of saturation. The excursion
is now 8.7 mV above VDD and 7.1 mV below ground - a 7.8x reduction, small
enough that the sources stay in saturation, but not literally inside the rails.
The improvement is the filter's doing, not the pump's: the fifth-order filter
puts `C_CP` directly on the pump output, which the published one did not.

Every row above was re-run against the netlists as they now stand. The CP +
LOOP_FILTER row moved twice. First, `simulations/tb_CP_LF.spice` turned out to
be a stale Xschem export carrying the superseded intermediate pump
(98.16 um/ng12) and the third-order filter, and was re-netlisted onto the
fifth-order filter. Then, on 2026-12-22, the charge pump was reverted to the
as-fabricated output devices (163.6 um/ng20 and 40.7 um/ng5), which moved the
row again - by under 5 mV on either rail, because the excursion is set by the
filter, not by the output-device sizing. `vcp_min` is now measured in the deck
rather than read off the raw by hand.

> The LC_VCO frequency above comes from a deck running `method=gear` at 10 ps,
> which reads about **17 MHz low** - see §7.

---

## 7. VCO tuning

`analysis/loop/measure_kvco.py` - edge counting, cubic fit, local slope.

| V_CTRL | f_out | local K<sub>VCO</sub> | |
|---:|---:|---:|---|
| 0.600 V | 2.4329 GHz | 94.2 MHz/V | |
| 0.700 V | 2.4434 GHz | 113.0 MHz/V | |
| **0.780 V** | 2.4529 GHz | **124.3 MHz/V** | published run settles here |
| 0.800 V | 2.4554 GHz | 126.7 MHz/V | |
| **0.839 V** | 2.4603 GHz | **130.6 MHz/V** | this revision settles here |
| 0.900 V | 2.4685 GHz | 135.2 MHz/V | |
| 1.000 V | 2.4822 GHz | 138.5 MHz/V | |

Straight-line fit over 0.60-1.00 V: 124.1 MHz/V. **Local slope at the settled
point: 130.8 MHz/V** - that is the one the loop gain sees, and the one used
throughout.

The slope varies **47 %** across the range because the varactor C(V) flattens at
both ends, so a K<sub>VCO</sub> figure is only meaningful with the V_CTRL it was
taken at. The 120 → 130.8 MHz/V change against the paper splits into
**+4.3 MHz/V** (the paper's 120 was an estimate; measured at its own operating
point it is 124.3) and **+6.3 MHz/V** (the loop now settles 59 mV further up a
rising curve). The oscillator itself is unchanged - every device identical to
the published schematic.

**Solver sensitivity.** At a fixed V_CTRL = 0.80 V:

| method | step | f_osc |
|---|---:|---:|
| trapezoidal (default) | 5 ps | 2.45538 GHz |
| gear | 5 ps | 2.45179 GHz |
| trapezoidal | 10 ps | 2.45172 GHz |
| gear | 10 ps | 2.43797 GHz |

Gear is numerically damped and a resonator answers with a frequency shift; a
coarse step does the same, and together the error compounds to 17.4 MHz against
the 7.3 MHz they cost separately. Use trapezoidal at ≥ 80 points per cycle for
absolute frequency. K<sub>VCO</sub> is barely affected because the sweep uses
one method at every point.

---

## 8. What is unchanged from the published design

Verified device by device:

- **LC_VCO** - every transistor identical (M1-M11, same W/L/ng), same
  `cap_rfcmim`, same two `sg13_svaricap`, same 4 nH EM-extracted inductor. Only
  substrate/well tap rings and explicit bulk connections were added, which are
  LVS structures.
- **PHASE_FREQ_DET** - same three cells, same wiring; only a symbol path and
  `VSS`→`GND` net naming differ.
- **BANDGAP_REF** - byte-identical netlist.

Changed: `CHARGE_PUMP` (M9 98.16→163.6 µm, M5 24.42→40.7 µm - back to the
fabricated sizes, so the netlist now matches `CHARGE_PUMP_V2.gds`), `LOOP_FILTER`
(4th→5th order), and the top level's divider model selection.

---

## 9. Open

- **Filter noise.** R5's 134 kΩ raised noise at V_CTRL from 43.9 to
  58.8 nV/√Hz at 200 kHz and now dominates above 100 kHz. The only genuine
  regression of this revision.
- **2 MHz fractional spur** at −16.5 dBc. **This is now closed as far as this die
  goes.** Three candidate fixes were measured and all three failed: a dithered
  revision-3 modulator is a 17.9 dB regression (and still worse than revision 1
  after re-tuning, 12.62 vs 11.34 ps); a current-matched charge pump moves it
  +0.2 dB, the wrong way; and re-proportioning the five loop-filter components
  under f_c = 200 kHz and PM ≥ 58°, over 2400 ngspice-swept candidates, is worth
  0.6 dB. At fixed f_c and PM the fractional tone of a fixed-order loop is an
  invariant. The two levers that remain - an active 2 MHz notch (~13 dB) and
  f_ref 10 → 20 MHz (~22.7 dB) - both need a second tapeout. See
  [`../analysis/fracspur/FINDINGS.md`](../analysis/fracspur/FINDINGS.md) result 9
  and [`../analysis/fracspur/FILTER_FINAL.md`](../analysis/fracspur/FILTER_FINAL.md).
- **VCO phase noise is assumed, not simulated.** Closing it needs Hajimiri ISF
  extraction or a PSS/pnoise tool.
- **Only the typical corner** is covered here, and the one corner that has now
  been run in full does not lock. A 100 µs transient at `mos_ss`/`res_wcs`/
  `cap_wcs`/`hbt_wcs`, −40 °C saturates V_CTRL at the 1.2 V supply, 15.3 MHz
  short of the 2.448 GHz carrier, with the PFD asserting UP 50 % of the time.
  Worst-case capacitance *alone*, at 27 °C, is enough to cause it — temperature
  is not the culprit. Typical carries only ~49 MHz of tuning headroom at the
  rail. See `analysis/loop/CORNER_TUNING_RANGE.md`.
- **The layout is stale** against this filter and must be updated before DRC,
  LVS and PEX can be re-run.

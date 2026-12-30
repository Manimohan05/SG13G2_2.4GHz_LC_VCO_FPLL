# Random-mismatch Monte Carlo: bandgap reference and charge pump

200 samples, `mos_tt_mismatch` / `res_typ_mismatch` / `cap_typ_mismatch`,
typical process corner, 27 °C, V<sub>DD</sub> = 1.2 V.

```bash
python3 analysis/mismatch_mc/mc_mismatch.py          # 200 samples, ~4 min
```

## Why this run exists

README §3.2 quoted a 200-sample mismatch Monte Carlo with no script, deck or
log archived anywhere in the repository, and
[`../cp_matching/FINDINGS.md`](../cp_matching/FINDINGS.md) stated plainly that
random mismatch had never been simulated for that study. The figures could
therefore not be reproduced or checked. They can now.

## The published table reproduces

| Quantity | Published | This run | Difference |
|---|---:|---:|---:|
| V<sub>BGR</sub> mean | 601.6 mV | 601.95 mV | +0.35 mV |
| V<sub>BGR</sub> std dev | 3.7 mV | 3.63 mV | −0.07 mV |
| `UP` current mean | 48.8 µA | 48.78 µA | −0.02 µA |
| `DN` current mean | 51.7 µA | 51.69 µA | −0.01 µA |
| Up/down mismatch mean | −5.8 % | −5.79 % | +0.01 % |
| Up/down mismatch std dev | 0.5 % | 0.50 % | 0.00 % |

Every row lands inside a tenth of its published value. The published table was
a real result; it was only ever missing its evidence.

The charge-pump rows are quoted at V<sub>CP</sub> = 0.600 V, which is where the
paper quotes them. The mean of the two branch currents there is
**50.236 ± 0.369 µA**, which also recovers the 50.2 µA I<sub>CP</sub> recorded
in `../cp_matching/FINDINGS.md` from the deterministic DC sweep.

## Full statistics

| Quantity | Mean | Std dev | Min | Max | ±3σ |
|---|---:|---:|---:|---:|---:|
| V<sub>BGR</sub> | 601.95 mV | 3.63 mV | 591.88 mV | 611.64 mV | 591.07 … 612.84 mV |
| Bandgap supply current | 182.98 µA | 1.10 µA | 180.30 µA | 185.82 µA | 179.69 … 186.27 µA |
| `UP` at 0.600 V | 48.781 µA | 0.361 µA | 47.811 µA | 49.887 µA | 47.698 … 49.864 µA |
| `DN` at 0.600 V | 51.691 µA | 0.419 µA | 50.590 µA | 53.067 µA | 50.435 … 52.948 µA |
| Mismatch at 0.600 V | −5.792 % | 0.501 % | −7.614 % | −4.474 % | −7.296 … −4.288 % |
| `UP` at 0.8387 V | 48.316 µA | 0.358 µA | 47.353 µA | 49.412 µA | 47.242 … 49.390 µA |
| `DN` at 0.8387 V | 53.864 µA | 0.426 µA | 52.742 µA | 55.267 µA | 52.586 … 55.141 µA |
| Mismatch at 0.8387 V | −10.859 % | 0.493 % | −12.622 % | −9.584 % | −12.337 … −9.380 % |

Per-sample values are in [`mc_samples.csv`](mc_samples.csv).

## Result 1: bandgap startup yield is 100 %

All 200 samples left the zero-current state and settled at a valid reference.
The startup network (`dn2`/`dn3`/`dn4`) is therefore not marginal against
device mismatch, which is the failure mode it exists to prevent.

The script reports non-starting samples separately rather than averaging them
in, because a bandgap that fails to start is a yield loss and not an outlier
to discard. Had any failed, they would be listed by seed.

| V<sub>BGR</sub> within | of 600 mV | Samples |
|---|---|---:|
| ±1 % | 594 – 606 mV | 173/200 = 86.5 % |
| ±2 % | 588 – 612 mV | 200/200 = 100 % |

So a ±2 % reference is met by every sample, and ±1 % by about seven in eight.

## Result 2: random mismatch is not what sets the pump's mismatch figure

This is the result worth carrying forward. At the two measurement voltages:

| | Systematic | Random (1σ) | Ratio |
|---|---:|---:|---:|
| at V<sub>CP</sub> = 0.600 V | −5.79 % | ±0.50 % | 11.6 × |
| at V<sub>CP</sub> = 0.8387 V | −10.86 % | ±0.49 % | 22.2 × |

The random spread is essentially the same at both voltages, about half a
percent, while the systematic offset nearly doubles between them. Random
device variation is therefore an order of magnitude smaller than the
topology's own V<sub>CP</sub> dependence, and twenty times smaller at the
voltage this loop actually settles to.

This confirms from a second direction what README §3.1 says about why the
mismatch row moves between the published and current columns while the pump
did not change: the −5.8 % and −10.92 % figures are one circuit measured at two
output voltages. The Monte Carlo puts −10.86 ± 0.49 % at the settled point,
which brackets the −10.92 % measured deterministically, so the two methods
agree and neither leaves room for mismatch to be the explanation.

It also closes the hypothesis that `../cp_matching/FINDINGS.md` left open. That
study concluded that static mismatch accounts for roughly −105 dBc of reference
spur, far below the −40.2 dBc observed, but flagged that it had only looked at
systematic mismatch. Adding ±0.5 % of random mismatch to a −5.8 % systematic
offset cannot change a conclusion with 65 dB of headroom.

## What this does not cover

- **Mismatch only.** Every sample runs at the typical corner and 27 °C.
  Process corners are swept separately in
  [`../loop/corners_asbuilt.py`](../loop/corners_asbuilt.py) and
  [`../loop/kvco_corners.py`](../loop/kvco_corners.py). The two axes are not
  combined here, and the published table did not combine them either.
- **Two blocks.** The bandgap and the charge pump, which is what the published
  table covered. A full sign-off across every block, and the 99 % yield figure
  in the target table, remain unverified.
- **Schematic level.** These are the pre-layout netlists. Layout-dependent
  mismatch, such as orientation and proximity effects, is not modelled by
  `delvto`/`factuo` scaling.

## Method notes

Two things in the implementation are worth knowing before changing it.

**`mm_ok=1` is required per instance.** The PDK gates every `agauss` draw on
that flag:

```
delvto='agauss(0, sg13g2_lv_nmos_delvto_mm/sqrt(m*l*w*1e12), (mm_ok != 1 ? 0 : 1))'
```

A device without it is silently simulated at its nominal size, so a deck can
appear to run a Monte Carlo and in fact vary nothing. `simulations/tb_BGR.spice`
already carries the flag on every device and the script asserts this before
running; `../cp_matching/cp_dc_match.spice` does **not**, which is why the pump
deck here is a copy with the flag added rather than that file reused.

**Seeds run 1 to n, not 0 to n−1.** `setseed 0` is not a valid seed and leaves
the generator running off the clock, which made sample 0 alone differ between
runs while samples 1 upward were identical. With the shift, two runs of the
same sample count produce byte-identical CSVs, and sample *i* is the same
sample in any run whatever else that run contains.

The σ on `delvto` and `factuo` carries a 1/√(area) factor, so the answer
depends on the real sizing. That is why the charge pump's large output devices
(163.6 µm/ng20 and 40.7 µm/ng5, all at L = 2 µm) match to half a percent: §4.3
notes they are drawn long for output impedance and matching, and this run is
the quantified version of that claim.

---

## The loop filter, 200 samples: mismatch is not what moves the phase margin

Run 2026-12-30 with `mc_filter.py`, the committed fifth-order netlist,
`res_typ_mismatch` + `cap_typ_mismatch`, I_CP and K_VCO held fixed so every
difference between samples is the filter's.

| Quantity | Mean | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|
| Loop bandwidth | 195.63 kHz | 0.12 kHz (±0.06 %) | 195.29 kHz | 195.98 kHz |
| Phase margin | 59.33° | 0.02° | 59.29° | 59.39° |

**0 of 200 samples below 45°**, and the mean reproduces the deterministic
195.6 kHz / 59.3° that `verify_netlists.py` measures, which is the check that
the chain is wired up correctly.

**The useful result is the size of the number.** Random mismatch moves the
phase margin by ±0.02°. The five process corners against three RC corners move
it from 65.3° to 47.4° — a span of 18°, nearly a thousand times larger
(`../loop/CORNERS_5PROCESS.txt`). Phase margin in this design is a corner
problem and not a mismatch problem, which is the same conclusion
`../loop/RESULTS.md` reaches from the corner side when it finds that RC
dominates and MOS barely matters.

The reason is area. Mismatch σ carries a 1/√(area) factor, and this filter is
built from the largest passives in the design: C1 is 48 units of
48.34 × 48.34 µm, and R1, R2 and R5 are 373.9, 367.0 and 1034.3 µm of 2 µm-wide
rppd. The same 1/√(area) argument that explains the charge pump's half-percent
matching explains the filter's hundredth of a degree.

Two consequences:

- **The 47.4° worst corner is the real margin**, and it does not need a
  mismatch guard band stacked on top of it. Adding 3σ of filter mismatch to it
  changes 47.4° into 47.3°.
- **It does not close the yield question.** This is the filter alone. Pump
  mismatch is ±0.50 % on I_CP (above), which moves f_c by the same ±0.50 % and
  the margin by a few tenths of a degree, and no run has yet combined mismatch
  with a process corner. That combination is still open.

```bash
python3 analysis/mismatch_mc/mc_filter.py          # 200 samples, about 25 s
```

Per-sample data in `mc_filter_samples.csv`.

---

## The LC-VCO, 200 samples: it starts in all of them

Run 2026-12-30 with `mc_vco.py`, the `LC_VCO` subckt exactly as
`simulations/LC_VCO_tb.spice` carries it, `mos_tt_mismatch` +
`cap_typ_mismatch`, VCTRL stepped 0.4 → 0.8 V, frequency and swing read over a
settled 300-400 ns window. 12.5 s per sample, about 42 minutes for the set.

| Quantity | Mean | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|
| Oscillation frequency | 2.43795 GHz | 0.68 MHz (±0.028 %) | 2.43635 GHz | 2.43977 GHz |
| Tank swing at `OUTp` | 0.7783 V | 4.78 mV | 0.7653 V | 0.7899 V |

**Started: 200 of 200. Inside the 2.40-2.48 GHz band: 200 of 200.**

The mean reproduces the deterministic sweep, which is the check that the chain
is right: `vco_tuning_pre.csv` gives 2.438014 GHz and 0.7785 V at
V<sub>CTRL</sub> = 0.8 V, against 2.43795 GHz and 0.7783 V here - 64 kHz and
0.2 mV apart.

**Start-up is the result worth having.** A cross-coupled oscillator that fails
to start produces nothing at all, and the loop then has nothing to lock to;
unlike a bandgap it has no startup network to check. The deterministic margin
is 2.656x excess transconductance over tank loss at the nominal 0.6 V bias
(`simulations/startup_margin.csv`). This run says mismatch does not eat it: the
worst sample still swings 765 mV, within 2 % of the mean, and none of the 200
even approaches the 50 mV threshold the script would have flagged.

**The frequency spread is negligible against the loop's authority.** Total
span is 3.42 MHz, 3σ is ±2.03 MHz. At K<sub>VCO</sub> = 130.8 MHz/V that is
26 mV of equivalent control voltage across the whole sample set - against a
tuning range that runs from 2.3840 to 2.4906 GHz over 1.2 V. A type-II loop
absorbs it without measurable static phase error. Mismatch on this VCO is a
non-issue for lock; it would matter for phase noise, which this run cannot
measure because an ngspice transient integrates no device noise.

Caveat on what "starts" means here: the oscillator is kicked by the VCTRL step
the committed testbench applies, which is how a noise-free simulation starts a
resonator at all. This is the deterministic effect of mismatch on a stimulated
start, not a statement about start-up from thermal noise alone.

```bash
python3 analysis/mismatch_mc/mc_vco.py          # 200 samples, about 42 min
```

Per-sample data in `mc_vco_samples.csv`.

---

## Where the mismatch picture now stands

| Block | Samples | Headline | Verdict |
|---|---:|---|---|
| Bandgap reference | 200 | V<sub>BGR</sub> 601.95 ± 3.63 mV | starts 200/200 |
| Charge pump | 200 | mismatch −5.79 ± 0.50 % | spread 12-22x smaller than the V<sub>CP</sub> dependence |
| Loop filter | 200 | PM 59.33 ± 0.02° | mismatch is ~1000x smaller than the corner span |
| LC-VCO | 200 | 2.43795 GHz ± 0.68 MHz | starts 200/200, band 200/200 |

Four of six blocks. **The PFD and the ΔΣ divider have none**, and no run has
combined mismatch with a process corner - every number above is the typical
corner at 27 °C. Those two gaps are what stands between this and a yield
sign-off.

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

## Mismatch stacked on a process corner, 200 samples each

Every result above this point is the typical corner at 27 °C, which left the
obvious question open: does a corner that already costs phase margin also widen
the mismatch spread, so that the two add?

It does not, and the PDK makes the experiment cheap. `cornerMOSlv.lib`,
`cornerRES.lib` and `cornerCAP.lib` each ship a `_mismatch` variant of every
section — `mos_ss_mismatch`, `res_wcs_mismatch`, `cap_wcs_mismatch` and so on —
so a corner and random mismatch stack in one deck. `mc_mismatch.py`,
`mc_filter.py` and `mc_vco.py` all take `--mos`, `--res`, `--cap` and `--temp`
for this, with `--tag` to keep the sample files apart.

### Charge pump

Three corners, 200 samples each, all with `res_wcs_mismatch` and
`cap_wcs_mismatch`:

| Corner | Mismatch at 0.600 V | Mismatch at 0.8387 V | Sample file |
|---|---:|---:|---|
| `mos_tt` / +27 °C | −5.79 ± 0.50 % | −10.86 ± 0.49 % | `mc_samples.csv` |
| `mos_ss` / −40 °C | −6.20 ± 0.56 % | −11.89 ± 0.55 % | `mc_samples_ss_cold.csv` |
| `mos_ff` / +125 °C | −5.43 ± 0.45 % | −10.00 ± 0.45 % | `mc_samples_ff_hot.csv` |
| `mos_fs` / −40 °C | −5.65 ± 0.48 % | −10.47 ± 0.47 % | `mc_samples_fs_cold.csv` |

The 1σ spread moves between 0.45 % and 0.56 % across the four corners — a
24 % change in the spread itself, against a mismatch figure that is 10–12 %
everywhere. The corner shifts the *mean* by about 1.9 points at 0.8387 V and
barely touches the distribution around it. Worst single sample anywhere in the
800: −13.79 % at `mos_ss` / −40 °C, against the −10.86 % typical mean. That is
the number to quote as the pump's worst case, and it is dominated by the corner
and by the V<sub>CP</sub> dependence, not by the random draw.

### Loop filter at the binding corner

`analysis/loop/CORNERS_5PROCESS.txt` puts the worst phase margin of all 21
PVT combinations at 47.4°, at `mos_fs` / −40 °C with worst-case RC. That is the
one corner where a mismatch guard band would actually matter, so it was run
with mismatch on top:

```bash
python3 analysis/mismatch_mc/mc_filter.py -n 200 \
    --res res_wcs_mismatch --cap cap_wcs_mismatch --temp -40 \
    --icp 68.02e-6 --tag _fs_cold_wcs
```

| Quantity | Mean | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|
| Loop bandwidth | 264.90 kHz | 0.14 kHz | 264.53 kHz | 265.30 kHz |
| Phase margin | 47.371° | 0.030° | 47.305° | 47.456° |

**0 of 200 samples fall below 45°**, and the worst is 2.3° clear of it. The
spread is 0.030° where the typical corner gave 0.020° — mismatch stays three
orders of magnitude below the 18° the corners move, even at the corner where
margin is tightest. The earlier conclusion holds at the place it had to hold:
**do not add a mismatch guard band to the 47.4° worst corner.**

Per-sample data in `mc_filter_samples_fs_cold_wcs.csv`.

### LC-VCO at the slow corner, 200 samples: it starts in every one

`mos_ss_mismatch` / `res_wcs_mismatch` / `cap_wcs_mismatch` at **+125 °C**, the
binding corner for start-up - lowest g<sub>m</sub>, highest tank loss,
worst-case capacitance. V<sub>CTRL</sub> stepped 0.4 → 0.8 V as the committed
testbench does. Per-sample data in `mc_vco_samples_ss_hot_wcs.csv`.

| Quantity | n | Mean | Std dev | Min | Max |
|---|---:|---:|---:|---:|---:|
| Oscillation frequency | 191 | 2.37807 GHz | 0.670 MHz | 2.37620 | 2.38004 |
| Tank swing at `OUTp` | 191 | 0.4750 V | 7.43 mV | 0.4548 | 0.4939 |

**Start-up: 191 of 191 samples that ran.** Not one failed to start. The lowest
swing in 191 draws is 0.4548 V, which is **9.1x** the 50 mV no-start threshold,
so the 2.656x deterministic start-up margin survives mismatch at the worst
corner with room to spare. Compare the typical corner: 2.43795 GHz and 0.778 V.
The corner costs 60 MHz and 0.30 V of swing; mismatch on top of it costs
0.67 MHz and 7 mV.

**Read the two caveats before quoting the summary this run printed.**

*Nine samples timed out, and none of them failed.* Samples 68, 115, 116, 117 and
121-125 hit the 1800 s per-sample limit. Every one carries `swing = 0.0`, which
is the placeholder written when no simulation completed - not a measured zero.
There are **zero genuine no-starts**: no sample produced a real swing below
50 mV. This run used the pre-fix code, which recorded a timeout as `(nan, 0.0)`
and so filed all nine with the start-up failures; its printed line reads
"started: 191 of 200", which understates the result. The same zeros were
averaged into the swing statistics, which is why it printed **0.4536 V ±
98.97 mV** where the 191 real measurements give **0.4750 V ± 7.43 mV**. The
table above is recomputed from the CSV excluding them. `mc_vco.py` now writes a
`status` column and scores start-up only over samples that ran, so this cannot
recur - note that makes the newer CSVs four-column and this one three.

*The timeouts were an artefact of machine load, not of the corner.* All nine
fall inside a window when another session was running PVT sweeps in the same
container. With that load removed the identical seeds ran in **~11 s**, against
20-30 minutes each while sharing 8 CPUs. See the threading note below; the
circuit was never the problem.

*Zero of 191 land in 2.40-2.48 GHz, and that is the corner, not mismatch.* The
band itself has moved: the whole distribution sits at 2.3781 GHz ± 0.67 MHz,
below the window, and no mismatch draw of a few MHz reaches it.
`analysis/loop/CORNER_TUNING_RANGE.md` already settles this deterministically -
at worst-case capacitance the VCO cannot reach the 2.448 GHz carrier even with
V<sub>CTRL</sub> at the rail, short by 35.1 MHz. `mc_vco.py --vctrl` exists to
separate the two; see the rail run below.

**Run it one at a time.** ngspice runs this deck multi-threaded with
`OMP_NUM_THREADS` unset, so it spawns a thread per core. Sharing the container
with ~3 cores of other work turned an 11 s sample into 20-30 minutes - a
100-160x slowdown from roughly 2.3x oversubscription, which is wildly
superlinear and consistent with spin-waiting at OpenMP barriers. Set
`OMP_NUM_THREADS` explicitly, or run with the machine to yourself:

```bash
python3 analysis/mismatch_mc/mc_vco.py -n 200 --mos mos_ss_mismatch \
    --res res_wcs_mismatch --cap cap_wcs_mismatch --temp 125 --tag _ss_hot_wcs
```

Alone this takes about 40 minutes. Do not read a slow run as a hard corner.

### The same corner with V_CTRL at the rail, 50 samples

Same corner and temperature, V<sub>CTRL</sub> stepped 0.4 → **1.2 V** instead of
0.8 V, to separate the corner's own frequency shift from mismatch. 50 samples,
`mc_vco_samples_ss_hot_wcs_rail.csv`, written by the fixed code so it carries a
`status` column.

| Quantity | n | Mean | Std dev | Min | Max |
|---|---:|---:|---:|---:|---:|
| Oscillation frequency | 50 | 2.42714 GHz | 0.69 MHz | 2.42585 | 2.42895 |
| Tank swing at `OUTp` | 50 | 0.5044 V | 7.94 mV | - | - |

**Started 50 of 50. No no-starts, no timeouts. In band: 50 of 50.**

That settles the question the 0.8 V run could not answer. At 0.8 V this corner
puts the oscillator at 2.3781 GHz and *none* of 191 samples land in
2.40-2.48 GHz; at the rail the same corner reaches 2.4271 GHz and *all* 50 do.
The zero-in-band result was the bias point, exactly as suspected, and says
nothing about mismatch.

**But the carrier is still out of reach, and mismatch cannot fetch it.** Against
the 2.448019 GHz carrier the rail leaves the mean **20.9 MHz short**, and the
best of 50 draws is still 19.1 MHz short. The entire 50-sample spread is
3.1 MHz, so the gap is **6.7x the full width of the distribution** - no
mismatch draw reaches the carrier, and none ever will. This is a tuning-range
limit, which is what `analysis/loop/CORNER_TUNING_RANGE.md` concluded by a
different route.

*Do not treat the two as the same measurement.* That study's headline
−35.1 MHz is `mos_tt` / `res_typ` / `cap_wcs` at **27 °C** with the layout held
ideal, measured by `kvco_corners.py` at a 1.210 V rail. This run is
`mos_ss` / `res_wcs` / `cap_wcs` at **+125 °C** with mismatch, from the
testbench subckt with the EM inductor, at 1.2 V. Mine lands 14 MHz *higher*
despite the slower process corner, which is not yet explained and should not be
read as corroboration - the two agree that the carrier is unreachable at
worst-case capacitance, and that is all. Reconciling them would need
`kvco_corners.py` run at this corner and temperature.

---

## The PFD, 200 samples: the reset path is matched to 17 ps

The phase-frequency detector is three PDK standard cells - two `sg13g2_dfrbp_2`
and one `sg13g2_nand2_2` - and it had never been Monte Carloed, for a reason
worth recording: **the shipped standard-cell netlist carries no `mm_ok` flag on
any device.**

```bash
$ grep -c mm_ok $PDK_ROOT/$PDK/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice
0
```

The SG13G2 mismatch models read `delvto='agauss(0, ..., (mm_ok != 1 ? 0 : 1))'`,
so a device without the flag is simulated at its nominal threshold however many
`_mismatch` sections are loaded. A Monte Carlo over the shipped library returns
200 identical samples and looks like a result. `mc_pfd.py` writes a patched copy
of the PDK netlist into a temporary directory - a pure addition of `mm_ok=1`,
no sizing or topology change - and refuses to run if the patch count is zero.

### What is measured

Not propagation delay, which is a corner question STA already answers. With
F_REF and F_DIV aligned - the locked condition - an ideal PFD emits two
identical minimum-width pulses set by the NAND reset path, and the pump sees no
net charge. Mismatch makes the two reset paths differ, so the pulses come out
unequal and the difference is a charge packet injected once per reference
cycle: the same mechanism as pump mismatch, originating in the detector.

**Polarity is the trap here.** The PDK flop's pin order is
`Q CLK D RESET_B VDD VSS`, and `spice/PHASE_FREQ_DET.spice` wires the reference
flop's **Q_N** to UP and the divider flop's **Q** to DN:

```
x1 net1 UP   FREF VDD nRST VDD VSS sg13g2_dfrbp_2   <- UP = Q_N
x2 DN   net2 FDIV VDD nRST VDD VSS sg13g2_dfrbp_2   <- DN = Q
x3 nRST net1 DN   VDD VSS          sg13g2_nand2_2   <- reset = NAND(Q1, Q2)
```

That is deliberate: UP drives the pump's PMOS source switch, which turns on
low, and DN the NMOS sink, which turns on high. So **UP emits a negative pulse
and DN a positive one**. Measuring both as positive pulses returns a bogus
-683 ps imbalance; the widths are `up_r - up_f` and `dn_f - dn_r`.

### Result

| Quantity | n | Mean | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|---:|
| UP pulse width (low) | 196 | 348.17 ps | 5.08 ps | 327.84 ps | 363.86 ps |
| DN pulse width (high) | 198 | 330.87 ps | 5.35 ps | 317.53 ps | 349.95 ps |
| UP - DN imbalance | 194 | **17.34 ps** | **7.47 ps** | -4.05 ps | 38.32 ps |

189 of 196 UP widths are distinct, so the mismatch draw is doing something.

**The imbalance is systematic, not random.** The mean is 17.34 ps against a
1 sigma spread of 7.47 ps - the two reset paths are not the same circuit (UP
comes off Q_N through an extra inversion, DN off Q), and that structural
asymmetry is 2.3x the mismatch spread. This is the same shape as the charge
pump, where systematic mismatch beat random by 12-22x.

In loop terms the worst sample, 38.32 ps, is **0.138 degrees** of a 10 MHz
reference period, and at I_CP = 51.08 uA it is a net packet of 1.96 fC per
reference cycle against the pump's own DC mismatch of -10.9 %. The detector is
not where this design's spur budget is spent.

Six of 200 samples returned nan on one of the two edges, where the measurement
window clipped a pulse. In each of those six the surviving edge is inside the
normal range (323-343 ps), so they are window artifacts and not circuit
failures; they are dropped rather than imputed.

```bash
python3 analysis/mismatch_mc/mc_pfd.py          # 200 samples, about 1.6 h
```

Per-sample data in `mc_pfd_samples.csv`.

---

## The divider front end, 200 samples: it divides by exactly 2 in all of them

### Why the front end, and why the whole divider was not practical

`simulations/tb_DSM_N_FREQ_DIV_gate.spice` simulates all 542 standard cells of
the as-fabricated revision-1 divider as transistors, but it runs 1.6 us at a
20 ps step, because the output period is ~100 ns and the modulus limit cycle is
five reference cycles long. One mismatch sample of that netlist was **measured
here at over 25 minutes**, so 200 samples is roughly 30 hours. It is also the
wrong experiment: random mismatch does not change which modulus the sigma-delta
picks, it changes *timing*, and the only place in this block where timing is
tight is the full rate.

Revision 1 is flat place-and-routed, but the full-rate path inside it is a
closed subgraph. Exactly one flop is clocked straight from the VCO, and
grepping for its output returns three lines and nothing else:

```
X_267_ _267_/Q freq_in _267_/D _240_/Y VDD GND sg13g2_dfrbpq_1
X_214_ _267_/D _267_/Q                 VDD GND sg13g2_inv_1
X_268_ _268_/Q _267_/Q _268_/D _241_/Y VDD GND sg13g2_dfrbpq_1
```

`X_214_` feeds Q back to D, which makes `X_267_` a toggle flop - the
divide-by-2 - and `X_268_` takes `_267_/Q` on its *clock* pin. All three lift
out together, so what is simulated is the fabricated circuit rather than a
model of it: same cells, same feedback inverter, same and only fanout.
`X_268_` is instantiated as a real cell, not a lumped capacitor, precisely so
the clock-pin load is the real one. Everything downstream runs at
f_VCO/2 = 1.22 GHz or slower, so this flop is the block's timing bottleneck.

### Result

200 samples, `mos_tt_mismatch` at 27 °C, input 2.4458 GHz:

| Quantity | Mean | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|
| Divide ratio | **2.000000** | 1.5e-06 | 1.999998 | 2.000003 |
| Clock-to-Q delay | 161.25 ps | 2.49 ps | 153.79 ps | 168.23 ps |
| Duty cycle | 0.4925 | 0.0035 | 0.4823 | 0.5028 |

**Exact divide-by-2 in 200 of 200 samples.** 180 of 200 clock-to-Q values are
distinct, so the draw is active; the ratio is nevertheless pinned, which is
what a working toggle flop must do - mismatch moves *when* the edge lands, not
*whether* it lands. The 3 sigma clock-to-Q spread is +-7.47 ps, about 1.8 % of
the 408.8 ps VCO period, and it appears at the divider output as jitter, not as
a division error. Duty sits 0.75 % below half, which is the rise and fall paths
through the flop and the feedback inverter not being the same circuit - the
same structural asymmetry the PFD shows, and harmless here because the next
stage is edge-triggered.

### Two bugs this run caught, worth not repeating

- **The whole standard-cell library was being randomised.** `mc_pfd.py` and the
  first `mc_div.py` patched `mm_ok=1` onto all **924** devices in the PDK
  netlist, but this deck instantiates **two cells**. ngspice evaluates the
  `agauss(...)` mismatch expression on every device it parses, so each run drew
  924 random values before the transient started. The tell was that a 50 ps
  step and a 20 ps step took the same time - 148 s against 130 s - which meant
  the cost was set-up, not the transient. Emitting only the cells used took it
  from **374 s/sample to 3.5 s/sample**, a factor of 107.
- **The measurement window did not contain the measurement.** The period was
  averaged from rise 1 to rise 100 of a 817.65 ps signal, which spans 80.9 ns,
  while `tstop` was 50 ns. The 100th edge never happened and every sample
  returned nan - reported as "exact /2: 0 of 5", which looks like a circuit
  failure rather than a deck error. `NCYC` is now 50, which lands at 45.5 ns.
  Separately, clock-to-Q was gated to one clock period, but the flop toggles on
  every *second* clock edge, so the raw difference was the delay plus a whole
  period at random; it is now reduced modulo the period, which is correct
  whichever edge each measurement lands on.

```bash
python3 analysis/mismatch_mc/mc_div.py --step 20p    # 200 samples, ~12 min
```

Per-sample data in `mc_div_samples.csv`.

---

## Where the mismatch picture now stands

| Block | Samples | Headline | Verdict |
|---|---:|---|---|
| Bandgap reference | 200 | V<sub>BGR</sub> 601.95 ± 3.63 mV | starts 200/200 |
| Charge pump | 200 | mismatch −5.79 ± 0.50 % | spread 12-22x smaller than the V<sub>CP</sub> dependence |
| Loop filter | 200 | PM 59.33 ± 0.02° | mismatch is ~1000x smaller than the corner span |
| LC-VCO | 200 | 2.43795 GHz ± 0.68 MHz | starts 200/200, band 200/200 |
| LC-VCO, ss/+125 °C/wcs | 200 | 2.37807 GHz ± 0.67 MHz | starts 191/191 that ran, 9 timeouts, 0 failures |
| LC-VCO, same corner at the rail | 50 | 2.42714 GHz ± 0.69 MHz | starts 50/50, band 50/50 |
| PFD | 200 | UP−DN 17.34 ± 7.47 ps | systematic 2.3x the random spread |
| ΔΣ divider (full-rate flop) | 200 | ratio 2.000000 ± 1.5e-06 | exact /2 in 200/200 |

**All six blocks now have one**, and the charge pump, loop filter and LC-VCO
have been run with mismatch stacked on a process corner as well. One theme runs
through every block: **systematic effects beat random mismatch everywhere in
this design** - 12-22x in the pump, 2.3x in the PFD, ~1000x in the filter
against the corners, and in the VCO a corner that moves the frequency 59.9 MHz
and the swing 0.303 V against mismatch contributions of 0.67 MHz and 7 mV.
Nothing here needs a mismatch guard band.

The LC-VCO corner question is now **closed**: it starts in every sample that ran
at the binding `mos_ss`/`res_wcs`/`cap_wcs`/+125 °C corner, with the worst swing
of 191 draws still 9.1x the no-start threshold. It also confirms, from a second
direction, that the carrier is unreachable at worst-case capacitance - at the
rail the gap is 20.9 MHz against a total 50-sample spread of 3.1 MHz, so
mismatch is 6.7x too small to matter either way.

What is still not covered: the PFD and divider have been run at the typical
corner only.

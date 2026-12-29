# VCO phase noise, measured

**Result: L(1 MHz) = −120.6 dBc/Hz**, from a 10 µs transient that contains real
device noise, validated against a noiseless control run of the same length.

This is the only phase-noise figure in this project that is measured rather than
assumed, and it is now backed by the two checks that the earlier attempt could
not make: a **numerical floor 90–120 dB below the result**, and a **1.1 dB spread
across FFT window lengths**.

| | |
|---|---:|
| L(1 MHz) | **−120.6 dBc/Hz** |
| fitted slope, 1–100 MHz | **−20.0 dB/decade** |
| spread across three FFT lengths | **1.1 dB** |
| margin over the numerical floor | **90–120 dB** |
| implied Leeson noise factor *F* | **6.3** |
| FOM | **−189.8 dBc/Hz** |
| f_osc | 2.4334 GHz |
| TIE rms, detrended | 1.137 ps |

## Why this had to be done outside ngspice

`analysis/loop/RESULTS.md` §4 records four different phase-noise figures for the
same VCO — −100.8, −109.0, −117.9 and −114.6 dBc/Hz. They disagree because none
of them measured noise:

- **ngspice `.noise` cannot analyse an oscillator.** It linearises about a DC
  operating point, and an oscillator's DC point is an unstable equilibrium.
- **An ngspice transient integrates no device noise at all.** Spectrumming one
  therefore divides deterministic content among FFT bins, and the answer moves
  with the window — `analysis/loop/binwidth_test.py` demonstrates exactly that.

VACASK (`/foss/tools/bin/vacask`, build fb8cc20) supports transient noise:
`noisemode="zoh"` injects each device's noise as a sampled source during the
transient, so the resulting waveform carries real jitter.

## The port

`vco_osc.sim` is the LC_VCO core, device for device, from
`simulations/LC_VCO_FPLL_tb.spice`. Two deliberate substitutions:

**1. The inductor.** `spice/4nH_INDUCTOR.spice` is a vector-fitted S-parameter
synthesis: two 50 Ω port terminations plus eighteen pole-residue sections and
controlled sources. Those resistors are mathematical, not physical — in a noise
run each would inject 4kTR that the real spiral does not have. It is replaced by
`L = 4.0 nH` in series with `R_ser = 3.623 Ω`, derived analytically from the
measured Q = 16.91 at ωL = 61.27 Ω. **Not fitted to the outcome.**

**2. The varactor model.** `svaricaphv_patched.lib` is a local patched copy of
the PDK's `sg13g2_svaricaphv_mod.lib`. Three patches, all documented in that
file's header, all forced by VACASK limitations rather than by choice. The
third removes the well-to-substrate `sp_diode` branch, because VACASK cannot run
`sp_diode` under transient noise at all (reproduced on a standalone two-component
circuit). **Verified not to shift the operating point** — see below.

## Validation

| | vacask | ngspice (this project) | error |
|---|---:|---:|---:|
| f_osc | 2.4334 GHz | 2.4380 GHz | **−0.19 %** |
| V_amp, single-ended | 0.3937 V | 0.38925 V | +1.1 % |
| OUTp mean | 0.7430 V | — | — |
| Vx, tail node | 0.2975 V | — | — |

The frequency error is the same **before and after** the substrate-branch patch,
so that branch contributes nothing to the tank. The tail node sitting at 0.30 V
confirms the bias is correct and the tail device is in saturation.

## The run

Both analyses, 10 µs each, on the same starting state:

```
start   40 ns  start-up, stored as "ss"          4.9 s
quiet   10 us  noise sources OFF - the control   1388.9 s   (0.29 GB)
noisy   10 us  noise sources ON                 16056.4 s   (3.94 GB)
```

The control is ordered **first** in the deck. The previous attempt at this
measurement died inside the noisy run and so never produced a control at all,
which is the single thing that made its result unquotable. Control first means
an interrupted run costs refinement, not interpretation.

## The measurement

Zero-crossing TIE on `v(OUTp) − v(OUTn)`: every rising crossing, least-squares
fit of the ideal carrier, residual taken as phase error, Welch PSD, `L = S_phi/2`.
Identical to `analysis/pll/phasenoise.py`, applied to the tank instead of a logic
output. The script is `pn_extract.py`; it reads both raws and reports the
comparison in one pass.

### Why the number is a fit, not a bin

**Reading a single bin is a bad estimator here.** With 4–22 Welch segments each
bin is chi-squared with 2·nseg degrees of freedom, so neighbouring bins scatter
by several dB — the raw slope between adjacent bins swings between +25 and
−58 dB/decade purely from that variance. Bin 0 is DC and bin 1 carries whatever
the least-squares detrend left behind, so both sit far above the true curve.

So L(1 MHz) is read from a least-squares fit over **bins ≥ 3, 1–100 MHz**, which
averages the scatter down and returns the slope as evidence:

| nfft | points | fitted slope | L(1 MHz) | residual rms |
|---:|---:|---:|---:|---:|
| 2048 | 82 | −20.1 dB/dec | −120.1 | 0.9 dB |
| 4096 | 166 | −20.0 dB/dec | −120.4 | 1.3 dB |
| 8192 | 333 | −19.8 dB/dec | −121.2 | 2.4 dB |

**mean −120.6 dBc/Hz, spread 1.1 dB.** The band stops at 100 MHz because the
buffer's white phase noise begins to flatten the curve above that, and a 1/f²
fit through a flattening tail biases low.

### The two checks that make it quotable

**1. Window independence.** A real noise density cannot depend on FFT length.
Across three window lengths the fitted L(1 MHz) moves by **1.1 dB**. For
comparison, the ngspice-transient method on the same project moves by **42 dB**
across saved runs (`analysis/pll/results/`, −68.3 to −110.4 at 1 MHz).

**2. The numerical floor.** The noiseless control returns TIE rms of exactly
0.000 ps and sits 90–120 dB below the noisy run at every offset:

| offset | noisy | quiet | margin |
|---|---:|---:|---:|
| 100 kHz | −104.2 | −197.2 | +92.9 |
| 300 kHz | −101.4 | −202.7 | +101.3 |
| 1 MHz | −112.6 | −231.8 | +119.1 |
| 3 MHz | −132.9 | −246.5 | +113.7 |
| 10 MHz | −141.8 | −253.5 | +111.7 |
| 30 MHz | −148.6 | −263.9 | +115.3 |

At that margin the floor contributes less than 0.01 dB. **Nothing in the
reported curve is the simulator's own truncation error.** The earlier run's
suspicious −8.8 dB/decade flattening between 3 and 10 MHz is absent here, which
confirms it was an artefact of the truncated record rather than a real floor.

### Physics cross-check

With the measured tank (Q = 16.91, R_p = 989 Ω, V_diff = 0.7785 V →
P_sig = 306.4 µW), the Leeson thermal floor at F = 1 is −128.5 dBc/Hz. The
measured −120.6 implies:

- **F = 6.3** — inside the 2…8 band a current-biased cross-coupled pair runs at.
- **FOM = −189.8 dBc/Hz** — at the good end of published 130 nm LC-VCOs
  (−178 to −190).

Four independent facts agree: the fitted slope is −20.0 dB/decade (pure thermal
1/f²), the result is window-independent, F is physical, and the FOM is consistent
with the literature.

## This supersedes the earlier −116.8 dBc/Hz

The previous value came from a run killed at 4.67 µs with no control, and was
read from **a single bin** — bin 2 of the nfft=4096 curve, at 1.188 MHz, quoted
as "1 MHz". Re-measuring that same partial raw with `pn_extract.py` reproduces
−116.8 exactly, so the two are consistent; the difference is method, not data.
The 3 MHz and 10 MHz rows from that run, which had to be withdrawn, are now
replaced by measured values with a known floor.

## Downstream: this inverts the PLL noise budget

Re-running `analysis/loop/pll_phase_noise.py --lvco -120.6`:

| offset | TOTAL | VCO | filter R | pump |
|---|---:|---:|---:|---:|
| 100 kHz | −89.3 | −106.1 | −90.5 | −95.7 |
| 1 MHz | −107.2 | −119.7 | −107.9 | −117.6 |

```
with VCO assumed -100:    VCO dominates,       87 % at 1 MHz
with VCO measured -120.6: filter R dominates,  85 % at 1 MHz
```

**R5 — the 134.1 kΩ, 1034.3 µm resistor the 5th-order revision added directly to
the control line — is the dominant noise source in the whole PLL**, by a wider
margin than the preliminary number suggested. That is the subject of
`analysis/loop/filter_variants.py`.

Note that `pll_phase_noise.py` still prints `*** ASSUMED ***` beside the VCO row.
That label is now wrong when the script is given this number; the VCO row is the
only one that is *measured* rather than simulated from a netlist.

## Reproducing

```bash
cd analysis/pn/vacask
vacask vco_osc.sim        # ~4.8 h total; writes quiet.raw then noisy.raw
python3 pn_extract.py     # both curves, margin, asymptote fit
python3 plot_pn.py        # -> images/results/vco_phase_noise_vacask.png
```

`vacask.toml` points at the PDK's vacask models and OSDI. Note VACASK writes the
raw's `No. Points` header field only on clean exit — a killed run leaves it blank.
`pn_extract.py` handles that: it recovers the record count from the file size and
binary-searches past the zero-padded tail, so a partial raw is still readable.

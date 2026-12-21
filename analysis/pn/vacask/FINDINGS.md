# VCO phase noise, measured

**Result: L(1 MHz) = −116.8 dBc/Hz, from a transient that contains real device
noise.** This is the first number for this circuit that is measured rather than
assumed, and it changes which block dominates the PLL noise budget.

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
| f_osc | 2.4333 GHz | 2.4380 GHz | **−0.19 %** |
| V_amp, single-ended | 0.3937 V | 0.38925 V | +1.1 % |
| OUTp mean | 0.7430 V | — | — |
| Vx, tail node | 0.2975 V | — | — |

The frequency error is the same **before and after** the substrate-branch patch,
so that branch contributes nothing to the tank. The tail node sitting at 0.30 V
confirms the bias is correct and the tail device is in saturation — the port is
not oscillating in some degenerate mode.

## The measurement

Zero-crossing TIE: every rising crossing of `v(OUTp)−v(OUTn)`, least-squares fit
of the ideal carrier, residual taken as phase error, Welch PSD, `L = S_phi/2`.

```
cycles 11369   span 4.6717 us   f_osc 2.4334 GHz
rms TIE (detrended) 0.939 ps
Welch: 4 segments of 4096 cycles, bin 594.1 kHz

  offset      L(f)
   1 MHz    -116.8 dBc/Hz
   3 MHz    -131.4
  10 MHz    -140.6
```

## What this number is NOT yet

**The run is 46.7 % of what was intended.** The container restarted and killed it
at 4.67 µs of a 10 µs target. Consequences, stated plainly:

- At 1 MHz offset the estimate rests on **a single 594 kHz-wide bin averaged
  over 4 Welch segments**. Treat it as **±3 dB**, not as a settled figure.
- **The noiseless control run never executed.** Without it the simulator's own
  numerical floor is unmeasured, so the far-out values cannot be trusted. The
  slope flattens to −8.8 dB/decade between 3 and 10 MHz where it should be −20,
  which is what hitting a floor looks like. **Do not quote the 3 MHz or 10 MHz
  rows.** The 1 MHz row sits in the −20 dB/dec region and is believable.

To finish this properly: re-run `vco_osc.sim` to completion, and run its `quiet`
analysis — a noiseless transient, which is far faster because it has no noise
discontinuities to force small timesteps.

## Why it matters anyway

Re-running `analysis/loop/pll_phase_noise.py --lvco -116.8` instead of the −100
dBc/Hz placeholder **inverts which block dominates**:

| offset | TOTAL | VCO | filter R | pump |
|---|---:|---:|---:|---:|
| 100 kHz | −89.2 | −102.3 | −90.5 | −95.7 |
| 1 MHz | −106.9 | −115.9 | −107.9 | −117.6 |

```
with VCO assumed -100:   VCO dominates,       87 % at 1 MHz
with VCO measured:       filter R dominates,  79 % at 1 MHz
```

**R5 — the 134.1 kΩ, 1034.3 µm resistor the 5th-order revision added directly to
the control line — is now the dominant noise source in the whole PLL.** That is
the subject of `analysis/loop/filter_variants.py`.

## Reproducing

```bash
cd analysis/pn/vacask && vacask vco_osc.sim      # hours; writes noisy.raw
```

`vacask.toml` points at the PDK's vacask models and OSDI. Note VACASK writes the
raw's `No. Points` header field only on clean exit — a killed run leaves it blank
and `vacask.rawfile.rawread` then fails. The data is still there; compute the
record count from the file size (40 bytes per record, 270-byte header) and scan
back past the zero-padded tail.

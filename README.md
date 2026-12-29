## A 2.4 GHz Type-II ΔΣ Fractional-N Phase Locked Loop (PLL) with a Type-IV Cross-Coupled Differential LC Voltage-Controlled Oscillator (VCO) for Bluetooth Low Energy Applications - [Universalization of IC Design from CASS](https://github.com/unic-cass)

**Paper:** [A 2.4 GHz LC-VCO Fractional-N Phase Locked Loop Open-Source Design in
130-nm BiCMOS](https://ieeexplore.ieee.org/document/11647761), SMACD 2026, Dresden.
DOI [10.1109/SMACD70206.2026.11647761](https://doi.org/10.1109/SMACD70206.2026.11647761).
Citation details in [Section 12](#paper).

[Section 2](#quickstart) covers cloning and running the flow, [Section 11](#repo)
describes the repository layout, [`docs/REPRODUCING.md`](docs/REPRODUCING.md) is the
long-form walkthrough, and [Section 3.1](#specs_achieved) lists the measured results.

<a name="toc"></a>
# Table of Contents

1. [Members](#members)
2. [Overview of the Project](#overview)
    - [Quick start](#quickstart)
3. [Specifications of the Project](#specs)
    - [Results: published and current](#specs_achieved)
    - [Corner coverage](#specs_corners)
    - [Specifications not yet verified](#specs_open)
4. [Circuit Design](#circuit)
    - [Phase-Locked Loop (PLL)](#pll)
    - [Phase-Frequency Detector (PFD)](#pfd)
    - [Charge Pump (CP)](#cp)
    - [Loop Filter (LF)](#lf)
    - [Bandgap Reference (BGR)](#bgr)
    - [LC Voltage-Controlled Oscillator (LC-VCO)](#vco)
    - [Delta-Sigma Modulator and Fractional-N Divider](#dsm)
5. [On-Chip Spiral Inductor](#inductor)
    - [Geometry and Performance](#ind_geom)
    - [Open-Source EM Extraction Flow](#ind_flow)
6. [Simulation Results (Pre-Layout)](#sim)
    - [LC-VCO Output Waveform and Spectrum](#sim_vco)
    - [Varactor Tuning Range](#sim_var)
    - [VCO Tuning Curve and K_VCO](#sim_kvco)
    - [Integrated PLL Testbench](#sim_pll)
    - [Integrated Pre-Layout Simulation Circuit](#sim_circuit)
7. [Layout Design](#layout)
    - [Integrated PLL Layout](#lay_pll)
    - [2.5D View](#lay_3d)
    - [Layout Information](#layout_info)
8. [Physical Verification (DRC, LVS)](#pv)
9. [Post-Layout Results after PEX](#pex)
    - [Parasitic Extraction (RC) with Magic](#pex_flow)
    - [Post-Layout Performance](#pex_results)
    - [Lock Behaviour](#pex_lock)
    - [Phase Noise](#pex_pn)
        - [How phase noise is calculated here](#pn_method)
    - [Reference Spur](#pex_spur)
    - [Combined Results](#pex_summary)
    - [Comparison with Published Work](#pex_cmp)
    - [Block-Level Pre- vs Post-Layout Comparison](#pex_blocks)
    - [LC-VCO Tuning: Pre- vs Post-Layout](#pex_vco)
10. [UNIC-CASS Tapeout](#tapeout)
11. [Repository Structure](#repo)
12. [Publication](#paper)
13. [References](#ref)
14. [License](#license)

---

<a name="members"></a>
## 1. Members (Department of Electronic and Telecommunication Engineering, University of Moratuwa)

- Manimohan	Thiriloganathan (BSc).
- Shenal Ranasinghe (UG).
- Avishka Herath (BSc).
- Rajinthan	Rameshkumar (UG).
- Hansa Marasinghe (BSc).
- Anjana Viduranga (UG).
- Gayangana Leelarathne (MSc) - School of Electrical Engineering, Aalto University, Finland.
- Kithmin Wickremasinghe (MASc) - Department of Electrical and Computer Engineering, University of British Columbia, Canada.


[Return to top](#toc)

---

<a name="overview"></a>
## 2. Overview of the Project

This project implements a charge-pump (Type-II) **fractional-N phase-locked loop** in the
**IHP SG13G2 130 nm open-source BiCMOS PDK**, using a fully open-source EDA flow. The
loop synthesises the 2.4 GHz ISM band from a stable `10 MHz` reference.

### Architecture

- **Phase-frequency detector** compares the reference `CLK_IN` against the divided VCO
  output and emits `UP`/`DN` pulses proportional to phase error.
- **Charge pump** converts those pulses into a signed current into the loop filter.
- **Third-order passive loop filter** integrates that charge into the control voltage
  `VCTRL` and suppresses reference-rate ripple.
- **Cross-coupled LC-VCO** converts `VCTRL` into an output near 2.44 GHz, tuned by an
  accumulation-mode varactor pair across a tank built on a **custom on-chip spiral
  inductor**.
- **Fractional-N divider** divides the output by 240 or 248, dithered by a first-order
  **delta-sigma modulator** so the *average* ratio is fractional.

### Frequency Relationship

`f_out = N_eff × f_ref`, where `N_eff` ranges from 240 to 248 as set by a 9-bit word
loaded serially over `SCLK`/`SDATA`/`EN`. With `f_ref = 10 MHz` this spans
`2.40 GHz to 2.48 GHz`, covering the 2.4 GHz ISM band. Fractional-N is what gets the
channel resolution below the 10 MHz reference spacing that integer-N would impose.

### Contribution

Open-source PDKs ship no on-chip spiral inductor models. Previously published
open-source PLLs therefore fall back on a ring oscillator and accept the phase-noise
penalty. This design builds the missing model from scratch with an electromagnetic
solver, making it, to the best of our knowledge, the first fully open-source CMOS PLL
with an integrated on-chip spiral inductor.

### Block Diagram

<center><img src="./images/architecture/block.png" width="1000"></center>
<p align="center"><em>Figure 1: Block diagram of the fractional-N PLL</em></p>

<a name="quickstart"></a>
### Quick start

Everything runs inside the
[uniccass-icdesign-tools](https://github.com/unic-cass/uniccass-icdesign-tools) container,
which ships Xschem, ngspice, KLayout, Magic, Verilator and the SG13G2 PDK. From the
repository root, inside the container:

```bash
bash scripts/check_env.sh     # or: make check
```

The check is read-only. It confirms that the clone is complete, that the PDK is visible,
that the tools are on the path and that ngspice can resolve the PDK device models,
finishing by solving a one-transistor circuit. Every failure line states the variable to
export.

Two things a fresh clone does not have, by design:

- **The co-simulated divider.** `*.so` is gitignored, so the Verilator object that
  [`simulations/LC_VCO_FPLL_tb.spice`](simulations/LC_VCO_FPLL_tb.spice) loads is not in the
  repository. Build it once with `make cosim-v1`. Without it the top-level PLL deck cannot
  run. `check_env.sh` detects this and reports it.
- **The model search path.** The decks ask for models by bare name
  (`.lib cornerMOSlv.lib mos_tt`) and nothing here points at the PDK. It resolves because
  the PDK ships a `.spiceinit` that appends its models directory to ngspice's `sourcepath`
  and the container sets `SPICE_USERINIT_DIR` at it. If those are wrong, *every* simulation
  fails to find its models while the repository itself is fine.

A `Makefile` wraps the flow; each target changes into the directory its deck expects:

| Command | What it does |
|---|---|
| `make check` | verify the environment |
| `make cosim-v1` | build the revision-1 divider object (once per clone) |
| `make sim-vco` | LC-VCO alone, 500 ns |
| `make sim-pll` | full PLL, 100 µs - **about six hours**, run it detached |
| `make varactor` / `make tank` / `make startup` | the VCO characterisation decks |
| `make drc` / `make lvs` | every block and the top level |
| `make drc-LOOP_FILTER` | one cell only |
| `make lvs-verdicts` | print the pass/fail line for every archived LVS run |
| `make schematics` / `make layouts` | regenerate the figures |

Run `make` with no target to list them all. [`docs/REPRODUCING.md`](docs/REPRODUCING.md)
gives the long-form walkthrough.

[Return to top](#toc)

---

<a name="specs"></a>
## 3. Specifications of the Project

The goal was a 2.4 GHz fractional-N synthesiser for the 2.4 GHz ISM band, suitable for
Bluetooth Low Energy (BLE), minimising power and area while meeting phase-noise and
settling requirements. BLE needs stringent phase noise and fast settling (typically
`< 150 µs`) for stable frequency hopping.

| Category | Specification | Min | Typ | Max | Unit |
|----------|---------------|-----|-----|-----|------|
| Top-level | Supply voltage | 1.08 | **1.20** | 1.32 | V |
| Top-level | Temperature | 20 | 27 | 50 | °C |
| Top-level | Reference frequency | - | 10 | - | MHz |
| Top-level | Output centre frequency range | 2.40 | 2.45 | 2.48 | GHz |
| Top-level | Expected PLL lock time | - | 25 | 40 | µs |
| Loop/Control | Loop bandwidth | 80 | 150 | 300 | kHz |
| Loop/Control | Phase margin | 50 | 55 | 60 | ° |
| Dividers | MMD division range | 240 | 245 | 248 | - |
| Charge Pump | CP current range | 50 | 150 | 300 | µA |
| VCO | Oscillation frequency | 2.35 | 2.45 | 2.55 | GHz |
| VCO | K<sub>VCO</sub> sensitivity | 50 | 80 | 150 | MHz/V |
| VCO | Phase noise (@1 MHz offset) | - | −100 | - | dBc/Hz |
| Power/Area | Total DC power consumption | - | 12 | 25 | mW |
| Power/Area | Die area | 0.48 | 0.8 | 1.2 | mm² |

The supply is 1.2 V throughout. SG13G2 low-voltage devices are 1.2 V parts, every
testbench runs at `.param VDD=1.2`, and the archived corner runs use
1.08 / 1.20 / 1.32 V.

<a name="specs_achieved"></a>
### 3.1 Results: published and current

Two versions are compared throughout this document:

| Column | Version | Date |
|---|---|---|
| **Published** | as printed in the SMACD 2026 paper | SMACD, Dresden, 29 June - 2 July 2026 |
| **Current** | this repository's `main` | December 2026 |

The published column is post-layout simulation with parasitic extraction at
V<sub>DD</sub> = 1.2 V, 27 °C, f<sub>REF</sub> = 10 MHz and a 2.44 GHz carrier. The
current column is this repository's latest result, and its rows are pre-layout
(schematic level), because the layout has not been re-extracted since the loop filter
changed. Where a row is technological or geometric and nothing in this revision touches
it, the current column reads "unchanged".

The current column reflects the as-fabricated charge pump and the fifth-order loop
filter, as netlisted into
[`simulations/LC_VCO_FPLL_tb.spice`](simulations/LC_VCO_FPLL_tb.spice). The charge-pump
revision was reverted so that schematic, netlist and layout agree, which is why the
mismatch row below reads −10.92 % rather than the +0.4 % the revision achieved; the
revised sizes survive only as `.param` alternatives in
[`xschem/charge-pump/tb_CP.sch`](xschem/charge-pump/tb_CP.sch). The fabricated chip
therefore differs from this column in the loop filter alone, which is fourth order on
silicon; see [§8](#pv) for the revision state of each file.

The up/down mismatch row differs between the columns although the pump does not.
The pump is device-for-device the fabricated one, M9 163.6 µm/ng20 and M5
40.7 µm/ng5 in both columns, so −5.8 % and −10.92 % describe the same circuit
measured at different output voltages. Up/down mismatch in this pump is a strong
function of V<sub>CP</sub>: the currents cross at 0.365 V and the mismatch sweeps
from +1.9 % at 0.3 V to −12.2 % at 0.9 V
([`analysis/cp_matching/FINDINGS.md`](analysis/cp_matching/FINDINGS.md)). The
published −5.8 % is quoted at V<sub>CP</sub> = 0.6 V; the Current figure is
taken at the **settled** V<sub>CTRL</sub> = 0.8387 V, which is where this loop
actually sits. The same effect explains I_CP, 50.2 µA at 0.6 V against 51.08 µA
at the settled point. The loop filter revision is what moved the settling
point, so a filter change shows up in the pump's row even though no pump device
changed.

| Parameter | Published (SMACD 2026) | Current |
|---|---:|---:|
| Technology | IHP SG13G2, 130 nm SiGe BiCMOS | unchanged |
| Architecture | Type-II fractional-N, 1st-order digital ΔΣ | unchanged |
| Reference frequency | 10 MHz | unchanged |
| Division ratios | 240 and 248, ΔΣ-dithered | unchanged |
| Output frequency range | 2.4 - 2.48 GHz | 2.3840 - 2.4906 GHz |
| VCO tuning range | > 3.3 % | 4.4 % |
| K<sub>VCO</sub> | ≈ 120 MHz/V (assumed) | 130.8 MHz/V (measured) |
| Charge-pump current | 50.2 µA | 51.08 µA |
| UP/DN current mismatch | −5.8 % | −10.92 % |
| Loop filter order | 4th | 5th |
| **Loop bandwidth** | 199.7 kHz | **195.6 kHz** |
| **Phase margin** | 60.0° | **59.3°** (53.0° worst of 9 corners) |
| **Reference spur (10 MHz)** | −40.2 dBc | **−66.7 dBc** |
| **Worst fractional spur** (1) | −17.7 dBc at 5 MHz | −16.5 dBc at 2 MHz |
| **PLL phase noise, L(1 MHz)** (2) | −100.8 dBc/Hz | −107.3 dBc/Hz |
| **VCO phase noise, L(1 MHz)** (2) | not reported | **−120.6 dBc/Hz** |
| Lock time | ≈ 8 µs | 13.25 µs |
| Total DC power | 12.73 mW | unchanged |
| Die area | 930 µm × 666 µm ≈ 0.619 mm² | unchanged |
| Varactor capacitance swing (3) | 70 - 200 fF | 177.7 - 281.8 fF |
| VCO start-up (4) | "reliable startup near 0.7 V" | holds to V<sub>BGR</sub> = 0.757 V |

<a name="specs_corners"></a>
### Corner coverage

Every Current row above is the **typical** corner. What the corners do to it:

**Loop stability, 9 MOS x RC combinations** (`analysis/loop/corners_asbuilt.py`,
small-signal, K<sub>VCO</sub> held at the measured 130.8 MHz/V):

| MOS / temp | RC | I_CP | f_c | PM |
|---|---|---:|---:|---:|
| ss, −40 °C | bcs | 45.25 µA | 158.2 kHz | 64.7° |
| ss, −40 °C | typ | 45.25 µA | 174.0 kHz | 61.4° |
| ss, −40 °C | wcs | 45.25 µA | 188.1 kHz | 56.5° |
| tt, +27 °C | bcs | 50.78 µA | 177.5 kHz | 63.6° |
| **tt, +27 °C** | **typ** | **50.78 µA** | **194.6 kHz** | **59.4°** |
| tt, +27 °C | wcs | 50.78 µA | 209.3 kHz | 53.7° |
| ff, +125 °C | bcs | 50.36 µA | 179.2 kHz | 63.3° |
| ff, +125 °C | typ | 50.36 µA | 196.3 kHz | 58.9° |
| ff, +125 °C | wcs | 50.36 µA | 210.8 kHz | 53.0° |

Phase margin stays above 53° at every corner, and charge-pump matching holds within
±1.03 %.

**VCO tuning range by corner** (`analysis/loop/kvco_corners.py`), which is the binding
limit. Frequency reachable with V<sub>CTRL</sub> at the 1.2 V rail, against the
2.448019 GHz carrier the locked loop needs:

| corner | pre-layout | margin | post-layout | margin | tank ΔC |
|---|---:|---:|---:|---:|---:|
| typ | 2.4918 GHz | **+43.8 MHz** | 2.4263 GHz | **−21.7 MHz** | +55.8 fF |
| slow, −40 °C | 2.4326 GHz | −15.4 MHz | 2.3742 GHz | −73.8 MHz | +53.3 fF |
| slow, 27 °C | 2.4282 GHz | −19.8 MHz | 2.3688 GHz | −79.2 MHz | +54.5 fF |
| cap_wcs, 27 °C | 2.4129 GHz | −35.1 MHz | 2.3531 GHz | **−94.9 MHz** | +56.0 fF |

Both columns are `gear` integration. Only the typical corner clears the carrier, and
only before layout; post-layout every corner is negative, typical included. The parasitic costs a near-constant 58 - 66 MHz at every corner, and the implied tank
capacitance is +53 to +56 fF throughout, consistent with a single fixed interconnect
capacitance.

These supersede an earlier table that used ngspice's default trapezoidal rule.
That is worth a uniform −13.0 to −14.3 MHz across all four corners, so the old
figures (typ +58, cap_wcs −22, slow27 −6, slow40 −2 MHz) were optimistic by
about 14 MHz each; the sign of every corner is unchanged.

A negative margin means the VCO cannot reach the carrier even with
V<sub>CTRL</sub> pinned at the supply, so the loop cannot lock. Worst-case
capacitance alone is enough to cause it, at 27 °C with nominal transistors and
nominal resistors, so this is a capacitance limit rather than a cold-corner effect. A
full 100 µs transient at that corner confirms it directly: V<sub>CTRL</sub>
saturates at the rail with the detector asserting UP 50 % of the time and
CLK_FB 63.7 kHz short of the reference. The nine-row table above presumes a
lock point exists; at `cap_wcs` none does. Full record in
[`analysis/loop/CORNER_TUNING_RANGE.md`](analysis/loop/CORNER_TUNING_RANGE.md).

The post-layout column makes this worse rather than different: with the
extracted netlist no corner reaches the carrier, typical included. That is
a block-level measurement and the closed-loop PLL has never been simulated on
the extracted netlist, so it predicts rather than demonstrates a lock failure -
but the pre-layout prediction at `cap_wcs` was confirmed by exactly such a
transient. See
[§9.8](#pex_vco) for the full tuning curves and the three extraction defects
corrected before measuring.

These are process corners, not Monte Carlo. Random device mismatch is a
separate axis and is not covered by any figure in this section. A 200-sample
mismatch Monte Carlo on the bandgap and charge pump is quoted in
[§3.2](#specs_open), but no script, deck or log for it is archived in this
repository, so it cannot be reproduced or checked here; it is a reported result
rather than an archived one. The charge-pump mismatch quoted
elsewhere in this document is *systematic* - topology and sizing - only;
`analysis/cp_matching/FINDINGS.md` is explicit that random mismatch was never
simulated for that study.

Notes on the rows where the two columns are not directly comparable:

**Note 1.** Both spur figures are the `frac = 256` channel, the benign one - its tone
lands at f<sub>REF</sub>/2, outside the loop. Across all channels the shipped
divider's worst case is **+15.0 dBc**, set by the first-order modulator and the
step-8 divider, not by the filter.
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md).

**Note 2.** The two phase-noise rows are different measurements, and neither is the
paper's. The PLL row is now the **simulated device-noise budget** -
`.noise` on the real charge-pump and loop-filter netlists, combined through the
loop transfer functions, with the VCO term supplied by the VACASK measurement
below. The paper's −100.8 dBc/Hz was instead read off a transient's
timing-error spectrum, which an ngspice transient cannot support: it integrates
no device noise, so that spectrum is a line spectrum and its value moves with
FFT bin width. On this run the same method gives −124.9 dBc/Hz at 12.1 kHz bins
and −109.0 dBc/Hz at 24.2 kHz, a 16 dB span, which is why it is no longer the
number quoted here. The VCO row is a genuine device-noise measurement from
VACASK transient noise. [§9.4](#pex_pn),
[`analysis/pn/vacask/FINDINGS.md`](analysis/pn/vacask/FINDINGS.md),
[`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md) §4.

**Note 3.** The Current figure is the *differential* capacitance the varactor pair
presents to the tank at 2.44 GHz. The paper reports the same quantity, so the
disagreement is real rather than a convention mismatch; the measured pair is the
one consistent with the tuning curve, falling 104.1 fF where the measured
frequency swing needs 93.3 fF. The published range looks like the varicap's
intrinsic C-V without the fixed tank parasitics in parallel.

**Note 4.** The paper says sizes "ensure enough transconductance for reliable startup
near 0.7 V" without naming the node, so this is not like-for-like. Current
measures the quantity that governs start-up: excess transconductance over tank
loss, 2.66× at the nominal 0.6 V bias, reaching unity at V<sub>BGR</sub> =
0.757 V. Both figures are at the typical corner and the nominal 1.20 V supply;
the CSV sweeps bias, not supply or process. [`simulations/startup_margin.csv`](simulations/startup_margin.csv).

The reference spur meets its −60 dBc target. The fractional spur does not, and remains
the weakest result in the project.


**Spiral inductor (paper §II):**

| Parameter | Value |
|-----------|-------|
| Geometry | 3-turn symmetric octagonal, TopMetal2 spiral, TopMetal1 underpass via TopVia2 |
| R<sub>out</sub> / S / W | 218 µm / 14 µm / 30 µm |
| L<sub>diff</sub> @ 2.45 GHz | **4.000 nH** (2 % tolerance constraint) |
| Q<sub>diff</sub> @ 2.45 GHz | **16.80** |
| Peak Q<sub>diff</sub> | ≈ 18.9 near 3.8 GHz |
| Self-resonant frequency | ≈ 10 GHz |
| Q<sub>diff</sub> over 2.3 - 2.7 GHz, ±5 % geometry | 16.32 - 17.49 |
| L<sub>diff</sub> over 2.3 - 2.7 GHz, ±5 % geometry | 3.9 - 4.1 nH |
| EM setup | OpenEMS FDTD, 0 - 12 GHz Gaussian excitation, 0.5 µm refined cell size |

<a name="specs_open"></a>
### 3.2 Specifications not yet verified

These appear in the target table but have no archived evidence in this repository:

| Specification | Status |
|---------------|--------|
| Lock time (25 - 40 µs) | Measured on the pre-layout schematic-level closed-loop run (§9.3): frequency-locked within ±1000 ppm from 7.6 µs, phase settled from 11 µs - inside the target. No post-layout closed-loop lock-time measurement yet |
| Loop bandwidth and phase margin | Design values from `model/calculations/PLL/`; no post-layout loop-gain measurement |
| PVT across TT/FF/SS/FS/SF | Loop swept over 9 MOS×RC corners (`analysis/loop/corners_asbuilt.py`): worst phase margin 53.0° at ff/wcs, none below 45°. Transient and phase-noise runs remain typical-only |
| Monte Carlo yield (99 %) | Not run as a full sign-off across all blocks. Bandgap and charge-pump mismatch are archived, 200 samples each, and the bandgap starts in 200 of 200 - see below |
| Power-down current | No power-down mode in this revision |

**Monte Carlo (mismatch), 200 samples, ngspice `mos_tt_mismatch`/`res_typ_mismatch`/`cap_typ_mismatch`,
typical corner, 27 °C.** Charge-pump rows at V<sub>CP</sub> = 0.600 V, where the
paper quotes them:

| Block | Quantity | Published | Mean | Std. dev. |
|-------|----------|----------:|-----:|----------:|
| Bandgap reference | V<sub>BGR</sub> | 601.6 mV | 601.95 mV | 3.63 mV |
| Bandgap reference | Supply current | not reported | 182.98 µA | 1.10 µA |
| Charge pump | `UP` current | 48.8 µA | 48.78 µA | 0.36 µA |
| Charge pump | `DN` current | 51.7 µA | 51.69 µA | 0.42 µA |
| Charge pump | Up/down mismatch | −5.8 % | −5.79 % | 0.50 % |

**This table is now reproducible.** It was not: until this run no Monte Carlo
script, deck or log existed anywhere in the repository and the figures were
carried over from the published work. Re-run from scratch against the PDK
mismatch models, every published row lands within a tenth of its original
value, so the published table was a real result that was only missing its
evidence. Script, per-sample CSV and full statistics are in
[`analysis/mismatch_mc/`](analysis/mismatch_mc/).

Two results beyond the reproduction:

- **The bandgap starts in 200 of 200 samples.** Its startup network is not
  marginal against device mismatch, which is the failure mode it exists to
  prevent. V<sub>BGR</sub> holds within ±2 % of 600 mV in every sample and
  within ±1 % in 173 of 200.
- **Random mismatch is not what sets the pump's mismatch figure.** The random
  spread is ±0.50 % at V<sub>CP</sub> = 0.600 V and ±0.49 % at the settled
  0.8387 V, while the systematic offset moves from −5.79 % to −10.86 %
  between those two voltages. Device variation is therefore 12 to 22 times
  smaller than the topology's own V<sub>CP</sub> dependence, and the
  −10.86 ± 0.49 % at the settled point brackets the −10.92 % measured
  deterministically. That is independent confirmation of what
  [§3.1](#specs_achieved) says about why the mismatch row moves between the two
  columns while the pump did not change, and it closes the one hypothesis
  [`analysis/cp_matching/FINDINGS.md`](analysis/cp_matching/FINDINGS.md) had
  left open.

Still not run: a full 99 % yield Monte Carlo across every block, and no PVT
corners were combined with mismatch.

[Return to top](#toc)

---

<a name="circuit"></a>
## 4. Circuit Design

<a name="pll"></a>
### 4.1 Phase-Locked Loop (PLL)

The top-level cell `LC_VCO_FPLL` has the interface:

```
.subckt LC_VCO_FPLL CLK_IN VDD CLK_OUT VSS EN RST SDATA SCLK
```

| Pin | Direction | Function |
|-----|-----------|----------|
| `CLK_IN` | input | 10 MHz reference clock |
| `CLK_OUT` | output | Buffered 2.4 GHz VCO output |
| `EN`, `SCLK`, `SDATA` | input | Serial configuration of the division ratio |
| `RST` | input | Asynchronous active-high reset |
| `VDD`, `VSS` | supply | 1.2 V / ground |

A bandgap reference biases both the charge pump and the VCO tail current source, so loop
gain and oscillation amplitude track together over supply and temperature. Forty MIM
capacitors (20 µm × 20 µm) decouple the supply at the top level, keeping the switching
digital divider out of the VCO tank.

<a name="pfd"></a>
### 4.2 Phase-Frequency Detector (PFD)

Two rising-edge-triggered D flip-flops with a NAND reset - built entirely from SG13G2
standard cells:

| Instance | Cell | Role |
|----------|------|------|
| `x1` | `sg13g2_dfrbp_2` | Reference-path flip-flop, sets `UP` |
| `x2` | `sg13g2_dfrbp_2` | Feedback-path flip-flop, sets `DN` |
| `x3` | `sg13g2_nand2_2` | Reset from `UP · DN` |

Being a PFD rather than a plain phase detector, its average output tracks frequency
error as well as phase, so the loop pulls in without a separate acquisition aid. The
delay through the NAND reset path sets a minimum `UP`/`DN` pulse width, which removes the
dead zone that would otherwise leave the VCO drifting near zero phase error.

<a name="cp"></a>
### 4.3 Charge Pump (CP)

A current-steering charge pump: cascoded PMOS source and NMOS sink branches, switched by
`UP` and `DN`, biased from `VBGR`.

| Device | Type | W / L | Fingers | Role |
|--------|------|-------|---------|------|
| `MM9` | `sg13_lv_pmos` | 163.6 µm / 2 µm | 20 | Source device into `VCP` |
| `MM5` | `sg13_lv_nmos` | 40.7 µm / 2 µm | 5 | Sink device from `VCP` |
| `MM7` | `sg13_lv_pmos` | 29.6 µm / 2 µm | 5 | `UP` switch |
| `MM1` | `sg13_lv_nmos` | 6 µm / 2 µm | 1 | `DN` switch |
| `MM6` | `sg13_lv_nmos` | 3.9 µm / 2 µm | 1 | `VBGR` reference current |

Every device is drawn at `L = 2 µm`, for output impedance and matching rather than for
speed. Up/down current mismatch injects a net charge packet once per reference cycle,
modulating the VCO at 10 MHz. This was taken to be the dominant reference-spur mechanism
here, but measurement shows otherwise: the spur improved 21 dB from a loop-filter change
alone, with mismatch unchanged at −5.9 %. The limiting mechanism was pump-output
compliance; see [§9.5](#pex_spur).

<a name="lf"></a>
### 4.4 Loop Filter (LF)

Third-order passive, entirely on-chip:

| Element | Device | Size | Value |
|---------|--------|------|-------|
| `RR1`, `RR2` | `rppd` | W = 2 µm, L = 407.2 µm | ≈ 14.84 kΩ each |
| `CC1` | `cap_cmim` | 48.34 µm × 48.34 µm, m = 16 | Integrating capacitor |
| `CC2` | `cap_cmim` | 18.63 µm × 18.63 µm, m = 4 | Ripple bypass |

`C1` gives the pole at the origin that makes the loop type-II (zero static phase
error). `R1` sets the stabilising zero that recovers phase margin. `R2`-`C2` add a third
pole well above the loop bandwidth to attenuate reference-rate ripple without eating the
margin `R1` just bought back.

<a name="bgr"></a>
### 4.5 Bandgap Reference (BGR)

An all-CMOS self-biased reference producing `VBGR ≈ 0.6 V`, with a startup network
(`dn2`/`dn3`/`dn4`) that forces the circuit out of its zero-current state at power-up and
then disengages. Channel lengths of 5 µm and above throughout - matching and low flicker
noise matter far more than speed here, because `VBGR` noise reaches the VCO tail and
up-converts into phase noise.

<a name="vco"></a>
### 4.6 LC Voltage-Controlled Oscillator (LC-VCO)

A type-IV cross-coupled topology: complementary NMOS and PMOS cross-coupled pairs
across a shared LC tank, with an NMOS tail current source.

<center><img src="./images/schematics/lc-vco-LC_VCO.png" width="1000"></center>
<p align="center"><em>Figure 2: LC-VCO schematic - rendered straight from
<a href="xschem/lc-vco/LC_VCO.sch"><code>xschem/lc-vco/LC_VCO.sch</code></a>, the cell the
PLL actually instantiates. Regenerate with <code>make schematics</code>.</em></p>

| Device | Type | W / L | Fingers | Role |
|--------|------|-------|---------|------|
| `MM1`, `MM2` | `sg13_lv_nmos` | 21.99 µm / 130 nm | 3 | NMOS cross-coupled pair |
| `MM3`, `MM4` | `sg13_lv_pmos` | 36 µm / 130 nm | 5 | PMOS cross-coupled pair |
| `MM5` | `sg13_lv_nmos` | 384 µm / 1 µm | 48 | Tail current source |
| `MM6` | `sg13_lv_nmos` | 64 µm / 1 µm | 8 | Tail mirror diode |
| `MM7` | `sg13_lv_pmos` | 38 µm / 1 µm | 5 | Bias injection from `VBGR` |
| `MM8`, `MM9` | lv pmos / nmos | 15 µm, 1.5 µm / 130 nm | 10 / 1 | Output buffer |
| `MM10`, `MM11` | lv pmos / nmos | 15 µm, 1.5 µm / 130 nm | 10 / 1 | Dummy, balances the load |

Adding the PMOS pair roughly doubles the transconductance available for a given bias
current. That buys startup margin, with reliable starting down to about `0.7 V` on the
tail bias, at the cost of extra tank parasitic capacitance.

`MM10`/`MM11` drive nothing. They exist so both tank nodes see the same capacitive load;
an asymmetric load would convert common-mode noise into phase noise.

**The tank:**

| Element | Device | Size | Value |
|---------|--------|------|-------|
| `x1` | `4nH_INDUCTOR` | see [§5](#inductor) | 4.0 nH, Q<sub>diff</sub> = 16.8 @ 2.45 GHz |
| `CC1` | `rfcmim` | 21.9 µm × 21.9 µm | Fixed tank capacitance |
| `CC2`, `CC3` | `sg13_hv_svaricap` | 9.74 µm / 0.8 µm, Nx = 7 | Tuning, 70-200 fF over 1.2 V |

<a name="dsm"></a>
### 4.7 Delta-Sigma Modulator and Fractional-N Divider

The only synthesised block, hardened from Verilog with Yosys and LibreLane into the
`DSM_N_FREQ_DIV` macro.

**Divider chain:**

```
CLK_OUT ──► ÷4 fixed ──► ÷4/÷5 prescaler ──► mod-7 counter ──► ÷2 duty corrector ──► CLK_FB
 2.4 GHz      600 MHz          ▲                     │
                               └─── modulus controller ◄─── SEL (from ΔΣ)
```

| Path | Arithmetic | Total |
|------|-----------|-------|
| ÷4 → (÷4/÷5 + mod-7 = 30) → ÷2 | 4 × 30 × 2 | **240** |
| ÷4 → (÷4/÷5 + mod-7 = 31) → ÷2 | 4 × 31 × 2 | **248** |

Only the first stage runs at 2.4 GHz; everything after it sees 600 MHz or less, so the
ratio-switching logic is ordinary synthesised standard-cell logic. The final ÷2 forces an
exact 50 % duty cycle, so the PFD sees no ratio-dependent phase offset.

**Delta-sigma modulator:** a first-order digital modulator - 9-bit signed accumulator,
9-bit comparator acting as a 1-bit quantiser, and a mapper expanding the decision back to
9 bits for subtraction. It shapes the quantisation error to high frequencies where the
loop filter attenuates it, replacing discrete fractional spurs with a small noise floor.
This is why the loop bandwidth must stay well below the frequency at which the shaped
noise rises.

[Return to top](#toc)

---

<a name="inductor"></a>
## 5. On-Chip Spiral Inductor

<a name="ind_geom"></a>
### 5.1 Geometry and Performance

<center><img src="./images/inductor/Inductor_symbol.png" width="600"></center>
<p align="center"><em>Figure 3: Inductor symbol used in the VCO schematic</em></p>

| Parameter | Symbol | Value |
|-----------|--------|-------|
| Turns | N | 3 |
| Shape | - | Symmetric octagonal |
| Outer radius | R<sub>out</sub> | 218 µm |
| Turn spacing | S | 14 µm |
| Trace width | W | 30 µm |
| Main spiral | - | TopMetal2 (3.0 µm thick, σ = 3.03e7 S/m) |
| Underpass | - | TopMetal1 via TopVia2 |

The shape is octagonal rather than square because the 45° corners avoid the current
crowding that square corners cause, and the spiral is on TopMetal2 because it is the
thickest metal in the stack and series resistance is what limits Q.

| Quantity | Value |
|----------|-------|
| L<sub>diff</sub> @ 2.45 GHz | 4.000 nH |
| Q<sub>diff</sub> @ 2.45 GHz | 16.80 |
| Peak Q<sub>diff</sub> | ≈ 18.9 near 3.85 GHz |
| Self-resonant frequency | ≈ 9.95 GHz |
| Q<sub>diff</sub> over 2.3-2.7 GHz (±5 % geometry) | 16.32 - 17.49 |
| L<sub>diff</sub> over 2.3-2.7 GHz (±5 % geometry) | 3.9 - 4.1 nH |

<center><img src="./images/inductor/inductor-LQ.png" width="1000"></center>
<p align="center"><em>Figure 4: Differential inductance and quality factor versus frequency, produced by the open-source flow in <code>em/</code></em></p>

Tank Q is essentially inductor Q, and oscillator phase noise falls as 1/Q², so every
point of Q is worth roughly 2 dB. Maximising Q<sub>diff</sub> at 2.45 GHz was therefore
the objective of the geometry optimisation, with the 4 nH target as the constraint.

<a name="ind_flow"></a>
### 5.2 Open-Source EM Extraction Flow

The on-chip inductor is characterised by a **fully open-source EM extraction flow** in
[`em/`](em/), which takes the layout and emits the SPICE model directly, with no
proprietary EM solver in the loop:

```
gds/blocks/4nH_INDUCTOR.gds
      │  flatten polygons, map GDS layers onto the SG13G2 stackup
      ▼
 OpenEMS FDTD (0-12 GHz, graded mesh, real BEOL stack and substrate)
      │  raw 2-port S-parameters
      ▼
 two-step open-short de-embedding
      │
      ├──► L_diff, Q_diff, peak Q, SRF + plot
      ▼
 vector fit (shared poles) ──► .subckt 4nH_INDUCTOR 1 2
```

The generated model's subcircuit name and pin order match the Xschem testbenches, so it
drops straight in with no schematic change. An Ansys HFSS characterisation of the same
geometry (archived in [`archive/hfss/`](archive/hfss/)) is kept for cross-reference. The
`em` stage (the OpenEMS FDTD solve itself) has not been run in this repository; what is
verified is the rest of the pipeline - running the de-embedding, vector-fit and
circuit-solve stages on the archived HFSS S-parameters reproduces every published figure
to within a fraction of a percent:

| Quantity | Open-source flow | HFSS |
|----------|------------------|--------------|
| L<sub>diff</sub> @ 2.45 GHz | 4.0005 nH | 4.000 nH |
| Q<sub>diff</sub> @ 2.45 GHz | 16.805 | 16.80 |
| Peak Q<sub>diff</sub> | 18.915 at 3.85 GHz | ≈ 18.9 near 3.8 GHz |
| Self-resonant frequency | 9.95 GHz | ≈ 10 GHz |

```bash
cd em
pip install -r requirements.txt
python scripts/validate.py                                   # self-check
python scripts/run_pipeline.py --config config/inductor_4nH.yaml
```

Full details in [`em/README.md`](em/README.md).

[Return to top](#toc)

---

<a name="sim"></a>
## 6. Simulation Results (Pre-Layout)

[`docs/RESULTS_PRELAYOUT.md`](docs/RESULTS_PRELAYOUT.md) collects every pre-layout
result in one place: loop, closed-loop transient, control-line ripple, noise budget,
per-block and VCO tuning, with what is unchanged from the published design and what
remains open.

[`docs/REPRODUCING.md`](docs/REPRODUCING.md) goes from a clone to these numbers:
container setup, the one build step a fresh clone needs, and what each testbench
produces and how long it takes. Every schematic is rendered in
[`images/schematics/`](images/schematics/), and each testbench with its waveforms loaded in
[`images/waveforms/`](images/waveforms/).


<a name="sim_vco"></a>
### 6.1 LC-VCO Output Waveform and Spectrum

<center><img src="./images/schematics/lc-vco-LC_VCO_tb.png" width="800"></center>
<p align="center"><em>Figure 5a: the testbench that produces the spectrum -
<a href="xschem/lc-vco/LC_VCO_tb.sch"><code>xschem/lc-vco/LC_VCO_tb.sch</code></a>,
instantiating the same <code>LC_VCO</code> cell as Figure 2.</em></p>

<center><img src="./images/vco/VCO_v2_FFT_2.4G.png" width="1000"></center>
<p align="center"><em>Figure 5b: LC-VCO output spectrum around the carrier,
2.30 - 2.50 GHz.</em></p>

<center><img src="./images/vco/vco_output_spectrum.png" width="1000"></center>
<p align="center"><em>Figure 5c: the same run over the full band, showing the
harmonics. Carrier 2.4374 GHz, markers at 2f<sub>0</sub>, 3f<sub>0</sub>,
4f<sub>0</sub>.</em></p>

Run it with `cd simulations && ngspice -b LC_VCO_tb.spice`, then
[`analysis/loop/plot_vco_spectrum.py`](analysis/loop/plot_vco_spectrum.py) for the wide
view. The odd harmonic (3f<sub>0</sub>) sits well above the even one (2f<sub>0</sub>), as
expected of a balanced differential pair, because the even-order products cancel at the
differential output.

Phase noise must not be read off the skirts of Figure 5b. An ngspice `.tran` integrates
no device noise at all, so the level between the tones is deterministic and numerical
power divided among the bins, and it moves with the FFT length, which a real noise
density cannot do. See [§9.4.0](#pn_method) and
[`docs/measurement_methods.md`](docs/measurement_methods.md) §5. The carrier frequency and the harmonic levels in this plot are meaningful; the level
between them is not.

<a name="sim_var"></a>
### 6.2 Varactor Tuning Range

<center><img src="./images/vco/varactor_cv_measured_vs_published.png" width="1000"></center>
<p align="center"><em>Figure 6: Varactor capacitance versus control voltage -
measured on this netlist against the published figure.</em></p>

The two disagree, and the measurement is the one to trust.
[`simulations/LC_VCO_varactor_tb.spice`](simulations/LC_VCO_varactor_tb.spice) drives the
pair `XC2 || XC3` with a differential AC current at 2.44 GHz, with V<sub>CTRL</sub> as the
AC virtual ground, which is the pair exactly as it sits inside `LC_VCO`, and reports
281.8 fF at 0 V falling to 177.7 fF at 1.2 V, a swing of 104.1 fF. The paper
(Sec. III.C) quotes 70-200 fF for the same quantity, a swing of 130 fF.

The measured swing is corroborated independently by the tuning curve: 104.1 fF of varactor
swing against the 93.3 fF the whole tank must lose to move from 2.3840 to 2.4906 GHz at
L<sub>diff</sub> = 4.000 nH, an agreement to 11 %, the remainder being the varactor's own
bias-dependent parasitics. The published 130 fF swing would instead imply 6.2 % tuning,
against the 4.4 % actually achieved. Method and sign convention are in
[`docs/measurement_methods.md`](docs/measurement_methods.md) §7a; the superseded figure is
kept at [`images/vco/Varicap_Range.png`](images/vco/Varicap_Range.png).

<a name="sim_kvco"></a>
### 6.3 VCO Tuning Curve and K<sub>VCO</sub>

<center><img src="./images/results/vco_tuning_pre.png" width="800"></center>
<p align="center"><em>Figure 7: Oscillation frequency and <strong>local</strong>
K<sub>VCO</sub> versus control voltage, pre-layout. The shaded box is the 2.40-2.48 GHz
band, reached over V<sub>CTRL</sub> = 0.39-1.12 V.</em></p>

The figure printed in the paper fitted one straight line across the whole sweep and
quoted a single K<sub>VCO</sub> = 120.42 MHz/V. That is the full-range fit rather than
the slope the loop sees; the curve here varies from about 30 MHz/V at 0 V to 137 MHz/V
near 1.0 V. The superseded figure is kept at
[`images/vco/VCO_v2_Kvco.png`](images/vco/VCO_v2_Kvco.png).

The tuning curve is strongly non-linear, which is why K<sub>VCO</sub> changed between
revisions. [`analysis/loop/measure_kvco.py`](analysis/loop/measure_kvco.py) sweeps
V<sub>CTRL</sub> on the netlist and counts output edges, then differentiates a cubic fit
to get the local slope, which is the one the loop gain sees:

| V<sub>CTRL</sub> | f<sub>out</sub> | local K<sub>VCO</sub> | |
|---:|---:|---:|---|
| 0.600 V | 2.4329 GHz | 94.2 MHz/V | |
| 0.700 V | 2.4434 GHz | 113.0 MHz/V | |
| **0.780 V** | 2.4529 GHz | **124.3 MHz/V** | the published run settles here |
| 0.800 V | 2.4554 GHz | 126.7 MHz/V | |
| **0.839 V** | 2.4603 GHz | **130.6 MHz/V** | this revision settles here |
| 0.900 V | 2.4685 GHz | 135.2 MHz/V | |
| 1.000 V | 2.4822 GHz | 138.5 MHz/V | |

The slope varies by 47 % across the tuning range, because the varactor C(V) flattens at
both ends. A single K<sub>VCO</sub> figure is therefore only meaningful together with the
V<sub>CTRL</sub> it was taken at, and a straight-line fit over the whole range
(124.1 MHz/V here) is not the number to put into the loop equations.

The change from 120 to 130.8 MHz/V between the paper and this revision splits into two
parts:

- +4.3 MHz/V, because the paper's 120 MHz/V was an estimate; the measured local slope at
  the published operating point is 124.3 MHz/V.
- +6.3 MHz/V, because the loop now settles at 0.839 V instead of 0.780 V, 59 mV further
  up a rising curve. This is the larger of the two.

Neither is a change to the oscillator: the LC-VCO schematic is the published one, device
for device (see [§9.7](#pex_blocks)). One consequence is that loop bandwidth tracks this
slope across the band, about 140 kHz at the bottom of the tuning range against 206 kHz at
the top, for the same filter.

<a name="sim_pll"></a>
### 6.4 Integrated PLL Testbench

<center><img src="./images/schematics/top-pll-Pll_tb.png" width="1000"></center>
<p align="center"><em>Figure 8: Closed-loop PLL testbench</em></p>

<a name="sim_circuit"></a>
### 6.5 Integrated Pre-Layout Simulation Circuit

The complete schematic driven for the pre-layout closed-loop runs - PFD, charge pump,
loop filter, LC-VCO, bandgap reference and the ΔΣ fractional-N divider wired as one
system.

<center><img src="./images/architecture/PLL_integrated_schematic.png" width="1000"></center>
<p align="center"><em>Figure 9: Integrated pre-layout simulation circuit</em></p>

[Return to top](#toc)

---

<a name="layout"></a>
## 7. Layout Design

<a name="lay_pll"></a>
### 7.1 Integrated PLL Layout

<center><img src="./images/layouts/PLL_Layout.jpeg" width="1000"></center>
<p align="center"><em>Figure 10: Top-level PLL layout - 907 µm × 670 µm</em></p>

<center><img src="./images/architecture/PLL_Architecture.png" width="1000"></center>
<p align="center"><em>Figure 11: The five blocks of the PLL - PFD (I), charge pump (II), loop filter (III), LC-VCO (IV), and the serially programmed ΔΣ modulator with divider (V)</em></p>

The spiral inductor dominates the die and sets its size. The floorplan reflects each
block's sensitivity: the inductor and VCO occupy a guard-ringed region as far as
practical from the digital divider; the switching `DSM_N_FREQ_DIV` macro is placed away
from the tank with its own decoupling; and the PFD, charge pump and loop filter sit
together as the `PFD_CP_LF` group, because charge-pump current matching depends on how
the filter loads it.

<a name="lay_3d"></a>
### 7.2 2.5D View

The metal stack rendered with KLayout's 2.5D viewer - the spiral on TopMetal2 with its
TopMetal1 underpass is clearly separated from the rest of the circuitry below.

<center><img src="./images/layouts/PLL_layout_2p5D_oblique_view.png" width="1000"></center>
<p align="center"><em>Figure 12: 2.5D view of the integrated PLL layout</em></p>

<a name="layout_info"></a>
### 7.3 Layout Information

| | **Width (µm)** | **Height (µm)** | **Area (µm²)** | Notes |
|--|---------------|-----------------|----------------|-------|
| **Integrated PLL** | 907.0 | 670.0 | 607,690 (≈ 0.608 mm²) | bounding box of all layers in `gds/LC_VCO_FPLL.gds` |
| **Spiral inductor** | 666 | 672 | ≈ 447,000 | TopMetal2 / TopMetal1, guard-ringed |

[Return to top](#toc)

---

<a name="pv"></a>
## 8. Physical Verification (DRC, LVS)

Every block was re-verified on **KLayout 0.30.12** against IHP-Open-PDK `7e53c77` and the
IHP SG13G2 rule decks (`main` and `sg13g2_maximal` tables for DRC, density rules off).
LVS was run with strict port checking, without `--ignore_top_ports_mismatch`, so pin
names and pin count on the layout must equal those of the schematic netlist.

Every block layout was re-swept from scratch on KLayout 0.30.12, DRC with `--no_density`
and LVS with `--run_mode=deep --no_parallel_res`, into a scratch directory so that the
archived runs below could not be mistaken for the new result. All nine reproduce
exactly: 0 DRC items each, eight LVS matches, and `4nH_INDUCTOR` extraction-only by
design. DRC took 7.5 min for the nine and LVS 1.7 min.

The archived runs were left in place rather than replaced, because replacing identical
results would only add large binary churn. Two properties were checked while
re-sweeping: that no archived run is older than the layout it covers (the closest is
`LOOP_FILTER`, run the same day its GDS was rebuilt), and that LVS is comparing devices
rather than passing on an empty cell, the `LC_VCO` extraction yielding 26 devices
(11 MOS, 2 varactors, 1 MIM capacitor, 12 substrate and well tap rings).

| Cell | DRC | LVS | Archived run |
|------|-----|-----|--------------|
| `LC_VCO_FPLL` (integrated top level) | 0 items | match | 2026-12-18, KLayout **0.30.12** |
| `PFD_CP_LF` | 0 items | match | 2026-12-01 |
| `PHASE_FREQ_DET` | 0 items | match | 2026-12-01 |
| `CHARGE_PUMP_V2` | 0 items | match | 2026-12-20 |
| `LOOP_FILTER` | 0 items | match | 2026-11-30 |
| `BANDGAP_REF` | 0 items | match | 2026-12-01 |
| `DSM_N_FREQ_DIV` | 0 items | match | 2026-12-01 |
| `LC_VCO_NOIND` | 0 items | match | 2026-12-01 |
| `LC_VCO` | 0 items | match | 2026-12-01 |
| `4nH_INDUCTOR` | 0 items | extraction only | 2026-12-01 |

The charge pump matches its layout; the loop filter does not. The charge-pump schematic
was reverted to the fabricated sizes (`M9` 163.6 µm/ng20, `M5` 40.7 µm/ng5), so
schematic, netlist and layout agree and `make lvs-CHARGE_PUMP` passes against
`spice/CHARGE_PUMP.spice` directly.

The fifth-order loop filter is the one block whose schematic is ahead of its layout. It
*is* drawn, as `gds/blocks/LOOP_FILTER.gds`, and passes DRC and LVS standalone - but at
746.7 × 215.6 µm it does not fit the 219.1 × 260.3 µm `PFD_CP_LF` that would contain it,
and the die is 99.3 % occupied (4507 µm² free against 160 955 µm² needed). Integrating it
needs a die re-floorplan and a second tapeout, so `gds/LC_VCO_FPLL.gds`,
`spice/PFD_CP_LF.spice` and the `UNIC-CASS-2025` final chip keep the third-order filter.
This is the intended steady state rather than unfinished work.

The whole table is one KLayout version. The two versions do not always agree: the
pre-revision `LOOP_FILTER.gds` reported 0 DRC items on 0.30.11 and 43 on 0.30.12, same
file and same command, for reasons not established. The top level, the last cell still
carrying an older 0.30.11 result, was therefore re-run with KLayout 0.30.12.
Both checks still pass: DRC with `--no_density` reports **0 items** (the archived
`..._full.lyrdb` holds 832 rule categories and no violation items, 251.6 s), and LVS in
strict port mode - `--run_mode=deep --no_parallel_res`, `flag_missing_ports` enabled -
reports **PASS, netlists match, 0 errors** in 59.9 s.

The DRC counts above exclude the density rules. Those are global fill checks over
the whole chip area, so an isolated block can never satisfy them; the full deck reports
9 such items on an otherwise clean block, and they clear in chip context.

**Block pin names.** The standalone block layouts carry the same pin names as their
schematics: ground is `GND` (`LOOP_FILTER`, `CHARGE_PUMP`), the supplies of
`DSM_N_FREQ_DIV` are `GND`/`VDD`, and `LC_VCO` has its five pins labelled on the top
cell. `LOOP_FILTER`, `CHARGE_PUMP` and `BANDGAP_REF` declare a `SUB!` substrate pin in
their schematics; each layout has a small P+ substrate tap on a Metal1 pad labelled
`SUB!` (placed clear of the existing shapes) so that pin exists in the layout as well.
These edits add labels and one tap per block and change no existing geometry. The
full-chip and `PFD_CP_LF` layouts contain their own copies of these blocks without the
extra pad and still match. `4nH_INDUCTOR` is extraction-only because there is no
schematic to compare a passive spiral against; LVS sees the two-terminal black box
`spice/4nH_INDUCTOR_LVS.spice`.

<center><img src="./images/chip/DRC_and_LVS_all_blocks_passed_log.jpeg" width="1000"></center>
<p align="center"><em>Figure 13: DRC and LVS run logs for the blocks</em></p>

Archived runs live in [`drc/`](drc/) and [`lvs/`](lvs/), one directory per cell.

[Return to top](#toc)

---

<a name="pex"></a>
## 9. Post-Layout Results after PEX

Nominal conditions: V<sub>DD</sub> = 1.2 V, 27 °C, typical corner, f<sub>REF</sub> =
10 MHz, carrier 2.44 GHz.

<a name="pex_flow"></a>
### 9.1 Parasitic Extraction (RC) with Magic

RC extraction is performed by Magic. Results are archived per cell in [`pex/`](pex/):

```
pex/<CELL>__<TOPCELL>/
  kpex.log                               - only for the cells driven through kpex
  magic_RC/<CELL>.pex.spice              - the extracted netlist used in PEX simulation
  magic_RC/<CELL>.ext
  magic_RC/<CELL>_MAGIC_RC_Script.tcl
```

PEX is archived for seven cells: `BANDGAP_REF`, `CHARGE_PUMP_V2`, `LOOP_FILTER`,
`PHASE_FREQ_DET`, `PFD_CP_LF`, `LC_VCO_NOIND` and `DSM_N_FREQ_DIV`. Four were driven
through `kpex` and carry a `kpex.log`; `LC_VCO_NOIND`, `PFD_CP_LF` and
`DSM_N_FREQ_DIV` were extracted by invoking Magic directly and have none. kpex 0.6.8 cannot extract a cell containing Verilog-A devices:
it aborts with `ValueError: 'veriloga' is not a valid DeviceType` while parsing for LVS,
which affects `LC_VCO_NOIND` (two `sg13_hv_svaricap` varactors and an `rfcmim`), and
`--blackbox` does not help because the abort happens first. The archived extraction was
originally produced with kpex 0.3.15, which handled it; the direct Magic invocation
reproduces those settings so the netlists stay comparable.

Extracted netlists feed the `*_PEX` testbenches in [`simulations/`](simulations/), for
example `tb_CP_LF_PEX.spice` and `tb_PHASE_FREQ_DET_PEX.spice`. The archived
`<CELL>.pex.spice` files are the testbench-ready netlists (subcircuit named `<CELL>_PEX`,
ports in the testbench pin order); the extraction is from the layouts in `gds/blocks/`,
including revision **V2** of the charge pump that ships in the top level.

**Digital divider.** `DSM_N_FREQ_DIV` is a standard-cell block from the OpenLane flow, so it has no separate
RC extraction here. Its post-layout simulation uses the layout-extracted netlist of the OpenLane run,
[`xschem/dsm/src/runs/RUN_2026-03-04_15-08-00/final/spice/dsm_and_freq_divider.spice`](xschem/dsm/src/runs/RUN_2026-03-04_15-08-00/final/spice/dsm_and_freq_divider.spice)
(transistor-level, no parasitic elements), with the standard cells taken from the PDK.

**LC-VCO.** Magic extracts only resistance and capacitance - no inductance and no
mutual coupling - so the spiral must not be extracted with the rest of the VCO. The VCO
is extracted without the inductor as `LC_VCO_NOIND`, and the EM-extracted
`4nH_INDUCTOR` model is connected between its `OUTn` and `OUTp` pins in
`simulations/LC_VCO_NOIND_pex_tb.spice`. `LC_VCO_NOIND.pex_sim.spice` is the same
netlist with the four extracted varactor lines replaced by two `sg13_hv_svaricap`
instances, which ngspice can bind to the PDK model.

<a name="pex_results"></a>
<a name="pex_perf"></a>
### 9.2 Performance - Published vs This Revision

One block changed. In the loop filter, a shunt capacitor was added on the charge-pump
output, C1 grew from 16 to 24 units and R2 doubled. That is worth 26.5 dB of reference
spur while holding the loop bandwidth and phase margin essentially at the published
values. The charge pump is unchanged from the fabricated design: a revision that
rescaled its output devices for better DC matching was explored and reverted, because
measured against this filter it was worth under 1 dB ([§3.1](#specs_achieved),
[`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md) §3).

The published-versus-current numbers are given in [§3.1](#specs_achieved) and are not
repeated here. Two figures belong to this section alone: the filter gives 21.2 dB of
extra rejection at 10 MHz, and the carrier moves from 2.439852 to 2.448000 GHz.

The two columns assumed different K<sub>VCO</sub>, the paper 120 MHz/V, which had never
been measured. Loop bandwidth scales linearly with K<sub>VCO</sub>, so
[`analysis/loop/compare_designs.py`](analysis/loop/compare_designs.py) re-measures both
filters as real netlists under **one** ngspice AC sweep at the **measured**
K<sub>VCO</sub> = 130.8 MHz/V:

| Design | f<sub>c</sub> | PM | vs published |
|---|---:|---:|---|
| published, SMACD 2026 | 214.4 kHz | 59.3° | reference |
| **this revision** | **195.6 kHz** | **59.3°** | **f<sub>c</sub> −8.7 %, PM +0.1°** |

Run the same script with `--kvco 120`, the paper's own assumption, and the published
filter returns 198.7 kHz / 59.4° against the paper's stated 199.7 kHz / 60.0°, so the
measurement chain reproduces the published numbers.

**Note 1.** That row moves with the modulator, not with the loop. Both columns run rev-1, a
first-order modulator driving the 240/248 dual-modulus divider, so the comparison is
like for like and the fractional spur is essentially unchanged, −17.7 against
−16.5 dBc. The
rev-3 divider is built and selectable
([`xschem/dsm/src/README_cosim.md`](xschem/dsm/src/README_cosim.md)) - as compiled it is a
dithered 12-bit MASH **1-1** (`ORDER(2)`), not 1-1-1 - but it has never been through
place-and-route, so no gate netlist of it exists and the top level cannot be LVS-checked
while it is selected. It has been run in the full loop and it makes this row worse rather
than better; see [§9.5](#pex_spur), which also explains why both figures being the
`frac = 256` channel matters.

**Note 2.** That row is the simulated device-noise budget, not the paper's estimator.
[`analysis/loop/pll_phase_noise.py`](analysis/loop/pll_phase_noise.py) takes filter and
charge-pump noise from ngspice `.noise` on the actual netlists and combines them through
the loop transfer functions, putting L(1 MHz) at **−98.5 dBc/Hz** with the paper's
−100 dBc/Hz VCO anchor or **−107.3 dBc/Hz** with a −123.6 dBc/Hz one, the spread being
the VCO term, which ngspice cannot simulate and which
[`vco_leeson.py`](analysis/loop/vco_leeson.py) bounds from the measured tank. The full
derivation, with every transfer function and one offset worked by hand, is
[`docs/phase_noise_calculation.md`](docs/phase_noise_calculation.md). The
published column says *not computed* because the paper reported a different quantity: a
level read off the spectrum of CLK\_OUT's timing error
([`plot_pn_comparison.py`](xschem/top-pll/plots/plot_pn_comparison.py), Figure 15a).
An ngspice transient integrates no device noise, so that spectrum is a line spectrum of
deterministic content and its absolute level depends on FFT bin width - the same raw
gives −86.3 dBc/Hz at 100 kHz with 12 kHz bins and −74.4 dBc/Hz with 24 kHz bins
([`analysis/loop/binwidth_test.py`](analysis/loop/binwidth_test.py)). §9.4 keeps the
like-for-like version of that comparison, with the same caution attached. Full method:
[§9.4.0](#pn_method).

Measured from a 100 µs closed-loop transient with
[`xschem/top-pll/plots/plot_pll_results.py`](xschem/top-pll/plots/plot_pll_results.py),
settled window only. Reproduce with:

```bash
python3 analysis/loop/verify_netlists.py     # I_CP, matching, f_c, PM - 3 s
python3 analysis/loop/compare_designs.py     # the three-way table above
python3 analysis/loop/vco_leeson.py          # VCO L(1 MHz) bound from the tank
cd xschem/top-pll/plots
python plot_pll_results.py ../../../simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw
```

Full detail, including the regressions this revision introduces, is in
[`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md).
| Total power consumption | **12.73 mW** |
| Die area | **907 µm × 670 µm (≈ 0.608 mm²)** |

The die area is measured from the current `gds/LC_VCO_FPLL.gds` (bounding box of all layers); the paper
reports 930 µm × 666 µm (≈ 0.619 mm², Table I and Fig. 5a caption), close to this
measurement, the small difference being fill cells and GDS revision rather than a
different floorplan. The output-frequency and K<sub>VCO</sub> rows are the paper's
figures. The extracted LC-VCO,
simulated on its own, covers 2.3255 - 2.4256 GHz with K<sub>VCO</sub> ≈ 106 MHz/V over
0.4 - 1.2 V; see [§9.8](#pex_vco).

<a name="pex_lock"></a>
### 9.3 Lock Behaviour

<center><img src="./images/results/pll_vctrl_transient.png" width="1000"></center>
<p align="center"><em>Figure 14: Control voltage over the full 100 µs closed-loop run (schematic level, this revision) - overshoot, lock at 13.25 µs, and a flat settled line at 0.839 V. The periodic disturbance seen in the published run is absent</em></p>

The loop locks at 13.25 µs and settles at V<sub>CTRL</sub> = 0.839 V, giving an output of
2.448000 GHz, exactly 244.8 × 10 MHz, as a locked type-II loop must. The figure is quoted
over the settled window only; averaging in the acquisition tail gives 2.448019 GHz.
[`docs/RESULTS_PRELAYOUT.md`](docs/RESULTS_PRELAYOUT.md) has the window-by-window
measurement and the −0.63 ns static phase offset that the charge-pump mismatch produces.
The published run settled at 0.780 V and locked in about 8 µs.

The periodic disturbance of the published run is gone, and this is measured rather than
assumed. That run showed a slip every 25.5 µs: with the control word used then, the
first-order modulator's
limit cycle repeated over 255 reference periods, placing a 39.2 kHz tone **inside** the
loop bandwidth, which the loop tracked as a periodic phase slip. Selecting a control word
whose limit cycle repeats every 5 reference periods moves that tone to 2 MHz, outside the
loop bandwidth. [`analysis/loop/vctrl_ripple.py`](analysis/loop/vctrl_ripple.py) reads the
residual ripple straight off V<sub>CTRL</sub> over the settled 80-100 µs window:

| V<sub>CTRL</sub> ripple, 80-100 µs | published run | this revision |
|---|---:|---:|
| mean level | 0.780 V | 0.839 V |
| 10 MHz reference | 1.626 mV → −39.5 dBc | **0.070 mV → −66.8 dBc** |
| 2 MHz fractional | 0.001 mV → −87.4 dBc | 4.437 mV → −16.8 dBc |
| below 500 kHz | 0.083 mV @ 50 kHz → −19.3 dBc | **0.148 mV @ 350 kHz → −31.2 dBc** |
| drift over the window | −0.64 mV | −1.34 mV |

Three results follow from it. The reference ripple is down 27 dB, which is the loop
filter doing its job. The close-in content moved out of the loop bandwidth, from 50 kHz
to 350 kHz, and dropped 12 dB, which is the slip fix holding. The ripple that remains is
almost entirely the 2 MHz fractional tone, which is the first-order modulator's own limit
cycle rather than a loop-filter failure; the published design had the same tone one
octave up. See [§9.5](#pex_spur).

This ripple reading is also an independent check on the reference spur: a ripple of
V<sub>pk</sub> at f<sub>m</sub> produces sidebands at
20·log<sub>10</sub>(K<sub>VCO</sub>·V<sub>pk</sub> / 2f<sub>m</sub>). It gives −67.6 dBc
here against −66.7 dBc read from the output spectrum, and −39.5 dBc for the published run
against the paper's −40.2 dBc: two different signals and two different methods, agreeing
inside 1.4 dB. The figure to quote is about −67 dBc, not either one to the decimal.

<a name="pex_pn"></a>
### 9.4 Phase Noise

<a name="pn_method"></a>
#### 9.4.0 How phase noise is calculated here

Four different quantities in this repository have at some point been called "phase
noise". They are not the same quantity, and only three of them should be quoted.

| # | Quantity | Produced by | Safe to quote? | Current value |
|---|---|---|---|---|
| 1 | Continuum of the timing-error spectrum | [`plot_pll_results.py`](xschem/top-pll/plots/plot_pll_results.py) | **No** - moves with FFT bin width | −124.9 dBc/Hz at 1 MHz |
| 2 | Discrete tone levels | the same script's `tones()` | **Yes** - resolution independent | −16.5 dBc at 2 MHz, −66.7 dBc at 10 MHz |
| 3 | Computed device-noise budget | [`pll_phase_noise.py`](analysis/loop/pll_phase_noise.py) | **Yes**, with its VCO anchor stated | −107.3 dBc/Hz at 1 MHz |
| 4 | Leeson bound on the VCO term | [`vco_leeson.py`](analysis/loop/vco_leeson.py) | **Yes**, as a bound | −119.5 to −125.5 dBc/Hz at 1 MHz |

**Quantity 1: why the transient spectrum is not phase noise.** The chain is: find the settled
window from the data, take CLK_OUT's rising-edge times, convert to timing error, then
to phase φ = 2π·f<sub>0</sub>·TIE, then a Welch PSD, then `L = 10·log10(S/2)`. The method
is the one a phase-noise analyser uses, but an ngspice `.tran` integrates no device noise
at all. What is spectrumed is therefore a line spectrum of deterministic ΔΣ content
sitting on a leakage floor, and the level between the tones is total deterministic power
divided among however many FFT bins were chosen.

The test is to change the bin width and see whether the answer moves. On the 100 µs run,
100 kHz reads −86.3 dBc/Hz with 12 kHz bins and −74.4 dBc/Hz with 24 kHz bins. A real
noise density cannot do that, and it is why the figure quoted for this design has ranged
over 17 dB across revisions: −100.8, −104.7, −109.0, −111.4, −114.6 and −117.9 dBc/Hz,
all from the same kind of file, differing only in window and estimator.

The paper's −100.8 dBc/Hz is one of these readings. It is not a measurement of this VCO's
noise, and this repository's −107.3 dBc/Hz is not an improvement on it; the two are
different quantities.

**Quantity 2: what the transient does give reliably.** Discrete tones, integrated over
±2 bins rather than read as a density. Those are resolution independent, and they are
where the real results are: the reference spur at −66.7 dBc and the ΔΣ fractional tone
at −16.5 dBc. Spur numbers in this repository are always this quantity.

**Quantity 3: the device-noise budget.** Simulate every source where it lives and push it
through its own transfer function:

| source | how it is obtained | transfer to output phase |
|---|---|---|
| filter resistors | ngspice `.noise` on the real filter - linear, so `.noise` is exactly valid | v<sub>n</sub>·2πK<sub>VCO</sub>/(s(1+T)) |
| charge pump | ngspice `.noise` at the settled operating point, scaled by duty t<sub>on</sub>/T<sub>REF</sub> | i<sub>n</sub>·F(s)·2πK<sub>VCO</sub>/(s(1+T)) |
| divider / reference | input-referred | φ<sub>in</sub>·N·T/(1+T) |
| **VCO** | **cannot be done in ngspice** | φ<sub>vco</sub>/(1+T) |

ngspice cannot do oscillator noise because `.noise` linearises about a DC operating
point, and an oscillator's DC point is an unstable equilibrium rather than its limit
cycle. The VCO term is therefore passed in by hand, and at 1 MHz it is 87 % of the total,
so the headline number is largely that assumption restated. The anchor must be quoted
with the result: at the paper's −100 dBc/Hz anchor the same budget gives −98.5 dBc/Hz,
and at −123.6 dBc/Hz it gives −107.3 dBc/Hz.

**Quantity 4: bounding the assumption.** The VCO term is not arbitrary; the tank it sits in is
measurable. Q = 16.91 and R<sub>p</sub> = 989 Ω from an AC sweep of the tank as netlisted,
0.7785 V differential amplitude and 595.6 µA tail current from the transient raw, giving
306.4 µW of tank power. Leeson then puts a **thermal floor of −128.5 dBc/Hz** on this
tank, and the usual F = 2 to 8 for a current-biased cross-coupled pair brackets it at
−119.5 to −125.5 dBc/Hz. The −123.6 dBc/Hz anchor needs F = 3.1 and is plausible; the
paper's −100.8 dBc/Hz would need F ≈ 700 and a FOM of −169 dBc/Hz, which no 130 nm
LC-VCO reports.

Which number to quote: spurs, quantity 2; loop phase noise, quantity 3 with its anchor;
VCO phase noise, quantity 4 as a bound. Never quantity 1.

<center><img src="./images/results/pll_phase_noise.png" width="1000"></center>
<p align="center"><em>Figure 15: Spectrum of the output timing error (closed-loop run at schematic level, settled 12.6 - 100 µs window of a 100 µs transient). The peaks at 2, 4, 6 MHz are discrete ΔΣ tones. The level between them is <strong>not</strong> a noise floor - see the bin-width table below - so the −124.9 dBc/Hz marker at 1 MHz is an artefact of this FFT's bin width, not a phase-noise figure</em></p>

<center><img src="./images/results/phase_noise_published_vs_current.png" width="1000"></center>
<p align="center"><em>Figure 15a: The published run and this revision, both put through the same script - one settled-window finder, one edge extractor, one Welch estimator, pinned axes. This is the only like-for-like phase-noise comparison in this repository</em></p>

Produced by [`plot_pn_comparison.py`](xschem/top-pll/plots/plot_pn_comparison.py) from
[`tb_LC_VCO_FPLL_100u.raw`](simulations/) and
`tb_LC_VCO_FPLL_100u_v1pump_5thLF.raw`, at 14.3 and 12.1 kHz bins:

| | published (SMACD 2026) | this revision |
|---|---:|---:|
| carrier | 2.439852 GHz | 2.448000 GHz |
| settled V<sub>CTRL</sub> | 0.77947 V | 0.83870 V |
| L(1 MHz), same estimator | −95.4 dBc/Hz | **−124.9 dBc/Hz** |
| strongest tone | **+6.8 dBc at 0.114 MHz** | −16.5 dBc at 2.005 MHz |
| next three | +1.9 at 0.200, 0.0 at 0.271, −2.3 at 0.357 MHz | −26.3 at 0.399, −29.2 at 0.326, −30.3 at 3.999 MHz |

The published run's four strongest tones are in-band and at or above 0 dBc. The paper
reports its worst fractional spur as −17.7 dBc at 5 MHz, which is the out-of-band tone.
The in-band ones, which the loop passes with the full N ≈ 244 gain, are some 24 dB larger
and were not reported. This is the same mechanism
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md) predicts for any
channel whose dither tone lands inside the loop bandwidth, now confirmed directly from
the published rawfile rather than from a behavioural model. Moving that content out to
2 MHz is the single largest change between the two columns.

The same script reports the published run's lock at 77.77 µs against the ≈ 8 µs quoted
in the paper. This is not a contradiction: the script declares lock on a 2 % settling
criterion, and the published run slips every 25.5 µs ([§9.3](#pex_lock)), so the
criterion is not met until the slips stop. It is a different definition rather than a
different circuit, and the paper's figure is not disputed here.

ngspice has no closed-loop PLL phase-noise analysis, so phase noise is derived by
post-processing a long transient. The spectrum is taken from the settled portion only, since including the acquisition
transient corrupts it. The reference open-source work this is compared against uses the
same method, so the comparison is like-for-like.

This is not a true phase-noise simulation. An ngspice transient integrates no device
noise sources, so the spectrum contains deterministic modulation, namely ΔΣ tones,
reference feedthrough and supply ripple, and not thermal or flicker noise. The measured
cycle-to-cycle period jitter over the settled window is 0.09 ps rms, which confirms it:
there is no random jitter in the run. Treat L(f) here as an upper bound on the
deterministic contribution, not as a predicted phase-noise floor.

There is no noise floor in this transient to read, which analysing one run over one
window at four FFT bin widths settles. Real noise power does not move with bin width,
whereas a tone misreported as noise climbs about 3 dB per halving. Current revision,
30-100 µs:

| offset | 114.3 kHz bin | 57.1 kHz | 28.6 kHz | 14.3 kHz | spread |
|---:|---:|---:|---:|---:|---:|
| 10 kHz | −73.5 | −60.8 | −52.7 | −50.5 | **23.0 dB** |
| 100 kHz | −74.8 | −73.4 | −74.3 | −85.0 | 11.6 dB |
| 1 MHz | −107.0 | −108.3 | −105.2 | −101.4 | 6.9 dB |
| 2 MHz | −67.2 | −62.8 | −59.7 | −56.7 | 10.5 dB |

No offset holds still, and the published run's 300 kHz column spans 73 dB. The cause is
a property of the design: the divider is a first-order modulator at N = 244.8 = 1224/5,
so its quantisation error is periodic over 5 reference cycles and produces a line
spectrum, with tones at multiples of 2 MHz and no floor between them. The level away
from the tones is window leakage plus estimator variance, which is why the figures
quoted for this design span 17 dB. A dithered MASH would break the periodicity and create a real shaped floor. Revision 3
was run in the full loop to check exactly that: it does break the 5-cycle periodicity and
does produce a real floor, yet in-band phase error gets 17.9 dB worse, with TIE rms
rising from 15.43 to 120.51 ps. The cause is not the modulator, whose sequence is the
cleaner of the two, but the phase detector, whose gain rises 5.6 × near lock and so
retunes the loop to PM = 11.4° when the modulator presents smaller phase errors. See
[§9.5](#pex_spur).

Reproduce with `python3 analysis/loop/binwidth_test.py`.

What is measurable from the transient is the discrete spurs, which are
resolution-independent: the 2 MHz fractional tone at −16.5 dBc and the 10 MHz reference
spur at −66.7 dBc ([§9.5](#pex_spur)).

For an actual noise level, [`analysis/loop/pll_phase_noise.py`](analysis/loop/pll_phase_noise.py)
computes the budget from ngspice `.noise` on the real netlists. The VCO's own noise is the
single assumed input, so the budget has to be quoted with its VCO anchor. The script
takes it as `--lvco`, and the answer moves with it:

| offset | `--lvco -100` (paper's anchor, the default) | `--lvco -123.6` (a good VCO) |
|---|---:|---:|
| 1 kHz | −81.1 | −81.1 |
| 100 kHz | −84.0 | −89.3 |
| 1 MHz | −98.5 | **−107.3** |

```bash
python3 analysis/loop/pll_phase_noise.py                 # -100 anchor
python3 analysis/loop/pll_phase_noise.py --lvco -123.6   # -123.6 anchor
```

Two conclusions hold at either anchor, because they do not depend on the VCO at all. At
1 kHz the charge pump's flicker noise sets the floor at −81.1 dBc/Hz (40.9 pA/√Hz,
multiplied by N² because it enters at the loop input). If the VCO is good, the filter
resistors become the limit, at 76 % of the noise power at 100 kHz, which is R5's 134 kΩ
on the control line. Closing the VCO term needs ISF extraction or a PSS/pnoise tool. Full
detail in [`docs/RESULTS_PRELAYOUT.md`](docs/RESULTS_PRELAYOUT.md) §5.

The 1 MHz figure is sensitive to the analysis window, because too short a window makes the
FFT bins wider than the offset being read. Two independent formulations - integrating the
period-jitter spectrum, and reading the time-interval-error spectrum directly - converge
once the bins are narrow enough:

| window | bin width | period-jitter route | direct route | gap |
|---|---:|---:|---:|---:|
| 55 - 75 µs | 400 kHz | −104.7 dBc/Hz | −99.0 dBc/Hz | 5.7 dB |
| 40 - 90 µs | 160 kHz | −110.6 dBc/Hz | −110.6 dBc/Hz | 0.0 dB |
| 20 - 100 µs | 100 kHz | −110.6 dBc/Hz | −110.5 dBc/Hz | 0.1 dB |

The top row, −104.7 dBc/Hz, is a resolution artefact of a 20 µs window.

This convergence study is superseded by the bin-width measurement above. Two
formulations agreeing with each other does not establish that either is measuring noise:
both read the same leakage, so they converge on the same artefact. The −111 dBc/Hz
figure should not be quoted as a phase-noise floor.

<a name="pex_spur"></a>
### 9.5 Reference Spur

<center><img src="./images/results/pll_reference_spur.png" width="1000"></center>
<p align="center"><em>Figure 16: Settled output spectrum of the current revision. The reference spur at f<sub>out</sub> ± 10 MHz is −66.7 dBc; the larger peaks at 2 and 4 MHz are ΔΣ fractional tones</em></p>

At −66.7 dBc the reference spur meets the −60 dBc target, improved from the −40.2 dBc
reported in the paper. It is no longer the dominant spur. Measured over the settled
window, the strongest discrete tones at the output are:

| offset | level | origin |
|---:|---:|---|
| 2.0054 MHz | **−16.5 dBc** | ΔΣ limit cycle, f<sub>REF</sub>/5 |
| 0.3987 MHz | −26.3 dBc | loop-bandwidth edge |
| 0.3262 MHz | −29.2 dBc | loop-bandwidth edge |
| 3.9988 MHz | −30.3 dBc | 2nd harmonic of the limit cycle |
| 0.4712 MHz | −32.9 dBc | loop-bandwidth edge |
| 9.9909 MHz | −66.7 dBc | reference spur |

Measured over the settled window of
[`tb_LC_VCO_FPLL_100u_v1pump_5thLF.raw`](simulations/) and recorded in
[`analysis/loop/RESULTS_100u_rev2.txt`](analysis/loop/RESULTS_100u_rev2.txt), which is
also what wrote the three figures on this page.

The 2 MHz tone is the direct consequence of the control word chosen to stop the periodic
slips described in [§9.3](#pex_lock). A first-order modulator driving a dual-modulus
240/248 divider has a limit cycle whose period is 255/gcd(·,255) reference cycles. The
previous word gave a 255-cycle period - a 39.2 kHz tone inside the 137 kHz loop bandwidth,
which the loop tracked. The present word gives a 5-cycle period, moving the tone to 2 MHz.
That is outside the loop bandwidth, so the loop no longer tracks it and the control line
is flat, but 2 MHz is only about 15 times the loop bandwidth, so the filter attenuates it
by a limited amount and it survives at −16.5 dBc. The published design had the same
problem one octave up (−17.7 dBc at 5 MHz), so this is neither a regression nor a fix.

Removing it needs a modulator that spreads the limit cycle into a shaped noise floor
instead of concentrating it in one tone. The MASH 1-1 in
[`xschem/dsm/src/mash111.v`](xschem/dsm/src/mash111.v), selectable by the `ORDER`
parameter, is the obvious candidate. Measured in the full loop it is a 17.9 dB
regression rather than a fix, with a matched pump or without one.

| measured over 80 - 100 us | rev 1 (shipped) | rev 3 | rev 3 + matched pump |
|---|---:|---:|---:|
| worst output bin | −16.5 dBc at 2.000 MHz | **+1.1 dBc at 0.500 MHz** | **+1.3 dBc at 0.500 MHz** |
| bin near 2 MHz | −16.5 dBc | −25.5 dBc | −25.7 dBc |
| TIE rms | 15.43 ps | 118.49 ps | 120.51 ps |
| reference spur | −66.7 dBc | −66.7 dBc | −66.7 dBc |

The 2 MHz tone does drop about 9 dB, as intended, and the energy reappears at
250 - 500 kHz. That is not the divider's own spectrum but the loop peaking, a
distinction that took a direct measurement of the phase detector to settle; see the
mechanism below. Full record in
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md) result 7.

The charge pump was then eliminated as a cause. The same 100 us run was repeated with
the revised, current-matched pump devices restored, on the hypothesis that −10.9 %
mismatch was intermodulating the modulator's shaped noise down to baseband. It moved the
worst bin by +0.2 dB, in the wrong direction, and left the reference spur unchanged. Pump
matching is not the lever here.

Two cautions apply to the rev-3 columns. First, revision 3 is dithered, so what it
produces is a noise floor rather than a line, and a floor's apparent dBc level falls 3 dB
every time the analysis window doubles. The −16.5 dBc of revision 1 is a genuine
resolution-independent tone, the +1.1 and +1.3 dBc figures are 50 kHz-bin floor readings,
and the two are not the same kind of number. The comparison to use is TIE rms, which is
window-independent, at 15.43 ps against 120.51 ps, a factor of 7.81 or 17.9 dB, and it
agrees with the dBc columns. Second, the compiled object is `ORDER(2)`, which injects the
dither into accumulator 2 where the cancellation network shapes it only to first order;
the `0.0279 rad / 1.8 ps` figure that `dsm_and_freq_divider.v` quotes as "as built"
belongs to the `ORDER(3)` accumulator-3 configuration, which has never been simulated in
closed loop.

The mechanism was established by characterising the phase detector directly.
`analysis/fracspur/pfd_curve.py` sweeps the real `PHASE_FREQ_DET` and `CHARGE_PUMP`
subcircuits over ±3 ns of input phase error and integrates the charge delivered per
reference cycle, 35 points. The result (`pfd_curve.csv`) is a strongly compressive
characteristic rather than a dead zone:

| | |
|---|---:|
| lock point, where Q = 0 | **+179.8 ps** |
| small-signal gain there | **286.0 µA** = 5.60 × nominal |
| asymptotic gain at ±3 ns | 49.2 µA = 0.96 × nominal |
| gain variation across the range | **5.8 ×** |

The asymptotic value recovers the independently measured I<sub>CP</sub> = 51.08 µA to
4 %, which validates the sweep. The cause is already recorded at
`analysis/loop/verify_netlists.py:41` - a fixed switching charge of 0.23 pC up and
0.07 pC down that dominates I<sub>CP</sub>·t<sub>on</sub> at small phase errors.

This accounts for revision 3. Its modulus sequence is cleaner than revision 1's
(standard deviation 1.45 against 3.92 VCO cycles), so it presents smaller phase errors to
the detector, which puts it in the high-gain region. Fitting the gain that reproduces
each measured TIE gives 72 µA for revision 1 and 318 µA for revision 3, a factor of 4.4.
At 318 µA the loop runs at f<sub>c</sub> = 751 kHz with PM = 11.4°. The 250 - 500 kHz
"floor" is that peaking, and the 72.21 µs lock time against revision 1's 13.25 µs is the
same effect in the time domain.

Re-tuned to the same operating point the two are nearly equal, and revision 3 is still
the worse: at f<sub>c</sub> = 200 kHz and PM = 58.9°, TIE is 11.34 ps for revision 1
against 12.62 ps for revision 3. Revision 3 is therefore not the answer even after
re-tuning, and the next step is not `ORDER = 3`.

A design rule follows. Because the detector gain varies 5.8 × with phase error, any
change to the modulator retunes the loop. I<sub>CP</sub> must be rescaled whenever the
modulator changes, or f<sub>c</sub> and PM move without the filter being touched.

The filter was checked last and is also exhausted: re-proportioning its five components
under f<sub>c</sub> = 200 kHz and PM ≥ 58°, over 2400 candidates swept in ngspice, is
worth 0.6 dB; see
[`analysis/fracspur/FILTER_FINAL.md`](analysis/fracspur/FILTER_FINAL.md). At fixed
f<sub>c</sub> and PM the fractional tone of a fixed-order loop is an invariant. The
remaining levers all need silicon that does not exist: an active 2 MHz notch (~13 dB), or
a higher reference frequency (about 22.7 dB for 10 to 20 MHz). Full record in
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md) result 8.

Every spur figure on this page is one channel, and it is the benign one. All the levels
above, and the −17.7 and −16.5 dBc quoted in [§3.1](#specs_achieved), are
`frac = 256`, where N alternates 240/248 on every reference cycle so the dither tone
sits at f<sub>REF</sub>/2, well outside the loop. A behavioural sweep across channels
([`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md); 65536 reference
cycles per channel, modulators reimplemented with the same integer arithmetic as the
RTL) gives the worst tone per channel as:

| configuration | worst channel |
|---|---:|
| v1 modulator + as-built filter - **what was fabricated** | **+15.0 dBc** |
| v1 modulator + revised filter | +15.2 dBc |
| MASH 1-1-1 + as-built filter | −22.1 dBc |
| MASH 1-1-1 + revised filter | **−30.1 dBc** |

The first two rows differ by 0.2 dB: no loop filter fixes this.
A first-order modulator driving a step-8 dual-modulus divider moves the feedback edge by
up to 8 VCO periods per decision, and on every `frac` except 256 the resulting tones
land *inside* the loop bandwidth, where they are passed with the full N ≈ 244 gain. At
`frac = 299` the peak phase deviation reaches 1.6 rad, above which the narrowband-FM
formula understates the spur - so those levels are approximate, but the conclusion is
not: as fabricated, the part is a usable fractional-N synthesiser at one channel only.
A fix needs the step-2 phase-switching divider with MASH 1-1-1, which has never been
through place-and-route, so no gate netlist of it exists.

The original 10 MHz figure was dominated by a single defect: the loop filter had no
capacitor on the charge-pump output. Only R1+C1 and R2+C2 hung off that node, so nothing
absorbed the pump's current pulses and VCP swung 83 mV above VDD and 55 mV below ground
every reference cycle, pushing the current sources out of saturation. Adding an 8-unit
shunt capacitor there, with C1 raised to 24 units and R2 doubled to hold the phase
margin, gives 21.2 dB more rejection at 10 MHz and keeps VCP inside both rails. The
charge-pump up/down mismatch was never the limiting mechanism, which the controlled
experiment confirms: reverting the pump from +0.36 % back to the fabricated −10.92 %,
with this filter and nothing else changed, moves the reference spur by under 1 dB
([`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md) §3). The loop pulses the pump
for about 1 ns, where its fixed switching-charge asymmetry dominates the I·t signal
charge, so DC matching barely reaches the output.

<a name="pex_summary"></a>
### 9.5a Combined Results

<center><img src="./images/results/results_summary_collage.png" width="1000"></center>
<p align="center"><em>Figure 16a: Phase noise, reference spur, and LC-VCO tuning (pre- vs post-layout) side by side, for a single at-a-glance view of §9.4, §9.5 and §9.8</em></p>

Panels (a) and (b) are two views of the same settled window: (a) plots it as if it were
a noise density, (b) as discrete tone levels. Panel (b) is the one to read. The 1 MHz
marker in (a) sits in the dip just before the 2 MHz ΔΣ tone, and that dip is window
leakage between two tones rather than a floor, which is why that marker moves with bin
width and must not be quoted as phase noise ([§9.4](#pex_pn)). Rebuild this figure with
[`make_collage.py`](xschem/top-pll/plots/make_collage.py) after re-running the plotting
script. For the tuning panel: the post-layout curve needs V<sub>CTRL</sub> ≈ 0.99 V to
reach 2.40 GHz, which lands almost exactly on the K<sub>VCO</sub> curve's peak (≈126 MHz/V), not the
≈106 MHz/V mean quoted in §9.8 over the full 0.4-1.2 V sweep. Pre-layout, the same
2.40 GHz needs only V<sub>CTRL</sub> ≈ 0.39 V, on the curve's shallow lower slope
(≈61 MHz/V). Post-layout the loop is therefore roughly twice as sensitive in MHz/V at
its actual operating point as the pre-layout design assumed, which affects loop-filter
phase margin and not only tuning range.

<a name="pex_cmp"></a>
### 9.6 Comparison with Published Work

| PLL Architecture | VCO | Process | Frequency (GHz) | Phase Noise (dBc/Hz) | Power (mW) | Area (mm²) |
|------------------|-----|---------|-----------------|----------------------|------------|------------|
| Integer-N PLL | Ring-Oscillator | 130 nm | 2.4 | −167.88 (@1 MHz) | 11.63 | 0.0495 |
| Integer-N PLL | CMOS LC VCO | 180 nm | 2.4 | −119 (@1 MHz) | 8 | 0.96 |
| CMOS LC-PLL | CMOS LC VCO | 65 nm | 10.3 | −95.12 (@1 MHz) | 6.8 | - |
| Fractional-N PLL | Multi-Core VCO | 130 nm | 0.125-8.4 | −152.9 (@10 MHz) | - | - |
| Fractional-N Oversampling PLL | CMOS LC VCO | 65 nm | 2.4 | −217.8 (FOM) | 4.97 | 0.58 |
| **Our Design [Fractional-N PLL]** | **CMOS LC VCO** | **130 nm** | **2.4** | **−100.8 (@1 MHz)** (1) | **12.73** | **0.619** |

Most entries are published silicon; this work is post-layout simulation. The
contribution is not a phase-noise record but the demonstration that an LC tank with a
real, EM-characterised on-chip inductor can be built in a fully open-source flow.

**Note 1.** This column is not like-for-like, and the −100.8 dBc/Hz should not be read as
a measured noise floor. Every other row is a device-noise figure from silicon or from a
PSS/pnoise simulator. Ours is a level read off a transient's timing-error spectrum, which
[§9.4](#pex_pn) shows to be bin-width dependent. The comparable quantities for this
design are the resolution-independent spurs (−66.7 dBc reference, −16.5 dBc at 2 MHz) and
the computed device-noise budget (−98.5 to −107.3 dBc/Hz at 1 MHz depending on the VCO
anchor). Closing this properly needs ISF extraction or `vacask` PSS+pnoise.

**Future work.** Reference-spur suppression via charge-pump current matching and loop
filter optimisation; higher-order ΔΣ modulators and fast-locking techniques to reduce
fractional spurs and settling time.

<a name="pex_blocks"></a>
### 9.7 Block-Level Pre- vs Post-Layout Comparison

Each block was simulated twice with the same testbench and stimulus: **pre-layout** on the
schematic netlist and **post-layout** on the layout-extracted netlist (the Magic RC extraction
archived in [`pex/`](pex/), and for the digital divider the layout-extracted netlist of the OpenLane
run). Conditions: V<sub>DD</sub> = 1.2 V, 27 °C, typical corner, ngspice. Each testbench is an xschem
schematic (`tb_<BLOCK>.sch` and `tb_<BLOCK>_PEX.sch`) whose waveform viewer shows the same
signals as its ngspice popup plots.

Both sides were re-run from scratch on the decks as they now stand, pre-layout in
[`analysis/blocks_final/`](analysis/blocks_final/) and post-layout in
[`analysis/blocks_post/`](analysis/blocks_post/). Rows marked (1) were not re-run and
carry their original 2026-09 values. Rows marked (2) compare the pre-revision
third-order loop filter on both sides, because that is the filter in the drawn layout;
see the note below the table.

| Block | Metric | Pre-layout | Post-layout | Difference |
|-------|--------|-----------:|------------:|-----------:|
| Bandgap reference | V<sub>BGR</sub> at 27 °C | 602.352 mV | 603.355 mV | +1.00 mV (+0.17 %) |
| | Supply current | 182.934 µA | 182.805 µA | −0.129 µA (−0.07 %) |
| Phase-frequency detector | `UP` average | 0.916218 V | 0.901994 V | −14.2 mV (−1.55 %) |
| | `DN` average | 0.039745 V | 0.053296 V | +13.6 mV (+34.1 %) |
| | `UP` second rising edge | 3.174 ns | 3.302 ns | +4.0 % |
| | `DN` second rising edge | 12.896 ns | 12.938 ns | +0.3 % |
| | Supply current | 20.007 µA | 24.428 µA | **+4.42 µA (+22.1 %)** |
| Charge pump + loop filter | `CTRL` peak | 1.12354 V | 1.12451 V | +0.97 mV |
| | `CTRL` minimum | 4.019 mV | 5.333 mV | +1.31 mV |
| | `VCP` peak | 1.20868 V | 1.20811 V | −0.57 mV |
| | Supply current | 104.752 µA | 104.584 µA | −0.168 µA (−0.16 %) |
| PFD + charge pump + loop filter (`PFD_CP_LF`) (2) | `VCTRL` at 6 µs | 406.348 mV | 401.348 mV | −5.00 mV (−1.23 %) |
| | `VCTRL` peak | 442.989 mV | 431.936 mV | −11.05 mV (−2.49 %) |
| | Integrating slope, 1-6 µs | 46.285 mV/µs | 44.888 mV/µs | **−3.02 %** |
| | Supply current | 110.461 µA | 111.057 µA | +0.60 µA (+0.54 %) |
| LC-VCO (with the EM-extracted inductor) | Spectral peak | 2.437439 GHz | **2.377439 GHz** | **−60.0 MHz (−2.46 %)** |
| | Peak level | −2.724 dB | −3.464 dB | −0.740 dB |
| | Output swing (`OUTp`) (1) | 0.769 V<sub>pp</sub> | 0.749 V<sub>pp</sub> | −2.6 % |
| | Supply power (1) | 0.93 mW | 1.00 mW | +8.6 % |
| ΔΣ modulator + divider (2.4 GHz, 1.2 V clock) | Output period (division ratio) | 103.3350 ns (248.0020) | 103.3350 ns (248.0020) | **0 ps** |
| | Output latency, first edge | 78.7220 ns | 79.4711 ns | **+749 ps** |
| | Duty cycle | 49.9655 % | 49.9562 % | −0.0093 pt |
| | At the shipped channel, N = 244.8: per-period divide sequence | 248/240 pattern | identical | **< 1e-3 per period** |
| | At the shipped channel: output latency | n/a | n/a | **+745.1 ps, spread 0.5 ps** |

The charge-pump and loop-filter rows moved from the values this table used to carry
(`CTRL` peak 1.176 V, supply 102.5 µA) because `simulations/tb_CP_LF.spice` was
re-netlisted onto the as-fabricated pump and the fifth-order filter, so both columns now
describe a different filter from the one measured in September. The pre- and post-layout
sides are consistent with each other; neither is comparable with the older numbers.

The post-layout charge-pump row is also the re-run on a **corrected extraction**: the
archived netlist had gone stale against a later layout change and still carried a
pump NMOS at the superseded 35.5 µm size. See
[`analysis/blocks_post/RESULTS.md`](analysis/blocks_post/RESULTS.md). The correction
moved the result by under 0.5 mV.

The VCO's full post-layout tuning curve, the margin against the carrier and the measured tank parasitic are in [§9.8](#pex_vco), which is where that comparison belongs; only the single-point spectral peak is quoted here.

The LC-VCO rows are quoted at the deck's own operating point rather than at
V<sub>ctrl</sub> = 0.6 V as before, which is why the absolute frequencies differ from
the older table. The −60 MHz shift is unchanged, and it was cross-checked by
re-extracting the core with Magic 8.3.685: the fresh netlist has 700 parasitic
resistors against the archived 1526, and lands on the identical frequency.

**Note 2.** The `PFD_CP_LF` rows use the old filter on both sides by design. The
extracted GDS carries the pre-revision third-order loop filter, while the current
integrated netlist carries the revised fifth-order one. Comparing those directly
would change the filter and the parasitics in one step and credit the whole difference
to parasitics, which is the error that produced the retracted "matching is worth roughly
10 dB" claim. The pre-layout side is therefore composed from git commit
`9de86e7`, the last netlist whose filter matched the drawn layout, by
[`scripts/mk_pfdcplf_pre.py`](scripts/mk_pfdcplf_pre.py), which verifies six device
signatures against [`spice/PFD_CP_LF.spice`](spice/PFD_CP_LF.spice) and writes nothing
if any fails. The revised filter has never been laid out at composite level, so it
cannot be extracted - it does not fit the die (see §8).

The divider's shipped-channel rows report a sequence match rather than an average. A
fractional-N divider only averages to 244.8 over a full modulator cycle of fifteen
output periods, and the post-layout run spans nine, so N = 244.800000 is not measured
post-layout. What is measured is that the per-period divide sequence is identical to
the pre-layout run to about four parts per million, which implies the same average.
The pre-layout run does span a full cycle and gives 244.800039, +0.16 ppm from target.

The blocks agree within a few percent wherever the quantity is a level or a frequency.
The larger percentages, the `DN` average and the PFD supply current, are differences of a
few tens of millivolts or microamps on small signals. The `DN` average in particular reads +34.1 % only
because its baseline is small: converted to a pulse width, `UP` and `DN` each widen by about
113 ps and the net phase error moves 5.6 ps, or 0.28 %; see result 11 in
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md). The 2.5 % lower VCO frequency is the expected effect of
the added interconnect capacitance; the inductor is the EM model in both runs (the extraction
covers the rest of the VCO only, see §9.1 and §9.8).

**DSM testbench.** The divider runs at the PLL's own condition: a 2.4 GHz, 1.2 V input clock
(what the VCO delivers) with the reset, enable and serial-load stimulus of `stimuli_test.cir`,
a 10 ps step and a 250 ns window. Pre-layout uses the compiled behavioural divider
(`dsm_and_freq_divider.so`); post-layout uses the Magic RC extraction of the placed-and-routed layout
(2852 devices, 3073 parasitic resistors, 4169 parasitic capacitors), so the comparison is
extracted silicon against the ideal model. Both divide by 248. The block was extracted on
later than the others - until then the deck named `tb_DSM_N_FREQ_DIV_PEX` included the bare OpenLane
gate netlist and carried no parasitics at all; it is kept for continuity, and
`tb_DSM_N_FREQ_DIV_POST` is the parasitic run. The paper
testbench's original 10 MHz, 1.8 V clock works pre-layout (first edge at 5.709 µs) but makes
the transistor-level netlist abort at about 15 µs, so it is not used post-layout.

Testbenches: `tb_BGR`, `tb_PHASE_FREQ_DET`, `tb_CP_LF`, `tb_DSM_N_FREQ_DIV` and `LC_VCO_tb`
(pre-layout) and the matching `*_PEX` testbenches, including `LC_VCO_PEX_tb` (post-layout), in
[`xschem/`](xschem/), with their netlists in [`simulations/`](simulations/).
The full closed-loop PLL is not simulated on the transistor-level extracted netlist: at 10 ps
steps it runs at roughly 4 ns of simulated time per minute on the machine used here, so 40 µs
would take weeks.

<a name="pex_vco"></a>
### 9.8 LC-VCO Tuning: Pre- vs Post-Layout

The LC-VCO alone was swept over V<sub>CTRL</sub> = 0 - 1.2 V in 0.1 V steps at V<sub>DD</sub> = 1.2 V,
V<sub>BGR</sub> = 0.6 V, 27 °C, typical corner (10 ps step, frequency from 20 oscillation cycles
after start-up). Pre-layout is the schematic netlist; post-layout is the Magic RC
extraction of `LC_VCO_NOIND` with the EM-extracted 4 nH inductor across `OUTp`/`OUTn` (§9.1). In
a noise-free simulation the oscillator can stay at its unstable equilibrium, so a small initial
voltage on `OUTp` starts the oscillation.

| Metric | Pre-layout | Post-layout |
|--------|-----------:|------------:|
| f<sub>osc</sub> at V<sub>CTRL</sub> = 0 V | 2.3840 GHz | 2.3255 GHz |
| f<sub>osc</sub> at V<sub>CTRL</sub> = 0.6 V | 2.4160 GHz | 2.3556 GHz |
| f<sub>osc</sub> at V<sub>CTRL</sub> = 1.2 V | 2.4906 GHz | 2.4256 GHz |
| Tuning range (of centre frequency) | 4.4 % | 4.2 % |
| V<sub>CTRL</sub> for 2.40 GHz | 0.39 V | 0.99 V |
| V<sub>CTRL</sub> for 2.48 GHz | 1.12 V | not reached |
| Peak K<sub>VCO</sub> (near 1.0 V) | 134 MHz/V | 126 MHz/V |
| Mean K<sub>VCO</sub>, 0.4 - 1.2 V | 112 MHz/V | 106 MHz/V |
| Mean K<sub>VCO</sub>, 0.7 - 1.2 V | 129 MHz/V | 121 MHz/V |
| VCO core power | 0.93 mW | 1.00 mW |
| Tank swing at `OUTp` | 0.75 - 0.80 V<sub>pp</sub> | 0.74 - 0.77 V<sub>pp</sub> |

<center><img src="./images/results/vco_tuning_pre_vs_post.png" width="900"></center>
<p align="center"><em>Figure 17: LC-VCO frequency and K<sub>VCO</sub> against V<sub>CTRL</sub>, pre- and post-layout; the shaded band is 2.40 - 2.48 GHz</em></p>

K<sub>VCO</sub> is not constant: it rises from about 30 MHz/V at 0 V to a peak near 1.0 V. The
paper's ≈ 120 MHz/V corresponds to the mean slope over the operating region (0.4 - 1.2 V:
112 MHz/V pre-layout, 106 MHz/V post-layout; 0.7 - 1.2 V: 129 and 121 MHz/V). The pre-layout
sweep reproduces the paper's tuning curve - 2.40 GHz at 0.39 V and 2.48 GHz at 1.12 V, against
0.40 V and 1.10 V from the paper's points.

The layout parasitics lower the frequency by about 2.5 % (≈ 60 MHz) at
every control voltage. With V<sub>CTRL</sub> limited to 1.2 V the extracted VCO reaches 2.4256 GHz, so it
cannot cover the top of the 2.40 - 2.48 GHz band, and the higher division ratios of the
240 - 248 range are out of reach. This revision keeps the layout as taped out. A frequency
recovery would need about 5 % less tank capacitance, which is a schematic and layout
change and is left to a later revision.

The sweep above was repeated on both netlists with the same integration method (`gear`),
the same startup condition and one extraction defect corrected: Magic had dropped
`wfeed=10.0e-6` from the MIM tank capacitor, so the model silently used its 2 µm
default. Results agree with the table above to about 1 MHz, and sharpen two points:

- The tank parasitic is +56 fF and constant to 0.5 fF across all five bias points, where
  it had been an estimate inferred from 1/√C scaling. A single fixed capacitance
  reproduces every point, which is what interconnect should look like and is evidence
  that the shift is physical rather than numerical.
- The shortfall against the loop's carrier is −21.7 MHz. The extracted VCO reaches
  2.4263 GHz at the 1.210 V rail against the 2.448019 GHz the locked loop needs, where
  the pre-layout design clears it by +43.8 MHz. Reaching the carrier post-layout would
  take V<sub>CTRL</sub> = 1.405 V, which does not exist on a 1.2 V supply.

This is a block measurement. The closed-loop PLL has never been simulated on the
extracted netlist, so a prediction that the loop would not lock is inference from a block
result rather than a result in itself. Method, the three deck defects found and fixed,
and the agreement with the archived decks are in
[`analysis/blocks_post/RESULTS.md`](analysis/blocks_post/RESULTS.md).

Data and plots: [`vco_tuning_pre.csv`](xschem/top-pll/simulations/vco_tuning_pre.csv),
[`vco_tuning_post.csv`](xschem/top-pll/simulations/vco_tuning_post.csv) and
[`plots/`](xschem/top-pll/plots/) (`vco_tuning_pre.png`, `vco_tuning_post.png`,
`vco_tuning_pre_vs_post.png`, drawn with `plot_vco_paper.py`).

[Return to top](#toc)

---

<a name="tapeout"></a>
## 10. UNIC-CASS Tapeout

The design is submitted through the **UNIC-CASS** programme, which fabricates user
designs on a shared shuttle using the IHP open-source PDK. The design is integrated into
the [unic-cass-wrapper](https://github.com/unic-cass/unic-cass-wrapper), a lightweight
chip integration template that provides the pad ring and chip-level interface.

### GPIO Configuration

<center><img src="./images/chip/unic-cass-mock-tapeout-pinlist.png" width="1000"></center>
<p align="center"><em>Figure 18: Shuttle GPIO assignment</em></p>

### Layout Integration

<center><img src="./images/chip/unic-cass-mock-tapeout.png" width="1000"></center>
<p align="center"><em>Figure 19: Integration of user projects into the shuttle</em></p>

### Final Chip

Team 1 integrates three analog designs behind one pad ring, in the
[unic-cass-2025-analog-team1](https://github.com/manuel-monge/unic-cass-2025-analog-team1)
repository. The PLL is taken from its own repository at commit `bc5ef31`, together with the
XPCAM and the multiplier. The final top cell is `MPC0388`: the `team1` integration, the seal
ring and the density fill, on a 2000 µm × 2000 µm die.

| Block | Position on the die (µm) | Source |
|-------|--------------------------|--------|
| `LC_VCO_FPLL` (this PLL, rotated 90°) | x 697 - 1363, y 754 - 1659 | [avishkaherath/LC_VCO_FPLL](https://github.com/avishkaherath/LC_VCO_FPLL) |
| `TOP_XPCAM` | x 1435 - 1618, y 612 - 724 | [EstebanJGC/IHP__CMP9794](https://github.com/EstebanJGC/IHP__CMP9794) |
| `multiplier_top` | x 448 - 622, y 1107 - 1386 | [LohanAtapattu/Unic_Cass_IHP](https://github.com/LohanAtapattu/Unic_Cass_IHP) |

The integration repository reports DRC and LVS clean for the three integrated top cells and
for the chip-level integration before fill. DRC and LVS were not re-run for the copy kept
here. The PLL inside the chip is the layout of this repository: compared layer by layer with
[`gds/LC_VCO_FPLL.gds`](gds/LC_VCO_FPLL.gds), 69 of the 71 layers are identical and the other
two differ by 22.8 µm² of Metal1 and a full-cell marker on layer 189/0.

The screenshots below were taken in KLayout in editor mode with the SG13G2 technology. The
density fill cells were removed from a temporary copy so that the circuit is visible; the
delivered GDS is unchanged.

<center><img src="./images/chip/final-chip-layout.png" width="1000"></center>
<p align="center"><em>Figure 20: Final chip <code>MPC0388</code> in KLayout - 2000 µm × 2000 µm, PLL and its on-chip inductor at the centre, pad ring around it</em></p>

<center><img src="./images/chip/Final_chip_uniccass.png" width="1000"></center>
<p align="center"><em>Figure 21: Final chip - top-level schematic, top-level layout with the on-chip inductor, cross-reference, and the top-level LVS run (netlists match)</em></p>

The wrapper mandates a fixed 17-in / 17-out pad interface, which is why this PLL loads
its division ratio over a 3-wire serial interface rather than nine parallel pins.

A 2.4 GHz output through a general-purpose digital pad is the weak point of this
arrangement, because pad and bond-wire parasitics dominate at that frequency. Bench
measurement should use a divided-down output or on-wafer probing.

The final chip is in [`UNIC-CASS-2025/final-chip/`](UNIC-CASS-2025/final-chip/) (GDS and
top-level schematics, with a README on provenance and verification status); the mock-tapeout
data is in [`UNIC-CASS-2025/mock-tapeout/`](UNIC-CASS-2025/mock-tapeout/). The wrapper flow is
documented in [`docs/UNIC-CASS-WRAPPER.md`](docs/UNIC-CASS-WRAPPER.md), which is the
upstream wrapper README kept verbatim for reference - it describes the wrapper, not this
design.

[Return to top](#toc)

---

<a name="repo"></a>
## 11. Repository Structure

**Design source.** These are the files to edit; everything downstream is rebuilt from
them.

| Path | Contents |
|------|----------|
| [`xschem/`](xschem/) | Schematics and symbols, grouped by block; the authority for every netlist below |
| [`gds/`](gds/) | Layouts, drawn in KLayout - `LC_VCO_FPLL.gds` (top) and `blocks/` |
| [`em/`](em/) | Open-source inductor EM flow: GDS → OpenEMS → SPICE model |
| [`model/`](model/) | Analytical sizing notebooks, gm/I<sub>D</sub> lookup tables, Qucs-S models |
| [`analysis/`](analysis/) | Post-processing and measurement scripts; the numbers quoted in this README come from here. Block results are in [`blocks_final/`](analysis/blocks_final/) (pre-layout) and [`blocks_post/`](analysis/blocks_post/) (post-layout); loop and spur studies in [`loop/`](analysis/loop/) and [`fracspur/`](analysis/fracspur/) |
| [`docs/`](docs/) | Documentation: [`RESULTS_PRELAYOUT.md`](docs/RESULTS_PRELAYOUT.md), [`REPRODUCING.md`](docs/REPRODUCING.md), [`measurement_methods.md`](docs/measurement_methods.md), [`phase_noise_calculation.md`](docs/phase_noise_calculation.md), [`Targets.md`](docs/Targets.md), and the figure-export scripts |
| [`scripts/`](scripts/), [`Makefile`](Makefile) | Environment check ([`check_env.sh`](scripts/check_env.sh)), the extracted-netlist fix-up [`make_pex_sim.py`](scripts/make_pex_sim.py), the markdown [`linkcheck.py`](scripts/linkcheck.py), and the one-word wrappers for the whole flow |

**Generated output.** Do not hand-edit; regenerate from the source above instead.

| Path | Produced by |
|------|-------------|
| [`spice/`](spice/) | Xschem, **LVS mode**. The golden netlists `lvs/` compares layouts against. Change the schematic, re-netlist, commit the result |
| [`simulations/`](simulations/) | Xschem, **simulation mode**, plus the hand-written simulation decks that drive them |
| [`drc/`](drc/), [`lvs/`](lvs/), [`pex/`](pex/) | KLayout and Magic. One archived run per cell; the logs, rather than this README, are the source of truth |
| [`images/schematics/`](images/schematics/), [`images/layouts/`](images/layouts/) | `make schematics` / `make layouts`. Rendered straight from `xschem/` and `gds/` |

**Reference and delivery.**

| Path | Contents |
|------|----------|
| [`archive/hfss/`](archive/hfss/) | Ansys HFSS characterisation of the inductor, kept for cross-reference against `em/` |
| [`UNIC-CASS-2025/`](UNIC-CASS-2025/) | Mock-tapeout wrapper data and the final-chip submission as fabricated |
| [`images/`](images/) | Photographs, chip renders and presentation figures |
| `paper_submission/` | Manuscripts and figure sources (kept locally, not in this repository) |

Build output is not tracked at all: LibreLane `runs/`, Verilator `obj_dir/`, `*.so`,
`*.raw`, `*.vcd` and KLayout `backups/` are all gitignored, which is why
[`make cosim-v1`](#quickstart) is needed once per clone.

**Windows users:** clone with `git clone -c core.longpaths=true ...`. Some archived
paths approach the 260-character limit, and checkout otherwise fails partway.

[Return to top](#toc)

---

<a name="paper"></a>
## 12. Publication

Published in the **2026 22nd International Conference on Synthesis, Modeling, Analysis
and Simulation Methods, and Applications to Circuits Design (SMACD)**, Dresden, Germany,
29 June - 2 July 2026.

> M. Thiriloganathan *et al.*, "**A 2.4 GHz LC-VCO Fractional-N Phase Locked Loop
> Open-Source Design in 130-nm BiCMOS**," *2026 22nd International Conference on Synthesis,
> Modeling, Analysis and Simulation Methods, and Applications to Circuits Design (SMACD)*,
> Dresden, Germany, 2026, pp. 1-4, doi: 10.1109/SMACD70206.2026.11647761.

Paper: [IEEE Xplore, document 11647761](https://ieeexplore.ieee.org/document/11647761).
DOI: [10.1109/SMACD70206.2026.11647761](https://doi.org/10.1109/SMACD70206.2026.11647761).

To cite this repository, cite the paper. The same metadata is in
[`CITATION.cff`](CITATION.cff), so GitHub's "Cite this repository" button produces this
entry. Both are IEEE's own citation export for the paper, reproduced verbatim.

```bibtex
@INPROCEEDINGS{11647761,
  author={Thiriloganathan, Manimohan and Ranasinghe, Shenal and Herath, Avishka and
          Rameshkumar, Rajinthan and Marasinghe, Hansa and Viduranga, Anjana and
          Leelarathne, Gayangana and Wickremasinghe, Kithmin},
  booktitle={2026 22nd International Conference on Synthesis, Modeling, Analysis and Simulation Methods, and Applications to Circuits Design (SMACD)},
  title={A 2.4 GHz LC-VCO Fractional-N Phase Locked Loop Open-Source Design in 130-nm BiCMOS},
  year={2026},
  volume={},
  number={},
  pages={1-4},
  keywords={Phase locked loops;Design methodology;Voltage-controlled oscillators;Inductors;Modeling;Printing;Spirals;Simulation;Frequency;Layout;Fractional-N PLL;2.4 GHz LC-VCO;Spiral inductor;RFIC design;Open-source;OpenEMS;IHP SG13G2},
  doi={10.1109/SMACD70206.2026.11647761}
}
```

<center><img src="./images/paper/smacd_paper.png" width="800"></center>
<p align="center"><em>Figure 22: SMACD 2026 paper</em></p>

<center><img src="./images/paper/SMACD_2026_conference_presentation.jpg" width="800"></center>
<p align="center"><em>Presenting the paper at SMACD 2026, Dresden</em></p>

Manuscripts and figure sources are held separately and are not part of this repository.

### In the news

<center><img src="./images/paper/ENTC_News.png" width="800"></center>
<p align="center"><em>Figure 23: Coverage by the Department of Electronic and Telecommunication Engineering, University of Moratuwa</em></p>

[Return to top](#toc)

---

<a name="ref"></a>
## 13. References

Built with the [IIC-OSIC-TOOLS](https://github.com/iic-jku/IIC-OSIC-TOOLS) open-source IC design container:

H. Pretl and G. Zachl, "GitHub repository of the IIC-OSIC-TOOLS," 2022.
[https://github.com/iic-jku/IIC-OSIC-TOOLS](https://github.com/iic-jku/IIC-OSIC-TOOLS)

```bibtex
@software{Pretl_IIC-OSIC-TOOLS_2022,
  author = {Pretl, Harald and Zachl, Georg},
  title = {{GitHub repository of the IIC-OSIC-TOOLS}},
  year = {2022},
  url = {https://github.com/iic-jku/IIC-OSIC-TOOLS}
}
```

The following open-source PLL designs were referred to during development:

- Our past IHP openMPW submission (30 MHz Fractional-N PLL) - [TO_July2025](https://github.com/avishkaherath/TO_July2025/blob/main/30_MHz_Fractional_N_PLL/doc/source/designdata.rst)
- The 2025 IHP tapeout PLL - [cmos-pll-ihp-sg13g2](https://github.com/SkillSurf/cmos-pll-ihp-sg13g2)
- tt08-tiny-pll - [https://github.com/LegumeEmittingDiode/tt08-tiny-pll](https://github.com/LegumeEmittingDiode/tt08-tiny-pll)
- Razavi papers

Cited in the paper:

1. N. F. Assaify *et al.*, "A ring-oscillator-based 2.4 GHz integer-N PLL design in skywater 130nm open-source technology," in *ISPACS*, 2025.
2. B. Razavi, "Education of chip designers at a large scale: A proposal," *IEEE Solid-State Circuits Mag.*, 2024.
3. K. Herman *et al.*, "On the versatility of the IHP BiCMOS open source and manufacturable PDK," *IEEE Solid-State Circuits Mag.*, vol. 16, no. 2, pp. 30-38, 2024.
4. D. Liao *et al.*, "A 2.4-GHz 16-phase sub-sampling fractional-N PLL with robust soft loop switching," *IEEE J. Solid-State Circuits*, 2018.
5. G. Z. Gomez *et al.*, "Bluetooth low energy (BLE) radio design trends and considerations," *Electronics*, 2021.
6. B. Razavi, *RF Microelectronics*. Pearson, 2011.
7. S. S. Mohan *et al.*, "Simple accurate expressions for planar spiral inductances," *IEEE J. Solid-State Circuits*, 1999.
8. T. Liebig *et al.*, "openEMS - a free and open source equivalent-circuit (EC) FDTD simulation platform," *Int. J. Numer. Model.*, 2013.
9. F. Zhang *et al.*, "Design optimization and modeling of on-chip RF inductors in CMOS," in *IEEE MWSCAS*, 2009.
10. D. Ham and A. Hajimiri, "Concepts and methods in optimization of integrated LC VCOs," *IEEE J. Solid-State Circuits*, 2001.
11. J. Jo *et al.*, "Low phase-noise, 2.4 and 5.8 GHz dual-band frequency synthesizer with Class-C VCO and bias-controlled charge pump," *Electronics*, 2022.
12. J. S. Gaggatur *et al.*, "A digitally programmable 9.1-11.2 GHz CMOS LC-PLL with integrated power management for X-Band FMCW radar systems," in *IEEE SPACE*, 2025.
13. H. Shi *et al.*, "An ultra-wideband 125-MHz-to-8.4-GHz fractional-N PLL featuring an isolated multi-core VCO and an active-feedback doubler," *IEEE Microw. Wireless Technol. Lett.*, 2026.
14. J. Qiu *et al.*, "A 32-kHz-reference 2.4-GHz Fractional-N oversampling PLL with 200-kHz loop bandwidth," *IEEE J. Solid-State Circuits*, 2021.


---

<a name="license"></a>

## 14. License

Licensed under the Apache License, Version 2.0; see [`LICENSE`](LICENSE). A copy is
available at <http://www.apache.org/licenses/LICENSE-2.0>.

Apache-2.0 matches the licence of the IHP SG13G2 PDK this design is built on, so the
design files, scripts and documentation here can be reused and redistributed without a
licence-compatibility question.

Third-party content included in this repository keeps its own terms:

| Path | Content | Terms |
|---|---|---|
| `archive/hfss/` | Ansys HFSS project, exported netlists and result CSVs, kept for cross-reference | Result data is the authors'; the exports were produced with a proprietary tool and the two `*IHP*XML*` stackup files are PDK-derived |
| `UNIC-CASS-2025/` | Mock-tapeout wrapper and final-chip submission data | Vendored from [unic-cass](https://github.com/unic-cass); upstream terms apply |
| `xschem/sg13g2_stdcells/`, `em/stackup/` | PDK-derived symbols and stackup definition | IHP SG13G2 PDK, Apache-2.0 |

Unless stated otherwise in a file's own header, everything else is Apache-2.0.

[Return to top](#toc)

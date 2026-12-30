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
    - [Specifications not fully signed off](#specs_open)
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
9. [Results](#pex)
    - [Parasitic Extraction (RC) with Magic](#pex_flow)
    - [Performance: published vs current](#pex_results)
    - [Lock Behaviour](#pex_lock)
    - [Phase Noise](#pex_pn)
    - [Reference Spur](#pex_spur)
    - [Combined Results](#pex_summary)
    - [Comparison with Published Work](#pex_cmp)
    - [Block-Level Verification](#pex_blocks)
    - [LC-VCO Tuning Curve](#pex_vco)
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
- **Passive loop filter** integrates that charge into the control voltage `VCTRL` and
  suppresses reference-rate ripple. It is third order as fabricated and fifth order in
  this revision ([§4.4](#lf)).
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
current column is pre-layout (schematic level), because the layout has not been
re-extracted since the loop filter changed. Where a row is technological or geometric and
nothing in this revision touches it, the current column reads "unchanged".

The current column is the as-fabricated charge pump with the fifth-order loop filter, as
netlisted into
[`simulations/LC_VCO_FPLL_tb.spice`](simulations/LC_VCO_FPLL_tb.spice). The fabricated
chip therefore differs from it in the loop filter alone, which is third order on
silicon; see [§8](#pv) for the revision state of each file.

The up/down mismatch row differs between the columns although the pump does not. It is
device-for-device the fabricated one in both, so -5.8 % and -10.92 % describe the same
circuit measured at different output voltages: mismatch in this pump is a strong function
of V<sub>CP</sub>, sweeping from +1.9 % at 0.3 V to -12.2 % at 0.9 V
([`analysis/cp_matching/FINDINGS.md`](analysis/cp_matching/FINDINGS.md)). The published
figure is quoted at 0.6 V, the current one at the settled V<sub>CTRL</sub> = 0.8387 V
where this loop actually sits. The same effect explains I<sub>CP</sub>, 50.2 against
51.08 µA.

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
| Loop filter order | 3rd (2 capacitors) | 5th (4 capacitors) |
| **Loop bandwidth** | 199.7 kHz | **195.6 kHz** |
| **Phase margin** | 60.0° | **59.3°** (47.4° worst of 21 corners) |
| **Reference spur (10 MHz)** | −40.2 dBc | **−66.7 dBc** |
| **Worst fractional spur** (1) | −17.7 dBc at 5 MHz | −16.5 dBc at 2 MHz |
| **PLL phase noise, L(1 MHz)** (2) | −100.8 dBc/Hz | −107.2 dBc/Hz |
| **VCO phase noise, L(1 MHz)** (2) | not reported | **−120.6 dBc/Hz** |
| Lock time | ≈ 8 µs | 13.25 µs |
| Total DC power | 12.73 mW | unchanged |
| Die area | 930 µm × 666 µm ≈ 0.619 mm² | 907 µm × 670 µm = 0.608 mm² (measured) |
| Varactor capacitance swing (3) | 70 - 200 fF | 177.7 - 281.8 fF |
| VCO start-up (4) | "reliable startup near 0.7 V" | holds to V<sub>BGR</sub> = 0.757 V |

<a name="specs_corners"></a>
### Corner coverage

Every Current row above is the **typical** corner.

**Loop stability over all five process corners × three RC corners**, 21 combinations
([`analysis/loop/corners_asbuilt.py`](analysis/loop/corners_asbuilt.py), small-signal,
K<sub>VCO</sub> held at the measured 130.8 MHz/V). The symmetric corners carry the
temperature that makes them worst; the two skew corners have no single worst
temperature, so each is run at both ends. Range is across the three RC corners:

| MOS / temp | I<sub>CP</sub> | mismatch | f<sub>c</sub> | PM (bcs → wcs) |
|---|---:|---:|---:|---:|
| ss, −40 °C | 45.45 µA | −12.45 % | 158.8 - 188.9 kHz | 64.7° → 56.4° |
| **tt, +27 °C** | **51.07 µA** | **−10.87 %** | **178.5 - 210.3 kHz** | **63.6° → 53.6°** |
| ff, +125 °C | 50.63 µA | −10.22 % | 180.1 - 211.7 kHz | 63.2° → 52.9° |
| sf, −40 °C | 53.04 µA | −11.75 % | 183.4 - 215.7 kHz | 63.4° → 53.2° |
| sf, +125 °C | 38.24 µA | −11.03 % | 138.7 - 165.9 kHz | 65.3° → 58.5° |
| fs, −40 °C | 68.02 µA | −10.77 % | 230.3 - 264.9 kHz | 60.3° → **47.4°** |
| fs, +125 °C | 45.86 µA | −10.54 % | 164.3 - 194.5 kHz | 64.2° → 55.0° |

The tt row reads 51.07 µA / −10.87 % where [§3.1](#specs_achieved) above quotes
51.08 µA / −10.92 % for the same operating point. Both are archived outputs of the
same V<sub>CP</sub> = 0.8387 V DC sweep on the same pump, from two scripts that do not
set up identically: `corners_asbuilt.py` loads `cornerMOSlv` and `cornerRES` and lifts
the subcircuit verbatim, while `verify_netlists.py` also loads `cornerMOShv` and
`cornerCAP` and passes the netlist through `blocknetlist.py`. They agree to 0.01 µA and
0.05 points, which is corroboration rather than disagreement; neither is rounded to
match the other.

**Worst of 21: 47.4° at fs / −40 °C / wcs. None below 45°.** The binding corner is a
skew one, six degrees below anything the earlier tt/ss/ff-only sweep saw: `fs` makes
the NMOS fast against a slow PMOS, which raises I<sub>CP</sub> to 68.0 µA and pushes
f<sub>c</sub> out to 264.9 kHz, where worst-case RC has already started eating margin.
Charge-pump mismatch stays between −10.22 % and −12.45 % across all seven, so it is
weakly corner-dependent and strongly V<sub>CP</sub>-dependent, as
[§3.1](#specs_achieved) describes. Full table in
[`analysis/loop/CORNERS_5PROCESS.txt`](analysis/loop/CORNERS_5PROCESS.txt).

**VCO tuning range by corner** ([`analysis/loop/kvco_corners.py`](analysis/loop/kvco_corners.py))
is the binding limit. Frequency reachable with V<sub>CTRL</sub> at the 1.2 V rail,
against the 2.448019 GHz carrier the locked loop needs:

| corner | reachable | margin |
|---|---:|---:|
| typ | 2.4918 GHz | **+43.8 MHz** |
| slow, -40 °C | 2.4326 GHz | -15.4 MHz |
| slow, 27 °C | 2.4282 GHz | -19.8 MHz |
| cap_wcs, 27 °C | 2.4129 GHz | **-35.1 MHz** |

A negative margin means the VCO cannot reach the carrier with V<sub>CTRL</sub> pinned at
the supply, so the loop cannot lock. Worst-case capacitance alone causes it, at 27 °C
with nominal transistors and resistors, so this is a capacitance limit rather than a
cold-corner effect; a full 100 µs transient at that corner confirms it directly. Full
record in
[`analysis/loop/CORNER_TUNING_RANGE.md`](analysis/loop/CORNER_TUNING_RANGE.md).

These are process corners. Random device mismatch is a separate axis, covered by the
200-sample Monte Carlo in [§3.2](#specs_open).

Notes on the rows where the two columns are not directly comparable:

**Note 1.** Both spur figures are the `frac = 256` channel, the benign one - its tone
lands at f<sub>REF</sub>/2, outside the loop. Across all channels the fabricated
divider's worst case is **+15.0 dBc**, set by the first-order modulator and the step-8
divider, not by the filter.
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md).

**Note 2.** The two phase-noise rows are different quantities. The Current PLL row is the
simulated device-noise budget: ngspice `.noise` on the real charge-pump and loop-filter
netlists, combined through the loop transfer functions, with the VCO term supplied by the
VACASK measurement. The paper's -100.8 dBc/Hz was read off a transient's timing-error
spectrum, which moves with FFT bin width and is therefore not quoted here. The Current
VCO row is a genuine device-noise measurement from VACASK transient noise.
[§9.4](#pex_pn), [`analysis/pn/vacask/FINDINGS.md`](analysis/pn/vacask/FINDINGS.md).

**Note 3.** The Current figure is the *differential* capacitance the varactor pair
presents to the tank at 2.44 GHz. The paper reports the same quantity, so the
disagreement is real: the measured pair falls 104.1 fF where the measured frequency swing
needs 93.3 fF. The published range looks like the varicap's intrinsic C-V without the
fixed tank parasitics in parallel.

**Note 4.** The paper says sizes "ensure enough transconductance for reliable startup
near 0.7 V" without naming the node, so this is not like-for-like. Current measures the
quantity that governs start-up: excess transconductance over tank loss, 2.66x at the
nominal 0.6 V bias, reaching unity at V<sub>BGR</sub> = 0.757 V. Both figures are at the
typical corner and the nominal 1.20 V supply; the sweep covers bias, not supply or
process. Reproduce with `make startup`
([`simulations/startup_margin.csv`](simulations/startup_margin.csv)).

The reference spur meets its -60 dBc target. The fractional spur does not, and remains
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
### 3.2 Specifications not fully signed off

Every row is a target or a checklist item from [`docs/Targets.md`](docs/Targets.md),
except the loop-gain and Monte Carlo rows, which that document does not list but a
reader will look for. Each row says what evidence exists and what is still missing:

| Specification | Status |
|---------------|--------|
| Lock time (< 100 µs, target 40 µs) | Measured on the pre-layout schematic-level closed-loop run (§9.3): frequency-locked within ±1000 ppm from 7.6 µs, phase settled from 11 µs, and 13.25 µs by the settled-window criterion [§9.3](#pex_lock) uses. All three are inside the target. No post-layout closed-loop lock-time measurement yet |
| VCO tuning range (2.1 - 2.7 GHz) | **Not met, and not close.** Measured 2.3840 - 2.4906 GHz, a 4.4 % range against the ~25 % that span implies. The target is a BT+Wi-Fi coverage figure; this design is a single-band 2.4 GHz demonstrator and the paper reports > 3.3 %, which it does meet. Closing the Targets.md figure needs a switched-capacitor bank, which this revision does not have |
| Phase noise, L(1 MHz) (< −115 dBc/Hz BT) | **Not met on the computed budget**: −107.2 dBc/Hz, 7.8 dB short of the BT target and 12.8 dB short of Wi-Fi. The 10 MHz target is met - the same budget gives −138.3 dBc/Hz against < −135. Dominated by the loop-filter resistors, 85 % of the noise power at 1 MHz, not by the VCO - see [§9.4](#pex_pn) |
| RMS phase jitter (< 2 ps BT) | **Not verified.** The 100 µs run gives 0.10 ps rms cycle-to-cycle period jitter and 198.41 ps absolute TIE, but neither is the quantity the target names - phase jitter integrated from 10 kHz to 10 MHz. That integral is not computed anywhere in this repository, and it cannot be taken from the transient, because an ngspice transient integrates no device noise ([§9.4](#pex_pn)). It would have to come from the device-noise budget |
| Loop bandwidth and phase margin | Design values from `model/calculations/PLL/`; no post-layout loop-gain measurement |
| PVT across TT/FF/SS/FS/SF | **Closed** for loop stability: all five process corners against three RC corners, 21 combinations (`analysis/loop/corners_asbuilt.py`), worst phase margin 47.4° at fs/−40 °C/wcs, none below 45°. Closed-loop transient and phase-noise runs remain typical-only, because one 100 µs integrated run takes about six hours |
| Monte Carlo yield (99 %) | **Closed for mismatch**: all six blocks, 200 samples each. The bandgap starts in 200 of 200, the VCO starts and lands in band in 200 of 200, the divider's full-rate flop divides by exactly 2 in 200 of 200, and no filter sample falls below 45° - including 200 samples run at the binding fs/−40 °C/wcs corner, where the worst is 47.31°. The charge pump has been run at three further process corners. Not covered: the LC-VCO has no completed corner-plus-mismatch run, and the PFD and divider are typical-corner only |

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
| Loop filter | Loop bandwidth | not reported | 195.63 kHz | 0.12 kHz |
| Loop filter | Phase margin | not reported | 59.33° | 0.02° |
| LC-VCO | Oscillation frequency | not reported | 2.43795 GHz | 0.68 MHz |
| LC-VCO | Tank swing at `OUTp` | not reported | 0.7783 V | 4.78 mV |
| PFD | UP pulse width (low) | not reported | 348.17 ps | 5.08 ps |
| PFD | DN pulse width (high) | not reported | 330.87 ps | 5.35 ps |
| PFD | UP − DN imbalance | not reported | 17.34 ps | 7.47 ps |
| ΔΣ divider | Full-rate divide ratio | not reported | 2.000000 | 1.5 × 10⁻⁶ |
| ΔΣ divider | Full-rate clock-to-Q | not reported | 161.25 ps | 2.49 ps |

Re-run from scratch against the PDK mismatch models, every published row lands
within a tenth of its original value. Script, per-sample CSV and full statistics are in
[`analysis/mismatch_mc/`](analysis/mismatch_mc/).

Four results beyond the reproduction:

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
- **Phase margin is a corner problem, not a mismatch problem.** Random
  mismatch on the loop filter moves it by ±0.02°, against the 18° span the
  process and RC corners cover (65.3° to 47.4°) — a factor of nearly a
  thousand. None of the 200 samples falls below 45°. The reason is area:
  mismatch σ carries 1/√(area), and this filter holds the largest passives in
  the design, C1 at 48 units of 48.34 × 48.34 µm and up to 1034.3 µm of rppd.
  The 47.4° worst corner therefore needs no mismatch guard band stacked on it.

- **The VCO starts in 200 of 200 samples, and all 200 land in band.**
  Frequency is 2.43795 GHz ± 0.68 MHz and the worst sample still swings
  765 mV, within 2 % of the mean. A cross-coupled oscillator that fails to
  start gives the loop nothing to lock to and, unlike the bandgap, has no
  start-up network to inspect, so this is the failure mode worth bounding.
  The total frequency span, 3.42 MHz, is 26 mV of equivalent control voltage
  at K<sub>VCO</sub> = 130.8 MHz/V — far inside the loop's authority.

Two further results close the gaps this section used to list:

- **The PFD's reset path is matched to 17 ps.** With the reference and divided
  edges aligned, the UP and DN pulses differ by 17.34 ± 7.47 ps. The mean is
  2.3× the spread, so the imbalance is structural rather than random — UP comes
  off `Q_N` through an extra inversion where DN comes off `Q`. The worst of 200
  samples is 0.138° of a 10 MHz period, or 1.96 fC per reference cycle against
  the pump's own −10.9 % DC mismatch. The detector is not where the spur budget
  goes.
- **The divider's full-rate flop divides by exactly 2 in 200 of 200 samples.**
  Mismatch moves its clock-to-Q delay (161.25 ± 2.49 ps, 3σ = ±7.47 ps, about
  1.8 % of the VCO period) but never its ratio. That flop is the block's timing
  bottleneck — everything downstream runs at f<sub>VCO</sub>/2 or slower.

Mismatch has also now been stacked on a process corner for the charge pump
(three corners) and for the loop filter at the binding fs/−40 °C/wcs corner,
where phase margin is 47.371 ± 0.030° and **none of 200 samples falls below
45°**. Still open: the LC-VCO has no completed corner-plus-mismatch run, and
the PFD and divider figures above are the typical corner at 27 °C.

One theme holds across every block measured: **systematic effects beat random
mismatch everywhere in this design** — by 12–22× in the charge pump, 2.3× in the
PFD, and roughly 1000× in the loop filter against the corner spread. No block
needs a mismatch guard band.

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
here, but measurement shows otherwise: the reference spur improved 26.5 dB from a
loop-filter change alone, with the pump untouched. The limiting mechanism was pump-output
compliance; see [§9.5](#pex_spur).

<a name="lf"></a>
### 4.4 Loop Filter (LF)

Passive, entirely on-chip. Two versions exist, and they are the one place where this
repository's schematics are ahead of the fabricated layout.

**As fabricated** ([`spice/LOOP_FILTER_v1.spice`](spice/LOOP_FILTER_v1.spice)), third
order — two capacitors:

| Element | Device | Size | Value |
|---------|--------|------|-------|
| `RR1`, `RR2` | `rppd` | W = 2 µm, L = 407.2 µm | 52.8 kΩ each |
| `CC1` | `cap_cmim` | 48.34 µm × 48.34 µm, m = 16 | Integrating capacitor |
| `CC2` | `cap_cmim` | 18.63 µm × 18.63 µm, m = 4 | Ripple bypass |

**This revision** ([`spice/LOOP_FILTER.spice`](spice/LOOP_FILTER.spice)), fifth order —
four capacitors, `IN ─[R2]─ net2 ─[R5]─ OUT`:

| Element | Device | Size | Value |
|---------|--------|------|-------|
| `RR1` | `rppd` | W = 2 µm, L = 373.9 µm | 48.5 kΩ |
| `RR2` | `rppd` | W = 2 µm, L = 367.0 µm | 47.6 kΩ |
| `RR5` | `rppd` | W = 2 µm, L = 1034.3 µm | 134.1 kΩ |
| `CCP` | `cap_cmim` | 18.63 µm × 18.63 µm, m = 4 | Shunt on the pump output |
| `CC1` | `cap_cmim` | 48.34 µm × 48.34 µm, m = 48 | Integrating capacitor |
| `CC2` | `cap_cmim` | 18.63 µm × 18.63 µm, m = 2 | Ripple bypass |
| `CC3` | `cap_cmim` | 18.63 µm × 18.63 µm, m = 1 | Output pole |

`C1` gives the pole at the origin that makes the loop type-II (zero static phase error).
`R1` sets the stabilising zero that recovers phase margin. `R2`-`C2` add a pole well
above the loop bandwidth to attenuate reference-rate ripple without eating the margin
`R1` just bought back. The revision adds `C_p`, which is what fixed the reference spur
([§9.5](#pex_spur)), and `R5`-`C3`, which cost noise and area: `R5` is the largest single
noise source in the loop ([§9.4](#pex_pn)) and `C1` going from m = 16 to m = 48 is what
stopped the cell fitting its slot ([§8](#pv)).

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

<center><img src="./images/schematics/LC_VCO.png" width="1000"></center>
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
current. That buys startup margin — the tank's negative resistance is still satisfied up
to V<sub>BGR</sub> = 0.757 V, against the 0.6 V it is biased at ([§3.1](#specs_achieved)
note 4) — at the cost of extra tank parasitic capacitance.

`MM10`/`MM11` drive nothing. They exist so both tank nodes see the same capacitive load;
an asymmetric load would convert common-mode noise into phase noise.

**The tank:**

| Element | Device | Size | Value |
|---------|--------|------|-------|
| `x1` | `4nH_INDUCTOR` | see [§5](#inductor) | 4.0 nH, Q<sub>diff</sub> = 16.8 @ 2.45 GHz |
| `CC1` | `rfcmim` | 21.9 µm × 21.9 µm | Fixed tank capacitance |
| `CC2`, `CC3` | `sg13_hv_svaricap` | 9.74 µm / 0.8 µm, Nx = 7 | Tuning; measured 281.8 fF at 0 V to 177.7 fF at 1.2 V ([§6.2](#sim_var)) |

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

<center><img src="./images/schematics/LC_VCO_tb.png" width="800"></center>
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

The carrier frequency and the harmonic levels in this plot are meaningful; the level
between them is not, and phase noise must not be read off the skirts of Figure 5b. The
reason is in [§9.4](#pex_pn) and
[`docs/measurement_methods.md`](docs/measurement_methods.md) §5.

<a name="sim_var"></a>
### 6.2 Varactor Tuning Range

<center><img src="./images/vco/varactor_cv_measured_vs_published.png" width="1000"></center>
<p align="center"><em>Figure 6: Varactor capacitance versus control voltage -
measured on this netlist against the published figure.</em></p>

The two disagree, and the measurement supersedes the published figure.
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
the slope the loop sees; the curve here varies from about 30 MHz/V at 0 V to a peak near
1.0 V. The superseded figure is kept at
[`images/vco/VCO_v2_Kvco.png`](images/vco/VCO_v2_Kvco.png).

Two sweeps of this VCO appear in this README and they are not the same run. The table
below is [`measure_kvco.py`](analysis/loop/measure_kvco.py), which counts edges at each
bias and differentiates a cubic fit; [§9.8](#pex_vco) is
[`vco_tuning_pre.csv`](xschem/top-pll/simulations/vco_tuning_pre.csv), a coarser 0.1 V
sweep run with `gear` at 10 ps. The second reads about 17 MHz low in absolute frequency,
because gear integration damps a resonator and a coarse timestep does the same
([`docs/RESULTS_PRELAYOUT.md`](docs/RESULTS_PRELAYOUT.md) §7). K<sub>VCO</sub> is barely
affected — 134 MHz/V peak against 138.5 here — because each sweep uses one method
throughout, but the absolute frequencies are not interchangeable.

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

<center><img src="./images/schematics/LC_VCO_FPLL_tb_xschem_view.png" width="1000"></center>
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
archived runs below could not be mistaken for the new result. All nine blocks — the
table below without its top-level row — reproduce exactly: 0 DRC items each, eight LVS
matches, and `4nH_INDUCTOR` extraction-only by design. DRC took 7.5 min for the nine and
LVS 1.7 min.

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
This split is deliberate and is the current state of the design, not work in progress.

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
## 9. Results

Nominal conditions: V<sub>DD</sub> = 1.2 V, 27 °C, typical corner, f<sub>REF</sub> =
10 MHz, carrier 2.44 GHz.

Two versions are reported throughout, as in [§3.1](#specs_achieved): **published**, as
printed in the SMACD 2026 paper, and **current**, this repository's `main`. The published
figures are post-layout with parasitic extraction; the current ones are pre-layout,
because the layout has not been re-extracted since the loop filter changed. The
extraction flow itself is archived and documented in §9.1.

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

One block changed. In the loop filter, a 4-unit shunt capacitor `C_p` was added on the
charge-pump output, `C1` grew from 16 to 48 units, and the single series resistor was
split into `R2` = 47.6 kΩ and a new `R5` = 134.1 kΩ with `C3` on the output. That is
worth 26.5 dB of reference spur while holding the loop bandwidth and phase margin
essentially at the published values. The charge pump is device-for-device the fabricated
one.

The published-versus-current numbers are in [§3.1](#specs_achieved) and are not repeated
here. Two figures belong to this section alone: the filter gives 21.2 dB of extra
rejection at 10 MHz, and the carrier moves from 2.439852 to 2.448000 GHz.

The two columns assumed different K<sub>VCO</sub> - the paper 120 MHz/V, which had never
been measured. Loop bandwidth scales linearly with K<sub>VCO</sub>, so
[`analysis/loop/compare_designs.py`](analysis/loop/compare_designs.py) re-measures both
filters as real netlists under **one** ngspice AC sweep at the **measured**
K<sub>VCO</sub> = 130.8 MHz/V:

| Design | f<sub>c</sub> | PM | vs published |
|---|---:|---:|---|
| published, SMACD 2026 | 214.4 kHz | 59.3° | reference |
| **this revision** | **195.6 kHz** | **59.3°** | **f<sub>c</sub> -8.8 %, PM unchanged** |

Run the same script with `--kvco 120`, the paper's own assumption, and the published
filter returns 198.7 kHz / 59.4° against the paper's stated 199.7 kHz / 60.0°, so the
measurement chain reproduces the published numbers.

Die area is measured from `gds/LC_VCO_FPLL.gds` as 907 µm × 670 µm (0.608 mm²); the
paper reports 930 µm × 666 µm (0.619 mm²), the difference being fill cells and GDS
revision rather than a different floorplan.

Reproduce with:

```bash
python3 analysis/loop/verify_netlists.py     # I_CP, matching, f_c, PM - 3 s
python3 analysis/loop/compare_designs.py     # the table above
python3 analysis/loop/vco_leeson.py          # VCO L(1 MHz) bound from the tank
```

Full detail in [`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md).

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
| 10 MHz reference | 1.626 mV → −39.5 dBc | **0.064 mV → −67.6 dBc** |
| 2 MHz fractional | 0.001 mV → −87.4 dBc | 4.348 mV → −16.9 dBc |
| below 500 kHz | 0.083 mV @ 50 kHz → −19.3 dBc | **0.281 mV @ 350 kHz → −25.6 dBc** |
| drift over the window | −0.64 mV | −1.61 mV |
| peak-to-peak | 27.3 mV | 28.9 mV |

The reference ripple is down 28 dB, which is the loop filter doing its job. The close-in
content moved out of the loop bandwidth, from 50 kHz to 350 kHz, and its level dropped
6 dB, which is the slip fix holding. The 29 mV peak-to-peak that remains is almost
entirely the 2 MHz fractional tone, which is the first-order modulator's own limit cycle
rather than a loop-filter failure. See [§9.5](#pex_spur).

This ripple reading is also an independent check on the reference spur: a ripple of
V<sub>pk</sub> at f<sub>m</sub> produces sidebands at
20·log<sub>10</sub>(K<sub>VCO</sub>·V<sub>pk</sub> / 2f<sub>m</sub>). It gives −67.6 dBc
here against −66.7 dBc read from the output spectrum, and −39.5 dBc for the published run
against the paper's −40.2 dBc: two different signals and two different methods, agreeing
inside 1 dB. The two are known to differ by up to 1.4 dB on the same rawfile, so the
result is about −67 dBc rather than either figure to the decimal.

<a name="pex_pn"></a>
### 9.4 Phase Noise

ngspice has no closed-loop PLL phase-noise analysis, and an ngspice transient integrates
no device noise at all, so a level read off a transient's spectrum is not a noise
density: it is deterministic power divided among however many FFT bins were chosen, and
it moves with bin width. Three quantities in this repository are safe to quote and one
is not:

| Quantity | Produced by | Current value |
|---|---|---|
| Discrete tone levels - resolution independent | [`plot_pll_results.py`](xschem/top-pll/plots/plot_pll_results.py) `tones()` | -16.5 dBc at 2 MHz, -66.7 dBc at 10 MHz |
| Computed device-noise budget, with its VCO anchor stated | [`pll_phase_noise.py`](analysis/loop/pll_phase_noise.py) | **-107.2 dBc/Hz at 1 MHz** |
| Leeson bound on the VCO term | [`vco_leeson.py`](analysis/loop/vco_leeson.py) | -119.5 to -125.5 dBc/Hz at 1 MHz |
| Continuum of the timing-error spectrum — **not a valid quantity** | [`plot_pll_results.py`](xschem/top-pll/plots/plot_pll_results.py) | figures quoted across revisions span 17 dB; at one offset it moves 6.9 dB (1 MHz) to 23.0 dB (10 kHz) with FFT bin width alone |

The paper's -100.8 dBc/Hz is the last of these. This repository's -107.2 dBc/Hz is not
an improvement on it; the two are different quantities.

**The device-noise budget.** Each source is simulated where it lives and pushed through
its own transfer function: filter resistors and charge pump from ngspice `.noise` on the
real netlists, divider and reference input-referred. The VCO term cannot be done in
ngspice, because `.noise` linearises about a DC operating point and an oscillator's DC
point is an unstable equilibrium rather than its limit cycle. It is passed in by hand,
and at 1 MHz it is 87 % of the total, so the anchor must be quoted with the result:

| offset | `--lvco -100` (paper's anchor) | `--lvco -120.6` (measured, VACASK) |
|---|---:|---:|
| 1 kHz | -81.1 | -81.1 |
| 100 kHz | -84.0 | -89.3 |
| 1 MHz | -98.5 | **-107.2** |

The measured anchor inverts the budget. With the VCO assumed at -100 dBc/Hz it is 87 %
of the total at 1 MHz; with it measured at -120.6 the **filter resistors** are 85 %, and
the resistor in question is R5, the 134 kΩ the fifth-order revision put directly on the
control line. The inversion reaches down to 100 kHz as well: the filter resistors are
74 % of the noise power there at the measured anchor, where at the paper's -100 anchor
the VCO still dominates with 71 %. One conclusion survives either anchor, because it
does not involve the VCO at all: at 1 kHz the charge pump's flicker noise sets the floor
at -81.1 dBc/Hz (40.9 pA/√Hz, multiplied by N² because it enters at the loop input).

**Bounding the VCO anchor.** The tank is measurable: Q = 16.91 and R<sub>p</sub> = 989 Ω
from an AC sweep of the tank as netlisted, 0.7785 V differential amplitude and 595.6 µA
tail current, giving 306.4 µW of tank power. Leeson puts a **thermal floor of
-128.5 dBc/Hz** on this tank, and the usual F = 2 to 8 for a current-biased
cross-coupled pair brackets it at -119.5 to -125.5 dBc/Hz. The measured -120.6 dBc/Hz
sits inside that bracket and needs F = 6.3; the paper's -100.8 dBc/Hz would need
F ≈ 700, which no 130 nm LC-VCO reports.

```bash
python3 analysis/loop/pll_phase_noise.py --lvco -120.6
python3 analysis/loop/vco_leeson.py
```

Full derivation, with every transfer function and one offset worked by hand, in
[`docs/phase_noise_calculation.md`](docs/phase_noise_calculation.md).

<center><img src="./images/results/pll_phase_noise.png" width="1000"></center>
<p align="center"><em>Figure 15: Spectrum of the output timing error (settled 12.6 - 100 µs window of the 100 µs closed-loop run). The peaks at 2, 4 and 6 MHz are discrete ΔΣ tones. The level between them is <strong>not</strong> a noise floor</em></p>

**Figure 15 carries no number on purpose.** The level between the tones is the
**continuum** - the last row of the table above, the one marked *not a valid quantity* -
and on a single curve there is nothing to compare it against, so printing it only invites
the comparison it must not be used for. It is still printed in the script's console
output, where the three lines of warning travel with it.

Figure 15a does annotate its two curves, and that is the one place it is defensible:
both raws go through one settled-window finder, one edge extractor and one Welch
estimator, so the **29.5 dB** between them is a real like-for-like result even though
neither absolute level is a density. Neither is the -107.2 dBc/Hz device-noise budget,
and neither is the -100.8 dBc/Hz in [§3.1](#specs); all three are different quantities
measured different ways, and the only one that is this design's L(1 MHz) is -107.2.

<center><img src="./images/results/phase_noise_published_vs_current.png" width="1000"></center>
<p align="center"><em>Figure 15a: The published run and this revision put through the same script - one settled-window finder, one edge extractor, one Welch estimator, pinned axes. This is the only like-for-like phase-noise comparison in this repository</em></p>

| | published (SMACD 2026) | current |
|---|---:|---:|
| carrier | 2.439852 GHz | 2.448000 GHz |
| settled V<sub>CTRL</sub> | 0.77947 V | 0.83870 V |
| strongest tone | **+6.8 dBc at 0.114 MHz** | **-16.5 dBc at 2.005 MHz** |
| next three | +1.9 at 0.200, 0.0 at 0.271, -2.3 at 0.357 MHz | -26.3 at 0.399, -29.2 at 0.326, -30.3 at 3.999 MHz |

The published run's four strongest tones are in-band and at or above 0 dBc. The paper
reports its worst fractional spur as -17.7 dBc at 5 MHz, the out-of-band tone; the
in-band ones, which the loop passes with the full N ≈ 244 gain, are some 24 dB larger and
were not reported. Moving that content out to 2 MHz is the single largest change between
the two columns; the mechanism is in [§9.5](#pex_spur).

<a name="pex_spur"></a>
### 9.5 Reference Spur

<center><img src="./images/results/pll_reference_spur.png" width="1000"></center>
<p align="center"><em>Figure 16: Settled output spectrum of the current revision. The reference spur at f<sub>out</sub> ± 10 MHz is -66.7 dBc; the larger peaks at 2 and 4 MHz are ΔΣ fractional tones</em></p>

At -66.7 dBc the reference spur meets the -60 dBc target, improved from the -40.2 dBc
reported in the paper, and is no longer the dominant spur. The strongest discrete tones
at the output, over the settled window:

| offset | level | origin |
|---:|---:|---|
| 2.0054 MHz | **-16.5 dBc** | ΔΣ limit cycle, f<sub>REF</sub>/5 |
| 0.3987 MHz | -26.3 dBc | loop-bandwidth edge |
| 0.3262 MHz | -29.2 dBc | loop-bandwidth edge |
| 3.9988 MHz | -30.3 dBc | 2nd harmonic of the limit cycle |
| 0.4712 MHz | -32.9 dBc | loop-bandwidth edge |
| 9.9909 MHz | -66.7 dBc | reference spur |

Measured from
[`tb_LC_VCO_FPLL_100u_v1pump_5thLF.raw`](simulations/) and recorded in
[`analysis/loop/RESULTS_100u_asbuilt_pump.txt`](analysis/loop/RESULTS_100u_asbuilt_pump.txt),
which also wrote the three figures on this page.

**What fixed the reference spur.** The original 10 MHz figure was dominated by a single
defect: the loop filter had no capacitor on the charge-pump output. Only R1+C1 and R2+C2
hung off that node, so nothing absorbed the pump's current pulses and V<sub>CP</sub>
swung 83 mV above VDD and 55 mV below ground every reference cycle, pushing the current
sources out of saturation. Adding a 4-unit shunt capacitor there, with `C1` raised to 48
units and the series resistor split into `R2` + `R5` to hold the phase margin, gives
21.2 dB more rejection at 10 MHz and keeps V<sub>CP</sub> inside both rails.

Charge-pump up/down matching was never the limiting mechanism. Reverting the pump from
+0.36 % back to the fabricated -10.92 %, with this filter and nothing else changed, moves
the reference spur by under 1 dB
([`analysis/loop/RESULTS.md`](analysis/loop/RESULTS.md) §3). The loop pulses the pump for
about 1 ns, where its fixed switching-charge asymmetry dominates the I·t signal charge, so
DC matching barely reaches the output. The mismatch appears instead as the -0.63 ns static
phase offset in [§9.3](#pex_lock), which no spur measurement sees.

**Why the fractional spur remains.** A first-order modulator driving a dual-modulus
240/248 divider has a limit cycle whose period is 255/gcd(·,255) reference cycles. The
control word used here gives a 5-cycle period, placing the tone at 2 MHz - outside the
loop bandwidth, so the control line stays flat, but only about 15 times the loop
bandwidth, so the filter attenuates it by a limited amount and it survives at -16.5 dBc.
The published design had the same problem one octave up (-17.7 dBc at 5 MHz), so this is
neither a regression nor a fix.

Three levers were measured and none of them helps:

- **The loop filter is exhausted.** Re-proportioning its five components under
  f<sub>c</sub> = 200 kHz and PM ≥ 58°, over 2400 candidates swept in ngspice, is worth
  0.6 dB. At fixed f<sub>c</sub> and PM the fractional tone of a fixed-order loop is an
  invariant. [`analysis/fracspur/FILTER_FINAL.md`](analysis/fracspur/FILTER_FINAL.md).
- **A higher-order modulator makes it worse.** The phase detector's gain varies 5.8x
  across its range (compressive, from a fixed switching charge of 0.23 pC up and 0.07 pC
  down), so a cleaner modulus sequence presents smaller phase errors, lands in the
  high-gain region and retunes the loop. Re-tuned back to the same f<sub>c</sub> and PM,
  the first-order modulator is still the better of the two on time-interval error.
- **Charge-pump matching is not the lever**, for the reason given above.

What would work is not available without another tapeout: an active 2 MHz notch (~13 dB),
a higher reference frequency (about 22.7 dB going from 10 to 20 MHz), or the step-2
phase-switching divider with MASH 1-1-1, which has never been through place-and-route.
Full record in
[`analysis/fracspur/FINDINGS.md`](analysis/fracspur/FINDINGS.md).

**One channel, and it is the benign one.** Every spur figure on this page, and the -17.7
and -16.5 dBc in [§3.1](#specs_achieved), are the `frac = 256` channel, where N
alternates 240/248 on every reference cycle so the dither tone sits at f<sub>REF</sub>/2,
well outside the loop. A behavioural sweep across all channels gives the worst tone per
channel as **+15.0 dBc for the fabricated design**. On every `frac` except 256 the tones
land *inside* the loop bandwidth, where they are passed with the full N ≈ 244 gain. As
fabricated, the part is a usable fractional-N synthesiser at one channel only.

<a name="pex_summary"></a>
### 9.5a Combined Results

<center><img src="./images/results/results_summary_collage.png" width="1000"></center>
<p align="center"><em>Figure 16a: Phase noise, reference spur and LC-VCO tuning side by side, for a single at-a-glance view of §9.4, §9.5 and §9.8</em></p>

Panels (a) and (b) are two views of the same settled window: (a) plots it as if it were
a noise density, (b) as discrete tone levels, and (b) is the quantitative one. The 1 MHz
marker in (a) sits in the dip just before the 2 MHz ΔΣ tone, which is window leakage
between two tones rather than a floor ([§9.4](#pex_pn)). Rebuild this figure with
[`make_collage.py`](xschem/top-pll/plots/make_collage.py) after re-running the plotting
script. For the tuning panel: the post-layout curve needs V<sub>CTRL</sub> ≈ 0.99 V to
reach 2.40 GHz, which lands almost exactly on that curve's K<sub>VCO</sub> peak
(≈127 MHz/V), not its ≈106 MHz/V mean over the full 0.4-1.2 V sweep. (§9.8 is the
pre-layout curve, whose corresponding mean is 112 MHz/V.) Pre-layout, the same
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
PSS/pnoise simulator; ours is a level read off a transient's timing-error spectrum
([§9.4](#pex_pn)). The comparable quantities for this
design are the resolution-independent spurs (−66.7 dBc reference, −16.5 dBc at 2 MHz) and
the computed device-noise budget (−98.5 to −107.2 dBc/Hz at 1 MHz depending on the VCO
anchor). Closing this properly needs ISF extraction or `vacask` PSS+pnoise.

**Future work.** Reference-spur suppression via charge-pump current matching and loop
filter optimisation; higher-order ΔΣ modulators and fast-locking techniques to reduce
fractional spurs and settling time.

<a name="pex_blocks"></a>
### 9.7 Block-Level Verification

Each block was simulated on its schematic netlist with its own testbench at
V<sub>DD</sub> = 1.2 V, 27 °C, typical corner. Every testbench is an xschem schematic
(`tb_<BLOCK>.sch`) and every deck is runnable from a clone:

```bash
make sim-bgr      # bandgap reference
make sim-pfd      # phase-frequency detector
make sim-cp       # charge pump, and charge pump + loop filter
make sim-dsm      # delta-sigma divider
make sim-vco      # LC-VCO
python3 analysis/sweep/plot_all.py        # all six figures into images/blocks/
```

| Block | Quantity | Value |
|---|---|---:|
| Bandgap reference | V<sub>BGR</sub> settled | 602.4 mV |
| Bandgap reference | drift over −50 - +100 °C | 24.1 ppm/°C |
| Charge pump | I<sub>CP</sub> at the settled V<sub>CTRL</sub> | 51.08 µA |
| Charge pump | up/down mismatch at the settled V<sub>CTRL</sub> | -10.92 % |
| Phase-frequency detector | UP / DN swing | -0.022 to +1.223 V / -0.033 to +1.286 V |
| ΔΣ divider | mean division ratio | 244.6047 |
| ΔΣ divider | instantaneous ratio | 240 - 248 |
| LC-VCO | oscillation at V<sub>CTRL</sub> = 0.8 V | 2.43797 GHz |
| LC-VCO | differential swing at `OUTp` | 778.5 mV<sub>pp</sub> |

Full per-block records, including the archived post-layout extractions, are in
[`analysis/blocks_final/`](analysis/blocks_final/) and
[`analysis/blocks_post/`](analysis/blocks_post/).

<a name="pex_vco"></a>
### 9.8 LC-VCO Tuning Curve

The LC-VCO alone was swept over V<sub>CTRL</sub> = 0 - 1.2 V in 0.1 V steps at
V<sub>DD</sub> = 1.2 V, V<sub>BGR</sub> = 0.6 V, 27 °C, typical corner (`gear`, 10 ps
step, frequency from 20 oscillation cycles after start-up). In a noise-free simulation
the oscillator can sit at its unstable equilibrium, so a small initial voltage on `OUTp`
starts it.

| Metric | Value |
|--------|------:|
| f<sub>osc</sub> at V<sub>CTRL</sub> = 0 V | 2.3840 GHz |
| f<sub>osc</sub> at V<sub>CTRL</sub> = 0.6 V | 2.4160 GHz |
| f<sub>osc</sub> at V<sub>CTRL</sub> = 1.2 V | 2.4906 GHz |
| Tuning range (of centre frequency) | 4.4 % |
| V<sub>CTRL</sub> for 2.40 GHz | 0.39 V |
| V<sub>CTRL</sub> for 2.48 GHz | 1.12 V |
| Peak K<sub>VCO</sub> (near 1.0 V) | 134 MHz/V |
| Mean K<sub>VCO</sub>, 0.4 - 1.2 V | 112 MHz/V |
| Mean K<sub>VCO</sub>, 0.7 - 1.2 V | 129 MHz/V |
| VCO core power | 0.93 mW |
| Tank swing at `OUTp` | 0.75 - 0.80 V<sub>pp</sub> |

<center><img src="./images/results/vco_tuning_pre_vs_post.png" width="900"></center>
<p align="center"><em>Figure 17: LC-VCO frequency and K<sub>VCO</sub> against V<sub>CTRL</sub>; the shaded band is 2.40 - 2.48 GHz</em></p>

K<sub>VCO</sub> is not constant: it rises from about 30 MHz/V at 0 V to a peak near
1.0 V. The paper's ≈ 120 MHz/V corresponds to the mean slope over the operating region.
This sweep reproduces the paper's tuning curve - 2.40 GHz at 0.39 V and 2.48 GHz at
1.12 V, against 0.40 V and 1.10 V from the paper's points.

Data: [`vco_tuning_pre.csv`](xschem/top-pll/simulations/vco_tuning_pre.csv), plotted by
[`plot_vco_paper.py`](xschem/top-pll/plots/plot_vco_paper.py) into
[`images/results/`](images/results/).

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

Build output is not tracked: Verilator `obj_dir/`, `*.so`, `*.raw`, `*.vcd`, KLayout
`backups/` and LibreLane `runs/` are gitignored, which is why
[`make cosim-v1`](#quickstart) is needed once per clone. The one exception is
[`xschem/dsm/src/runs/RUN_2026-03-04_15-08-00/`](xschem/dsm/src/runs/RUN_2026-03-04_15-08-00/),
kept deliberately: its layout-extracted divider netlist is what the post-layout
testbenches use and it cannot be regenerated without re-running place-and-route.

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

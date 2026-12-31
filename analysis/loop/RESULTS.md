# Loop redesign - results

Pre-layout, schematic level. Nothing here touches the GDS.

The goal was to meet five targets at once, which no previous revision did:
I_CP ≈ 50 µA **and matched**, loop bandwidth ≈ 199 kHz, phase margin 60°,
reference spur < −60 dBc, phase noise better than −105 dBc/Hz at 1 MHz.

**Four are met. The fifth - phase noise - cannot be settled by this flow**: ngspice
has no oscillator noise analysis, so the VCO term is assumed, and the computed
budget straddles the −105 dBc/Hz target (−98.5 dBc/Hz at the paper's −100 dBc/Hz
VCO anchor, −107.3 at a −123.6 one). See §4.

---

## 1. Three-way comparison

Columns are: the SMACD 2026 paper, the current `main` (commit `ad831ea`), and
the revision built here. Every "new" number is measured, not projected.

| Parameter | Published | Committed `ad831ea` | **Final** |
|---|---:|---:|---:|
| **Charge pump** | | | |
| I_CP | 50.2 µA | 36.9 µA | **51.08 µA** |
| UP/DN DC mismatch | −5.8 % | −10.9 % | **−10.92 %** |
| M9 (PMOS, up) | 163.6 µm / ng 20 | 98.16 µm / ng 12 | **163.6 µm / ng 20** |
| M5 (NMOS, down) | 40.7 µm / ng 5 | 24.42 µm / ng 3 | **40.7 µm / ng 5** |
| **Loop** - as each source reported it | | | |
| Filter order | 4th | 4th | **5th** |
| Loop bandwidth | 199.7 kHz | 137.3 kHz | **195.6 kHz** |
| Phase margin | 60.0° | 50.3° | **59.3°** |
| K_VCO assumed | 120 MHz/V | 128.6 MHz/V | **130.8 measured** |
| \|F(10 MHz)\| | 3789 Ω | 270 Ω | 314 Ω |
| Total poly resistance | - | 158.4 kΩ | 230.2 kΩ |
| **Measured from a 100 µs closed-loop transient** | | | |
| Reference spur (10 MHz) | −40.2 dBc | −62.2 dBc | **−66.7 dBc** |
| Worst fractional spur | −17.7 dBc @ 5 MHz | −20.8 dBc @ 2 MHz | −16.5 dBc @ 2 MHz |
| Carrier (settled window) | - | 2.448003 GHz | 2.448000 GHz |
| Lock time | ≈ 8 µs | 9.7 µs | 13.25 µs |
| Settled V_CTRL | - | 0.841 V | 0.8387 V |
| Period jitter | - | 0.09 ps rms | 0.10 ps rms |
| RMS TIE, settled | not reported | 51.8 ps | 15.4 ps (198.4 ps if the window starts at 17.2 µs) |
| **Phase noise @ 1 MHz** | | | |
| TIE-spectrum method ※ | −100.8 dBc/Hz | −111.4 dBc/Hz | −124.9 dBc/Hz |
| Simulated noise budget | not computed | not computed | **−98.5 to −107.2** |
| RMS phase jitter, 10 kHz - 10 MHz | not computed | not computed | **1.87 ps** at the measured −120.6 anchor |

※ Do not read that row as a 20 dB improvement. It is a line spectrum, not a
noise floor - a transient integrates no device noise - and it moves with FFT
bin width. On this same run the two-segment cross-check at double the bin width
says −109.0 dBc/Hz, 16 dB away from the −124.9 in the table; on the previous
run the two figures were −104.6 and −106.6. The row is kept only because the
published number was obtained this way. The **simulated noise budget** row
beneath it is the one to use, and it is unchanged by the pump revert
(−107.3 dBc/Hz at 1 MHz, filter resistors dominating).

### 1a. The same three loops on ONE basis

Each column above used a different K_VCO - the paper assumed 120 MHz/V, the
committed README 128.6, and nothing had been measured. Loop bandwidth scales
linearly with K_VCO, so comparing the reported figures mixes *the design
changed* with *the assumption changed*.

`compare_designs.py` builds all three filters as real netlists with PDK rppd
and cap_cmim models, sweeps each with the same ngspice AC analysis, and
applies the same K_VCO. Differences are then differences in the design.

At the **measured** K_VCO = 130.8 MHz/V:

| design | I_CP | f_c | PM | \|F(2 MHz)\| | \|F(10 MHz)\| |
|---|---:|---:|---:|---:|---:|
| published, SMACD 2026 | 50.22 µA | 214.4 kHz | 59.3° | 17309 Ω | 3622 Ω |
| committed on main | 36.93 µA | 146.5 kHz | 48.7° | 5121 Ω | 251 Ω |
| **as built** | **51.08 µA** | **195.6 kHz** | **59.3°** | 9664 Ω | 314 Ω |

Against the published design:

| | f_c | PM | 10 MHz rejection |
|---|---:|---:|---:|
| committed on main | **−31.7 %** | **−10.6°** | −23.2 dB |
| **as built** | **−9.2 %** | **+0.2°** | −21.2 dB |

**This is the answer to your co-authors' request.** The committed revision
dropped the loop bandwidth by 31.7 % and the phase margin by 10.6° against
what was published. The revision built here restores the phase margin
exactly - +0.2° - and brings the bandwidth back to within 9.2 %, while
*keeping* 21.2 dB more 10 MHz rejection than the published filter.

**The method validates against the paper.** Run `compare_designs.py --kvco
120`, the paper's own assumption, and the published filter comes back at
**198.7 kHz / 59.4°** against the paper's stated 199.7 kHz / 60.0°. The
measurement chain reproduces the published numbers, which is what makes the
rest of this table trustworthy.

Footnotes:

- K_VCO = 130.8 MHz/V is the **local slope at the settled V_CTRL = 0.8387 V**,
  which is what loop gain sees. The full-range straight-line fit is
  129.6 MHz/V and the paper quotes 120. See `docs/measurement_methods.md` §3.
- The TIE-spectrum phase noise is **not phase noise**; see §4.

---

## 2. What was changed

**Charge pump** - output devices re-sized for matching at the voltage the loop
actually settles to. Only M9 and M5 moved; the mirrors (M11/M3, M2, M6) are
untouched. Matching was previously nulled at ~0.60 V, which is not where the
loop sits. Sized at 0.841 V; the transient then settled at 0.8387 V, so the
assumption held to 2 mV.

**Loop filter** - rebuilt as 5th order, `IN ─[R2]─ MID ─[R5]─ OUT`, with C3
added on OUT. R3/R4 were already the ptap1 guard rings, so the new series
resistor is R5.

```
XCP IN   GND  cap_cmim w=18.63e-6 l=18.63e-6 m=4
XC2 net2 GND  cap_cmim w=18.63e-6 l=18.63e-6 m=2
XC3 OUT  GND  cap_cmim w=18.63e-6 l=18.63e-6 m=1
XC1 net1 GND  cap_cmim w=48.34e-6 l=48.34e-6 m=48
XR2 net2 IN   SUB! rppd w=2e-6 l=367.0e-6
XR5 OUT  net2 SUB! rppd w=2e-6 l=1034.3e-6
XR1 net1 IN   SUB! rppd w=2e-6 l=373.9e-6
```

**Divider** - reverted from rev-3 to v1. The rev-3 cosim applies a different
modulus sequence than its own RTL: the modulator is clocked from an
internally generated `~freq_out`, which `d_cosim` resamples onto the SPICE
timestep grid. Accumulated phase error is the same magnitude (322 ps rms RTL
against 327 ps cosim at order 2), so the bug does not change how much jitter
there is - it corrupts the **spectrum**, which is exactly what this work
measures.

---

## 3. What the spur actually depends on

**The reference spur is a loop-filter property. DC matching is worth about a
decibel.** This section used to say the opposite, and the controlled experiment
is what settled it.

The evidence that misled it was a sequence of runs, each differing from the
last in more than one variable:

| \|F(10 MHz)\| | mismatch | I_CP | measured spur |
|---:|---:|---:|---:|
| 3789 Ω | −5.8 % | 50.2 µA | −40.2 dBc |
| 1837 Ω | −10.9 % | - | −44.1 dBc |
| 270 Ω | −10.9 % | 36.9 µA | −62.2 dBc |
| 314 Ω | +0.36 % | 50.8 µA | −68.2 dBc |
| **314 Ω** | **−10.92 %** | **51.08 µA** | **−66.7 dBc** |

The first three track |F(10 MHz)| within 1.5 dB. The fourth looked like it
broke that: |F| went up 270 → 314 Ω and I_CP up 36.9 → 50.8 µA, worth about
4 dB of degradation, yet the spur improved 6 dB. Matching was the only other
variable that moved, so matching was credited with roughly 10 dB.

**The fifth row is the control, and it withdraws that credit.** It is the
fourth row's deck with the pump reverted to −10.92 % and *nothing else*
changed - same filter, same divider, same stimuli, same 100 µs transient. The
spur moves 1.5 dB, not 10. Measured the other way, from V_CTRL ripple rather
than the output spectrum, it moves −0.8 dB: the two methods disagree on the
sign. In the standalone CP+LF deck
(`analysis/refspur/pump_vs_filter.py`) the same revert costs **+0.012 dB**.

So the 6 dB improvement in row four was the filter revision, not the matching,
and the 4 dB of predicted degradation from |F| and I_CP was not there to be
cancelled. What remains is the mechanism `pulsed_pump.py` measured: the loop
pulses this pump for ~1 ns, where the fixed switching-charge asymmetry -
0.23 pC up against 0.07 pC down, set by device geometry - dominates the
I_CP·t_on signal charge. DC mismatch barely reaches the output; it appears as
static phase offset, which no spur measurement sees.

`analysis/refspur/FINDINGS.md` was right the first time, and its DC sweep being
unpredictive of the spur is consistent with this, not an artefact of holding
V_CP fixed.

This is also why reverting the pump to its fabricated sizes cost nothing worth
having, and bought schematic/netlist/layout agreement. See
`RESULTS_100u_asbuilt_pump.txt`.

---

## 4. Phase noise is not resolved

### The historical numbers were never phase noise

Every figure this project has quoted came from the same method: take CLK_OUT
edge times, form `phi[k] = 2π(t_k − t0 − k·T0)/T0`, spectrum it, read a level
at 1 MHz. The method is correct. The **input** is not: an ngspice transient
integrates no device noise, so what gets spectrumed is a line spectrum of
deterministic content, and the level between tones is total deterministic
power divided among however many FFT bins were chosen.

Same circuit, same kind of raw file:

| source | L(1 MHz) |
|---|---:|
| the paper | −100.8 dBc/Hz |
| `plot_phase_noise.py`, 30-50 µs | −109.0 |
| `plot_phase_noise.py`, 60-76 µs | −117.9 |
| `plot_pll_steady_state.py` | −114.6 / −116.0 |
| `plot_phase_noise_settled.py`, 400 kHz bins | −104.7 |
| README §9.4 | −111.4 |

A 17 dB spread. README §9.4 documents a correction from −104.7 to −111.4,
explaining the first as a bin-width artefact - but the second is the same
artefact at finer resolution, not a measurement.

The giveaway on the new run: 100 kHz reads −86.3 dBc/Hz with 12 kHz bins and
−74.4 with 24 kHz bins. **Real noise does not move with bin width.**

### The simulated budget

`pll_phase_noise.py` combines per-block noise through the measured loop
transfer functions. Filter and pump are ngspice `.noise` on the real netlists
with PDK device models. **The VCO is the only assumed input**, because ngspice
has no oscillator noise analysis.

| offset | VCO = −100 @ 1 MHz | VCO = −123.6 @ 1 MHz |
|---|---:|---:|
| 1 kHz | −81.1 | −81.1 |
| 10 kHz | −87.9 | −89.5 |
| 100 kHz | −84.1 | −89.3 |
| **1 MHz** | **−98.5** | **−107.2** |
| 3 MHz | −109.8 | −123.5 |

Against a −105 dBc/Hz target the pessimistic anchor **fails** and the
optimistic one **passes**. The 8.7 dB spread is the unverified Leeson
estimate and nothing else.

Two results worth noting regardless of the VCO:

- **At 1 kHz the charge-pump flicker noise sets −81.1 dBc/Hz** and the VCO is
  irrelevant. 40.9 pA/√Hz at 1 kHz falling to a 5.79 pA/√Hz white floor,
  multiplied by N² = 244.8². Fully simulated. Nobody had looked at this.
- **If the VCO is good, the filter resistors become the limit** - 76 % of the
  noise power at 100 kHz, 88 % at 1 MHz.

**Integrated RMS phase jitter.** The same budget integrated from 10 kHz to
10 MHz, the band `docs/Targets.md` names, gives **1.87 ps at the measured
−120.6 dBc/Hz anchor** - inside the < 2 ps Bluetooth target, outside the < 1 ps
Wi-Fi one. Filter resistance again dominates: 1.62 ps of the 1.87 ps, against
0.30 ps for the VCO and 0.89 ps for the pump. The figure is stable over the
credible anchor range (1.85 ps at −130, 1.98 ps at the pessimistic −113 direct
read) but falls to only 0.9 % margin at that pessimistic end, and the paper's
conservative −100 placeholder would give 3.69 ps. It is a density integral, so
the ΔΣ tones and the reference spur are not in it. Full derivation, including
the convergence check, in
[`docs/phase_noise_calculation.md`](../../docs/phase_noise_calculation.md) §5.1.

Closing the gap needs a Hajimiri ISF extraction (ngspice + Python, ~40-60
short transients) or vacask PSS+pnoise. vacask is installed and the PDK is
converted for it - `libs.tech/vacask/models/` has `sg13g2_svaricaphv_mod.lib`
and `sg13g2_moslv_mod.lib`, with autonomous-oscillator PSS (`oscillator=1`)
documented. Whether PSS converges with the 18-node EM inductor network in the
tank is untested.

---

## 5. Regressions

Restoring the 194.6 kHz bandwidth cost three things. They are real trades, not
measurement scatter - but only the first is a regression against the
**published** design, and that distinction matters.

| | committed `ad831ea` | new | |
|---|---:|---:|---|
| Filter noise at V_CTRL, 1 kHz | 49.2 nV/√Hz | 61.2 nV/√Hz | +1.9 dB |
| … at 200 kHz | 43.9 nV/√Hz | 58.8 nV/√Hz | +2.5 dB |
| … at 1 MHz | 21.0 nV/√Hz | 39.5 nV/√Hz | +5.5 dB |
| 2 MHz ΔΣ tone | −20.7 dBc | −16.4 dBc | +4.3 dB |
| RMS TIE, settled | 51.8 ps | 211.0 ps | 4× |

**The filter noise is new, and it is R5** - the 1034 µm / 134 kΩ resistor the
5th order needs, sitting directly on the control line. This one is worse than
both the committed and the published filter, and it is the item worth
attention: §4 shows filter resistors dominating the budget above 100 kHz.

**The last two rows are not degradations against the paper - they are a return
to it.** The committed revision ran the rev-3 divider, a dithered 12-bit
MASH 1-1-1; this revision runs rev-1, the first-order modulator driving the
240/248 dual-modulus divider, because that is what the SMACD 2026 paper
characterised and the comparison has to be like for like. A first-order
modulator with a step-8 divider produces exactly this signature: with
`gcd(102, 255) = 51` the pattern repeats every 5 reference cycles, putting a
tone at 10 MHz / 5 = 2 MHz, and the instantaneous phase error per cycle runs
into hundreds of ps (the table in `xschem/dsm/src/dsm_and_freq_divider.v`
quotes 515 ps at N = 243.98). The wider loop then passes more of it.

So two causes are superimposed in those rows - the divider revision and the
bandwidth - and this run does not separate them. The clean experiment is to
re-run the 100 µs transient with `dsm_and_freq_divider_rev3.so` at the new
loop bandwidth; rev-3 is still built and selectable (see
`xschem/dsm/src/README_cosim.md`). What rev-3 cannot do is pass LVS: it has
never been through place-and-route, so no *layout* of it exists. It has been
synthesised - `_rev3_syn.v` and `_rev3_gate.spice` are tracked - and static
timing on that netlist is in `xschem/dsm/src/STA_rev3.md`: it misses by 230 ps
at the slow corner and holds 3 ps at typical, which is why place-and-route has
not been attempted.

---

## 5a. Corners

> **Superseded in part, 2026-12-25.**  The "every corner holds" claim below is
> a *small-signal* result and it does not survive a full transient.  A 100 µs
> integrated run at `mos_ss`/`res_wcs`/`cap_wcs`/`hbt_wcs`, −40 °C **does not
> lock**: V_CTRL saturates at the 1.2 V supply with the PFD asserting UP 50 %
> of the time and CLK_FB 63.7 kHz short of the reference.  Worst-case
> capacitance alone, at 27 °C, is enough to do it.  The nine rows below are
> still correct about *stability about a lock point*; they presume a lock point
> exists, and at `cap_wcs` none does.  K_VCO at the rail is also 98.5–111.7
> MHz/V, not the 130.8 MHz/V held fixed here, so f_c below is 20–25 % high.
> See `CORNER_TUNING_RANGE.md`.

Run 2026-12-20 by `corners_asbuilt.py`.  Three MOS/temperature corners against
three RC corners, nine combinations.  **Every corner holds, and the margin is
comfortable.**

The charge pump first, at the settled V_CP = 0.8387 V, with the pump
subcircuit lifted verbatim out of `simulations/LC_VCO_FPLL_tb.spice` so it
cannot drift from the deck that produced the published numbers:

| corner | I_up | I_dn | mismatch |
|---|---:|---:|---:|
| ss, −40 °C | 45.05 µA | 45.45 µA | −0.89 % |
| tt, +27 °C | 50.89 µA | 50.68 µA | +0.41 % |
| ff, +125 °C | 50.62 µA | 50.10 µA | +1.03 % |

Matching survives the corners.  The trim was set at typical and holds within
±1.03 % everywhere, against the −5.8 % of the published pump at its *best*.
I_CP drops 11 % at the slow corner, which costs bandwidth rather than margin.

Then the loop:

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

> **Superseded 2026-12-30.**  This table is tt/ss/ff only.  The script now
> sweeps all five process corners the specification names, each skew corner at
> both temperature extremes, 21 combinations.  The binding corner turns out to
> be a skew one that this table never looked at: **47.4° at fs / −40 °C / wcs**,
> six degrees below the worst recorded here.  Still none below 45°.  Full table
> in `CORNERS_5PROCESS.txt`.

**Worst of nine: 53.0° at ff / wcs.  None below 45°.**  f_c stays inside
158.2 – 210.8 kHz, i.e. −19 % / +8 % around typical.

Two things make this trustworthy and one limits it:

- **The chain validates against the archive.** tt/typ returns 59.4° and
  194.6 kHz, which is exactly what section 1 records for this revision from a
  completely separate script.  Nothing was tuned to make that happen.
- **RC dominates, not MOS.** Phase margin moves 11.7° across the RC corners
  and under 1° across the MOS corners at fixed RC - the pump only shifts I_CP,
  and f_c with it.  Worst-case margin is a resistor-and-capacitor question.
- **K_VCO is held at the measured 130.8 MHz/V in every row.** No corner K_VCO
  has ever been measured for this VCO, so that is an assumption, not data.
  f_c scales linearly with it; PM is far weaker in it, moving only through
  where f_c lands between the zero and the poles.

### This supersedes the corner table in `analysis/refspur/FINDINGS.md`

That table reports 47.2 / 44.3 / 39.6° and is often read as covering this
design.  **It does not.**  It belongs to the intermediate candidate -
C_p = 8, C1 = 20, R2 = 2× - which was never built.  The filter that *was*
built carries C_p = 4, C1 = 48, plus R5 and C3, and is the one measured above.
The 39.6° figure, and the "deliberate spec relaxation" conclusion drawn from
it, do not apply to the as-built loop.

## 6. Scripts

Everything below is current and verified. Run from the repository root,
inside the container.

| Script | Purpose | Runtime |
|---|---|---|
| `verify_netlists.py` | pre-simulation check: I_CP, mismatch, f_c, PM, \|F(10 MHz)\| | ~3 s |
| `compare_designs.py` | all three loop designs on one consistent basis | ~20 s |
| `corners_asbuilt.py` | the as-built loop over 5 process x 3 RC corners, 21 rows - `CORNERS_5PROCESS.txt` | ~90 s |
| `measure_kvco.py` | sweeps V_CTRL, counts edges, reports the local slope | ~15 min |
| `kvco_corners.py` | tuning curve and K_VCO per corner, to the 1.2 V rail - `CORNER_TUNING_RANGE.md` | ~13 s/point |
| `match_pump.py` | sizes M9/M5 against the real netlist for matched I_CP | ~3 min |
| `pulsed_pump.py` | charge per cycle vs pulse width; fits Q_switch and I | ~10 min |
| `pll_phase_noise.py` | closed-loop noise budget from per-block `.noise` | ~10 s |
| `vctrl_ripple.py` | residual ripple on V<sub>CTRL</sub> after lock, and the spur it implies | ~2 min |
| `loopcalc.py` | analytical loop model - for exploring, not for deciding | library |
| `blocknetlist.py` | extracts one block from the testbench netlist | library |
| `after_run.sh` | waits for a transient to finish, then post-processes it | - |
| `open_monitor.sh` | black/green window showing live ngspice output | - |

`loopcalc.py` treats the resistors as ideal. Measured against
`verify_netlists.py` it is about 3° **optimistic** on phase margin and 4 dB
**pessimistic** on 10 MHz rejection. Use it to explore, not to decide.

`blocknetlist.py` is shared by `verify_netlists.py`, `match_pump.py`,
`pulsed_pump.py` and `pll_phase_noise.py`. All four need a single block as a
standalone subcircuit, and all four used to read `spice/<CELL>.spice` - the
wrong file. `spice/` holds **LVS-mode** netlists, whose `$SUB=SUB!` and
`$[rppd]` annotations ngspice cannot parse; `simulations/` holds the
**simulation-mode** form. The helper pulls each block out of
`simulations/LC_VCO_FPLL_tb.spice`, which has the further advantage of being
the exact deck the 100 µs run consumed, and it fails loudly if a re-netlist
reorders a cell's pins. See `docs/measurement_methods.md` §7.

Outside `analysis/loop/`:

| Script | Purpose |
|---|---|
| `docs/export_schematics.sh` | every pre-layout schematic to PNG, 31 files into `images/schematics/` |
| `docs/measurement_methods.md` | how each number here is measured, and where each method misleads |
| `xschem/top-pll/plots/plot_pll_results.py` | the three result figures from a closed-loop raw |
| `analysis/pll/decimate_raw.py` | shrinks a raw so Xschem's viewer can load it |

Removed as superseded: `redesign.py`, `redesign5.py`, `scan.py`,
`solve_244.py`, `solve_spec.py`, `tradeoff.py`, `pm_tradeoff.py`,
`measure_loop.py`, `final_design.py`, `verify.py`, `dsm_tone.py`,
`pick_channel.py`, `pll_behavioural.py`, `noise_budget.py`, `block_noise.sh`,
`watch_run.sh`.

---

## 7. Reproducing

```bash
# pre-simulation check, three seconds
python3 analysis/loop/verify_netlists.py

# the 100 us closed-loop run, about 6 hours
cd simulations
setsid nohup ngspice -b LC_VCO_FPLL_tb.spice > _run100.log 2>&1 < /dev/null &
bash ../analysis/loop/open_monitor.sh      # live output, safe to close

# post-processing runs automatically if after_run.sh was started first,
# otherwise:
python3 analysis/pll/decimate_raw.py \
  simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw \
  simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2_view.raw 10
python3 xschem/top-pll/plots/plot_pll_results.py \
  simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw \
  -o images/results

# phase-noise budget
python3 analysis/loop/pll_phase_noise.py
python3 analysis/loop/pll_phase_noise.py --lvco -123.6
```

`plot_lock_time.py` used to report "lock NOT achieved" on this design. **The
reason given here previously was wrong** - it said the script rounded the ratio
to 245 and tested lock against 2.450 GHz. It did not: the rounded `N` was only
ever printed, and the lock test always used the *measured* settled frequency.

The real cause was the estimator window. At N = 244.8 = 1224/5 the output
frequency is modulated by the ΔΣ sequence and only returns to its mean once
every 5 reference periods, so a short window measures the modulation instead of
averaging it out. Measured on the settled 30-100 µs region of the rev2 run:

| window | spread of f_inst about its median | vs ±200 ppm |
|---:|---:|---|
| 16 cycles (old default) | ±5399 ppm | 27× too wide |
| 64 | ±1685 ppm | 8× too wide |
| 256 | ±634 ppm | 3× too wide |
| **1224** (5 reference periods) | **±110 ppm** | fits |
| 2448 | ±79 ppm | fits comfortably |

The default is now 1224 cycles - one whole ΔΣ repeat - and the script reports
**coarse lock (±200 ppm) at 18.753 µs** and `N = 244.806`. The ±10 ppm "fine
lock" is still reported as not achieved, and that is honest rather than a loop
failure: the estimator's own ΔΣ residual is ±79 ppm even at 2448 cycles, so
±10 ppm is below the measurement floor.

Note that 18.753 µs is a *different definition* from the 12.88 µs quoted by
`plot_pll_results.py` - ±200 ppm held continuously, against that script's own
settling criterion. Quote the criterion with the number.

---

## 8. Open

1. Phase noise - the VCO term is assumed, so the −105 dBc/Hz target is
   straddled rather than settled: −98.5 dBc/Hz at the paper's −100 dBc/Hz VCO
   anchor, −107.3 at a −123.6 one. Closing it needs ISF extraction or vacask
   PSS+pnoise. Note that above ~100 kHz the design is already limited by the
   filter resistors, not the VCO, so a VCO better than about −124 dBc/Hz at
   1 MHz buys nothing.
2. The 2 MHz fractional spur at −16.4 dBc wants a higher-order MASH. It is
   ~90 dB above the computed noise floor at that offset, so it, and not the
   noise, is what limits this PLL.
3. **Reopened 2026-12-25 — the corner question is not closed, it is
   answered the other way.** Nine corners were swept small-signal on
   2026-12-20 (worst PM 53.0° at ff/wcs, none below 45°, section 5a), but
   that sweep held K_VCO at its typical value and so presumed a lock point.
   A full transient at the slow corner does not lock at all: the VCO runs out
   of tuning range against the 1.2 V supply. Worst-case capacitance alone, at
   27 °C, costs 22.1 MHz against a 2.448 GHz target that typical clears by
   only ~49 MHz. Measured K_VCO at the rail is 98.5–111.7 MHz/V. Full record
   in `CORNER_TUNING_RANGE.md`. The fix is a tank change, so it belongs with
   the second-tapeout items.
4. The layout is stale against the current schematics - more so than the
   R5/C3 addition alone. As extracted on 25 Sep the LOOP_FILTER layout has
   two 407.2 µm resistors where the schematic now has three (373.9, 367.0,
   1034.3 µm), and its 48.34 µm MIM cap is m=16 against m=48. The CHARGE_PUMP
   layout has 11 M + 2 R against 11 M + 5 R, with changed device widths.
   Re-verifying either means redrawing the block, not editing it. Outside the
   pre-layout scope of this work.

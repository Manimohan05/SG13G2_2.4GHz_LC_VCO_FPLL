# How each number in this repository is measured

Written for the authors of the SMACD 2026 paper and anyone reviewing the
pre-layout results. Every quantity below is produced by a script in
`analysis/loop/`; this explains what each one does, why it does it that way,
and where the method can mislead you.

Everything here is **schematic level**. No layout, DRC, LVS or PEX.

---

## The one idea everything rests on

A charge-pump PLL is a feedback loop, and almost every figure of merit is
some noise or disturbance pushed through a transfer function. The open-loop
gain is

```
            I_CP            2 pi K_VCO       1        I_CP * K_VCO * F(s)
    T(s) = ------ * F(s) * ------------ * ----- =  ---------------------
            2 pi                 s           N            N * s
```

- `I_CP / 2π` - phase error in radians to pump current in amps
- `F(s)` - the loop filter, in **ohms**: volts at V_CTRL per amp of pump current
- `2π K_VCO / s` - control volts to output phase (the VCO integrates)
- `1 / N` - the divider

Three consequences worth internalising:

1. **The filter sets the shape; I_CP, K_VCO and N slide the crossover along
   it.** You cannot get more phase margin than the filter's shape allows, no
   matter what you do to the pump.
2. **Loop bandwidth scales linearly with I_CP and with K_VCO.** A 10 % error
   in K_VCO is a 10 % error in every bandwidth number you quote.
3. **Where a disturbance enters decides how it is filtered.** VCO noise is
   high-pass filtered by `1/(1+T)`; anything at the input - reference,
   divider, pump - is low-pass filtered by `N·T/(1+T)`. This is why in-band
   noise is dominated by the pump and out-of-band by the VCO.

---

## 1. Charge-pump current and UP/DN matching

**Script:** `analysis/loop/verify_netlists.py` (check),
`analysis/loop/match_pump.py` (sizing)

**Method.** Wrap `spice/CHARGE_PUMP.spice` as a subcircuit, hold V_CTRL with
an ideal source through a zero-volt sense source, and run three DC operating
points: UP on alone, DN on alone, both on. Read `i(vsense)` each time.

```
I_CP     = (|I_up| + |I_dn|) / 2
mismatch = (|I_up| - |I_dn|) / I_CP
```

**The subtlety that matters.** Mismatch is a strong function of output
voltage, because the two branches are mirrored through different device
types and their output conductances differ. The published pump was matched
at about 0.60 V - that is where its −5.8 % figure was taken. But the loop
does not sit at 0.60 V. It sits wherever V_CTRL settles, which for this
design is **0.8387 V**, and at that voltage the same pump is −10.9 %.

So: **measure matching at the settled V_CTRL, not at mid-rail.** Get the
settled value from a closed-loop transient first, then size the pump there.
Done that way, sizing at 0.841 V produced a loop that settled at 0.8387 V -
the assumption closed on itself to 2 mV.

**What the DC number does not tell you.** The pump never reaches DC in
operation; the pulses are about 1 ns long. `pulsed_pump.py` measures the
actual charge per event by sweeping the pulse width and fitting

```
Q(tw) = Q_switch + I * tw
```

For this pump: `Q_switch` = 0.186 pC up against 0.068 pC down. That fixed
asymmetry is set by device geometry, does not scale with sizing, and puts a
floor under the reference spur. It is why 30× better DC matching bought
10 dB of spur rather than 30 dB.

---

## 2. Loop bandwidth and phase margin

**Script:** `analysis/loop/verify_netlists.py`, and
`analysis/loop/compare_designs.py` for several designs at once

**Method.** Drive the real filter netlist with a 1 A AC current source and
sweep. `v(OUT)` is then numerically equal to `F(jω)` in ohms. Form `T` from
the equation above, find the **last** downward crossing of `|T| = 1`, and
read the phase there.

```
f_c = the last frequency where |T| = 1
PM  = 180 deg + arg T(f_c)
```

"Last" matters: a higher-order filter can cross unity more than once, and
only the final crossing is the real bandwidth.

**Why the real netlist and not a formula.** `analysis/loop/loopcalc.py`
treats the resistors as ideal. They are not - R5 is 1034 µm of 2 µm-wide
rppd poly with real distributed capacitance to substrate. Measured against
the AC sweep, the ideal model is about **3° optimistic on phase margin** and
**4 dB pessimistic on 10 MHz rejection**. Use the model to explore the design
space quickly; use the AC sweep to decide.

**Validation.** Run `compare_designs.py --kvco 120` - the paper's own K_VCO
assumption - and the published filter comes back at 198.7 kHz / 59.4°
against the paper's stated 199.7 kHz / 60.0°. That agreement is what makes
the rest of the comparison trustworthy.

---

## 3. K_VCO - and why it is easy to get wrong

**Script:** `analysis/loop/measure_kvco.py`

**Method.** For each V_CTRL, run a transient, let the oscillator settle,
then **count interpolated rising edges** over the settled window:

```
f_out = (number of edges - 1) / (t_last - t_first)
```

**Mistake 1 - using an FFT peak.** The first version of this script took the
FFT peak. With 400 ns of settled data the bin width is 2.5 MHz, so every
frequency was quantised onto a 2.5 MHz grid, consecutive points came back
exactly 5.00 MHz apart, and one interval reported a "local K_VCO" of
187.5 MHz/V purely from rounding into the next bin. The fitted slope then
landed anywhere between 132 and 134 MHz/V. Edge counting over the same
window resolves the period to a few parts in 10⁵.

**Mistake 2 - using the full-range straight-line fit.** The tuning curve is
not a straight line; the varactor C(V) flattens at both ends. Measured:

```
local K_VCO    115 MHz/V at 0.72 V  ...  138 MHz/V at 0.96 V
full-range fit 129.6 MHz/V
local at the settled 0.8387 V    130.8 MHz/V   <- the one the loop sees
```

Loop gain is set by the **local slope at the operating point**. Quoting the
full-range fit understates f_c by about 1 %. The paper's 120 MHz/V is 8 %
low against the netlist.

**Mistake 3 - comparing frequencies measured with different integrators.**
`simulations/LC_VCO_tb.spice` reports 2.43797 GHz at V_CTRL = 0.80 V while
`measure_kvco.py` reports 2.45538 GHz at the same voltage. Neither is wrong
about its own run; they use different solver settings, and an LC oscillator
is unusually sensitive to that. Holding V_CTRL at 0.80 V and changing only
the integration method and the step:

| method | step | f_osc | vs trapezoidal at 5 ps |
|---|---|---:|---:|
| trapezoidal (ngspice default) | 5 ps | 2.45538 GHz | - |
| gear | 5 ps | 2.45179 GHz | −3.6 MHz |
| trapezoidal | 10 ps | 2.45172 GHz | −3.7 MHz |
| **gear** | **10 ps** | **2.43797 GHz** | **−17.4 MHz** |

Gear is numerically damped - it deliberately loses energy to stay stable on
stiff circuits - and a resonator answers that damping by shifting frequency.
A coarse step does the same. Together they cost **17.4 MHz, far more than
the 7.3 MHz the two cost separately**, so they do not simply add.

That is 0.71 % of the carrier. It is the difference between claiming the VCO
reaches the top of the band and claiming it does not.

Two practical rules:

- For an **absolute** oscillator frequency - tuning range, whether the band
  is covered - use the default trapezoidal integrator and at least 80 points
  per cycle (5 ps at 2.4 GHz). `measure_kvco.py` does.
- For **K_VCO itself** this matters much less, because the sweep uses one
  method at every point and a roughly uniform offset largely cancels in the
  slope. Never mix: do not take f_out from one deck and the slope from
  another.

`simulations/LC_VCO_tb.spice` keeps `method=gear` because the full closed
loop needs it to converge. That is the right choice for that deck - just do
not read a tuning point off it.

---

## 4. Reference spur

**Script:** `xschem/top-pll/plots/plot_pll_results.py`, on a 100 µs
closed-loop transient

**Where it comes from physically.** Every reference cycle the pump injects a
net error charge - from UP/DN mismatch, from the switching-charge asymmetry,
from clock feedthrough. That is a disturbance at exactly `f_ref` = 10 MHz,
it reaches V_CTRL through `F(j·2π·10 MHz)`, and the VCO converts it to FM
sidebands at ±10 MHz around the carrier.

**Method.** Take CLK_OUT rising-edge times from the settled part of the run,
build the phase error, spectrum it, and read the level at the 10 MHz offset.

```
phi[k] = 2 pi (t_k - t0 - k T0) / T0
```

**Why this measurement is sound even though the transient has no device
noise:** the spur is **deterministic**. It is a discrete tone at a known
frequency, and a noiseless transient reproduces deterministic content
exactly. This is the one spectral number from the transient you can trust.

**Two design levers, and their relative size** - this was gotten wrong in
this repository once, so it is worth stating with the evidence:

| \|F(10 MHz)\| | UP/DN mismatch | measured spur |
|---:|---:|---:|
| 3789 Ω | −5.8 % | −40.2 dBc |
| 1837 Ω | −10.9 % | −44.1 dBc |
| 270 Ω | −10.9 % | −62.2 dBc |
| 314 Ω | **+0.36 %** | **−68.2 dBc** |

The first three track |F(10 MHz)| within 1.5 dB, which led to the conclusion
that the spur is purely a filter property. The fourth row disproves it: |F|
rose 270 → 314 Ω and I_CP rose 36.9 → 50.8 µA, together worth roughly 4 dB
of degradation, yet the spur improved 6 dB. **Both levers matter**, and
matching saturates against the switching-charge floor from §1.

### Measuring it the other way: ripple on V_CTRL

**Script:** `analysis/loop/vctrl_ripple.py`

The method above counts the spur in the *output* spectrum. You can also read
it off the *input* to the VCO. Whatever ripple survives on the control line
is frequency-modulating the oscillator, and for small deviations

```
L_sideband = 20*log10( K_VCO * V_ripple_pk / (2 * f_ripple) )     [dBc]
```

Take the settled window, interpolate V_CTRL onto a uniform grid, window it,
FFT it, and read the amplitude at 10 MHz. The two routes share no
intermediate step - one uses CLK_OUT edge times, the other the analogue node
voltage - so agreement between them is a real check rather than a
restatement.

On this design they agree inside 1.4 dB:

| run | from V_CTRL ripple | from the output spectrum |
|---|---:|---:|
| published | −39.5 dBc | −40.2 dBc (paper) |
| this revision | −66.8 dBc | −68.2 dBc |

Three traps:

- **The transient is non-uniformly stepped.** ngspice chooses its own time
  points, so an FFT straight off the raw columns smears everything. Resample
  onto a uniform grid first; the script does this with `np.interp`.
- **Read the settled window only**, and check the drift it reports. If the
  loop is still creeping, the low-frequency bins are settling, not ripple.
- **Peak-to-peak is not the spur.** This design shows ~29 mV p-p on V_CTRL,
  which sounds alarming, but almost all of it is the 2 MHz ΔΣ tone. The
  10 MHz component inside that is 0.07 mV. Always decompose before judging.

The low-frequency bins are worth reading on their own. The published run
shows 0.083 mV at 50 kHz - that is the first-order modulator's limit cycle
sitting *inside* the loop bandwidth, which the loop tracked as a periodic
phase slip every 25.5 µs. After the control word was changed the same
measurement shows the content moved out to 350 kHz and 12 dB down. That is
how to confirm the slip fix is still holding rather than assuming it.

---

## 5. Phase noise - the part that is most often misreported

### What a transient can and cannot give you

`plot_pll_results.py` also prints an `L(f)` curve from the same phase data.
**That curve is not phase noise.** An ngspice `.tran` integrates no device
noise - no thermal, no flicker, nothing. What gets spectrumed is a *line
spectrum*: discrete ΔΣ tones sitting on a numerical and leakage floor. The
level between the tones is not a noise density; it is total deterministic
power divided among however many FFT bins you happened to choose.

**How to tell, in one check:** change the bin width and see if the answer
moves. On the 100 µs run, the 100 kHz offset reads −86.3 dBc/Hz with 12 kHz
bins and −74.4 dBc/Hz with 24 kHz bins. A real noise density cannot do that.

This is why the number quoted for this design has ranged over 17 dB -
−100.8, −104.7, −109.0, −111.4, −114.6, −117.9 dBc/Hz - all from the same
kind of raw file, differing only in window and estimator. An earlier README
revision "corrected" −104.7 to −111.4 on the grounds that the first used
400 kHz bins. The correction was in the right direction but the second
number is the same artefact at finer resolution, not a measurement.

### How to actually compute it

**Script:** `analysis/loop/pll_phase_noise.py`

Simulate each noise source where it lives, then push it through its own
transfer function:

| source | how it is obtained | transfer to output phase |
|---|---|---|
| filter resistors | ngspice `.noise` on the real filter - the filter is linear, so `.noise` is exactly valid | `v_n · 2πK_VCO / (s(1+T))` |
| charge pump | ngspice `.noise` at the settled operating point, scaled by the on-time duty `t_on/T_ref` | `i_n · F(s) · 2πK_VCO / (s(1+T))` |
| VCO | **cannot be done in ngspice** | `φ_vco / (1+T)` |
| divider / reference | input-referred | `φ_in · N·T/(1+T)` |

One practical trap: probing the pump's output node returns exactly zero
noise, because the ideal source that sets the operating point clamps it. Use
a current-controlled source - `Hsense NI 0 Vsense 1` makes `v(NI)` equal to
`i(Vsense)·1 Ω` - and read the noise there instead.

### The gap

**ngspice has no oscillator noise analysis.** A `.noise` run linearises
about a DC operating point, and an oscillator's DC operating point is an
unstable equilibrium, not its limit cycle. So the VCO term is the one input
that is assumed rather than simulated, and it dominates most offsets:

| offset | VCO = −100 dBc/Hz @1 MHz | VCO = −123.6 |
|---|---:|---:|
| 1 kHz | −81.1 | −81.1 |
| 100 kHz | −84.1 | −89.3 |
| 1 MHz | −98.5 | −107.2 |

### Bounding the VCO term from the measured tank

The VCO row above is assumed, but it is not unconstrained. `analysis/loop/
vco_leeson.py` puts a Leeson bound on it using only measured quantities:

| quantity | value | where it comes from |
|---|---:|---|
| f0 | 2437.968 MHz | zero crossings of `v(x1.outp)`, `tb_LC_VCO_tran.raw` |
| differential tank amplitude | 0.7785 V | same raw, settled window |
| tail current | 595.6 µA | 0 V sense source in the tail leg |
| loaded tank Q at f0 | 16.91 | `simulations/LC_VCO_tankQ_tb.spice` |
| tank R_p, differential | 989 Ω | same AC sweep |
| tank power P_sig | 306.4 µW | V_diff² / 2R_p - 43 % of the 714.7 µW core |

    L(df) = 10 log10[ (2 F k T / P_sig) (f0 / (2 Q df))^2 ]

F = 1 is the thermal floor of this tank: **−128.5 dBc/Hz at 1 MHz**. The
anchors used so far imply

| L(1 MHz) | F | FOM |
|---:|---:|---:|
| −123.6 dBc/Hz (repo `--lvco`) | 3.1 | −192.8 |
| −110.4 dBc/Hz | 64.9 | −179.6 |
| −100.8 dBc/Hz (the paper) | ≈ 700 | −169.2 |

A current-biased cross-coupled pair is normally F = 2…8, so this tank should
give **−119.5 to −125.5 dBc/Hz**. The repo's −123.6 anchor sits inside that
window; the paper's −100.8 would need F ≈ 700 and a FOM of −169 dBc/Hz,
which no 130 nm LC-VCO reports. That is further evidence the published
figure is the FFT artefact described above rather than this VCO's noise.

Two caveats. The Q is measured with a *lossless* padding capacitor standing
in for the active devices, so it is an upper bound and the real floor is
somewhat higher. And Leeson covers only the thermal 1/f² region - valid at
1 MHz for a 2.4 GHz oscillator, not near the 1/f³ corner.

Two conclusions that hold regardless of the VCO:

- **At 1 kHz the charge-pump flicker noise sets the floor at −81.1 dBc/Hz.**
  40.9 pA/√Hz at 1 kHz, multiplied by `N² = 244.8²` because it enters at the
  loop input. Fully simulated, nothing assumed.
- **If the VCO is good, the filter resistors become the limit** - 76 % of the
  noise power at 100 kHz.

### Closing the gap

Two honest routes, neither yet done:

1. **Hajimiri ISF extraction.** Inject a charge impulse into the tank at
   phase θ, measure the resulting steady-state phase shift, sweep θ over a
   period to get Γ(θ). Then `L(f)` follows from Γ_rms and the device noise
   currents. Pure ngspice plus a Python driver, roughly 40-60 short
   transients. Nothing assumed.
2. **vacask PSS + pnoise.** vacask is installed in the container and the PDK
   is already converted for it - `libs.tech/vacask/models/` contains
   `sg13g2_svaricaphv_mod.lib` and `sg13g2_moslv_mod.lib`. It supports
   autonomous-oscillator PSS (`oscillator=1`, shooting Newton with the
   period as an extra unknown) and `pnoise` on the converged limit cycle.
   One deck instead of sixty transients, if PSS converges with the 18-node
   EM inductor network in the tank - untested.

Doing both would give two independent numbers for the same quantity, which
is a far stronger claim for a paper than either alone.

---

## 6. Lock time and the integrated run

**Script:** `plot_pll_results.py`, from `simulations/LC_VCO_FPLL_tb.spice`

The deck runs `tran 10p 100u` - 10 ps steps resolve the 2.4 GHz edges, and
100 µs gives enough settled data for 12 kHz FFT bins. It takes about 6 hours
and produces a 1.3 GB rawfile.

Lock time and the settled level are found **from the data**, not assumed.
Earlier scripts hard-coded a settled window; `plot_phase_noise_settled.py`
defaulted to 55-75 µs, which was sized for the older 40 µs runs and never
revisited.

**Do not use `plot_lock_time.py` on this design.** It is an integer-N script:
it rounds the division ratio to 245, tests lock against 2.450 GHz, and
therefore always reports "lock NOT achieved" for a fractional-N PLL running
at N = 244.8 → 2.448 GHz.

Practical notes for the long run:

- Launch it detached - `setsid nohup ngspice -b ... &` - so it is parented to
  init. A simulation started as a child of an xterm dies when that window
  closes; that cost one run at 0.5 µs.
- Do not use `stop`/`resume` checkpointing on this circuit. It works on
  simple circuits and even across the `d_cosim` divider, but on the full PLL
  the restart cannot re-converge: `Timestep too small ... trouble with node
  vbgr#branch`. One uninterrupted run is the only reliable option.

---

## 7. Traps when re-netlisting

**`spice/` and `simulations/` are two different netlisting modes, and a plain
re-netlist silently writes the wrong one.** This is the trap that cost the
most, so it comes first.

Xschem emits the same schematic two ways, selected by the `lvs_netlist`
variable (menu: *Simulation → LVS → LVS netlist + Top level is a .subckt*):

| | `spice/` - LVS mode | `simulations/` - simulation mode |
|---|---|---|
| top cell | `.subckt LOOP_FILTER OUT IN GND SUB!` | `**.subckt …` - commented out |
| pins | `*.PININFO OUT:O IN:I GND:B` | `*.opin OUT` / `*.ipin IN` / `*.iopin GND` |
| transistor | `MM9 VCP Vbp net3 NW sg13_lv_pmos w=179.96u l=2u ng=22` | `XM9 … sg13_lv_pmos w=179.96u l=2u ng=22 m=1 mm_ok=1` |
| resistor | `RR2 net2 IN 47.6k $SUB=SUB! $[rppd] w=2e-6 l=367.0e-6 b=0` | `XR2 net2 IN SUB! rppd w=2e-6 l=367.0e-6 m=1 b=0 mm_ok=1` |
| substrate taps | present | present |
| reads it | KLayout LVS | ngspice |

Neither file works in the other's tool. `$SUB=` and `$[rppd]` are Xschem
annotations that ngspice cannot parse, and a commented-out `.subckt` gives LVS
no top cell to compare. **Default-mode netlisting produces the simulation
form**, so regenerating a `spice/` file without setting `lvs_netlist` quietly
replaces an LVS reference with something LVS cannot read. Nothing errors - the
file looks plausible, and the device values in it are correct.

Regenerate a `spice/` cell like this:

```bash
xschem --preinit "set lvs_netlist 1; set lvs_ignore 1" \
       -n -q xschem/loop-filter/LOOP_FILTER.sch
# lands in simulations/ (see "Where netlists land" below) - move it across
sed "1s|^\*\* sch_path: $(pwd)/|** sch_path: |" simulations/LOOP_FILTER.spice \
  > spice/LOOP_FILTER.spice
rm simulations/LOOP_FILTER.spice
```

`lvs_ignore=1` additionally enables the code blocks gated on it - the inlined
standard-cell library that the top-level LVS netlist needs. Verify the mode
took by checking that line 2 is a real `.subckt`, not `**.subckt`.

Because the two modes are not comparable line by line, **a schematic↔netlist
sync check has to compare like with like**: netlist in the same mode as the
file you are checking, then diff. The only legitimate difference is the
`** sch_path:` header comment.

Two corollaries worth knowing:

- The analysis scripts in `analysis/loop/` therefore read block netlists out
  of `simulations/LC_VCO_FPLL_tb.spice`, never out of `spice/`. One helper,
  `analysis/loop/blocknetlist.py`, does the extraction and checks the port
  order, so a re-netlist that reorders pins fails loudly instead of miswiring
  a deck.
- `spice/LC_VCO_FPLL.spice` is deliberately **not** regenerated from the
  current top-level schematic. That schematic drives the divider from a
  `d_cosim` behavioural model, which cannot be LVS-checked at all, so
  regenerating it would produce a file that looks like an LVS reference and
  can never pass. It is kept as the gate-level netlist the archived
  `lvs/lvs_run_LC_VCO_FPLL/` run used.

### Two smaller ones

**Xschem writes absolute `sch_path` comments.** Commit `d257dfe` made the
netlists repo-relative on purpose, but a plain re-netlist undoes that: the
header comes back as
`** sch_path: /foss/designs/.../xschem/top-pll/LC_VCO_FPLL.sch`. It is only
a comment, so nothing breaks, but it adds churn to every diff. Before
committing a regenerated netlist:

```bash
sed -i 's|^\*\* sch_path: /foss/designs/unicasss-tools/SG13G2_2.4GHz_LC_VCO_FPLL/|** sch_path: ../|' simulations/*.spice
```

**Re-netlisting a PEX testbench rewrites its include path and breaks it.**
`.include ../pex/...` comes back as `.include ../../pex/...`, which points
outside the repository. Those testbenches are post-layout; if you are
working pre-layout, do not re-netlist them, and check `git diff` if you did.

**Where netlists land.** `xschemrc` sets `netlist_dir` to `[pwd]/simulations`,
so Xschem must be started from the repository root and *every* netlist -
block cells included - is written into `simulations/`, not into `spice/`.
Anything destined for `spice/` has to be moved across by hand. A sync check
that compares `spice/<CELL>.spice` against a copy of itself passes trivially
and proves nothing; generate into `simulations/` and diff from there.

(There is also a `.xschemrc` in the repository root, left from the IHP
reference flow, which sets a *different* `netlist_dir`. Xschem reads
`xschemrc`, not `.xschemrc`, so the dotted file has no effect - do not edit
it expecting a change.)

---

## 7a. Varactor C-V and VCO start-up margin

Both of these use the same trick: drive the node pair with a **differential AC current**
and read the driving-point impedance, instead of trying to infer the quantity from a
transient. One `op` plus one `ac` per bias point costs seconds, where a transient sweep of
the same thing costs tens of minutes and still needs a start-up kick to leave the unstable
equilibrium.

**Sign convention, which is easy to get wrong.** `Iac OUTp OUTn AC 1` injects 1 A *into
OUTn* and pulls 1 A out of OUTp, so the current entering OUTp is −1 A and the
driving-point impedance is

    Z_diff = -( v(OUTp) - v(OUTn) )

Forget the minus sign and capacitance comes out negative and negative resistance comes out
positive. Both decks below already include it.

### Varactor C-V - `simulations/LC_VCO_varactor_tb.spice`

The pair `XC2 || XC3` is driven at 2.44 GHz with `VCTRL` acting as the AC virtual ground,
exactly as the pair sits in `LC_VCO`, and C = 1/(2*pi*f*Im Z_diff). Output:
`simulations/varactor_cv.csv`.

Result: **281.8 fF at 0 V falling to 177.7 fF at 1.2 V**. Cross-check against the tuning
curve: the pair falls by 104.1 fF, and the measured 2.3840 -> 2.4906 GHz swing needs the
whole tank to fall by 93.3 fF at L_diff = 4.000 nH. Agreement to 11 %, the rest being the
varactor's own bias-dependent parasitics.

### Start-up margin - `simulations/LC_VCO_startup_tb.spice`

The core is flattened to the top level so `OUTp`/`OUTn` are reachable. At each tail bias,
`Re Z_diff` is read at resonance (where `Im Z_diff` crosses zero):

- `Re Z_diff < 0` - the small-signal pole pair is in the right half plane, perturbations
  grow, the oscillator starts.
- `Re Z_diff > 0` - losses dominate and oscillation decays.

Because `Re Z` passes through a pole rather than through zero at the critical point, the
sweep reports `Re Y = 1/Re Z`, which crosses zero smoothly, and the excess transconductance
`gm/gcrit = (G_tank - Re Y)/G_tank` with `G_tank = 1/989 ohm`.

`VBGR` is the gate of the mirror PMOS `XM7`, so **raising** it starves the core. Output:
`simulations/startup_margin.csv`.

| V_BGR | V(Vgs) | Re Z at resonance | gm/gcrit | starts |
|---|---|---|---|---|
| 0.60 V (nominal) | 0.306 V | −580 ohm | 2.71 | yes |
| 0.70 V | 0.258 V | −3179 ohm | 1.31 | yes |
| 0.757 V | 0.226 V | → infinity | 1.00 | threshold |
| 0.80 V | 0.200 V | +2639 ohm | 0.63 | no |
| 1.00 V | 0.034 V | +965 ohm | −0.03 | no |

The far end of the sweep validates the method: once the core is starved the resonant
resistance converges to 965 - 983 ohm, against the 989 ohm measured independently on the
bare tank in section 5. Only the tank's own loss is left, which is what should happen.

One bias per ngspice invocation. A single `.control` loop does **not** work here: `let`
defines vectors in the current plot, and `ac` switches plot, so anything captured after
`op` reads back empty.

## 8. Quick reference

```bash
# three seconds: I_CP, matching, f_c, PM, |F(10 MHz)|
python3 analysis/loop/verify_netlists.py

# all three designs on one consistent basis
python3 analysis/loop/compare_designs.py

# K_VCO, local slope at the settled operating point
python3 analysis/loop/measure_kvco.py

# charge per pump event, and the switching-charge floor
python3 analysis/loop/pulsed_pump.py

# closed-loop phase-noise budget, and the RMS jitter integrated over it
python3 analysis/loop/pll_phase_noise.py
python3 analysis/loop/pll_phase_noise.py --lvco -120.6
python3 analysis/loop/pll_phase_noise.py --lvco -120.6 --ptsdec 200   # converged?

# the 100 us closed-loop run, ~6 hours
cd simulations
setsid nohup ngspice -b LC_VCO_FPLL_tb.spice > _run100.log 2>&1 < /dev/null &
bash ../analysis/loop/open_monitor.sh

# schematics to PNG
bash docs/export_schematics.sh
```

# Post-layout (PEX) block simulation, 2026-12-26

Every individual block that has a parasitic-extracted netlist, simulated against
it and compared with the pre-layout run of the same day
(`analysis/blocks_final/RESULTS.md`). Driver: `run_post.sh`. Logs in `logs/`.
ngspice in the `iic-osic-tools` container, typical corner, V<sub>DD</sub> = 1.2 V,
27 °C.

There is no top-level extraction in this repository and none was made: the
integrated post-layout run is deliberately out of scope.

## What the parasitics cost

| Block | measure | pre-layout | post-layout | change |
|---|---|---:|---:|---:|
| `BANDGAP_REF` | V<sub>BGR</sub> | 602.352 mV | 603.355 mV | +1.003 mV (+0.17 %) |
| | I<sub>DD</sub> | 182.934 µA | 182.805 µA | −0.129 µA (−0.07 %) |
| `CHARGE_PUMP`+`LOOP_FILTER` | V_CTRL max | 1.12354 V | 1.12451 V | +0.97 mV |
| | VCP max | 1.20868 V | 1.20811 V | −0.57 mV |
| | I<sub>DD</sub> | 104.752 µA | 104.584 µA | −0.168 µA (−0.16 %) |
| `PHASE_FREQ_DET` | UP avg | 0.916218 V | 0.901994 V | −14.22 mV (−1.55 %) |
| | DN avg | 0.039745 V | 0.053296 V | +13.55 mV (+34.1 %) |
| | I<sub>DD</sub> | 20.007 µA | 24.428 µA | **+4.42 µA (+22.1 %)** |
| `LC_VCO` | spectral peak | 2.437439 GHz | **2.377439 GHz** | **−60.0 MHz (−2.46 %)** |
| | peak level | −2.724 dB | −3.464 dB | −0.740 dB |

Wall time and peak memory: `tb_BGR_PEX` 3.5 s / 88 MB, `tb_CP_LF_PEX` 785 s /
1842 MB, `tb_PHASE_FREQ_DET_PEX` 1.0 s / 27 MB, `LC_VCO_PEX_tb` 107 s / 33 MB.
All exit 0, no convergence failures.

> [!NOTE]
> **The `PHASE_FREQ_DET` rows above overstate the change.** Converted from DC
> averages to pulse widths, UP's pulse grows 118.5 ps and DN's grows 112.9 ps -
> the same slowed reset loop - so the *difference* the charge pump integrates
> moves only **+5.6 ps, or 0.28 %**. The +34.1 % is that 113 ps measured against
> DN's small baseline; the identical shift on UP reads as +1.2 %. The +22.1 %
> supply current is extracted interconnect charged at the testbench's 100 MHz,
> ten times the real reference rate. Measured and derived in
> [`../fracspur/FINDINGS.md`](../fracspur/FINDINGS.md) result 11. There is no
> detector defect here.

## The divider, extracted at last (2026-12-27)

`DSM_N_FREQ_DIV` was the one block with a laid-out, DRC-clean, LVS-passing GDS
and **no extraction at all**. The deck named `tb_DSM_N_FREQ_DIV_PEX.spice`
includes the LibreLane gate netlist and carries no parasitics, so the table
above covers four blocks, not five. That gap is now closed.

Magic 8.3.685, same kpex-0.3.15 settings as every other archived block
(`pex/DSM_N_FREQ_DIV__DSM_N_FREQ_DIV/magic_RC/`):

| | |
|---|---:|
| devices | 2852 |
| parasitic R | 3073 |
| parasitic C | 4169 |
| nets | 955 |
| ports | all 8, none missing, none extra |

**The extraction is device-exact.** Expanding the 542 placed standard cells
against the PDK library predicts 1426 NMOS and 1426 PMOS; the extraction
contains 1426 and 1426. A first comparison showed +604 devices, which was
multi-finger instances being split by flattening, not an extraction error -
counting library devices by their `ng` removes the discrepancy entirely.

> The extraction emits **1034 warnings**, which no other block does. They are
> exactly the 1034 devices contributed by the `decap` and `fill` cells: MOS
> capacitors with source and drain tied to the same node, which is what a decap
> is. Benign, and the count matching to the device is the evidence.

### What the parasitics cost

`tb_DSM_N_FREQ_DIV_POST.spice` against the archived `tb_DSM_N_FREQ_DIV_PEX`
run. Both use `stimuli_test.cir` - deliberately, because that is what the
archived run used, so the pair isolates the parasitics and nothing else. 2534 s
wall, 249 MB peak, exit 0.

| measure | pre-layout | post-layout | change |
|---|---:|---:|---:|
| output period | 103.3350 ns | 103.3350 ns | **0 ps** |
| divide ratio | 248.0020 | 248.0020 | **0** |
| first rising edge | 78.7220 ns | 79.4711 ns | **+749 ps** |
| first falling edge | 130.3540 ns | 131.0930 ns | **+739 ps** |
| half period | 51.6319 ns | 51.6222 ns | −9.7 ps |
| duty cycle | 49.9655 % | 49.9562 % | −0.0093 pt |
| output max | 1261.08 mV | 1249.31 mV | −11.77 mV |
| output min | −34.55 mV | −25.68 mV | +8.87 mV |

**Extraction costs this block ~745 ps of latency and nothing else.** The divide
ratio is identical, the period is identical to the printed precision, and the
duty cycle moves by under a hundredth of a point. The reduced overshoot and
undershoot are the added capacitance damping the edges.

A constant feedback-path latency is absorbed by a locked loop as extra static
phase offset rather than as a frequency error, so this should cost settling
margin rather than accuracy - but that is reasoning, not measurement. The
integrated top level has never been post-layout simulated, and is out of scope.

> **No supply current is recorded for this block.** Both decks omitted `i(V2)`
> from `.save`, so `meas tran idd` returned nothing and failed silently - the
> archived pre-layout run has the same hole. Both decks were corrected on
> 2026-12-27; a re-run will produce it, these numbers do not have it.

### The functional run at the shipped channel, N = 244.8

The comparison above says what extraction changed. It does **not** say the
divider works, because `stimuli_test.cir` loads an all-zero word - hence
divide-by-248 rather than the shipped 244.8. `tb_DSM_N_FREQ_DIV_gate_PEX.spice`
mirrors `tb_DSM_N_FREQ_DIV_gate.spice` exactly - `stimuli_v1_244p8.cir`, word
`0x01e6`, N = 244.800000, same `freq_in` period and timestep - with only the
netlist swapped. It completed on 2026-12-27: 1 us of transient, 83 508 points,
about 2.8 h wall.

The two runs cover different spans (pre 1.6 us, post 1 us), so **every number
below is taken over the same first nine output periods**. Comparing the raw
averages instead would be wrong: a fractional divider only averages to 244.8
over a whole modulator cycle, so a 9-period window reads 245.33 and a 15-period
window reads 244.80 for the *same* divider.

Per-period instantaneous divide value, pre against post:

| cycle | pre | post | delta |
|---:|---:|---:|---:|
| 0 | 248.00058 | 248.00081 | +2.3e-04 |
| 1 | 239.99936 | 239.99870 | -6.7e-04 |
| 2 | 247.99827 | 247.99898 | +7.2e-04 |
| 3 | 248.00279 | 248.00167 | -1.1e-03 |
| 4 | 239.99959 | 239.99976 | +1.7e-04 |
| 5 | 248.00010 | 247.99999 | -1.2e-04 |
| 6 | 239.99955 | 239.99980 | +2.5e-04 |
| 7 | 247.99947 | 247.99963 | +1.6e-04 |
| 8 | 248.00128 | 248.00082 | -4.7e-04 |

**The modulator sequence is identical.** The same 248/240 pattern in the same
order, each value matching to about 1e-3 in 248 - four parts per million. Mean
over those nine periods: pre 245.333445, post 245.333350, a difference of
9.4e-05, or 0.4 ppm.

Output latency, all ten edges:

| edge | pre | post | delta |
|---:|---:|---:|---:|
| 0 | 45.3768 ns | 46.1220 ns | +745.3 ps |
| 1 | 146.7661 ns | 147.5115 ns | +745.4 ps |
| 2 | 244.8843 ns | 245.6294 ns | +745.1 ps |
| 3 | 346.2727 ns | 347.0181 ns | +745.4 ps |
| 4 | 447.6630 ns | 448.4079 ns | +744.9 ps |
| 5 | 545.7813 ns | 546.5263 ns | +745.0 ps |
| 6 | 647.1704 ns | 647.9154 ns | +745.0 ps |
| 7 | 745.2887 ns | 746.0338 ns | +745.1 ps |
| 8 | 846.6776 ns | 847.4227 ns | +745.1 ps |
| 9 | 948.0672 ns | 948.8121 ns | +744.9 ps |

**+745.1 ps mean, total spread 0.5 ps over 1 us.** This is the same figure the 250 ns
`stimuli_test` run gave (+749 / +739 ps) and it does not drift, so it is a fixed
pipeline delay, not an accumulating error. It independently confirms the
250 ns result at the channel the chip actually ships.

Two things this run does **not** establish, stated plainly:

- The post-layout side never completes a full modulator cycle - 1 us is nine
  output periods and the cycle needs fifteen - so **N = 244.800000 is not
  measured post-layout**. What is measured is that the per-period sequence is
  bit-identical to the pre-layout run, which is the stronger claim: the state
  machine is unchanged, so its long-run average must be too. The pre-layout run
  does span a full cycle and gives N = 244.800039, +0.16 ppm from target.
- Supply current is still absent. `.save` omitted `i(V2)` when this run was
  launched; the deck is corrected but was not re-run for one number after 2.8 h.

Reproduce with `analysis/blocks_post/divratio.py`.

### The two results worth acting on

**The VCO loses 60 MHz.** Now measured across the tuning range rather than at
one point - see "The VCO post-layout, measured as a tuning curve" below, which
supersedes this paragraph's single number and settles the loop-margin question
it leaves open. That is by far the largest post-layout shift here, and
it lands on the one parameter that is already short of margin. The corner work
in `analysis/loop/CORNER_TUNING_RANGE.md` found the typical corner carrying only
about +49 MHz of tuning headroom at the 1.2 V rail, and the loop failing to lock
at worst-case capacitance. A 60 MHz post-layout drop is the same size as that
entire margin. These two numbers come from different decks and are not directly
additive - the VCO deck here sweeps a fixed V_CTRL rather than running the loop -
but they point the same way and the combination has never been simulated.

**The phase detector draws 22 % more current** post-layout, and its UP/DN duty
moves apart: UP down 14.2 mV, DN up 13.6 mV. The pre-layout asymmetry is already
the subject of `analysis/fracspur/` result 7; extraction makes it worse rather
than better.

The bandgap and the pump-plus-filter are essentially unchanged - under 1 mV and
under 0.2 % of supply current - which is the expected result for slow, heavily
decoupled blocks.

## The charge-pump extraction was stale, and is now corrected

`pex/CHARGE_PUMP_V2__CHARGE_PUMP/magic_RC/CHARGE_PUMP.pex.spice` was generated
2026-12-01, but `gds/blocks/CHARGE_PUMP_V2.gds` changed on 2026-12-20 - inside
`826abd3`, a commit about DSM timing. A per-layer XOR of the two layout versions
shows 26.72 µm² of real geometry differing across six layers, with the same
bounding box and the same cell list.

What differed mattered. Counting NMOS finger widths in the extracted netlists:

| extraction | NMOS fingers |
|---|---|
| archived (old GDS, Magic 8.3.681) | 5 x 7.1 µm **+ 5 x 8.14 µm** |
| control (old GDS, Magic 8.3.685) | 5 x 7.1 µm **+ 5 x 8.14 µm** |
| current layout (Magic 8.3.685) | **10 x 8.14 µm** |

5 x 7.1 µm is 35.5 µm and 5 x 8.14 µm is 40.7 µm. The archived netlist therefore
still carried one charge-pump NMOS at the **superseded 35.5 µm revision size**,
while the layout, the schematic and the LVS-passing netlist all have both devices
at **40.7 µm as fabricated**.

The control run is the reason that statement is safe. Extracting the *old* layout
with the *current* Magic reproduces the archived device geometry exactly, so the
width difference comes from the layout and not from the four-revision tool gap.
Tool skew is not zero, but it is confined to net-tap naming (`VDD.t2` against
`VDD.t3`) and small parasitic-node counts: R 2313 archived against 2332 control
on the same layout.

Regenerated with the archived script, installed with `simulations/install_pex.py`,
which restored the exact interface the testbench expects - `.subckt
CHARGE_PUMP_PEX UP VDD VCP VBGR GND DN`, no missing and no extra ports.

**The correction barely moved the answer**, and that is worth recording so nobody
re-opens it: V_CTRL max 1.12447 V on the stale netlist against 1.12451 V on the
corrected one, VCP max 1.20859 against 1.20811 V, and I<sub>DD</sub> identical at
104.584 µA. The fix was necessary for the netlist to describe the design; it was
not worth a measurable amount of performance. The `tb_CP_LF_PEX` row in the table
above is the corrected run.

`pex/PFD_CP_LF__PFD_CP_LF` was checked for the same problem and does not have it -
its extraction carries 10 x 8.14 µm, matching the schematic.

## `tb_DSM_N_FREQ_DIV_PEX.spice` is not a post-layout deck

Despite the name, it includes no extracted netlist at all - only
`sg13g2_stdcell.spice` and the LibreLane gate-level netlist from
`xschem/dsm/src/runs/RUN_2026-03-04_15-08-00/`. There is no `pex/` directory for
the divider anywhere in the repository, so there is nothing for it to include.

It is therefore a **pre-layout** gate-level deck, and a much weaker one than
`tb_DSM_N_FREQ_DIV_gate.spice`: its transient is 250 ns and its `.meas` lines
capture a single output period, 103.335 ns, rather than the five-cycle limit
cycle. It ran clean (814 s, 198 MB, exit 0) and is listed here only so the
distinction is on record. **Do not count it as post-layout coverage.**

Post-layout coverage is therefore four blocks, not five.

## The composite PFD+CP+LF, the last extracted block without a deck (2026-12-27)

`pex/PFD_CP_LF__PFD_CP_LF` had an extraction and no testbench, so the composite
block was the one place where a laid-out, extracted cell had never been
simulated. That is now closed. Every one of the **seven extracted blocks** in `pex/`
now has a post-layout deck - `BANDGAP_REF`, `CHARGE_PUMP_V2`, `LOOP_FILTER`
(the pump and filter share `tb_CP_LF_PEX`), `DSM_N_FREQ_DIV`, `LC_VCO_NOIND`,
`PHASE_FREQ_DET` and now `PFD_CP_LF`.

This block carries 212 devices, 611 parasitic capacitors and **16 515 parasitic
resistors** - more R than any block except the loop filter alone.

### The version trap, and how the baseline was built

The obvious baseline - today's `simulations/LC_VCO_FPLL_tb.spice` - is the wrong
one. Today's netlist carries the **revised fifth-order** loop filter, while the
GDS that was extracted carries the **pre-revision third-order** one:

| | capacitors | resistors |
|---|---|---|
| today's netlist | 4 (m = 4, 2, 1, 48) | 373.9 um, 367 um, 1034.3 um |
| the extracted layout | 2 (m = 4, 16) | 407.2 um, 407.2 um |

Running that pair would change the filter *and* the parasitics in one step and
attribute the whole difference to parasitics. That is exactly the mistake that
produced the retracted "matching is worth roughly 10 dB" claim, and it is not
being repeated.

The baseline is therefore composed from **git commit `9de86e7` (2026-09-26)**,
the last netlist whose filter still matched the drawn layout.
`scripts/mk_pfdcplf_pre.py` extracts the three subcircuits from that commit,
checks six device signatures against `spice/PFD_CP_LF.spice` - the netlist LVS
holds the layout to - and **writes nothing if any check fails**:

- `PHASE_FREQ_DET` - byte-identical to today's
- `CHARGE_PUMP` - as-fabricated, M9 163.6 um/ng20, M5 40.7 um/ng5
- `LOOP_FILTER` - pre-revision, C2 m = 4, C1 m = 16, R1 = R2 = 407.2 um

All six pass. The two decks are otherwise identical apart from the netlist
include, the subcircuit name and the output filename.

### What the parasitics cost

Stimulus is a 10 MHz reference with the feedback edge 2 ns late, so UP pulses
dominate and `V_CTRL` integrates upward - the same arrangement
`tb_CP_LF_PEX.spice` uses. `tran 1n 6u`. Pre 14 s wall; post **274 s**, about
20x slower, which is the 16 515 resistors.

| measure | pre-layout | post-layout | change |
|---|---:|---:|---:|
| V_CTRL at 1 us | 174.922 mV | 176.908 mV | +1.986 mV |
| V_CTRL at 6 us | 406.348 mV | 401.348 mV | -5.000 mV |
| V_CTRL peak | 442.989 mV | 431.936 mV | **-11.053 mV (-2.49 %)** |
| peak occurs at | 5.9264 us | 5.9321 us | +5.7 ns |
| V_CTRL floor | 3.241 mV | 4.712 mV | +1.471 mV |
| I_DD mean, 1-6 us | 110.461 uA | 111.057 uA | +0.596 uA (+0.54 %) |
| wall time | 14.0 s | 274.2 s | 19.6x |

The figure that matters is the integrating slope over 1-6 us, because that is
what sets loop gain:

| | slope |
|---|---:|
| pre-layout | 46.285 mV/us |
| post-layout | 44.888 mV/us |
| change | **-3.02 %** |

**Extraction costs this block 3 % of its integrating slope and nothing else of
consequence.** Supply current is flat to half a percent, so the charge is not
being burned - and a 3 % slope loss at constant current is a 3 % rise in the
capacitance at the filter node, which is what 611 parasitic capacitors across a
cell whose whole job is a capacitor bank would do. That reading is inference
from the two numbers, not a separate measurement; what is measured is the slope
and the current.

A 3 % capacitance rise lowers loop bandwidth by roughly the same 3 % and lifts
phase margin slightly - the safe direction. Against the 195.6 kHz / 59.3 deg of
the integrated run, 3 % is far inside the 80-300 kHz and 50-60 deg spec bands,
so this does not threaten the design.

> **Only `V_CTRL` and supply current are probed.** Internal node names differ
> between a composed netlist and an extracted one, so probing anything else
> would compare two different nodes. This bounds the block at its terminals,
> which is what it is for.

## The VCO post-layout, measured as a tuning curve (2026-12-27)

The earlier table reports a single post-layout VCO number, -60.0 MHz at one bias
point, and flags it as the result worth acting on. This is that measurement done
properly: the same five bias points on both netlists, the same integration
method, the same startup condition, and the extraction's one parameter error
corrected. **No VCO device is modified.** The flow is the only one available -
Magic cannot extract a spiral inductor, so `LC_VCO_NOIND` is extracted without
it and the EM-derived `spice/4nH_INDUCTOR.spice` is attached externally.

Method: `analysis/loop/kvco_corners.py --pex --gear`, `tran 10p 400n 200n`,
interpolated edge count over the settled window, typical corner, 27 C.

| V_CTRL | pre-layout | post-layout | shift | implied dC on tank |
|---:|---:|---:|---:|---:|
| 0.600 V | 2.4160 GHz | 2.3556 GHz | -60.4 MHz | +56.3 fF |
| 0.800 V | 2.4380 GHz | 2.3763 GHz | -61.7 MHz | +56.0 fF |
| 0.839 V | 2.4429 GHz | 2.3809 GHz | -62.0 MHz | +56.0 fF |
| 1.000 V | 2.4644 GHz | 2.4010 GHz | -63.4 MHz | +55.8 fF |
| 1.210 V | 2.4918 GHz | 2.4263 GHz | -65.5 MHz | +55.8 fF |
| K_VCO | 120.9 MHz/V | 111.4 MHz/V | -7.9 % | |

**The implied capacitance is constant at +56 fF across the whole range**, while
the frequency shift grows from -60 to -65 MHz. That is the signature of a fixed
parasitic capacitance rather than anything bias-dependent: a fixed dC moves a
higher frequency further, and 1/(2*pi*sqrt(LC)) reproduces all five rows off one
number. The 7.9 % drop in K_VCO is the same effect - a larger fixed capacitance
dilutes the varactor's share of the tank.

### The consequence, stated carefully

| | f at the 1.210 V rail | margin vs 2.448019 GHz |
|---|---:|---:|
| pre-layout | 2.4918 GHz | **+43.8 MHz** |
| post-layout | 2.4263 GHz | **-21.7 MHz** |

**At the typical corner the extracted VCO cannot reach the carrier the loop
needs.** Reaching 2.448019 GHz would take V_CTRL = 1.405 V, extrapolating at
111.4 MHz/V; the supply is 1.2 V, so that voltage does not exist on this chip.
The pre-layout design clears the target by 43.8 MHz and the parasitics spend all
of it and 21.7 MHz more.

What this does **not** establish is that the fabricated loop fails to lock. The
integrated top level has never been post-layout simulated and is out of scope,
so the loop-level consequence is inference from a block measurement. It is
consistent with, and sharper than, the capacitance limit `CORNER_TUNING_RANGE.md`
found at `cap_wcs` - that was worst-case capacitance at nominal layout, this is
nominal capacitance with extracted layout, and they stack.

### Three deck defects found on the way, all fixed

**1. `wfeed` was lost in extraction.** The schematic and `spice/LC_VCO.spice`
both set `wfeed=10.0e-6` on the `cap_rfcmim` tank capacitor. Magic cannot infer
it from geometry, so the extracted netlist omitted it and the model fell back to
its 2e-6 default:

| | extracted default | schematic |
|---|---:|---:|
| C_ox | 7.8167 fF | 8.4967 fF |
| R_mim | 0.6014 ohm | **0.2169 ohm** |
| L_feed | 6.519 pH | 3.503 pH |

Worth only -0.78 MHz, and in the direction that made the *uncorrected* netlist
read high - so it was never the explanation for the 60 MHz. The 2.8x series
resistance error was costing tank Q for no reason. Restored in
`LC_VCO_NOIND.pex_sim.spice`, which is already a documented hand-made simulation
copy; the header records both edits. **Re-extracting that file drops this
again.**

**2. The extracted core does not self-start.** With `gmin` stepping, true `gmin`
stepping and source stepping all failing, ngspice's transient op lands on the
exactly balanced equilibrium of a noiseless differential pair and stays there -
FOUT sat flat at 1.1168 V for a full 400 ns, reporting "no oscillation". The
archived decks never hit this because they ramp V_CTRL 0.4 -> 0.8 V and the ramp
itself kicks the tank; but that pins the bias at 0.8 V and so cannot sweep. The
sweep decks now carry a 200 ps, 100 uA differential current pulse that is over by
1.2 ns. **Verified inert**: pre-layout reads 2.4429 GHz at 0.839 V with and
without it, identically.

**3. The inductor is wired in opposite orientations in the two archived decks.**
The EM model is not symmetric between its terminals - the port self-terms differ
by 10 %, which is the real spiral's underpass. The pre-layout cell wires it
`OUTn OUTp`, the archived `LC_VCO_PEX_tb.spice` wires it `OUTp OUTn`. This was a
genuine risk to the comparison and turns out **not to be material**: see the
cross-check below, which bounds it under 0.4 MHz. The sweep decks use the
pre-layout orientation on both sides.

### Why these numbers can be trusted

Two confounds were checked and one was real:

- **Integration method matters more than expected.** `gear` against the default
  trapezoidal rule moves the pre-layout answer by -13.8 MHz on its own
  (2.4567 -> 2.4429 GHz at 0.839 V). Had the two archived decks differed in
  method, a fifth of the 60 MHz would have been an artifact. **Both set
  `method=gear`**, so the archived comparison is clean on that axis, and
  everything above is `gear` on both sides.
- **Both archived numbers are at V_CTRL = 0.800 V.** Both decks use the
  identical `PULSE(0.4 0.8 10n 90n 1n 1s 2s)` with `tran 10p 500n 100n`, so
  V_CTRL is constant at 0.8 V across the entire measured window. The archived
  -60 MHz is a like-for-like comparison, which could not be assumed before.

Agreement with the archived decks at that bias point:

| | this sweep | archived deck | difference |
|---|---:|---:|---:|
| pre-layout | 2.4380 GHz | 2.437439 GHz | +0.56 MHz |
| post-layout | 2.3763 GHz | 2.377439 GHz | -1.14 MHz |

Of the post-layout -1.14 MHz, the `wfeed` correction accounts for -0.78 MHz,
leaving -0.36 MHz for inductor orientation and the shorter window. The
pre-layout sweep also reproduces `CORNER_TUNING_RANGE.md` exactly on
trapezoidal: 2.456718 GHz against its 2.4567 at the same point.

Reproduce with:

```bash
cd analysis/loop
python3 kvco_corners.py       --corners typ --volts 0.600,0.800,0.839,1.000,1.210 --jobs 1 --gear
python3 kvco_corners.py --pex --corners typ --volts 0.600,0.800,0.839,1.000,1.210 --jobs 1 --gear
```

> **Use `--jobs 1`.** ngspice spawns about seven OpenMP threads per process, so
> the default `--jobs 6` oversubscribes an ordinary laptop badly - a point that
> takes 18 s alone took 11 m 54 s with two running, burning 81 minutes of CPU
> for 36 seconds of work. Sequential is both faster and leaves the machine
> usable.

## What this does and does not cover

- Typical corner only, as with the pre-layout sweep.
- `LC_VCO_PEX_tb` simulates the extracted `LC_VCO_NOIND` core together with the
  EM-derived `4nH_INDUCTOR.spice` model, since the spiral is not extracted by
  Magic. The 60 MHz shift is therefore interconnect parasitics in the core, not
  a change in the inductor.
- The `PFD_CP_LF` pair compares the **pre-revision third-order** filter on both
  sides, because that is what the extracted GDS holds. The revised fifth-order
  filter has never been laid out at composite level and cannot be extracted.
- The charge pump was re-extracted with Magic 8.3.685 while the other blocks
  were extracted with 8.3.681. The control above bounds what that is worth.

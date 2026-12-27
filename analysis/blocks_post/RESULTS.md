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

### Still pending: the functional run at the shipped channel

The comparison above says what extraction changed. It does **not** say the
divider works, because `stimuli_test.cir` loads an all-zero word - hence
divide-by-248 rather than the shipped 244.8. `tb_DSM_N_FREQ_DIV_gate_PEX.spice`
mirrors `tb_DSM_N_FREQ_DIV_gate.spice` exactly - `stimuli_v1_244p8.cir`, word
`0x01e6`, N = 244.800000, same `freq_in` period and timestep - with only the
netlist swapped, and answers that. It reached 255 of 1000 ns before the
container stopped and has to be re-run; budget about 2.5 hours.

### The two results worth acting on

**The VCO loses 60 MHz.** That is by far the largest post-layout shift here, and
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

## What this does and does not cover

- Typical corner only, as with the pre-layout sweep.
- `LC_VCO_PEX_tb` simulates the extracted `LC_VCO_NOIND` core together with the
  EM-derived `4nH_INDUCTOR.spice` model, since the spiral is not extracted by
  Magic. The 60 MHz shift is therefore interconnect parasitics in the core, not
  a change in the inductor.
- `pex/PFD_CP_LF__PFD_CP_LF` exists but has no testbench, so the composite block
  has an extraction and no post-layout result.
- The charge pump was re-extracted with Magic 8.3.685 while the other blocks
  were extracted with 8.3.681. The control above bounds what that is worth.

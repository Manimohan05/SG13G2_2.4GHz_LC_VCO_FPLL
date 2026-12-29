# Reference spur: mechanism found and fixed

**Result: −40.2 dBc → −63.1 dBc typical, −61.2 dBc at the worst corner.**
The −60 dBc target is met by a **loop-filter change alone**. The charge pump, PFD,
divider and VCO are untouched.

Tooling: ngspice in the IIC-OSIC-TOOLS container, IHP SG13G2,
`cornerMOSlv`/`cornerMOShv`/`cornerRES`/`cornerCAP`, 2 µs transients at ~1.0 M points
each, plus AC transimpedance for phase margin. Decks and scripts are in this directory.

## The mechanism

The loop filter has **no capacitor on the charge-pump output node.** From the shipped
netlist `spice/LOOP_FILTER_v1.spice`:

```
RR1 net1 IN ...      CC1 net1 GND     56.20 pF  behind 52.8 kOhm
RR2 OUT  IN ...      CC2 OUT  GND      2.09 pF  behind 52.8 kOhm
```

`IN` is the pump output. Both capacitors sit *behind* a 52.8 kΩ resistor, so a current
pulse arriving at `IN` has nothing to charge and develops a voltage across
R1∥R2 ≈ 26.4 kΩ instead. A type-II filter needs the small capacitor as a **shunt on
`IN`** precisely to absorb that pulse.

With realistic coincident UP/DN reset pulses (348 ps / 331 ps, the widths measured from
the real PFD) at the 10 MHz reference, **V_CP swings from 0.31 V to 0.77 V on every
reference edge** - 467 mV peak-to-peak. Both current sources leave saturation during
the pulse, so the up and down charges stop cancelling, and what is left is 4.69 mV of
10 MHz ripple straight on the VCO control node. See `images/results/refspur_fix.png`.

## Why the earlier DC measurement missed it

The DC sweep in `analysis/cp_matching/` found 5.8 % static current mismatch, predicting
only **−105 dBc** - about 1800x too small to explain the measurement. That sweep holds
V_CP fixed, so it structurally cannot see a mechanism caused by V_CP *moving*.

What that justifies is narrow: **the fixed-V_CP mismatch number is not a predictive
instrument for this spur.** It does not justify the stronger claim this section used to
make - that matching is irrelevant. `analysis/loop/RESULTS.md` section 3 later measured
matching directly and found it worth **about 10 dB**, by holding the filter roughly
fixed (|F(10 MHz)| 270 → 314 Ω, I_CP 36.9 → 50.8 µA, together ~4 dB of expected
degradation) while improving matching 30x: the spur still went −62.2 → −68.2 dBc.

Both results stand, because they are about different quantities. The DC sweep reports
mismatch at one V_CP. The mismatch that sets the spur is the instantaneous one *during*
the pulse, while V_CP traverses 0.31 → 0.77 V with both sources out of saturation - far
larger than 5.8 %, and invisible to a fixed-bias sweep. Better device matching improves
the mismatch at every V_CP, the excursion included, which is why it buys 10 dB even
though the fixed-bias number predicts −105 dBc.

So the mechanism identified below - no shunt capacitor on V_CP, hence the excursion - is
the dominant one, and the filter fix for it works on its own. Matching is a real second
lever worth ~10 dB, not a non-factor. Both routes stop at the same floor: the
switching-charge asymmetry measured by `analysis/loop/pulsed_pump.py`, 0.23 pC up
against 0.07 pC down, set by device geometry.

## Calibration against the paper

Narrowband FM, K_VCO = 120 MHz/V, f_ref = 10 MHz:

    spur(dBc) = 20*log10( K_VCO * V_ripple,peak / (2*f_ref) )

The as-built ripple gives −31.0 dBc against the paper's measured −40.2 dBc, i.e. the
model is 9.2 dB pessimistic - the expected sign and size, since the deck drives fully
coincident UP/DN pulses whereas a PFD in lock produces partly cancelling ones. All
numbers below are quoted as **deltas from the measured −40.2 dBc**, which removes that
offset. The deltas are what the simulation actually measures.

## The fix

| | as-built | final |
|---|---|---|
| C_p shunt on V_CP (18.63 µm cmim) | **none** | **8 units, 4.19 pF** |
| C1 (48.34 µm cmim) | 16 units, 56.20 pF | 20 units, 70.25 pF |
| R2 (407.22 µm rppd) | 1 unit, 52.8 kΩ | 2 units, 105.6 kΩ |
| R1, C2 | unchanged | unchanged |

Device values were **measured from the PDK models**, not assumed (`rc_meas.spice`):
R = 52.815 kΩ per unit, C1 = 56.20 pF at m=16, C2 = 2.094 pF at m=4. The
`-14840.7` annotation in the old netlist is a stale artifact; re-netlisting now emits
the correct `52.81k` / `105.6k`.

### Cross-validation

Three independent methods agree on the improvement at typical:

| method | improvement |
|---|---|
| transient ripple at 10 MHz | 22.9 dB |
| AC transimpedance abs(Z) at 10 MHz | 23.2 dB |
| analytic RC model | 22.9 dB |

The analytic model predicted this exact configuration at −63.1 dBc before the transient
was run, which then measured −63.1 dBc.

## Corners

All three corners pass. 2 µs transient each, ~1.0 M points; phase margin from AC
analysis with the real PDK devices.

| corner | as-built ripple | final ripple | improvement | **spur** | phase margin |
|---|---|---|---|---|---|
| ss, −40 °C | 6104.4 µV | 542.0 µV | 21.0 dB | **−61.2 dBc** | 47.2° |
| tt,  27 °C | 4690.8 µV | 337.4 µV | 22.9 dB | **−63.1 dBc** | 44.3° |
| ff, 125 °C | 3898.3 µV | 229.2 µV | 24.6 dB | **−64.8 dBc** | 39.6° |

Worst corner **−61.2 dBc** against a −60 dBc target.

The ff pair was re-run with a 0.01 Ω series resistor on the supply and looser tolerances
(`reltol=1e-3`, `abstol=1e-13`, `trtol=7`): at the fast corner the ideal voltage source
makes `vdds#branch` stiff and the original deck aborted at 9.08 ns. Both the as-built
and the final deck were re-run with identical options so the comparison stays fair.

## Layout feasibility

This drove the final choice as much as the electrical result did. Geometry is taken
from the shipped `gds/blocks/LOOP_FILTER.gds` instance placement (`layout_fit.py`):

- There is a **free region of 44.7 x 96.8 µm** between the two `rppd` blocks
  (x 110.6...155.3, y -7.9...88.9).
- **C_p = 8 units drops straight into it** as a 2x4 array on the C2 array's existing
  22.31 µm pitch - 42.2 x 86.7 µm. C_p costs no cell growth at all.
- **C1 16 to 20 needs a 5th row**, growing the cell from 216.4 µm to 268.4 µm (+24 %).

The loop filter sits rotated inside `PFD_CP_LF` (219.1 x 260.3 µm), whose left edge is
already on the die boundary, so LF height grows the **width** of `PFD_CP_LF`:
219.1 to 271.1 µm.

This is why the more conservative filters were rejected. Holding phase margin >= 45 deg
at *every* corner needs C1 = 25-28 units (`robust2.py`, cheapest 1.61x capacitor area),
which is 7 rows - cell height 216 to 372 µm (+72 %) and `PFD_CP_LF` 219 to 375 µm.
That is almost certainly not placeable on this die.

## The trade that remains

The spur target is met at every corner, but **phase margin falls from ~58-59 deg to
39.6 deg at the fast corner** (44.3 deg typical, 47.2 deg slow). The loop is still
stable and this is a workable value for a type-II PLL, but it is less conservative than
the as-built design. Buying >= 45 deg everywhere costs 1.6-1.8x capacitor area, which
the floorplan will not take. **This is a deliberate spec relaxation and should be an
explicit decision, not an oversight.**

## Routes tried and rejected

- **Halving I_CP to 24.5 µA.** Buys 6 dB of ripple for free, but lowers f_c, forcing a
  larger R1 which costs phase margin. Under the same all-corner constraint it needs
  **2.00x** capacitor area - worse than the filter-only route, and it touches the
  charge pump as well.
- **Moving C2 to be the shunt** (variant B). Drops V_CP excursion 467 to 58 mV but
  removes the post-filter, so V_CTRL ripple gets *worse*. The as-built R2-C2 post-filter
  is doing useful work and must be kept.
- **Keeping C1 at 16 units.** With I_CP unchanged there is no configuration meeting
  −60 dBc at PM >= 45 deg (`c1fixed.py`). C1 must grow.

## The other spur mechanism

Fractional spurs are a separate mechanism, analysed in `analysis/fracspur/`. The new
filter helps them too (its extra pole adds high-frequency rejection), but the dominant
factor there is the divider architecture, not the filter.

## Status

- [x] Mechanism identified and cross-validated three ways
- [x] All three corners simulated and passing
- [x] `xschem/loop-filter/LOOP_FILTER.sch` updated (original in `v1_original/`)
- [x] `spice/LOOP_FILTER.spice` regenerated from the schematic (original in `LOOP_FILTER_v1.spice`)
- [ ] **Layout not updated.** Needs: place the 2x4 C_p array, add the 5th C1 row,
      redraw R2 as a 2x serpentine, reroute, then fresh DRC + LVS, then top-level
      re-placement of `PFD_CP_LF` and fresh top-level DRC + LVS.

## Files

| file | what it is |
|---|---|
| `cp_tran.spice` | as-built filter, the calibration point |
| `cp_tran_D2/D4/D8/D16.spice` | C_p sweep establishing the trend |
| `cp_tran_A_*/cp_tran_G_*.spice` | as-built vs final, across corners |
| `cp_tran_A_ff_fix/G_ff_fix.spice` | the ff pair with the supply-stiffness fix |
| `filt_ac_G_*.spice` | AC transimpedance for phase margin |
| `rc_meas.spice` | measures the real R and C from the PDK models |
| `robust2.py`, `c1fixed.py`, `margin.py` | design-space search under corner spread |
| `layout_fit.py` | geometric feasibility from the shipped GDS |
| `corners_final.py`, `plot_refspur.py` | results table and the figure |
| `images/results/refspur_fix.png` | three-panel figure for the paper |
| `pump_vs_filter.py` | reference-spur cost of the charge-pump revert |


## What the charge-pump revert costs in reference spur: nothing measurable

Measured 2026-12-22 with `pump_vs_filter.py --vcp 0.84`, at the settled V_CTRL
rather than the 0.60 V the published mismatch figure used. Three configurations,
all regenerated locally so the comparison does not depend on an archived file.
2 us transient, `mos_tt` 27 C, real PDK devices, PFD emulated in lock with the
measured 348 ps UP / 331 ps DN reset widths - the 17 ps asymmetry is itself a
charge-imbalance term, so it is reproduced rather than idealised.

| configuration | V_CTRL ripple @ 10 MHz | V_CP p-p |
|---|---:|---:|
| as-fabricated pump + final 5th-order filter (the revert) | 417.0 uV | 52.1 mV |
| revised pump + final 5th-order filter | 417.6 uV | 52.5 mV |

**The revert costs +0.012 dB.** 417.0 uV against 417.6 uV is 0.14 %, which is
below anything the run resolves. So reverting the pump to the fabricated sizes
is free in reference-spur terms.

That is not obvious, because the revert takes DC current mismatch from +0.4 %
to -10.9 %. The reason it does not show up here is that the 10 MHz ripple is set
by the UP/DN *timing* asymmetry and by the filter's transimpedance at 10 MHz,
not by the DC mismatch: both pumps see the same 17 ps skew and the same
|F(10 MHz)| = 314.4 Ohm. `verify_netlists.py` reaches the same conclusion from
the other direction - it reports an identical -60.9 dBc reference-spur line for
both pumps, because that line is a filter term and is blind to mismatch. The DC
mismatch instead shows up as static phase offset, which this deck does not
measure.

### Deck A, the published-filter anchor, does not converge

The third configuration - as-built pump + published filter, intended as the
-40.2 dBc absolute anchor - **stops at 3.29 ns of a 2 us run**, before the UP/DN
pulses start at 10 ns, so it reports the DC solution: exactly 0 uV of ripple and
0 mV of V_CP swing. The first version of the script divided by that zero and
printed a cheerful +129.4 dBc.

The cause is physical, not a typo: the published filter puts **no capacitor on
the pump output at all**. `spice/LOOP_FILTER_v1.spice` has C1 behind R1 and C2
behind R2 and nothing at `IN`, so VCP is a purely resistive node driven by two
switched current sources, and `method=gear` does not converge on it. The final
5th-order filter adds `XCP VCP 0 cap_cmim m=4` directly at that node, which is
what makes V1F and REVF solve.

`ripple()` now raises `Truncated` unless the transient reaches 98 % of `TSTOP`,
and the script reports deck A as non-convergent instead of inventing an anchor.
ngspice writes whatever it reached and still exits 0, so this failure mode is
silent by default - any deck here that reports suspiciously round numbers should
be checked for its final timestamp first.

The `_pvf_*.txt` data files are ~93 MB each and are not committed; rerun the
script to regenerate them. The generated `_pvf_*.spice` decks are kept.

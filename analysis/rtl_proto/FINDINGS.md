# Step-1 multi-modulus divider — prototype, simulation and timing

Prototype only. **Nothing in `xschem/`, `spice/`, `gds/` or `xschem/dsm/src/` was
modified.**

## Result in one line

The architecture **works** — exact step-1 modulus, verified in simulation — but it
**does not close timing at 2.44 GHz in SG13G2 standard cells**, and no amount of RTL
restructuring will change that. The full-rate logic has to be custom.

## What was built

| File | Purpose |
|---|---|
| `johnson_div4.v` | Synchronous ÷4, four phases one VCO period apart |
| `mmd_phase_switch.v` | `N = 8·M + S`, step 1, via glitch-free phase switching |
| `tb_mmd.v` | Counts VCO cycles per output period for every (M, S) |
| `syn.ys`, `sta.tcl` | Yosys synthesis and OpenSTA timing |

## Functional verification — passes exactly

```
   M   S   expected   measured   result
  30   0        240        240         OK
  30   1        241        241         OK
  30   2        242        242         OK
  30   3        243        243         OK
  30   4        244        244         OK
  30   5        245        245         OK
  30   6        246        246         OK
  30   7        247        247         OK
  31   0        248        248         OK
  31   1        249        249         OK
  31   2        250        250         OK
```

Continuous, step 1, across the range a MASH 1-1-1 needs. The granularity problem is
solved *in principle*.

### Two bugs worth recording

**The −3 bug.** The first version measured −3 VCO cycles per swallow instead of +1.
Cause: the mux select was changed on the falling edge of the selected phase, but the
*next* phase is still high at that instant, so the mux output jumps back up and the
counter loses a whole divided-clock edge — worth 4 cycles. Net +1 − 4 = −3. This is
the classic phase-switching hazard. The fix is to switch only while `ph[sel]` and
`ph[sel+1]` hold the same level; they agree for exactly one VCO cycle in each half
period, and switching inside that window produces no edge at all.

**Reset.** `rst` was initialised high in the testbench, so the asynchronous reset
blocks never saw a *posedge* and `sel` stayed at `x`, leaving the mux output undefined
and the whole divider dead. Testbench issue, not RTL.

## Synthesis

Against `sg13g2_stdcell_typ_1p20V_25C`:

| | |
|---|---|
| Cells | 80 |
| Area | ≈ 1340 µm² |
| Flip-flops | 14 |
| Phase mux | 2 × `sg13g2_mux4_1` |

Small — area is not the problem.

## Timing — this is the blocker

**The fundamental budget at 2.44 GHz:**

```
VCO period                    409.8 ps
sg13g2_dfrbpq clk->Q         -205.5 .. -236.8 ps
sg13g2_dfrbpq setup          -124.0 ps
                             ------------------
logic budget between flops     49 .. 80 ps
```

Against the cheapest cells in the library:

| Cell | Delay | Fits in the budget? |
|---|---|---|
| `sg13g2_inv_1` | 29 ps | **yes** |
| `sg13g2_nor3_1` | 61 ps | no |
| `sg13g2_xnor2_1` | 97 ps | no |
| `sg13g2_nand2_1` | 112 ps | no |
| `sg13g2_mux4_1` | 366 ps | no |

**At 2.44 GHz this library affords roughly one inverter of logic between flip-flops.
Not a NAND. Not a 2:1 mux.**

That is why the existing `Divide_by_4.v` works: it is two bare toggle flip-flops with
nothing in between. It is also why every attempt to add full-rate control logic fails.

### Measured progression

| Version | Worst slack | Critical path |
|---|---|---|
| Safe-window computed through the phase mux | **−761 ps** | DFF → `mux4` → `xnor2` → `nand4` → `xnor2` |
| Safe-window reduced to `XNOR(q0^q1, sel[0])`, mux moved to the clock path | **−394 ps** | DFF → `nor3` → `nor3` → `nand2` → `xnor2` |
| Best conceivable restructure (one-hot select, toggle-maintained safe flag) | ≈ **−20 ps** (estimated) | DFF → 2:1 mux → DFF |

Even the most aggressive restructure — one-hot phase select maintained as a rotating
ring, and the safe flag maintained as its own toggle rather than recomputed — lands at
roughly 430 ps against a 410 ps period. Knife-edge at best, with zero margin for
placement, routing, or the slow corner.

## Correction to earlier advice

I previously said the step-8 → step-1 divider change was "synthesised RTL only, no
analog layout". **That was wrong**, and this timing analysis is why. Swallowing a
single VCO cycle requires decision logic in the 2.44 GHz domain, and that domain has
no room for logic in this standard-cell library.

Realistic options:

| Option | Benefit | Cost |
|---|---|---|
| **Custom / CML ÷4 + phase mux** | Full 18 dB | Analog design and layout, not RTL |
| **Phase-switch after a ÷2** (swallow 2 cycles) | ≈ 12 dB, step 2 | Still needs full-rate ÷2, logic at 1.22 GHz — feasible in standard cells |
| **Keep step 8, improve elsewhere** | 0 dB on granularity | No divider work |

The middle option is the interesting one: at 1.22 GHz the period is 820 ps, giving a
logic budget of roughly 460 ps — comfortable for the control logic. It yields a
modulus step of 2 rather than 1, worth 20·log₁₀(4) ≈ 12 dB instead of 18 dB, and it
still supports a multi-bit modulator over a reduced range.

## Caveats

- Timing is pre-layout, ideal clock, typical corner. Real numbers will be worse:
  clock network delay, routing parasitics, and the slow corner (1.08 V, 125 °C) all
  subtract further.
- `out_q` is sampled in the full-rate domain to detect the start of an output period.
  That is a clock-domain crossing and needs a proper synchroniser before this is
  anything more than a prototype.
- No power analysis.
- The MASH 1-1-1 has not been wired to this divider yet; that was the next step and
  is now blocked pending a decision on the architecture above.

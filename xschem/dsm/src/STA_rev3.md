# Revision-3 divider: static timing

Run 2026-12-20. OpenSTA 3.1.0, IHP SG13G2 stdcell liberty, pre-layout
(ideal clock network, no wire parasitics). Clock `freq_in` at 2.44 GHz,
period 0.4098 ns, matching `my_constraints.sdc`.

Reproduce:

    cd xschem/dsm/src
    sed -E 's/^(  wire) signed /\1 /' _rev3_syn.v > _rev3_sta.v
    sta -exit _sta_rev3.tcl

(The `signed` strip is required because OpenSTA's Verilog reader rejects
signed wire declarations. Same preprocessing as `_rev2_sta.v`.)

## Result: rev-3 does not meet timing at the slow corner

| corner | rev-1 (as fabricated) | **rev-3** |
|---|---:|---:|
| slow, 1.08 V, 125 °C | −0.08 ns **FAIL** | **−0.23 ns FAIL** |
| typ, 1.20 V, 25 °C | +0.10 ns | **+0.0032 ns** |
| fast, 1.32 V, −40 °C | +0.21 ns | +0.15 ns |

Two separate facts here, and they need to be kept apart:

1. **The slow-corner failure is pre-existing.** Revision 1 - the divider on
   the fabricated chip - also misses at 1.08 V / 125 °C, by 80 ps. This
   project has never had a timing-clean divider at that corner. Revision 3
   did not introduce the problem.

2. **Revision 3 makes it about 3x worse, and removes the typical-corner
   margin.** +0.10 ns of typical slack becomes +0.0032 ns. Three picoseconds
   will not survive clock-tree insertion delay, skew, or wire parasitics, so
   in practice rev-3 is not placeable-and-routable as synthesised - it would
   fail at typical too, not only at slow.

## The failing path

Identical at every corner: a single toggle flip-flop in the VCO-rate domain,
its own Q inverted back to its own D.

    _907_/CLK -> _907_/Q   360.8 ps   (sg13g2_dfrbpq_1, slow corner)
    _402_/Y                 79.4 ps   (sg13g2_inv_1)
    _907_/D setup          200.2 ps
    ------------------------------------
    required               640.4 ps
    available              409.8 ps
    slack                 -230.6 ps

**A single standard-cell flip-flop cannot divide 2.44 GHz at the slow corner
in this library.** 640 ps of unavoidable flop delay against a 410 ps period.
This is a cell-library limit, not congestion or routing, so place-and-route
cannot recover it and there is no point running P&R on this netlist as it
stands.

## Drive strength does not fix it

The library offers only two strengths (`_1`, `_2`). Mapping *every* flop to
`sg13g2_dfrbpq_2`:

| corner | rev-3 `_1` | rev-3 all `_2` |
|---|---:|---:|
| slow | −0.23 ns | −0.16 ns |
| typ | +0.0032 ns | +0.05 ns |

Worth 70 ps at slow and 47 ps at typical - helpful, still failing. The load
on the critical net is one inverter, so clk-to-Q is close to intrinsic and
upsizing cannot move it much.

## What would actually fix it

The first divide-by-2 must come out of the standard-cell domain. Options, in
rough order of effort:

- **Custom TSPC or CML divide-by-2** on the VCO output, feeding the
  synthesised logic at <= 1.22 GHz. This is the conventional solution and it
  is what the VCO buffer already half-does.
- **Re-time so no VCO-rate flop closes a loop** - the Johnson counter in
  `johnson_div4.v` is the structure to attack.
- **Relax the sign-off corner.** If 1.08 V is not a real operating condition
  (nominal is 1.20 V), sign off at 1.14 V or at typical and state it. Note
  this is the status quo: rev-1 shipped failing the same corner.

## Caveat

Pre-layout numbers. Every figure above will degrade once a clock tree and
parasitics exist. Treat them as an upper bound on achievable slack, not a
prediction.

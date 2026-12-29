# Revision-4 divider: static timing

Run 2026-12-29. OpenSTA, IHP SG13G2 stdcell liberty, pre-layout (ideal clock
network, no wire parasitics).

> **Status: closed, and not part of the design.** This answers a question that
> was open - whether revision 3's divider can be built at all. It can. It is
> not an improvement to ship: revision 4 is bit-exact to revision 3, and the
> README concludes revision 3's modulus sequence is the worse of the two once
> the loop is re-tuned (TIE 11.34 ps for revision 1 against 12.62 ps for
> revision 3, because the cleaner sequence pushes the phase detector into its
> high-gain region). Revision 4 inherits that verdict, so there is no reason
> to implement it and no LibreLane run should be spent on it. Nothing in
> `xschem/`, `spice/`, `gds/` or `simulations/` uses any of this.
>
> What does carry over independently: the divide-by-2 cell as a reusable
> full-rate prescaler, and the two LC-VCO findings below - its second output
> buffer already generates an unrouted complementary clock, and it does not
> oscillate at the slow process corner below 1.20 V.

Revision 4 is revision 3 with the full-rate divide-by-2 moved out of the
standard-cell domain into a custom cell, plus three retimings in the
phase-switch core that this exposed. See `mmd_div2_hard.v`,
`mmd_phase_switch_r4.v`, and `analysis/div2_frontend/FINDINGS.md`.

Reproduce:

    cd xschem/dsm/src
    yosys -q _syn_rev4.ys
    sed -E 's/^(  wire) signed /\1 /' _rev4_syn.v > _rev4_sta.v
    LIB=/foss/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib \
      PER=0.8197 sta -exit _sta_rev4.tcl

## What revision 3's report did not say

`STA_rev3.md` reports one failing path, the 2.44 GHz toggle flop, and nothing
about the logic below it. That was not because the logic was clean. The
divided clock was never declared to OpenSTA, so every path inside
`mmd_phase_switch` was unconstrained and simply not reported.

Constrained at 820 ps, the revision-3 core as written misses too:

| corner | rev-3 core at 1.22 GHz, as written |
|---|---:|
| slow, 1.08 V, 125 °C | −0.5555 ns **FAIL** |
| typ, 1.20 V, 25 °C | −0.0519 ns **FAIL** |
| fast, 1.32 V, −40 °C | +0.2340 ns |

So halving the clock is necessary and was never sufficient. Both problems had
to be fixed, and the second one had not previously been seen.

## Result

The 2.44 GHz domain no longer contains standard-cell logic at all. It is one
custom cell, measured in `analysis/div2_frontend/`: f_max 3.58 GHz at the slow
corner, 1.47x the 2.44 GHz requirement, and an exact division ratio of 2 on
the real LC-VCO output at every corner.

What remains in standard cells runs at 1.22 GHz, period 0.8197 ns:

| corner | rev-3 core, as written | **rev-4** |
|---|---:|---:|
| slow, 1.08 V, 125 °C | −0.5555 ns | **−0.2911 ns FAIL** |
| typ, 1.20 V, 25 °C | −0.0519 ns | **+0.1128 ns MET** |
| fast, 1.32 V, −40 °C | +0.2340 ns | **+0.3521 ns MET** |
| slow, 1.35 V, 125 °C | - | **+0.1111 ns MET** |

The worst remaining path is inside the swallow-control logic, flip-flop to
flip-flop in the divided-clock domain.

## On the 1.08 V corner

It is not an operating point of this chip. `analysis/div2_frontend/FINDINGS.md`
measures the LC-VCO at the slow process corner with an explicit differential
preset on the tank, and it does not oscillate below the nominal supply:

| VDD at slow, 125 °C | VCO |
|---|---|
| 1.08 V | kick decays, pair latches |
| 1.12 V | decays |
| 1.16 V | decays |
| 1.20 V | oscillates, 2.4053 GHz |

There is no divider requirement at a supply where the oscillator that feeds
it will not start. The slow 1.35 V row above brackets the useful case from
the other side: slow process at nominal-and-above supply meets timing with
111 ps to spare. A slow 1.20 V liberty is not shipped with the PDK, so the
corner that actually matters sits between the −0.2911 ns and +0.1111 ns rows
and is not directly measurable with these libraries.

This is also the status quo, not a new concession: revision 1, the divider on
the fabricated chip, misses 1.08 V by 80 ps.

## Functional equivalence is checked, not assumed

`_tb_r4_cmp.v` drives revision 3 and revision 4 from one clock and one
configuration word and records the number of VCO cycles in every output
period from each. At word = {offset 2, frac 1234}, N = 244.6025:

    periods compared          19942
    rev-3 mean N              244.602247
    rev-4 mean N              244.602247
    periods differing         0
    histogram, both           240:1  242:2330  244:9677  246:7531  248:403

Bit-exact. The custom divide-by-2 and all three retimings leave the sequence
of division ratios unchanged, which is what has to be true - the retimings are
pure, and the custom cell replaces a toggle flop with a toggle flop.

Shifting one sequence against the other by +/-1 or +/-2 periods makes 11 500
to 14 000 of them differ, which is only there to show the agreement above is
not an artefact of comparing two slowly-varying sequences.

Run it with:

    iverilog -g2005 -o /tmp/tbr4.vvp _tb_r4_cmp.v dsm_and_freq_divider.v \
        mmd_div2_phase.v _rev4_sim.v mmd_div2_hard.v _div2_c2mos_sim.v \
        mmd_phase_switch.v mmd_phase_switch_r4.v johnson_div4.v \
        shift_reg_serial15.v mash111.v lfsr16.v
    vvp /tmp/tbr4.vvp

## What is left, and what will not move it

The typical-corner margin is 113 ps on an ideal clock network. Clock-tree
insertion delay, skew and wire parasitics all come out of that, so this is an
upper bound, as `STA_rev3.md` says of its own numbers.

Three things were measured and do not help:

- **Giving abc a delay target.** `-D 600`, `-D 400` and `-D 250` all produce
  byte-identical slack. The mapper is not making a delay-area trade here.
- **Upsizing every flip-flop to `_2`.** Worth 13 ps at typical.
- **Thermometer-coding the swallow count** so the zero test is a bare
  register bit and the decrement is a shift. Structurally cleaner, and worse:
  +0.0194 ns typical against +0.1128 ns.
- **Replicating the high-fanout reload register.** −0.0237 ns: the extra
  guard term it needs on `sel` costs more than the split saves.

What is left on the worst path is not logic depth but drive and fanout - one
gate on it costs 263 ps where a lightly loaded one costs 80 ps. Buffer
insertion and gate resizing are exactly what OpenROAD's repair pass does and
what this yosys-plus-abc flow has none of. The next step for this block is a
LibreLane run, which `STA_rev3.md` correctly said not to spend on revision 3
"as written - it needs a custom divide-by-2 front end first". That front end
now exists.

The custom cell has no layout, so a LibreLane run also needs it abstracted:
a LEF for placement and a liberty for timing, both of which have to be
characterised from the extracted cell. None of that exists yet.

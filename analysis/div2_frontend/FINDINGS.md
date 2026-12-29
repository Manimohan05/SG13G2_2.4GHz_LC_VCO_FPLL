# A full-rate divide-by-2 front end for the rev-3 divider

Run 2026-12-29. ngspice inside `iic-osic-tools_xserver_uid_1000`, IHP SG13G2
PDK models, pre-layout (schematic-level devices, no extracted parasitics).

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

## The problem this closes

`xschem/dsm/src/STA_rev3.md` reduces revision 3 of the divider to one cell.
The modulus logic below 1.22 GHz closes timing comfortably; a single bare
toggle flip-flop in the 2.44 GHz domain does not, and cannot:

    _907_/CLK -> _907_/Q   360.8 ps   (sg13g2_dfrbpq_1, slow corner)
    _402_/Y                 79.4 ps   (sg13g2_inv_1)
    _907_/D setup          200.2 ps
    ------------------------------------
    required               640.4 ps
    available              409.8 ps   (2.44 GHz)
    slack                 -230.6 ps

640 ps of intrinsic flop delay against a 410 ps period is a cell-library
limit. Place-and-route cannot recover it, and the library's only other drive
strength (`_2`) is worth 70 ps. The first divide-by-2 has to leave the
standard-cell domain.

## Result

A buffered C2MOS divide-by-2, `div2c2b` in `div2_cells.py`, divides 2.44 GHz
at every corner with margin, and does it on the clock the LC-VCO actually
delivers rather than on an ideal one.

Sizing: `wn=4u wp=8u` in the loop, `wninv=6u wpinv=12u` on the output,
`wnclk=3u wpclk=6u` on the input clock buffers, all at `l=0.13u`.

### Speed, ideal complementary clock, 20 fF on each output

| corner | f_max | margin over 2.44 GHz | I_DD at 2.44 GHz |
|---|---:|---:|---:|
| slow, 1.08 V, 125 °C | 3.58 GHz | **1.47x** | 0.418 mA |
| typ, 1.20 V, 25 °C | 6.07 GHz | 2.49x | 0.484 mA |
| fast, 1.32 V, -40 °C | 8.99 GHz | 3.69x | 0.551 mA |

Against the standard-cell flop's 0.64x at the slow corner, which is the
-230.6 ps above expressed the same way.

### Division on the real VCO clock

`vco_iface.py` instantiates the extracted `LC_VCO` subcircuit from
`simulations/LC_VCO_FPLL_tb.spice` - the same netlist the 100 us closed-loop
run consumed - with `VCTRL` at 0.8387 V, that run's settled value, and feeds
its output buffers straight into the cell.

| corner | VCO | FOUT duty | ratio | Q | Q duty |
|---|---:|---:|---:|---:|---:|
| slow (at 1.20 V, see below) | 2.4039 GHz | 58.3 % | **1.9997** | 1.2021 GHz | 53.6 % |
| typ | 2.4628 GHz | 51.9 % | **1.9999** | 1.2314 GHz | 50.4 % |
| fast | 2.4989 GHz | 55.8 % | **2.0000** | 1.2495 GHz | 53.4 % |

### Robustness, all at the slow corner and 2.44 GHz

| | tolerated | measured need |
|---|---|---|
| input duty cycle | 35 - 70 % (fails at 30 %) | 50 - 58 % from the VCO |
| clock amplitude | down to 0.5 x VDD | 0.85 - 1.03 x VDD from the VCO |
| output load | 1.36x margin still at 50 fF per output | a few fF plus routing |
| power-up state | divides from all four (X, Y) presets | - |

## It needs no reset pin, and that is measured

`mmd_div2_phase.v` declares an asynchronous reset on the flop this cell
replaces. The cell does not need one, for two independent reasons:

1. **Functionally.** The reset on `half` only pins the first half-period.
   The `mmd_phase_switch` core below it carries its own `rst` and counts
   whatever edges arrive, so the divided clock's phase at reset release is a
   don't-care for a *frequency* divider. The worst case is a one-VCO-cycle
   phase uncertainty at startup, which a PLL acquires through.
2. **Electrically.** The cell self-starts. Preset to each of the four
   (X, Y) power-up combinations it reaches ratio 2.000 in every case.

A reset is also expensive here. A divider has no stable state while the
clock runs unless the loop is broken, so the reset must sit *in* the loop -
and in a divider every loop element is on the critical path, because the
state has to settle inside one clock period. Measured, on the
transmission-gate variant: f_max at the slow corner falls from 4.09 GHz to
3.06 GHz, a 21 % tax, for the pin alone. `div2bufr` keeps that option if a
pin-identical drop-in is ever wanted.

## Two things about the VCO interface, found on the way

Both are properties of the existing VCO. Neither is a change to it, and
neither was made.

### 1. The complementary clock is already drawn

`LC_VCO` carries two identical output buffers:

    XM8  FOUT OUTp VDD NW   sg13_lv_pmos w=15u  ng=10
    XM9  FOUT OUTp GND SUB! sg13_lv_nmos w=1.5u
    XM10 net1 OUTn VDD NW   sg13_lv_pmos w=15u  ng=10
    XM11 net1 OUTn GND SUB! sg13_lv_nmos w=1.5u

The second one's output `net1` is connected to nothing - it is there so both
sides of the tank see the same load. Loaded with equal capacitance the two
are indistinguishable: both 103 % of VDD swing and 52 % duty, measured. So
the true complementary clock this cell wants already exists in silicon,
already loads the tank symmetrically, and is simply not brought out of the
cell. Routing it out is a port addition, not a circuit change - but it *is*
a change to `LC_VCO`, so it is recorded here as a recommendation and nothing
in `xschem/` or `gds/` has been touched. `vco_iface.py` promotes `net1` to a
port in the extracted copy it simulates, and asserts that the two devices on
that node are still the pair driven from `OUTn` before it does.

### 2. The VCO does not oscillate at the slow corner below nominal supply

At `mos_ss / res_wcs / cap_wcs`, 125 °C, with an explicit 0.4 V differential
preset on the tank to rule out the simulator sitting on the symmetric DC
solution:

| VDD | outcome |
|---|---|
| 1.08 V | kick decays, pair latches, 2 % residual swing |
| 1.12 V | decays, 11 % |
| 1.16 V | decays, 41 % |
| 1.20 V | **oscillates**, 2.4053 GHz, 83 % swing |

So the slow corner has no supply margin at all: the VCO needs the full
nominal 1.20 V there. The likely mechanism is the tail bias - `XM7` is a
PMOS whose gate sits at the fixed 0.6 V bandgap while its source follows
VDD, so a -10 % supply takes 0.12 V straight out of its overdrive.

This is pre-existing, it is independent of the divider, and it is the reason
the slow-corner row of the VCO-driven table above is taken at 1.20 V. It
also means the divider is not the limiting block at that corner: the cell has
1.47x margin at 1.08 V on an ideal clock, at a supply where the VCO that
feeds it will not start.

## What was tried and rejected

Every row was measured, not reasoned about.

| candidate | outcome at the slow corner | why it fails |
|---|---|---|
| `sg13g2_dfrbpq_1` | 0.64x | 640 ps of flop against a 410 ps period |
| `tspc` | no output at all | - |
| `etspc` | ratio 1.000 | does not divide |
| `cml` | fails slow and fast | internal swing measured 0.994-1.004 V; 1 V rails the differential pairs and it degenerates into a slow digital gate |
| `tg` | ratio 3.125 | the on-chip clock inverter puts each gate's n and p halves two inverter delays apart |
| `div2fb`, `div2fbr` | no output | closing the loop on the slave's storage node drops it from four elements to three, but then the node feeding the master gate is driven only by its keeper. Strengthening the keeper makes it fight the pass gate instead - swept, monotonically worse. Three inverters is the floor |
| `tgdiff` | 4.09 GHz ideal, **dead on the real clock** | the VCO's two buffers are not exact complements at the slow corner, 58.3 % against 50.4 %, so each cycle has a window where both transmission gates conduct and the loop goes transparent |
| `div2buf` | 1.86 GHz, 0.76x | transmission gates plus input buffers: the buffers' own skew *is* the overlap |
| `div2rst` | 3.06 GHz, 1.26x | works, including reset, but pays 21 % for the pin |
| **`div2c2b`** | **3.58 GHz, 1.47x** | **chosen** |

The C2MOS core is what survives the real clock. Each half is a clocked
inverter, so when both phases sit on the same side of the trip point the
p-side clock device is on and the n-side one is off: the stage can only pull
up, it cannot short the loop. An overlap degrades it to a dynamic hold for
that window - a couple of hundred picoseconds at 2.44 GHz, far too short for
leakage to matter. That tolerance is the whole reason to prefer it over a
transmission gate when the clock comes from an oscillator rather than from a
clock tree.

The input buffers are not optional either. The VCO's buffers are sized 15 um
PMOS against 1.5 um NMOS, a 10:1 skew meant for a high-impedance load. Driven
into raw pass-gate inputs the complementary output only falls to 0.465 V -
above the n-channel threshold, so the master gate never turns off. One
inverter per clock fixes it, because 0.465 V is still well below the
inverter's trip point, and it presents the VCO a plain gate instead of a pass
gate. It also removes the amplitude sensitivity entirely: unbuffered,
`tgdiff` stops dividing below 0.7 x VDD; buffered, `div2c2b` still divides at
0.5 x VDD.

## Method notes worth keeping

- **Count edges over a whole number of output cycles, or time them.** Edges
  per fixed window is off by one at the boundary; it reported ratio 2.069 on
  a divider that was dividing exactly. `vco_iface.py` interpolates the first
  and last midpoint crossing and divides by the number of intervals.
- **Hold a reset long enough to propagate before checking it.** The reset
  has to travel the whole loop, and each gate is transparent for only half a
  clock period, so it does not settle inside one cycle. A two-cycle
  assertion checked from 0.2 periods reported NOT HELD at two corners on a
  reset that works at all three; eight cycles checked from the end of the
  assertion reports it correctly.
- **An LC tank's symmetric state is a valid DC solution.** A transient
  started from the operating point can sit on it. Tell a real startup
  failure from that one with an explicit differential `.ic`, not by
  believing the first run.

## Reproduce

Run from the repository root, inside the container.

    # speed and margin on an ideal clock
    python3 analysis/div2_frontend/run_div2.py -c div2c2b --fmax \
        --param ".param wn=4u wp=8u wninv=6u wpinv=12u"

    # division on the real VCO clock
    python3 analysis/div2_frontend/vco_iface.py -c div2c2b --ic 0.4 --tstop 80e-9
    python3 analysis/div2_frontend/vco_iface.py -c div2c2b --corner ss \
        --vdd 1.20 --ic 0.4 --tstop 80e-9

    # the VCO's own startup limit, divider detached
    python3 analysis/div2_frontend/vco_iface.py --corner ss --probe \
        --ic 0.4 --vdd 1.16 --tstop 80e-9

    # robustness
    python3 analysis/div2_frontend/run_div2.py -c div2c2b --corner ss --duty 35
    python3 analysis/div2_frontend/run_div2.py -c div2c2b --corner ss --swing 0.5
    python3 analysis/div2_frontend/run_div2.py -c div2c2b --list

## What this does to the divider's timing

Recorded in full in `xschem/dsm/src/STA_rev4.md`. In short:

- The 2.44 GHz domain no longer contains standard-cell logic. It is this one
  cell, with 1.47x margin.
- Halving the clock turned out to be necessary but not sufficient. Revision
  3's report showed only the full-rate flop because the divided clock was
  never declared to OpenSTA, so the logic below it was unconstrained and
  unreported. Constrained at 820 ps it misses as well: -0.0519 ns typical,
  -0.5555 ns slow.
- Three retimings in `mmd_phase_switch_r4.v` fix that: typical goes to
  +0.1128 ns and fast to +0.3521 ns. Slow at 1.08 V still misses by
  0.2911 ns, which is the corner at which the VCO above does not oscillate.
  Slow process at 1.35 V meets with +0.1111 ns.
- The retimed core is bit-exact against revision 3 - 19942 output periods
  compared, zero differ, identical ratio histograms.

## Still open

- The cell has no layout. It is schematic-level devices only, so every
  number here is pre-layout; a C2MOS stack is sensitive to the internal node
  capacitance that extraction will add. A LibreLane run on the divider also
  needs this cell abstracted - a LEF to place it and a liberty to time it -
  and neither exists.
- The remaining typical-corner margin is limited by drive and fanout, not by
  logic depth, which is what place-and-route's repair pass exists to fix. See
  STA_rev4.md for the four things that were measured and do not help.
- The VCO slow-corner startup limit above needs its own investigation. It is
  not a divider problem and nothing here fixes it.
- Routing the VCO's second buffer output out of `LC_VCO` is a schematic and
  layout change that has NOT been made. Until it is, the cell has no
  complementary clock to take.

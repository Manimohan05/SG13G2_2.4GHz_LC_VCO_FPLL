# Rebuilding the divider co-simulation object

The top-level PLL schematic does not netlist the ΔΣ modulator and
multi-modulus divider as transistors. It instantiates a `d_cosim` block that
loads a compiled shared object:

```
.model dsmmod d_cosim simulation=./dsm_and_freq_divider_v1.so
```

The transient would be impractically slow otherwise - the divider is roughly
550 standard cells switching at 2.4 GHz, and the 100 µs closed-loop run
already takes hours with the divider behavioural.

`*.so` is in `.gitignore` (compiled output), so **a fresh clone has no
co-simulation object and the top-level testbench will not run until you build
one.** Both revisions build from tracked sources with the commands below.

## Revision 1 - what the paper characterised

First-order modulator driving the 240/248 dual-modulus divider. Two ratios,
eight apart. This is the divider behind every number in the SMACD 2026 paper,
and it is what `simulations/LC_VCO_FPLL_tb.spice` loads today.

```bash
mkdir -p /tmp/cosim_v1 && cd /tmp/cosim_v1
cp <repo>/xschem/dsm/src/v1_original/*.v .
cp <repo>/xschem/dsm/src/DFF.v .          # not duplicated under v1_original/
ngspice vlnggen dsm_and_freq_divider.v
cp dsm_and_freq_divider.so <repo>/simulations/dsm_and_freq_divider_v1.so
```

`DFF.v` has to be copied in separately: `v1_original/Divide_by_4.v`
instantiates `DFF`, but `v1_original/` does not carry its own copy, so
Verilator stops with `%Error-MODMISSING: Cannot find file containing module:
'DFF'` if you only copy that directory.

## Revision 3 - lower fractional spur, not LVS-able

Dithered 12-bit MASH 1-1-1 driving a step-2 phase-switching divider. Cleaner
in-band fractional spectrum, but it has never been through place-and-route, so
there is no layout of it and the top level cannot be LVS-checked against a
layout while it is selected.

It *has* been synthesised: `_rev3_syn.v` (518 cells, 91 flops) and
`_rev3_gate.spice` are both tracked, produced by `_syn_rev3.ys`. What is
missing is place-and-route, not synthesis.

Before spending a LibreLane run on it, read `STA_rev3.md`: as synthesised,
revision 3 misses timing by 230 ps at the slow corner and holds only 3 ps of
slack at typical, so place-and-route cannot succeed on this netlist without a
change to the first divide-by-2.

```bash
mkdir -p /tmp/cosim_rev3 && cd /tmp/cosim_rev3
cp <repo>/xschem/dsm/src/*.v .
ngspice vlnggen dsm_and_freq_divider.v
cp dsm_and_freq_divider.so <repo>/simulations/dsm_and_freq_divider_rev3.so
```

## Switching revisions

Edit the `FREQ_DIV` code block in `xschem/top-pll/LC_VCO_FPLL.sch` - change the
`.so` filename on the `.model dsmmod d_cosim` line - then re-netlist the
testbench from the repository root:

```bash
xschem -n -q xschem/top-pll/LC_VCO_FPLL_tb.sch
```

Afterwards, rewrite the `** sch_path:` header comments back to repository-relative
form; Xschem always emits them absolute.

```bash
sed -i "s|^\*\* sch_path: $(pwd)/|** sch_path: ../|" simulations/LC_VCO_FPLL_tb.spice
```

### The `.so` and the stimulus switch together

The two revisions load configuration words of different width, so a bench that
swaps the `.so` without swapping the `.include` is silently measuring nothing:

| | shift register | word | commanded ratio |
|---|---|---|---|
| rev 1 | `shift_reg_serial` | 9 bit | `N = 248 - 8*(DI+128)/255`, `DI` = signed word |
| rev 3 | `shift_reg_serial15` | 15 bit | `N = 240 + 2*offset + frac/2048` |

Point the rev-1 bench at `stimuli_rev3.cir` and it keeps the low 9 bits of the
15-bit word - `0x24d2 & 0x1ff = 210`. Revision 1 needs `DI <= 127` for
`(DI+128)/255` to be a density at all, so `DI = 210` overloads its first-order
modulator. The bench still runs, still oscillates and still looks plausible; the
mean ratio just sits at 242.58 instead of the commanded value. Measured over 397
output periods that is a 10.8-sigma miss, and it is purely the wrong word.

Matching stimulus files are committed: `simulations/stimuli_v1_244p8.cir`
(`N = 244.800`) and `stimuli_v1_245p33.cir` for revision 1, `stimuli_rev3.cir`
for revision 3. See `analysis/dsm_sim/FINDINGS.md`.

## Build determinism

Both builds are byte-reproducible with Verilator 5.052 and ngspice 47 in the
`uniccass-icdesign-tools` container - rebuilding from the tracked sources
reproduces the committed objects' MD5 exactly:

| object | MD5 | built from |
|---|---|---|
| `dsm_and_freq_divider_v1.so` | `ffed0d54acb4f7422d17305ea0c0707b` | `v1_original/*.v` + `DFF.v` |
| `dsm_and_freq_divider_rev3.so` | `347f96c58997d2de2590306fd56f9169` | `xschem/dsm/src/*.v` |

There is also an older `dsm_and_freq_divider.so`
(`39ca3d491e5505984d802de7b802a1c2`, 215800 bytes) referenced by the published
schematic and by some scripts under `analysis/`. It is the same revision-1 RTL
built with an older Verilator, and it does **not** reproduce from the current
container. Build `_v1.so` instead; it is the supported revision-1 object.

The `Makefile` in this directory predates the co-simulation flow. Its `ngspice`
target names the right tool but its `SRC_FILES` list is stale, and `all`
defaults to an iverilog + GTKWave waveform flow rather than building the shared
object. Use the commands above.

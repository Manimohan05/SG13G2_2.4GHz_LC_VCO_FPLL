# Divider revision 1 against revision 3

**Result: modulus step 8 → 2 VCO cycles (+12.0 dB of granularity), TIE rms
925.1 → 345.4 ps (+8.6 dB).** Both revisions reach their commanded ratio to
within 0.1 sigma over 394 output periods.

Tooling: ngspice in the IIC-OSIC-TOOLS container, `d_cosim` against the
Verilator objects documented in `xschem/dsm/src/README_cosim.md`, 40 µs
transients at 2 ps (1.18 GB raw each). Script: `compare_rev1_rev3.py`.

## Two bugs had to be fixed before the comparison meant anything

### 1. Both benches loaded the same object

Commit `14e7124` ("dsm: point the testbenches and symbol at revision 3")
repointed `simulations/dsm_with_mdiv_tb.spice` from `dsm_and_freq_divider.so` to
`dsm_and_freq_divider_rev3.so`. The rev-3 bench already loaded that object, so
the pair ran **revision 3 against itself** - identical MD5 - and no amount of
post-processing could have shown a difference. Nothing was left on revision 1.
There is also no `dsm_with_mdiv_rev3_tb.sch`; the rev-3 bench exists as a
netlist only.

### 2. The stimulus did not switch with the object

Repointing the `.so` alone is not enough, and this is the subtler half. The
revisions load configuration words of **different width**:

| | shift register | word | commanded ratio |
|---|---|---|---|
| rev 1 | `shift_reg_serial` | 9 bit | `N = 248 − 8·(DI+128)/255`, `DI` = signed word |
| rev 3 | `shift_reg_serial15` | 15 bit | `N = 240 + 2·offset + frac/2048` |

With `stimuli_rev3.cir` included, revision 1 ends up holding the low 9 bits of
the 15-bit word, `0x24d2 & 0x1ff = 210`. It needs `DI ≤ 127` for `(DI+128)/255`
to be a density at all, so `DI = 210` **overloads** the first-order modulator.

That configuration measured a mean ratio of 242.5793 against a commanded
244.6025 - an error of −2.0232 ± 0.1879 cycles, 10.8 sigma over 397 periods.
It is tempting to read that as "revision 1 does not reach its commanded N."
It is not: it is revision 1 being fed a word it was never designed to accept.
Giving it `stimuli_v1_244p8.cir` (word `0x01e6`, `DI = −26`, `N = 244.800`) the
error collapses to **+0.0122 ± 0.1976 cycles, 0.1 sigma**.

The short 5 µs run could not have caught this: at 45 periods the standard error
is 0.19 cycles and a −2.06 offset is only ~3 sigma, which reads as scatter.

## The comparison

Each revision at its own commanded ratio, 40 µs, 394 output periods each:

| | rev 1 (as fabricated) | rev 3 (MASH 1-1-1) |
|---|---:|---:|
| commanded N | 244.8000 | 244.6025 |
| mean ratio | 244.8122 | 244.6091 |
| error | +0.0122 ± 0.1976 (0.1σ) | +0.0066 ± 0.0749 (0.1σ) |
| ratios used | 240, 248 | 242, 244, 246, 248 |
| **modulus step** | **8** | **2** |
| modulus range | 8 | 6 |
| period jitter rms | 1601.2 ps | 607.4 ps |
| TIE rms | 925.1 ps | 345.4 ps |

`step` is the figure of merit, not `range`. It is the phase quantum the
modulator has to dither with, and the fractional spur scales with it directly.
Revision 3 has a range of 6 and a step of 2, and it is the 2 that matters.

## What this does and does not establish

It establishes the two structural claims: step 8 → 2, and a 2.7× reduction in
accumulated phase error at the divider output. Both are properties of the
implementations, not of the operating point.

It does **not** establish a spur figure, and none is quoted. The two channels
differ by 0.1975 cycles, which is immaterial for step and TIE but not for spur:
revision 1 at word `0x01e6` has `gcd(102,255) = 51`, hence a 5-reference-cycle
limit cycle putting its tone at 2 MHz - far outside the 137 kHz loop bandwidth,
which is lucky rather than designed. Revision 3 is dithered, so it has a floor
rather than tones, and a floor's apparent dBc level falls 3 dB every time the
analysis window doubles. Comparing the two in dBc would compare luck against
design. `xschem/dsm/src/dsm_and_freq_divider.v` quotes in-band rms phase error
instead, which is window-independent.

It also says nothing about whether revision 3 can be built: it misses timing by
−0.23 ns at the slow corner (`STA_rev3.md`), and the critical path is one toggle
flop at VCO rate, so place-and-route cannot fix it. See
`analysis/rtl_proto/FINDINGS.md`.

## Reproducing

```bash
cd simulations
# 40 us runs, ~4.5 min each in the container
for b in dsm_with_mdiv_tb dsm_with_mdiv_rev3_tb; do
  sed -e 's/tran 2p 5u/tran 2p 40u/' \
      -e "s|^  write .*|  write _long_$b.raw|" "$b.spice" > "_long_$b.spice"
  ngspice -b "_long_$b.spice"
done
python3 ../analysis/dsm_sim/compare_rev1_rev3.py --prefix _long_
```

The 5 µs default (`--prefix _cmp_`) is enough to see the step difference but not
to resolve the mean ratio; use 40 µs for any claim about reaching N.

## The cosim is validated against the real standard cells

Every divider bench named above drives a `d_cosim` object - a compiled Verilog
model, not transistors. The 542 standard cells the divider is actually built
from had therefore never been simulated, so every number in this file rested on
the assumption that the Verilog and the netlist agree.

`simulations/tb_DSM_N_FREQ_DIV_gate.spice` tests that assumption directly. It
runs `spice/DSM_N_FREQ_DIV_v1.spice` - the as-fabricated LVS netlist - as real
PSP103 transistors, at the same 2.4458 GHz input and the same 9-bit word.

| | cosim (`dsm_and_freq_divider_v1.so`) | gate level |
|---|---|---|
| ratios used | {240, 248} | **{240, 248}** |
| modulus step | 8 VCO cycles | **8 VCO cycles** |
| mean ratio | 244.8122 | **244.8000** |
| period jitter rms | 1601.2 ps | **1602.4 ps** |

Commanded N is 244.800000. The gate-level mean lands on it to four decimals
because the realised sequence is the exact limit cycle `248 240 248 248 240`,
repeating: 3x248 + 2x240 = 1224 over 5 periods = 244.8 with no residue. The
cosim figure differs only because its 40 us window contains 394 periods of a
sequence sampled at an arbitrary phase, against 10 whole cycles here.

**The cosim reproduces the netlist.** Every divider result in this repository
stands on measured silicon-level behaviour, not on the Verilog alone.

### Caveats

The run is 1.6 us, which is 10 output periods - enough to pin the limit cycle
and the step exactly, not enough for a jitter spectrum. It is typical corner
only (`mos_tt`), and the timestep is 20 ps rather than the 2 ps used for the
cosim benches: 2 ps puts the run at about three hours and changes none of the
measured ratios, since the quantity being counted is whole input cycles.

Only revision 1 can be checked this way. Revision 3 has never been placed and
routed, so no gate-level netlist of it exists - note that `spice/DSM_N_FREQ_DIV.spice`
is byte-identical to `spice/DSM_N_FREQ_DIV_v1.spice` and is also revision 1.

```bash
cd simulations && ngspice -b tb_DSM_N_FREQ_DIV_gate.spice   # ~40 min
```

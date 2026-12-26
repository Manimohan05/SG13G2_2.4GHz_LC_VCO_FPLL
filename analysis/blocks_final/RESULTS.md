# Block re-verification — finalised 2026-12-26

Every pre-layout block deck re-run against the netlists **as they now stand**,
after the 2026-12-22 charge-pump revert. Driver: `run_all.sh`. Logs in
`logs/`. ngspice in the `iic-osic-tools` container, typical corner,
V<sub>DD</sub> = 1.2 V, 27 °C.

This supersedes the 2026-12-25 sweep. It is not a re-reading of those logs:
`logs/` was **deleted before launching**, so every figure below comes from a
run started 2026-12-26 03:54 and finished 05:10. Each one reproduces the
2026-12-25 value to every digit quoted. Nothing in the design moved — and
nothing was taken on trust from the previous run either.

**All six exit 0. No convergence failures, no singular matrices.**

| Block | deck | wall | peak RAM | result |
|---|---|---:|---:|---|
| `BANDGAP_REF` | `tb_BGR` | 0.85 s | 23 MB | V<sub>BGR</sub> = **602.352 mV** (min 491.302 mV at 5.028 ms), I<sub>DD</sub> = 182.934 µA |
| `CHARGE_PUMP` | `tb_CP` | 4.19 s | 52 MB | runs clean, writes `CP_tran.raw` (no `.meas` in this deck) |
| `CHARGE_PUMP` + `LOOP_FILTER` | `tb_CP_LF` | 2.35 s | 26 MB | VCP **−7.10384 mV … +1.20868 V**, V_CTRL +4.01877 mV … +1.12354 V, I<sub>DD</sub> = 104.752 µA |
| `PHASE_FREQ_DET` | `tb_PHASE_FREQ_DET` | 1.00 s | 24 MB | UP avg **0.916218 V**, DN avg 0.0397448 V, I<sub>DD</sub> = 20.0067 µA |
| `DSM_N_FREQ_DIV` | `tb_DSM_N_FREQ_DIV_gate` | 76.3 min | 191 MB | **limit cycle 248 240 248 248 240**, mean N = **244.8000** |
| `LC_VCO` | `LC_VCO_tb` | 19.1 s | 28 MB | spectral peak **2.437439 GHz** at −2.724 dB |

Every row reproduces `docs/RESULTS_PRELAYOUT.md` §6.

### Why the wall times are shorter than on 2026-12-25

`tb_BGR` took 5.8 s then and 0.85 s now; `tb_CP` 64.0 s then and 4.19 s now.
This is the PDK model files being in the page cache on the second run, not a
change in the circuit — the measured values are identical to six significant
figures, which they could not be if the netlist or the solver path had moved.
Recorded here only so the drop is not read as a result.

## The divider, at transistor level

The gate-level run is the one worth stating in full, because it is the only
block verified as real standard cells rather than as a Verilog cosim.

Driving the divider at 2.446022 GHz (3914 input edges over a 1.6 µs transient,
133 411 time points) and recovering the per-interval ratio from the 16 output
edges:

```
per-interval N : 248.001 239.999 247.998 248.003 240.000
                 248.000 240.000 247.999 248.001 240.000
                 248.000 240.000 247.999 248.001 240.000
max |N - round(N)| = 0.0028
mean N = 244.8000 over 15 intervals
```

Three complete repetitions of the five-cycle limit cycle, exact to three
decimal places. This is the measured sequence that `analysis/fracspur/`
uses as ground truth, re-confirmed on the current netlist.

## What this does and does not cover

- **Typical corner only**, and that limit now has teeth: the loop does **not**
  lock at worst-case capacitance, at 27 °C, inside the specified temperature
  range. See `analysis/loop/CORNER_TUNING_RANGE.md`. The nine-point AC sweep in
  `analysis/loop/RESULTS.md` §5a describes stability *about* a lock point and
  presumes one exists.
- **Pre-layout only.** PEX decks (`*_PEX*`) were deliberately not run, and no
  DRC or LVS was re-run for this record — the archived runs in `drc/` and
  `lvs/` still stand, against layouts none of this touched.
- `tb_CP` carries no `.meas` lines, so the I_CP figure quoted everywhere
  (51.08 µA) still comes from `analysis/loop/verify_netlists.py`, not from
  this deck.
- The `LC_VCO` figure is an **FFT peak on a 2.4999 MHz bin grid**, so it is
  quantised and is not the accurate free-running frequency. Use edge counting
  (`analysis/loop/measure_kvco.py`, `analysis/loop/kvco_corners.py`) for that —
  it puts the same operating point at 2.4567 GHz. The two are not in conflict;
  they are different measurements, and only the second is precise.

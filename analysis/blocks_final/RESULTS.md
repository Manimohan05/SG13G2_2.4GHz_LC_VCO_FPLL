# Block re-verification, 2026-12-25

Every pre-layout block deck re-run against the netlists **as they now stand**,
after the 2026-12-22 charge-pump revert. Driver: `run_all.sh`. Logs in
`logs/`. ngspice in the `iic-osic-tools` container, typical corner,
V<sub>DD</sub> = 1.2 V, 27 °C.

**All six exit 0. No convergence failures, no singular matrices.**

| Block | deck | wall | peak RAM | result |
|---|---|---:|---:|---|
| `BANDGAP_REF` | `tb_BGR` | 5.8 s | 23 MB | V<sub>BGR</sub> = **602.352 mV**, I<sub>DD</sub> = 182.9 µA |
| `CHARGE_PUMP` | `tb_CP` | 64.0 s | 52 MB | runs clean, writes `CP_tran.raw` (no `.meas` in this deck) |
| `CHARGE_PUMP` + `LOOP_FILTER` | `tb_CP_LF` | 6.2 s | 27 MB | VCP **−7.10 mV … +1.2087 V**, V_CTRL +4.02 mV … +1.1235 V, I<sub>DD</sub> = 104.8 µA |
| `PHASE_FREQ_DET` | `tb_PHASE_FREQ_DET` | 3.8 s | 25 MB | UP avg 0.9162 V, DN avg 0.0397 V, I<sub>DD</sub> = 20.0 µA |
| `DSM_N_FREQ_DIV` | `tb_DSM_N_FREQ_DIV_gate` | 77.5 min | 192 MB | **limit cycle 248 240 248 248 240**, mean N = **244.8000** |
| `LC_VCO` | `LC_VCO_tb` | 15.3 s | 29 MB | spectral peak **2.43744 GHz** at −2.724 dB |

Every row reproduces `docs/RESULTS_PRELAYOUT.md` §6. Nothing moved.

## The divider, at transistor level

The gate-level run is the one worth stating in full, because it is the only
block verified as real standard cells rather than as a Verilog cosim.

Driving the divider at 2.446022 GHz (3914 input edges) and recovering the
per-interval ratio from the output edges:

```
per-interval N : 248 240 248 248 240 248 240 248 248 240 248 240 248 248 240
max |N - round(N)| = 0.0028
mean N = 244.8000 over 15 intervals
```

Three complete repetitions of the five-cycle limit cycle, exact to three
decimal places. This is the measured sequence that `analysis/fracspur/`
uses as ground truth, re-confirmed on the current netlist.

## What this does and does not cover

- Typical corner only. The loop's own corner coverage is the 9-point AC sweep
  in `analysis/loop/RESULTS.md` §5a.
- Pre-layout only. PEX decks (`*_PEX*`) were deliberately not run.
- `tb_CP` carries no `.meas` lines, so the I_CP figure quoted everywhere
  (51.08 µA) still comes from `analysis/loop/verify_netlists.py`, not from
  this deck.

# Charge-pump matching and the reference spur

Worked in the `iic-osic-tools` container against the real SG13G2 models.
**Nothing in `xschem/`, `spice/` or `gds/` was modified** - everything here is new.

## Headline

**Charge-pump current mismatch is not what limits the −40.2 dBc reference spur.**
Static mismatch accounts for roughly **−105 dBc**. The limiter is the first-order
ΔΣ modulator driving a **÷8 modulus step**, which injects ~166× more charge per
reference cycle than the mismatch does.

Re-sizing the charge pump will not move the spur. The levers are in the divider.

## What was measured

| Quantity | Value | How |
|---|---|---|
| I_CP | **49 µA** (50.2 µA at V_CTRL = 0.6 V) | DC sweep, `cp_dc_match.spice` |
| Up/down mismatch at 0.6 V | **−5.8 %** (sink stronger) | same |
| Mismatch over 0.3-0.9 V | +1.9 % … −12.2 % | same |
| Currents cross at | V_CP = 0.365 V | same |
| PFD reset width, UP | **348 ps** | transient, `pfd_ton.spice` |
| PFD reset width, DN | **331 ps** | same |

### I_CP is 49 µA, not 150 µA

This settles an open question. The loop filter was sized for I_CP = 50 µA and the
silicon delivers 49 µA, so **the filter is correct** and gives 200 kHz bandwidth at
60° phase margin. The "150 µA typ" row in the README spec table is wrong and should
be corrected to 50 µA.

## Charge budget per reference cycle

| Mechanism | Charge | Relative |
|---|---|---|
| Static up/down mismatch (ΔI × t_reset) | 0.97 fC | reference |
| ΔΣ dither (I_CP × 8 × T_VCO) | **160.7 fC** | **166× / +44 dB** |

The divider switches between 240 and 248, so a single modulus decision moves the
feedback edge by **8 VCO periods = 3.3 ns** - ten times the PFD reset pulse. The
charge pump sees that every reference cycle.

## Model vs measurement

`cp_spur_model.py` solves for the static phase offset that balances charge in lock,
builds the current waveform, takes its f_ref Fourier component, pushes it through the
loop-filter transimpedance (|Z_ctrl| = 3.81 kΩ at 10 MHz) and converts to an FM
sideband:

```
static mismatch only          -> -105 dBc
+44 dB from the DSM dither    ->  -61 dBc   (same mechanism, larger charge)
measured                      ->  -40.2 dBc
```

The residual gap is first-order-ΔΣ idle tones: a 9-bit first-order modulator produces
strong discrete tones at f_ref·α, and the quick scan in this directory puts the worst
of them between −4 and −29 dBc before loop filtering, depending on the fractional word.

## Why re-sizing the charge pump does not help

A sweep of the NMOS sink width (36 µm … 40.7 µm) moves the mismatch only from
−5.40 % to −5.81 %:

```
W_NB     mismatch@0.6V   worst 0.3-0.9V
36.0u       -5.40 %         11.70 %
40.7u       -5.81 %         12.20 %   <- as built
```

The sink current is set by the **mirror** (the PMOS leg feeding the `Vbn` diode), and
`W_NB` scales the diode `MM2` and the output `MM5` together, so the 1:1 mirror ratio is
untouched. What remains is a **V_DS difference** between the PMOS and NMOS output
branches as V_CP swings - channel-length modulation, not sizing.

Structural fixes, in order of effectiveness:

1. **Active matching** - a unity-gain amplifier holding the off-branch drain at V_CP,
   so both branches always see the same V_DS. This is the standard solution.
2. **Cascode** the output devices to raise r_ds.
3. Longer channels (already 2 µm, little headroom left).

## What would actually move the spur

| Change | Expected | Cost |
|---|---|---|
| **Modulus step 8 → 1** (multi-modulus divider) | **−18 dB** | Divider redesign |
| **First-order ΔΣ → MASH 1-1-1** | −20…−40 dB in band | RTL only, block is synthesised |
| Narrow the loop bandwidth | shifts the trade | Hurts lock time |
| CP active matching | ~0 dB on the spur | Still worth it for loop-gain linearity |

The ΔΣ is **synthesised RTL** (`rtl/`), so a MASH 1-1-1 is a contained change that does
not touch any analog layout - by far the best effort-to-benefit ratio here.

## Files

| File | Purpose |
|---|---|
| `cp_dc_match.spice` | DC sweep of I_up / I_dn vs V_CP, parameterised device sizes |
| `pfd_ton.spice` | PFD reset-path width at zero phase error |
| `cp_spur_model.py` | Behavioural model: mismatch → charge → ripple → spur in dBc |
| `cp_sweep_wnb.sh` | Sink-width sweep driver |
| `cp_up.txt`, `cp_dn.txt`, `cp_net.txt` | Sweep output |

Reproduce:

```bash
docker start iic-osic-tools_xserver_uid_1000
docker exec iic-osic-tools_xserver_uid_1000 bash -lc \
  'cd /foss/designs/unicasss-tools/SG13G2_2.4GHz_LC_VCO_FPLL/analysis/cp_matching && \
   ngspice -b cp_dc_match.spice && ngspice -b pfd_ton.spice'
python cp_spur_model.py
```

## Caveats

- The spur numbers from the model are open-loop estimates: the current is pushed
  through the loop-filter transimpedance without the closed-loop suppression that
  applies inside the loop bandwidth. The **ratios** between mechanisms are solid; the
  absolute dBc figures are indicative.
- The ΔΣ tone scan is a quick behavioural check, not a full closed-loop simulation.
- Mismatch here is systematic (topology) only. Random mismatch from device variation
  has since been simulated separately: 200 samples against the PDK mismatch models put
  it at ±0.50 % 1σ at V_CP = 0.600 V, against the −5.79 % systematic offset measured
  here, so it is 12 × smaller and cannot move a conclusion that has 65 dB of headroom.
  See [`../mismatch_mc/FINDINGS.md`](../mismatch_mc/FINDINGS.md). That run also
  reproduces the −5.8 % and the 50.2 µA I_CP recorded above.

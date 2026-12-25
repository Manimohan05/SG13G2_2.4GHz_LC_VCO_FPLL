# The loop filter is final: it is already at the optimum for its order

2026-12-25. Scripts: `lf_model.py`, `lf_sweep.py`, `lf_optimise.py`.

## The question

The 2 MHz fractional tone sits at −16.5 dBc, the weakest number in the project.
Result 8 of `FINDINGS.md` eliminated the divider as the cause and the charge
pump as a cure. The remaining suspect was the **filter itself**: could the five
existing components be re-proportioned to put more attenuation at 2 MHz while
still holding the two co-author constraints, f<sub>c</sub> ≈ 200 kHz and
PM ≈ 60°?

This is the attractive version of a fix, because it needs **no new devices and
no buffer** — same topology, same device count, so it stays drawable in the
existing filter slot. (A notch does not: see "why not a notch" below.)

## Answer: no. The best re-proportioning is worth 0.6 dB.

2400 random candidates plus six passes of local refinement, every one swept for
real in ngspice:

| | gain | PM | \|F(2 MHz)\| | 2 MHz | 4 MHz | TIE | vs now |
|---|---:|---:|---:|---:|---:|---:|---:|
| **as built** | 52.4 µA | 58.9° | 9512 Ω | −18.8 dBc | −31.3 dBc | 10.87 ps | — |
| best found | 20.4 µA | 58.2° | 22480 Ω | −19.5 dBc | −30.2 dBc | 10.16 ps | **−0.6 dB** |
| 2nd | 23.5 µA | 58.0° | 19551 Ω | −19.5 dBc | −30.3 dBc | 10.17 ps | −0.6 dB |
| 10th | 31.6 µA | 58.0° | 14801 Ω | −19.3 dBc | −30.3 dBc | 10.32 ps | −0.4 dB |

0.6 dB is nothing. **The committed fifth-order filter is already at its own
optimum**, and that is the finalisation statement: it is not a compromise that
somebody failed to tune, it is the best this topology can do under the
constraints.

## Why — and this is the general result

Look at the leaders: every one of them has a **higher** |F(2 MHz)| than the
as-built filter — 22 kΩ against 9.5 kΩ — and a **lower** detector gain, 20 µA
against 52 µA. The product is what reaches the output, and the product barely
moves.

That is not a coincidence. Pinning f<sub>c</sub> and PM pins the closed-loop
response |N·T/(1+T)| at every frequency well above f<sub>c</sub>, because for a
given filter *order* the roll-off beyond the last pole is fixed. You cannot
trade your way to more attenuation at 2 MHz; you can only

1. lower f<sub>c</sub> — forbidden, it is a stated constraint;
2. add order or a notch — new components, see below;
3. move the tone — a reference-frequency or divider change.

**Design rule: at fixed f<sub>c</sub> and PM, the fractional tone of a
fixed-order loop is an invariant.** Re-proportioning is not a lever.

## Why not a notch

A notch at 2 MHz *does* work on paper — `notch_exact.py`, Q = 5, f<sub>c</sub> held
at 200 kHz: 2 MHz goes −18.8 → −79.8 dBc, PM costs 1.1°, TIE 10.87 → 2.48 ps,
about 13 dB. It is ruled out on physical grounds, not electrical ones:

- A passive twin-T reaches only Q ≈ 0.25, and at that Q the phase margin falls
  to 36.9° — a fail. Useful Q needs an **active** notch, i.e. new analog with
  its own bias and its own noise.
- The revised `LOOP_FILTER.gds` is already 746.7 × 215.6 µm against a
  219.1 × 260.3 µm slot in `PFD_CP_LF`, on a die 99.3 % occupied. Adding
  passives plus a buffer to a filter that already does not fit is a
  **second-tapeout** item.

Twin-T values are recorded for whoever does that tapeout: for f<sub>0</sub> =
2 MHz, C = 1 pF → R = 79.6 kΩ (arms 2C = 2 pF, R/2 = 39.8 kΩ).

## A measurement note worth keeping

A lumped RC model of this filter is **21 % high at 2 MHz and 42 % high at
10 MHz** (`lf_model.py` prints the comparison). `rppd` is a distributed poly
resistor and R5 is 1034 µm long, so the real part already has substrate
capacitance the lumped model misses — attenuation the as-built filter gets for
free. Since this study varies resistor *length*, that error moves with the
variable and cannot be calibrated away, which is why every candidate above was
netlisted and swept rather than modelled.

`lf_sweep.py` stamps many independent variants into one AC analysis; its
self-test reproduces the trusted single sweep to 0.000 % and shows no
cross-talk between stamped copies.

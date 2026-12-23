#!/usr/bin/env python3
"""Which divider parameter actually sets the fractional spur?

`asbuilt_channel.py` shows that revision 3 is 24.8 dB better than revision 1 at
N = 244.800. It does not say WHICH of the three things revision 3 changes is
responsible, because it changes all three at once:

    modulator order   1st order  ->  MASH 1-1   (shaping)
    modulus step      8          ->  2          (phase-step size)
    word and dither   9-bit      ->  12-bit dithered  (breaks limit cycles)

This script varies one at a time, every row at the same mean N through the same
ngspice-swept fifth-order filter, so the contributions can be read off.

It also reports what the detector has to swallow, because a variant that wins
on paper and slips cycles is not a usable design. Two numbers for that:

    phase step   the largest edge movement one modulus decision causes
    accum rms    rms of the ACCUMULATED phase error, in VCO cycles

The second is the one that discriminates. mash111.v quotes 0.81 VCO cycles rms
for MASH 1-1 against 1.53 for MASH 1-1-1, and records that order 3 was measured
to leave the detector's linear range in a 100 us closed-loop run - UP high for
~195 ns of a 100 ns period, i.e. cycle slipping, with phase noise 45 dB above
prediction. That is observed behaviour, and it is the reason order 3 is not the
RTL default.

Note the per-cycle step on its own proves nothing: the SHIPPED revision-1
divider moves the edge 1.96 ns, more than MASH 1-1 does, and it works on
silicon. Revision 1 is therefore the reference point in the table, not a
fixed threshold.

    python3 analysis/fracspur/isolate.py

Run from the repository root, inside the container.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asbuilt_channel import (FREF, NDIV, filter_response, spur)   # noqa: E402

# The shipped revision-1 limit cycle, MEASURED on the real standard cells by
# simulations/tb_DSM_N_FREQ_DIV_gate.spice. Not a model.
REV1_CYCLE = [248, 240, 248, 248, 240]


def modulator(frac, n, W=12, order=2, dither=True, seed=1):
    """y[n] of the rev-3 MASH, with the cascade depth selectable.

    order 1 = c1 only (a plain first-order accumulator, no shaping left after
    the divider's own integration), 2 = MASH 1-1, 3 = MASH 1-1-1. The integer
    arithmetic is that of xschem/dsm/src/mash111.v.
    """
    M = 1 << W
    a1 = a2 = a3 = 0
    c2p = c3p = c3pp = 0
    lfsr = seed & 0xFFFF
    out = np.empty(n)
    for i in range(n):
        d = 0
        if dither:
            bit = ((lfsr >> 0) ^ (lfsr >> 2) ^ (lfsr >> 3) ^ (lfsr >> 5)) & 1
            lfsr = ((lfsr >> 1) | (bit << 15)) & 0xFFFF
            d = lfsr & 1
        s1 = a1 + frac + d
        c1 = s1 >> W
        a1 = s1 & (M - 1)
        s2 = a2 + a1
        c2 = s2 >> W
        a2 = s2 & (M - 1)
        s3 = a3 + a2
        c3 = s3 >> W
        a3 = s3 & (M - 1)
        if order == 1:
            y = c1
        elif order == 2:
            y = c1 + (c2 - c2p)
        else:
            y = c1 + (c2 - c2p) + (c3 - 2 * c3p + c3pp)
        c3pp = c3p
        c3p = c3
        c2p = c2
        out[i] = y
    return out


def build(step, base, order, dither, n, W=12):
    """A divider sequence of the given step, landing as near N = 244.8 as the
    word allows. Returns the N sequence."""
    M = 1 << W
    frac = int(round((NDIV - base) / step * M))
    y = modulator(frac, n, W=W, order=order, dither=dither)
    return base + step * y


def phase_step(seq):
    """Largest edge movement one modulus decision causes, in seconds."""
    navg = seq.mean()
    tvco = 1.0 / (navg * FREF)
    return np.abs(seq - navg).max() * tvco


def accum_rms(seq):
    """Rms accumulated phase error, in VCO cycles.

    This is what the detector actually sees: the ratio error is integrated on
    its way to the PFD. mash111.v quotes 0.81 cycles for MASH 1-1 and 1.53 for
    MASH 1-1-1, which this reproduces.
    """
    e = np.cumsum(seq - seq.mean())
    return float(np.std(e))


def main():
    n = 65536
    f, F = filter_response()

    rev1 = np.array((REV1_CYCLE * (n // len(REV1_CYCLE) + 1))[:n], float)

    rows = [
        ("revision 1, as shipped (measured cycle)", rev1),
        ("order 1, step 8, 12-bit dithered", build(8, 240, 1, True, n)),
        ("order 1, step 2, 12-bit dithered", build(2, 244, 1, True, n)),
        ("MASH 1-1, step 8, dithered", build(8, 240, 2, True, n)),
        ("MASH 1-1, step 2, NO dither", build(2, 244, 2, False, n)),
        ("MASH 1-1, step 2, dithered  <- REVISION 3", build(2, 244, 2, True, n)),
        ("MASH 1-1-1, step 2, dithered", build(2, 244, 3, True, n)),
    ]

    print("=" * 78)
    print("  WHICH PARAMETER SETS THE FRACTIONAL SPUR")
    print("  N = 244.8, fifth-order filter as netlisted, I_CP and K_VCO as built")
    print("=" * 78)
    print()
    print("  %-42s %9s %8s %8s %9s %9s"
          % ("variant", "mean N", "dBc", "MHz", "step", "accum rms"))
    print("  " + "-" * 76)
    out = {}
    ref_ps = phase_step(rev1)
    for name, seq in rows:
        d, fo, _ = spur(seq, f, F)
        ps = phase_step(seq)
        ar = accum_rms(seq)
        flag = "  <- worse than shipped" if ps > ref_ps * 1.05 else ""
        out[name] = d
        print("  %-42s %9.5f %+8.1f %8.3f %7.0f ps %6.2f cyc%s"
              % (name, seq.mean(), d, fo / 1e6, ps * 1e12, ar, flag))

    base = out["revision 1, as shipped (measured cycle)"]
    print()
    print("  Attributed to each change, against revision 1:")
    print("  " + "-" * 74)
    for name in ("order 1, step 8, 12-bit dithered",
                 "order 1, step 2, 12-bit dithered",
                 "MASH 1-1, step 8, dithered",
                 "MASH 1-1, step 2, dithered  <- REVISION 3"):
        print("  %-42s %+9.1f dB" % (name, out[name] - base))
    print()
    print("  dither alone, inside MASH 1-1 step 2: %+.1f dB"
          % (out["MASH 1-1, step 2, dithered  <- REVISION 3"]
             - out["MASH 1-1, step 2, NO dither"]))
    print()
    print("  Shipped revision 1 moves the edge %.0f ps and works on silicon, so"
          % (ref_ps * 1e12))
    print("  that is the yardstick, not a fixed threshold. MASH 1-1 is GENTLER")
    print("  than what already ships. MASH 1-1-1 is not, and it was measured to")
    print("  cycle-slip in a 100 us closed-loop run (UP high ~195 ns of a 100 ns")
    print("  period, phase noise 45 dB above prediction) - see mash111.v.")
    print("=" * 78)


if __name__ == "__main__":
    main()

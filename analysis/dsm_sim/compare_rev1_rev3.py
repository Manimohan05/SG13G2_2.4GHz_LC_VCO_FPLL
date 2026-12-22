#!/usr/bin/env python3
"""Revision 1 against revision 3, on the divider testbenches.

Why this exists
---------------
Both `simulations/dsm_with_mdiv_tb.spice` and `dsm_with_mdiv_rev3_tb.spice` used
to load `dsm_and_freq_divider_rev3.so` - the same object, identical MD5. The
"rev1 versus rev3" comparison therefore ran revision 3 against itself and could
not have shown a difference. Commit 14e7124 ("point the testbenches and symbol
at revision 3") repointed the base bench and nothing was left on revision 1.

The base bench now loads `dsm_and_freq_divider_v1.so` again.

The two revisions do NOT share a configuration word, and this is the second
half of the same bug. Revision 1 loads 9 bits (`shift_reg_serial` feeding
`dsm_9bit`); revision 3 loads 15 (`shift_reg_serial15` feeding `mash111`).
Pointing the rev-1 bench at `stimuli_rev3.cir` leaves it holding the low 9 bits
of the 15-bit word, 0x24d2 & 0x1ff = 210, and rev 1 needs DI <= 127 for
p = (DI+128)/255 to be a density at all. DI = 210 overloads its first-order
modulator, which is why that configuration measured a mean ratio of 242.58 over
397 periods - an artefact of the wrong word, not a property of revision 1.

Each bench therefore carries its own stimulus and its own commanded N:

    rev 1  stimuli_v1_244p8.cir  word 0x01e6, DI = -26
           N = 248 - 8*(DI+128)/255 = 248 - 8*(102/255) = 244.800000
    rev 3  stimuli_rev3.cir      word 0x24d2, offset 2, frac 1234
           N = 240 + 2*offset + frac/2048            = 244.602500

The channels differ by 0.1975 VCO cycles, which the comparison does not try to
remove. It matters for neither figure reported here: `step` is structural, and
TIE rms at these two settings is set by the step size, not by the 0.08 % offset
in N. It would matter for a spur comparison, which is why none is quoted - rev 1
at this word has a 5-reference-cycle limit cycle (2 MHz, benign) while rev 3 is
dithered, so a dBc figure would compare luck against design.

What is measured
----------------
From `v(freq_out)` rising edges, after the shift-register load window:

    N_k          per-period divide ratio, in VCO cycles
    step         smallest non-zero gap between the ratios actually used
    range        largest minus smallest ratio used
    TIE          residual of a least-squares fit of edge time against edge
                 number - the quantity that becomes phase noise in the loop

`step` is the figure of merit. It is the phase quantum the modulator has to
dither with, and the fractional spur scales with it directly. `range` is not a
substitute: a modulator that uses 242/244/246/248 has a range of 6 but a step of
2, and it is the 2 that matters.

    python3 analysis/dsm_sim/compare_rev1_rev3.py
    python3 analysis/dsm_sim/compare_rev1_rev3.py --prefix _long_
"""
import argparse
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "analysis", "pll"))
from rawread import read_raw                                    # noqa: E402

SIMS = os.path.join(ROOT, "simulations")
TVCO = 408.827e-12                 # input clock period, from the testbench PULSE card
TSKIP = 0.5e-6                     # shift-register load window

# Commanded ratio per revision - different encodings, see the module docstring.
NCMD_REV1 = 248 - 8 * (102 / 255)       # stimuli_v1_244p8.cir, word 0x01e6
NCMD_REV3 = 240 + 2 * 2 + 1234 / 2048   # stimuli_rev3.cir,      word 0x24d2


def analyse(path, tag, ncmd):
    names, d = read_raw(path)
    col = {k: i for i, k in enumerate(names)}
    key = next((k for k in names if "freq_out" in k), None)
    if key is None:
        raise SystemExit(f"{path}: no freq_out signal, have {names}")

    t, v = d[:, 0], d[:, col[key]]
    m = t > TSKIP
    tt, vv = t[m], v[m]
    th = (vv.max() + vv.min()) / 2.0
    i = np.flatnonzero((vv[:-1] < th) & (vv[1:] >= th))
    frac = (th - vv[i]) / (vv[i + 1] - vv[i])
    te = tt[i] + frac * (tt[i + 1] - tt[i])

    ratios = np.diff(te) / TVCO
    used = np.array(sorted(set(np.round(ratios).astype(int))))
    gaps = np.diff(used)
    step = int(gaps.min()) if gaps.size else 0
    rng = int(used[-1] - used[0]) if used.size > 1 else 0

    k = np.arange(len(te), dtype=float)
    slope, icept = np.linalg.lstsq(
        np.vstack([k, np.ones_like(k)]).T, te, rcond=None)[0]
    tie = te - (icept + k * slope)

    # standard error on the mean ratio, so "does it hit N" is answerable
    sem = ratios.std(ddof=1) / np.sqrt(len(ratios))
    err = ratios.mean() - ncmd

    print(f"  {tag}")
    print(f"    output periods            {len(ratios):,}")
    print(f"    ratios used               {list(used)}")
    print(f"    modulus STEP              {step} VCO cycles      <- the figure of merit")
    print(f"    modulus range             {rng} VCO cycles")
    print(f"    mean ratio                {ratios.mean():.4f}  (commanded {ncmd:.4f})")
    print(f"    error                     {err:+.4f} +- {sem:.4f} cycles "
          f"({abs(err)/sem:.1f} sigma)" if sem > 0 else "")
    print(f"    period jitter rms         {ratios.std()*TVCO*1e12:.1f} ps")
    print(f"    TIE rms                   {tie.std()*1e12:.1f} ps")
    return dict(step=step, tie=tie.std(), err=err, sem=sem, n=len(ratios))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="_cmp_",
                    help="raw filename prefix (_cmp_ short run, _long_ long run)")
    a = ap.parse_args()

    pairs = [(f"{a.prefix}dsm_with_mdiv_tb.raw",
              "revision 1  (as fabricated)", NCMD_REV1),
             (f"{a.prefix}dsm_with_mdiv_rev3_tb.raw",
              "revision 3  (MASH 1-1-1)", NCMD_REV3)]
    missing = [p for p, _, _ in pairs if not os.path.isfile(os.path.join(SIMS, p))]
    if missing:
        raise SystemExit("missing raw files: " + ", ".join(missing))

    print("=" * 72)
    print("  REVISION 1 vs REVISION 3 - each at its own commanded N")
    print("=" * 72)
    r1 = analyse(os.path.join(SIMS, pairs[0][0]), pairs[0][1], pairs[0][2])
    print()
    r3 = analyse(os.path.join(SIMS, pairs[1][0]), pairs[1][1], pairs[1][2])

    print()
    print("  VERDICT")
    print(f"    modulus step    {r1['step']} -> {r3['step']} VCO cycles "
          f"({20*np.log10(r1['step']/r3['step']):+.1f} dB of granularity)")
    print(f"    TIE rms         {r1['tie']*1e12:.1f} -> {r3['tie']*1e12:.1f} ps "
          f"({20*np.log10(r1['tie']/r3['tie']):+.1f} dB)")
    for tag, r in (("rev1", r1), ("rev3", r3)):
        hits = abs(r["err"]) < 3 * r["sem"]
        print(f"    {tag} reaches commanded N:  {'yes' if hits else 'NO'} "
              f"({r['err']:+.3f} +- {r['sem']:.3f} cycles over {r['n']} periods)")
    print("=" * 72)


if __name__ == "__main__":
    main()

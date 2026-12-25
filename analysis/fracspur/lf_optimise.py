#!/usr/bin/env python3
"""Re-proportion the fifth-order LOOP_FILTER to cut the 2 MHz fractional tone,
holding the two co-author constraints: f_c ~ 200 kHz and PM ~ 60 deg.

No new components and no buffer: same topology, same device models, same
device count as the fabricated-revision filter. Only geometries move, so the
result is drawable in the existing filter slot.

Scoring
-------
The shipped divider's modulus sequence is EXACTLY periodic with period 5
(248 240 248 248 240, measured on the real standard cells in
simulations/tb_DSM_N_FREQ_DIV_gate.spice, 0 mismatches in 3592 samples), so a
5-point DFT is the complete truth about it - no window, no leakage, no
estimator floor. Its phase harmonics land at 2 MHz and 4 MHz only.

Each candidate filter is swept for real in ngspice (distributed `rppd`
included), the detector gain is re-solved so f_c lands on 200 kHz, and the two
harmonics are pushed through |N.T/(1+T)|.

Constraints applied
-------------------
  f_c      pinned to 200 kHz by solving for the gain
  PM       >= PM_MIN
  gain     the solved gain must stay within reach of the real pump
  area     C1 <= 48 large units (the area hog); small units capped
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asbuilt_channel import FREF, ICP, KVCO, loop_fc_pm                 # noqa: E402
from lf_sweep import AS_BUILT, sweep                                    # noqa: E402

FOUT_NOM = 2.448e9
FC_TARGET = 200e3
PM_MIN = 58.0
GAIN_MAX = 120.0        # uA of effective detector gain we will consider reachable
CMIM_SMALL_A = 18.63e-6 ** 2
CMIM_LARGE_A = 48.34e-6 ** 2

# Exact harmonics of the shipped 5-cycle limit cycle, as derived in _exact.py.
SEQ = np.array([248.0, 240.0, 248.0, 248.0, 240.0])
NAVG = SEQ.mean()


def harmonics():
    tvco = 1.0 / (NAVG * FREF)
    dt = np.cumsum(SEQ - NAVG) * tvco
    dt -= dt.mean()
    ph = 2 * np.pi * dt * FREF
    P = np.fft.fft(ph) / len(ph)
    fh = np.array([1, 2]) * FREF / 5.0
    amp = np.array([2 * abs(P[1]), 2 * abs(P[2])])
    return fh, amp


FH, AMP = harmonics()


def area(p):
    return (p["ccp"] + p["c2"] + p["c3"]) * CMIM_SMALL_A \
        + p["c1"] * CMIM_LARGE_A + (p["r1"] + p["r2"] + p["r5"]) * 1e-6 * 2e-6


def solve_gain(f, F, target=FC_TARGET):
    lo, hi = 1.0, 4000.0
    for _ in range(70):
        m = 0.5 * (lo + hi)
        fc, _ = loop_fc_pm(f, F, m * 1e-6)
        if fc is None or fc < target:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def score(f, F):
    """Returns dict of metrics for one candidate, or None if unusable."""
    g = solve_gain(f, F)
    fc, pm = loop_fc_pm(f, F, g * 1e-6)
    if fc is None:
        return None
    T = g * 1e-6 * KVCO * (np.interp(FH, f, F.real) + 1j * np.interp(FH, f, F.imag))
    T = T / (NAVG * 2j * np.pi * FH)
    G = np.abs(NAVG * T / (1 + T))
    o = AMP * G
    dbc = 20 * np.log10(o / 2)
    tie = np.sqrt(np.sum((o / np.sqrt(2)) ** 2)) / (2 * np.pi * FOUT_NOM)
    i2 = int(np.argmin(np.abs(f - 2e6)))
    return dict(gain=g, fc=fc, pm=pm, dbc2=dbc[0], dbc4=dbc[1],
                tie=tie, f2m=abs(F[i2]))


def evaluate(variants, dec=100):
    """Sweep and score a list of variants in one ngspice call."""
    f, Fs = sweep(variants, dec=dec, fmin=10e3, fmax=3e7)
    out = []
    for p, F in zip(variants, Fs):
        m = score(f, F)
        out.append(None if m is None else dict(m, p=p))
    return out


def feasible(m, a_ref):
    return (m is not None and m["pm"] >= PM_MIN and m["gain"] <= GAIN_MAX
            and area(m["p"]) <= a_ref * 1.05)


def main():
    rng = np.random.default_rng(7)
    a_ref = area(AS_BUILT)

    base = evaluate([AS_BUILT])[0]
    print("=" * 78)
    print("  BASELINE - the filter as it stands, gain solved for f_c = 200 kHz")
    print("=" * 78)
    print("    effective detector gain %.1f uA   f_c %.1f kHz   PM %.1f deg"
          % (base["gain"], base["fc"] / 1e3, base["pm"]))
    print("    |F(2 MHz)| %.0f ohm" % base["f2m"])
    print("    2 MHz tone %+.1f dBc    4 MHz tone %+.1f dBc    TIE %.2f ps"
          % (base["dbc2"], base["dbc4"], base["tie"] * 1e12))
    print("    filter area %.0f um2 (C1 is %.0f %% of it)"
          % (a_ref * 1e12, 100 * AS_BUILT["c1"] * CMIM_LARGE_A / a_ref))
    print()

    # ---- stage 1: random search over the box -----------------------------
    N, BATCH = 2400, 300
    best, tried, feas = [], 0, 0
    for _ in range(N // BATCH):
        vs = []
        for _ in range(BATCH):
            vs.append(dict(
                ccp=int(rng.integers(1, 13)),
                r1=float(np.round(rng.uniform(100, 1500), 1)),
                c1=int(rng.integers(32, 49)),
                r2=float(np.round(rng.uniform(100, 1800), 1)),
                c2=int(rng.integers(1, 13)),
                r5=float(np.round(rng.uniform(200, 3000), 1)),
                c3=int(rng.integers(1, 13))))
        for m in evaluate(vs):
            tried += 1
            if feasible(m, a_ref):
                feas += 1
                best.append(m)
    best.sort(key=lambda m: m["tie"])
    print("  stage 1 random search: %d candidates, %d feasible" % (tried, feas))

    # ---- stage 2: local refinement around the leaders --------------------
    for it in range(6):
        seeds = best[:8]
        vs = []
        for m in seeds:
            for _ in range(36):
                p = dict(m["p"])
                p["ccp"] = int(np.clip(p["ccp"] + rng.integers(-2, 3), 1, 14))
                p["c1"] = int(np.clip(p["c1"] + rng.integers(-3, 4), 28, 48))
                p["c2"] = int(np.clip(p["c2"] + rng.integers(-2, 3), 1, 14))
                p["c3"] = int(np.clip(p["c3"] + rng.integers(-2, 3), 1, 14))
                for k, s in (("r1", 60.0), ("r2", 80.0), ("r5", 150.0)):
                    p[k] = float(np.round(np.clip(p[k] * np.exp(rng.normal(0, 0.18)),
                                                 80.0, 3200.0), 1))
                vs.append(p)
        got = [m for m in evaluate(vs) if feasible(m, a_ref)]
        best = sorted(best + got, key=lambda m: m["tie"])[:40]
        print("  stage 2 pass %d: best TIE %.2f ps" % (it + 1, best[0]["tie"] * 1e12))
    print()

    print("=" * 78)
    print("  BEST FEASIBLE RE-PROPORTIONINGS  (f_c = 200 kHz, PM >= %.0f deg,"
          % PM_MIN)
    print("   gain <= %.0f uA, area <= as-built +5%%)" % GAIN_MAX)
    print("=" * 78)
    print("  %-4s %6s %6s %8s %9s %9s %8s %7s" %
          ("#", "gain", "PM", "|F|2MHz", "2 MHz", "4 MHz", "TIE", "vs now"))
    for i, m in enumerate(best[:10]):
        print("  %-4d %5.1fu %5.1f %7.0f O %+8.1f dBc %+8.1f dBc %6.2f ps %+6.1f dB"
              % (i + 1, m["gain"], m["pm"], m["f2m"], m["dbc2"], m["dbc4"],
                 m["tie"] * 1e12, 20 * np.log10(m["tie"] / base["tie"])))
    print()
    print("  geometries of the leaders (um for rppd length, units for cap_cmim)")
    print("  %-4s %5s %8s %4s %8s %4s %8s %4s %9s" %
          ("#", "Ccp", "R1", "C1", "R2", "C2", "R5", "C3", "area"))
    print("  %-4s %5d %7.1f %5d %7.1f %5d %7.1f %5d %8.0f" %
          ("now", AS_BUILT["ccp"], AS_BUILT["r1"], AS_BUILT["c1"],
           AS_BUILT["r2"], AS_BUILT["c2"], AS_BUILT["r5"], AS_BUILT["c3"],
           a_ref * 1e12))
    for i, m in enumerate(best[:10]):
        p = m["p"]
        print("  %-4d %5d %7.1f %5d %7.1f %5d %7.1f %5d %8.0f"
              % (i + 1, p["ccp"], p["r1"], p["c1"], p["r2"], p["c2"],
                 p["r5"], p["c3"], area(p) * 1e12))


if __name__ == "__main__":
    main()

"""Divider quantisation noise: first-order DSM vs MASH 1-1-1.

Answers one question with a number rather than a rule of thumb: how much of the
reference/fractional spur problem goes away if the delta-sigma modulator is
replaced, and how much of it is really the divider's +/-8 modulus step.

Three configurations:

  A  as built      1st-order DSM, modulus {240, 248}      step = 8
  B  granularity   1st-order DSM, modulus {240, 241}      step = 1
  C  proposed      MASH 1-1-1,    modulus {237 ... 244}   step = 1

Method
------
The instantaneous divide ratio N[n] makes the feedback edge arrive early or
late. Accumulated timing error at the PFD is

    t_err[n] = T_vco * cumsum(N[n] - N_avg)
    phi_e[n] = 2*pi * f_ref * t_err[n]            [rad, sampled at f_ref]

That cumulative sum is an integration, which removes one order of the
modulator's (1-z^-1)^m shaping. A first-order modulator therefore leaves a
*flat* phase-noise floor at the PFD - the worst possible case - while MASH
1-1-1 leaves (1-z^-1)^2, rising at 40 dB/decade into the region the loop
filter attenuates.

phi_e is then referred to the output through the closed-loop response,
    S_out(f) = S_phi(f) * |N * H(f)|^2 ,   H = G/(1+G)

    python dsm_compare.py
"""
from __future__ import annotations

import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- loop constants (measured / as drawn) ---------------------------------
F_REF = 10e6
F_VCO = 2.44e9
N_INT = 244
KVCO = 120.42e6                         # Hz/V
I_CP = 49e-6                            # measured, not the 150 uA in the spec table
R1 = R2 = 259.4 * (407.2 / 2.0)
C1 = 48.34 ** 2 * 16 * 1.5e-15
C2 = 18.63 ** 2 * 4 * 1.5e-15
BITS = 9


# ---- loop transfer ---------------------------------------------------------
def z_filter(f):
    s = 2j * np.pi * np.asarray(f, float)
    return (((R1 + 1 / (s * C1)) * (R2 + 1 / (s * C2)))
            / ((R1 + 1 / (s * C1)) + (R2 + 1 / (s * C2))))


def closed_loop(f):
    """H(f) = G/(1+G), the response seen by noise entering at the PFD."""
    s = 2j * np.pi * np.asarray(f, float)
    g = (I_CP / (2 * np.pi)) * (2 * np.pi * KVCO) * z_filter(f) / (N_INT * s)
    return g / (1 + g)


# ---- modulators ------------------------------------------------------------
def dsm1(alpha, n, bits=BITS):
    """First-order: single accumulator, 1-bit carry out."""
    m = 1 << bits
    k = int(round(alpha * m)) % m
    acc = 0
    out = np.empty(n, dtype=float)
    for i in range(n):
        acc += k
        c = 1 if acc >= m else 0
        acc -= c * m
        out[i] = c
    return out


def mash111(alpha, n, bits=BITS):
    """MASH 1-1-1: three cascaded accumulators, output in -3 .. +4."""
    m = 1 << bits
    k = int(round(alpha * m)) % m
    a1 = a2 = a3 = 0
    c1 = np.empty(n, int)
    c2 = np.empty(n, int)
    c3 = np.empty(n, int)
    for i in range(n):
        a1 += k
        c1[i] = 1 if a1 >= m else 0
        a1 -= c1[i] * m
        a2 += a1
        c2[i] = 1 if a2 >= m else 0
        a2 -= c2[i] * m
        a3 += a2
        c3[i] = 1 if a3 >= m else 0
        a3 -= c3[i] * m
    z1 = lambda v: np.concatenate(([0], v[:-1]))          # noqa: E731
    return c1 + (c2 - z1(c2)) + (c3 - 2 * z1(c3) + z1(z1(c3)))


# ---- phase noise from a modulus sequence ----------------------------------
def phase_noise(nseq, step, nfft=None):
    """Return (freq, L(f) dBc/Hz, tone list) for a modulus-offset sequence."""
    n = len(nseq)
    nfft = nfft or n
    dn = (nseq - nseq.mean()) * step                      # divider counts
    t_err = np.cumsum(dn) / F_VCO                          # seconds
    phi = 2 * np.pi * F_REF * t_err                        # rad at the PFD

    w = np.hanning(n)
    cg = (w ** 2).sum() / n                                # coherent gain
    spec = np.fft.rfft(phi * w, nfft)
    f = np.fft.rfftfreq(nfft, 1 / F_REF)
    psd = (np.abs(spec) ** 2) / (F_REF * n * cg) * 2       # rad^2/Hz, one-sided

    with np.errstate(divide="ignore"):
        h = np.abs(N_INT * closed_loop(np.maximum(f, 1.0))) ** 2
        s_out = psd * h
        L = 10 * np.log10(np.maximum(s_out / 2, 1e-30))    # SSB dBc/Hz
    return f, L


def at(f, L, target):
    i = int(np.argmin(abs(f - target)))
    return L[i]


def main():
    n = 1 << 17
    alphas = [0.5, 0.25, 0.125, 0.3, 0.1]
    print(f"I_CP = {I_CP*1e6:.0f} uA   N = {N_INT}   f_ref = {F_REF/1e6:.0f} MHz   "
          f"K_VCO = {KVCO/1e6:.1f} MHz/V\n")

    cfgs = [("A  1st-order, step 8  (as built)", dsm1, 8),
            ("B  1st-order, step 1", dsm1, 1),
            ("C  MASH 1-1-1, step 1", mash111, 1)]

    print(f"  {'configuration':<34} {'@100kHz':>9} {'@1MHz':>9} {'@3MHz':>9}"
          f" {'worst tone':>11}")
    res = {}
    for name, mod, step in cfgs:
        acc = {k: [] for k in (1e5, 1e6, 3e6)}
        worst = -300.0
        for a in alphas:
            seq = mod(a, n)
            f, L = phase_noise(seq, step)
            for k in acc:
                acc[k].append(at(f, L, k))
            band = (f > 3e4) & (f < F_REF / 2)
            worst = max(worst, L[band].max())
        res[name] = (np.mean(acc[1e5]), np.mean(acc[1e6]), np.mean(acc[3e6]), worst)
        print(f"  {name:<34} {res[name][0]:9.1f} {res[name][1]:9.1f} "
              f"{res[name][2]:9.1f} {worst:11.1f}")

    a = res["A  1st-order, step 8  (as built)"]
    b = res["B  1st-order, step 1"]
    c = res["C  MASH 1-1-1, step 1"]
    print("\n  improvement vs as-built (dB, more negative is better):")
    print(f"    step 8 -> step 1 only      : {a[1]-b[1]:6.1f} dB at 1 MHz, "
          f"{a[3]-b[3]:6.1f} dB on the worst tone")
    print(f"    + MASH 1-1-1               : {a[1]-c[1]:6.1f} dB at 1 MHz, "
          f"{a[3]-c[3]:6.1f} dB on the worst tone")
    print(f"\n  measured spur on the current design: -40.2 dBc")
    print(f"  modelled worst tone, config A      : {a[3]:.1f} dBc")
    print(f"  modelled worst tone, config C      : {c[3]:.1f} dBc")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 5))
        for name, mod, step in cfgs:
            f, L = phase_noise(mod(0.3, n), step)
            m = (f > 1e4) & (f < F_REF / 2)
            ax.semilogx(f[m], L[m], lw=1.2, label=name)
        ax.set_xlabel("Offset frequency (Hz)")
        ax.set_ylabel("L(f)  (dBc/Hz)")
        ax.set_title("Divider quantisation noise referred to the PLL output")
        ax.grid(alpha=0.3, which="both")
        ax.legend(fontsize=8)
        fig.tight_layout()
        p = os.path.join(HERE, "..", "..", "images", "results",
                         "dsm_mash_compare.png")
        fig.savefig(p, dpi=150)
        print(f"\n  wrote {p}")
    except Exception as e:                                  # pragma: no cover
        print("  (plot skipped:", e, ")")


if __name__ == "__main__":
    main()

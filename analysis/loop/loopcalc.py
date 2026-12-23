#!/usr/bin/env python3
"""Open-loop analysis of the type-II PLL for the 4th-order passive filter.

Topology (LOOP_FILTER.sch).  The charge pump drives node IN; the VCO control
line is node OUT.

        IN  o---+-------+------[R2]------+---o  OUT
                |       |                |
              [CCP]    [R1]            [C2]
                |       |                |
               GND     [C1]             GND
                        |
                       GND

    Z_IN(s) = CCP || (R1 + 1/sC1) || (R2 + 1/sC2)
    F(s)    = V_OUT/I = Z_IN(s) / (1 + s R2 C2)          [ohm]
    T(s)    = I_CP * K_VCO * F(s) / (N * s)              [open loop]

K_VCO is in Hz/V, so the 2*pi of the VCO and the 1/2*pi of the PFD cancel.
"""

import numpy as np

# ---------------------------------------------------------------- constants
CAREA = 1.5e-15          # F per um^2   (cap_carea, SG13G2 cmim)
CJSW = 40e-18            # F per um     (sidewall)


def cmim(w_um, l_um, m=1):
    """Capacitance of an m-way cap_cmim array, in farads."""
    return m * (CAREA * w_um * l_um + CJSW * 2 * (w_um + l_um))


class Loop:
    """4th-order passive loop filter, or 5th-order when r3/c3 are given.

    With the optional third section the ladder becomes

        IN --[R2]-- MID --[R3]-- OUT
         |           |            |
       CCP,R1C1     C2           C3
    """

    def __init__(self, icp, kvco, n, ccp, r1, c1, r2, c2, r3=None, c3=None):
        self.icp, self.kvco, self.n = icp, kvco, n
        self.ccp, self.r1, self.c1, self.r2, self.c2 = ccp, r1, c1, r2, c2
        self.r3, self.c3 = r3, c3

    @property
    def third(self):
        return self.r3 is not None and self.c3 is not None

    def F(self, s):
        """V_OUT / I_pump, in ohms."""
        if self.third:
            z_c3 = 1.0 / (s * self.c3)
            z_tail = self.r3 + z_c3                 # seen from MID onward
            z_shunt = 1.0 / (s * self.c2 + 1.0 / z_tail)
            z_post = self.r2 + z_shunt
            div_mid = z_shunt / z_post              # V_MID / V_IN
            div_out = z_c3 / z_tail                 # V_OUT / V_MID
        else:
            z_post = self.r2 + 1.0 / (s * self.c2)
            div_mid = 1.0 / (1.0 + s * self.r2 * self.c2)
            div_out = 1.0

        y = (s * self.ccp
             + 1.0 / (self.r1 + 1.0 / (s * self.c1))
             + 1.0 / z_post)
        return (1.0 / y) * div_mid * div_out

    def T(self, f):
        """Open-loop gain at frequency f (Hz)."""
        s = 2j * np.pi * f
        return self.icp * self.kvco * self.F(s) / (self.n * s)

    def crossover(self):
        """Unity-gain frequency (Hz) and phase margin (deg).

        Coarse log sweep to bracket the last downward crossing of |T| = 1,
        then a bisection on log|T| to refine it.  Brute-force sweeping to the
        needed precision is far too slow inside an optimiser loop.
        """
        f = np.logspace(2, 8, 601)
        g = np.log(np.abs(self.T(f)))
        above = g >= 0.0
        if not above.any():
            return float("nan"), float("nan")
        i = np.where(above)[0][-1]
        if i == len(f) - 1:                        # never comes back down
            return float("nan"), float("nan")

        lo, hi = np.log(f[i]), np.log(f[i + 1])
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if np.log(abs(self.T(np.exp(mid)))) >= 0.0:
                lo = mid
            else:
                hi = mid
        fc = np.exp(0.5 * (lo + hi))

        # np.angle wraps into (-180, 180], and a type-II loop sits right on
        # that seam: its phase starts at -180 deg at DC, so a solution a
        # hair below it reads back as +180 and the margin comes out near
        # 360.  Unwrap along frequency from DC, where the phase is known to
        # be -180, so the value at fc is the true continuous phase.
        fs = np.concatenate([np.logspace(np.log10(fc) - 6,
                                         np.log10(fc), 600), [fc]])
        ph = np.unwrap(np.angle(self.T(fs))) * 180.0 / np.pi
        ph -= round((ph[0] + 180.0) / 360.0) * 360.0
        return fc, 180.0 + ph[-1]

    def ripple_gain(self, f):
        """|V_OUT / I_pump| at f, in ohms - the spur-relevant number."""
        return abs(self.F(2j * np.pi * f))

    def report(self, title):
        fc, pm = self.crossover()
        print("\n  " + title)
        print("  " + "-" * len(title))
        print("    I_CP      : {:7.2f} uA".format(self.icp * 1e6))
        print("    CCP       : {:7.3f} pF".format(self.ccp * 1e12))
        print("    R1 / C1   : {:7.2f} kohm   {:7.2f} pF".format(
            self.r1 / 1e3, self.c1 * 1e12))
        print("    R2 / C2   : {:7.2f} kohm   {:7.2f} pF".format(
            self.r2 / 1e3, self.c2 * 1e12))
        print("    f_zero    : {:7.2f} kHz".format(
            1 / (2 * np.pi * self.r1 * self.c1) / 1e3))
        print("    loop BW   : {:7.2f} kHz".format(fc / 1e3))
        print("    phase marg: {:7.2f} deg".format(pm))
        for f in (2e6, 10e6):
            print("    |F| @{:4.0f} MHz: {:9.1f} ohm   ({:+.1f} dB re 1k)".format(
                f / 1e6, self.ripple_gain(f),
                20 * np.log10(self.ripple_gain(f) / 1e3)))
        return fc, pm


# --------------------------------------------------------------- the designs
#
# K_VCO is the LOCAL slope at the settled V_CTRL, not the full-range fit.
# The tuning curve is not straight - the varactor flattens at both ends - and
# measure_kvco.py reports both. Loop gain sees the local slope.
KVCO = 130.8e6          # Hz/V, local slope at V_CTRL = 0.8387 V
NDIV = 244.8

# 2 um rppd poly: 259.3 ohm/sq at w = 2 um -> 129.65 ohm per um of length
RPPD = 129.65

PUBLISHED = Loop(
    icp=50.22e-6, kvco=KVCO, n=NDIV,
    ccp=0.0,                                   # no pump-output cap at all
    r1=52.81e3, c1=cmim(48.34, 48.34, 16),
    r2=105.6e3 / 2, c2=cmim(18.63, 18.63, 4))

COMMITTED = Loop(                              # main, commit ad831ea
    icp=36.93e-6, kvco=KVCO, n=NDIV,
    ccp=cmim(18.63, 18.63, 8),
    r1=52.81e3, c1=cmim(48.34, 48.34, 24),
    r2=105.6e3, c2=cmim(18.63, 18.63, 4))

AS_BUILT = Loop(                               # 5th order, this revision
    icp=51.08e-6, kvco=KVCO, n=NDIV,
    ccp=cmim(18.63, 18.63, 4),
    r1=373.9 * RPPD, c1=cmim(48.34, 48.34, 48),
    r2=367.0 * RPPD, c2=cmim(18.63, 18.63, 2),
    r3=1034.3 * RPPD, c3=cmim(18.63, 18.63, 1))


if __name__ == "__main__":
    print("\n  unit caps: 18.63um sq = {:.1f} fF    48.34um sq = {:.3f} pF"
          .format(cmim(18.63, 18.63) * 1e15, cmim(48.34, 48.34) * 1e12))
    print("  K_VCO {:.1f} MHz/V (local slope at the settled V_CTRL)"
          .format(KVCO / 1e6))
    PUBLISHED.report("published, SMACD 2026 (no pump-output cap)")
    COMMITTED.report("committed on main, ad831ea (4th order)")
    AS_BUILT.report("as built, this revision (5th order)")
    print("\n  REMINDER: this model treats the resistors as ideal. Measured")
    print("  against verify_netlists.py, which sweeps the real netlist, it is")
    print("  4.3 deg OPTIMISTIC on phase margin and 4.1 dB PESSIMISTIC on")
    print("  10 MHz rejection. Use it to explore; use verify_netlists.py to")
    print("  decide.")

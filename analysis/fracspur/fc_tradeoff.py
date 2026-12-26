#!/usr/bin/env python3
"""Trade loop bandwidth against the 2 MHz fractional spur.

!! TESTED AND REJECTED, 2026-12-26.  The prediction below is optimistic and the
trade is a net REGRESSION.  A 100 us closed-loop transient at I_CP = 24.546 uA
(simulations/_int_lowbw.spice, both loops verified locked with zero edge
deficit) gives only +2.7 dB at 2 MHz, not the +6.4 dB this script predicts, and
raises a real 350 kHz tone from -27.2 to -12.7 dBc.  The worst spur therefore
goes from -16.9 to -12.7 dBc: 4.2 dB WORSE.  The mechanism is unexplained; the
detector operating point was measured and barely moves, so the result-7
nonlinearity is not the cause.  See FINDINGS.md result 10.

Keep this script for the f_c-to-I_CP mapping and the phase-margin trend, which
are sound.  Do NOT quote its spur column as achievable.

WHY THIS EXISTS.  Every previous attempt on the fractional spur held f_c at
200 kHz:

  * lf_optimise.py searched 2400 filter geometries with FC_TARGET = 200 kHz and
    PM_MIN = 58 deg, and found 0.6 dB.  Its leaders all had HIGHER |F(2 MHz)|
    and LOWER pump gain - the product is conserved - which is where the
    "at fixed f_c and PM the fractional tone of a fixed-order loop is an
    invariant" result comes from.
  * the dithered higher-order modulator made things 17.9 dB worse.
  * the matched pump moved it 0.2 dB the wrong way.

The invariance is real, but it is an invariance AT FIXED f_c.  f_c itself was
never swept, and it is not pinned by anything: the spec table allows
80 - 300 kHz and the design sits at 195.6 kHz.  The 2 MHz tone is far outside
the loop, so lowering f_c should attenuate it directly.

The cost is lock time, and there is margin there too: 13.25 us measured
against a 40 us specification limit.

Method: take the real 5th-order filter response (ngspice AC on the actual
netlist, not a lumped model - the lumped model is 21 % wrong at 2 MHz), scale
the charge-pump current to move f_c, and recompute f_c, phase margin and the
spur of the exact N = 244.8 limit cycle at each point.

    python3 fc_tradeoff.py

Run inside the container, from anywhere.
"""
import numpy as np

import asbuilt_channel as ab

# The N = 244.8 limit cycle: gcd(102, 255) = 51, so the pattern closes in 5
# reference cycles and the quantisation error is periodic at 10 MHz / 5 = 2 MHz.
SEQ = np.array([248, 240, 248, 248, 240], float)

# t_lock * f_c is roughly constant for a given damping. Anchor it on the one
# measured point: 13.25 us at 195.6 kHz.
LOCK_FC = 13.25e-6 * 195.6e3

SPEC_FC_MIN, SPEC_FC_MAX = 80e3, 300e3
SPEC_PM_MIN = 50.0
SPEC_LOCK_MAX = 40e-6


def icp_for_fc(f, F, target):
    """Pump current that puts the unity-gain crossing at `target`, by bisection."""
    lo, hi = 1e-9, 1e-3
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        fc, _ = ab.loop_fc_pm(f, F, mid)
        if fc is None or fc < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ref_spur(f, F, icp):
    """Reference feedthrough attenuation at 10 MHz, relative to as-built.

    The 10 MHz tone is attenuated by the same closed-loop rolloff as the
    fractional one, so lowering f_c helps it too. Reported as the change in
    |G(10 MHz)| so it is a clean relative number.
    """
    T = icp * ab.KVCO * np.interp(10e6, f, F.real) \
        + 1j * icp * ab.KVCO * np.interp(10e6, f, F.imag)
    T = T / (ab.NDIV * 2j * np.pi * 10e6)
    return 20 * np.log10(abs(ab.NDIV * T / (1 + T)))


def main():
    f, F = ab.filter_response()

    print("=" * 78)
    print("  LOOP BANDWIDTH vs THE 2 MHz FRACTIONAL SPUR")
    print("  real 5th-order filter, N = 244.8 limit cycle 248 240 248 248 240")
    print("  spec: f_c 80-300 kHz, PM >= 50 deg, lock <= 40 us")
    print("=" * 78)
    ref0 = [ref_spur(f, F, ab.ICP)]
    print("  %8s %8s %8s %9s %10s %8s  %-14s %7s"
          % ("I_CP", "f_c", "PM", "spur", "tone", "lock", "", "ref"))
    print("  %8s %8s %8s %9s %10s %8s  %-14s %7s"
          % ("(uA)", "(kHz)", "(deg)", "(dBc)", "(MHz)", "(us)", "", "(dB)"))
    print("  " + "-" * 86)

    rows = []
    targets = [195.6e3, 180e3, 160e3, 140e3, 120e3, 110e3, 100e3,
               95e3, 90e3, 85e3, 80e3, 75e3, 70e3]
    for tgt in targets:
        icp = ab.ICP if tgt == 195.6e3 else icp_for_fc(f, F, tgt)
        fc, pm = ab.loop_fc_pm(f, F, icp)
        if fc is None:
            print("  %8.2f  (no unity-gain crossing)" % (icp * 1e6))
            continue
        s, tone, _ = ab.spur(SEQ, f, F, icp=icp)
        lock = LOCK_FC / fc
        ok = (SPEC_FC_MIN <= fc <= SPEC_FC_MAX and pm >= SPEC_PM_MIN
              and lock <= SPEC_LOCK_MAX)
        note = "in spec" if ok else ""
        if fc < SPEC_FC_MIN:
            note = "f_c below spec"
        elif pm < SPEC_PM_MIN:
            note = "PM below spec"
        elif lock > SPEC_LOCK_MAX:
            note = "lock over spec"
        print("  %8.2f %8.1f %8.1f %9.1f %10.2f %8.1f  %-14s %+7.1f"
              % (icp * 1e6, fc / 1e3, pm, s, tone / 1e6, lock * 1e6, note,
                 ref_spur(f, F, icp) - ref0[0]))
        rows.append((icp, fc, pm, s, lock, ok))

    base = rows[0]
    feas = [r for r in rows if r[5]]
    print("\n  as-built : f_c %.1f kHz, PM %.1f deg, spur %.1f dBc, lock %.1f us"
          % (base[1] / 1e3, base[2], base[3], base[4] * 1e6))
    if feas:
        best = min(feas, key=lambda r: r[3])
        print("  best in spec: I_CP %.2f uA -> f_c %.1f kHz, PM %.1f deg,"
              % (best[0] * 1e6, best[1] / 1e3, best[2]))
        print("                spur %.1f dBc, lock %.1f us"
              % (best[3], best[4] * 1e6))
        print("\n  improvement: %+.1f dB  (cost: lock %.1f -> %.1f us,"
              " %.0f %% of the 40 us budget)"
              % (base[3] - best[3], base[4] * 1e6, best[4] * 1e6,
                 100 * best[4] / SPEC_LOCK_MAX))
        print("\n  NOTE: the spec table also lists a charge-pump current RANGE of")
        print("  50 - 300 uA. Every improving point here is BELOW 50 uA, so this")
        print("  trade needs that line revisited - it is a specification")
        print("  question, not a physics one. It also cuts pump power.")
    else:
        print("  no in-spec point improves on the as-built design.")


if __name__ == "__main__":
    main()

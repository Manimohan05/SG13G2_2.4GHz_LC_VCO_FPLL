#!/usr/bin/env python3
"""LC-VCO phase noise at 1 MHz from the measured tank - not from an anchor.

Why this exists
---------------
pll_phase_noise.py simulates every noise source in the loop except the VCO,
because ngspice cannot do oscillator noise analysis: a .noise run linearises
about a DC operating point and an oscillator's DC point is an unstable
equilibrium, not its limit cycle. The VCO term was therefore passed in by
hand via --lvco, and at 1 MHz it is 87 % of the total, so the headline
L(1 MHz) was really just the anchor restated.

This script replaces the guess with a Leeson estimate whose every input is
measured from the as-built netlists:

    f0, V_amp    simulations/tb_LC_VCO_tran.raw, settled window, zero
                 crossings of v(x1.outp) about its own mean. OUTn is the
                 complement, so the differential amplitude is 2x the
                 single-ended one.
    I_tail       the same testbench with a 0 V sense source inserted in the
                 tail leg - split XM5's source off GND onto a new node NTS
                 and add `Vts NTS GND 0`, then
                 `meas tran itail_avg avg i(v.x1.vts) from=400n to=500n`.
                 ngspice will not report @m.x1.xm5[id] directly because
                 SG13G2 MOS devices are subcircuits, not primitives.
    Q_tank, R_p  simulations/LC_VCO_tankQ_tb.spice - ngspice AC on the tank
                 exactly as netlisted (4 nH spiral + cap_rfcmim + 2x
                 sg13_hv_svaricap), padded to the real f0. Run it from
                 simulations/ and read the peak of |Z_diff| in tankq.txt.

    L(df) = 10 log10[ (2 F k T / P_sig) (f0 / (2 Q df))^2 ]
    P_sig = V_amp_diff^2 / (2 R_p_diff)

F, the oscillator noise factor, is the one thing still not simulated. F = 1
is the hard thermal floor of this tank; a current-biased cross-coupled pair
is usually quoted at F = 4...8. Both are reported, plus the figure-of-merit
cross-check

    FOM = L(df) - 20 log10(f0/df) + 10 log10(P_DC / 1 mW)

which is how the result should be compared against published VCOs.

    python3 analysis/loop/vco_leeson.py
"""
import argparse
import math

K_B = 1.380649e-23


def leeson(f0, q, df, p_sig, f_factor, temp_c=27.0):
    """Leeson thermal phase noise, dBc/Hz."""
    t = temp_c + 273.15
    return 10.0 * math.log10(
        (2.0 * f_factor * K_B * t / p_sig) * (f0 / (2.0 * q * df)) ** 2
    )


def fom(l_df, f0, df, p_dc_w):
    """Oscillator figure of merit, dBc/Hz (more negative is better)."""
    return l_df - 20.0 * math.log10(f0 / df) + 10.0 * math.log10(p_dc_w / 1e-3)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    # every default below is a measured number - see the table printed at the end
    ap.add_argument("--f0", type=float, default=2.437968e9,
                    help="oscillation frequency, Hz (from the raw)")
    ap.add_argument("--vamp-se", type=float, default=0.38925,
                    help="single-ended tank amplitude, V zero-to-peak (from the raw)")
    ap.add_argument("--rp", type=float, default=989.0,
                    help="differential tank parallel resistance, ohm (from AC)")
    ap.add_argument("--q", type=float, default=16.91,
                    help="loaded tank Q at f0 (from AC)")
    ap.add_argument("--itail", type=float, default=595.6e-6,
                    help="tail current, A (sense source, settled average)")
    ap.add_argument("--ivco", type=float, default=770.5e-6,
                    help="total VCO supply current, A (includes output buffers)")
    ap.add_argument("--vdd", type=float, default=1.2, help="supply, V")
    ap.add_argument("--df", type=float, default=1e6, help="offset, Hz")
    ap.add_argument("--temp", type=float, default=27.0, help="deg C")
    a = ap.parse_args()

    v_diff = 2.0 * a.vamp_se              # OUTn is the complement of OUTp
    p_sig = v_diff ** 2 / (2.0 * a.rp)
    p_core = a.vdd * a.itail
    p_tot = a.vdd * a.ivco

    print("=" * 72)
    print("  LC-VCO PHASE NOISE AT %g MHz  -  Leeson, from the measured tank"
          % (a.df / 1e6))
    print("=" * 72)
    print("  measured inputs")
    print("    f0                         %10.4f MHz" % (a.f0 / 1e6))
    print("    tank amplitude, diff       %10.4f V zero-to-peak" % v_diff)
    print("    tank R_p, diff             %10.1f ohm" % a.rp)
    print("    loaded tank Q at f0        %10.2f" % a.q)
    print("    tail current               %10.1f uA" % (a.itail * 1e6))
    print("    tank power P_sig           %10.1f uW" % (p_sig * 1e6))
    print("    core DC power              %10.1f uW  (tank efficiency %.0f %%)"
          % (p_core * 1e6, 100.0 * p_sig / p_core))
    print("    total VCO DC power         %10.1f uW  (with buffers)" % (p_tot * 1e6))
    print()
    print("  L(%g MHz) versus the one un-simulated input, F" % (a.df / 1e6))
    print("    %-34s %10s  %12s" % ("F", "L(1 MHz)", "FOM (core)"))
    print("    " + "-" * 58)
    for f_factor, note in ((1.0, "thermal floor of this tank"),
                           (2.0, ""),
                           (4.0, "typical cross-coupled pair"),
                           (8.0, "pessimistic"),
                           (16.0, "")):
        l = leeson(a.f0, a.q, a.df, p_sig, f_factor, a.temp)
        print("    F = %-5.0f (%-24s) %7.1f dBc/Hz  %8.1f" %
              (f_factor, note, l, fom(l, a.f0, a.df, p_core)))
    print()
    print("  what the anchors used so far would imply")
    print("    %-28s %10s  %12s" % ("L(1 MHz) assumed", "implied F", "implied FOM"))
    print("    " + "-" * 54)
    l1 = leeson(a.f0, a.q, a.df, p_sig, 1.0, a.temp)
    for anchor, label in ((-100.0, "paper anchor"),
                          (-123.6, "repo --lvco"),
                          (-110.4, "untracked plot")):
        print("    %-28s %10.1f  %8.1f dBc/Hz   %s"
              % ("%.1f dBc/Hz" % anchor, 10 ** ((anchor - l1) / 10.0),
                 fom(anchor, a.f0, a.df, p_core), label))
    print()
    print("  Published 130 nm LC-VCOs sit at FOM -178 to -190 dBc/Hz.")
    lo = leeson(a.f0, a.q, a.df, p_sig, 8.0, a.temp)
    hi = leeson(a.f0, a.q, a.df, p_sig, 2.0, a.temp)
    print("  F = 2...8 brackets L(1 MHz) at %.1f to %.1f dBc/Hz." % (lo, hi))
    print("  F is the only input here that is not simulated. Everything else")
    print("  comes from the netlists; replacing F needs a Hajimiri ISF")
    print("  extraction or vacask PSS+pnoise.")
    print("=" * 72)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Pre-simulation check of the regenerated CHARGE_PUMP and LOOP_FILTER netlists.

Run this after every re-netlist from Xschem, BEFORE launching a closed-loop
transient. It takes about three seconds and answers four of the five design
targets without a long run:

    I_CP and its DC mismatch      from a DC operating point on the pump
    f_c, phase margin, |F(10MHz)| from an AC sweep on the filter

Why it exists
-------------
The analytical model in loopcalc.py treats R1/R2/R5 as ideal resistors. They
are not: R5 is about 1.45 mm of 2 um rppd poly with real distributed
capacitance to substrate. Measured against this script the model was 4.3 deg
OPTIMISTIC on phase margin and 4.1 dB PESSIMISTIC on 10 MHz rejection. So the
model is for exploring, and this is for deciding.

The reference spur is estimated from |F(10 MHz)| AND the pump's DC mismatch.
The measured calibration points are:

    |F(10MHz)|   mismatch   measured spur
      3789 ohm    -5.8 %      -40.2 dBc    published
      1837 ohm   -10.9 %      -44.1 dBc    intermediate
       270 ohm   -10.9 %      -62.2 dBc    previous revision
       314 ohm    +0.36 %     -68.2 dBc    revised pump, 100 us run
       314 ohm   -10.92 %     -66.7 dBc    AS BUILT, 100 us run

The last two rows are the same deck with only the pump changed, so they are
the controlled experiment: DC mismatch is worth about 1.5 dB by the output
spectrum, -0.8 dB by V_CTRL ripple, and +0.012 dB in the standalone CP+LF
deck. The methods disagree on the sign. Matching is not what sets this spur.

An earlier version of this file argued the opposite, from the fourth row
alone: going from 270 to 314 ohm and from 36.9 to 50.8 uA should have cost
4 dB, the spur instead improved 6 dB, and matching was the only other
variable, so matching was credited with 10 dB. The fifth row withdraws that
credit - the improvement was the filter revision. What is left is the
mechanism pulsed_pump.py measures: the loop pulses this pump for ~1 ns,
where the fixed switching-charge asymmetry (0.23 pC up against 0.07 pC down,
set by device geometry) dominates the I_CP*t_on signal charge, so DC
mismatch barely reaches the output. It appears as static phase offset
instead.

The estimate below uses the filter term only and so reads low - it predicts
-60.9 dBc where the transient measures -66.7. Only a transient settles it.

    python3 verify_netlists.py              # run both checks
    python3 verify_netlists.py --vctrl 0.82 # pump at a different operating pt

Must be run inside the container (needs ngspice and the PDK corner libs).
"""
import argparse
import os
import re
import subprocess

import numpy as np

import blocknetlist

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")

# measured K_VCO and the v1 channel at 2.448 GHz
KVCO = 130.8e6   # measured by measure_kvco.py: LOCAL slope at the
                 # settled V_CTRL = 0.8387 V. The full-range fit is
                 # 129.6 MHz/V and the paper quotes 120; the loop sees
                 # the local slope, so that is what is used here.
NDIV = 244.8
# calibration anchor: 270.4 ohm of 10 MHz gain measured -62.2 dBc
SPUR_REF_OHM = 270.4
SPUR_REF_DBC = -62.2

LIBS = """.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerRES.lib res_typ
.lib cornerCAP.lib cap_typ
"""


# The as-fabricated pump. MM9 and MM5 are the ONLY devices the November
# revision touched - checked against spice/CHARGE_PUMP_v1.spice - so reverting
# is a two-line substitution rather than a second netlist to keep in step.
# Keyed on instance name plus the W/ng tokens only. Matching whole lines is
# fragile: blocknetlist sanitises `SUB!` to `SUB_` and appends `m=1 mm_ok=1`.
PUMP_V1 = [
    ("XM9", "w=179.96u l=2u ng=22", "w=163.6u l=2u ng=20"),
    ("XM5", "w=35.50u l=2u ng=4", "w=40.7u l=2u ng=5"),
]


def wrap(cell, subs=None):
    """`cell` from the exported testbench netlist, as an includable subckt.

    See blocknetlist.py for why this reads simulations/ and not spice/.
    `subs` optionally rewrites device lines, for asking what the as-fabricated
    pump would do without editing the schematic.
    """
    path = os.path.join(SIMS, "_vrfy_" + cell + ".spice")
    r = blocknetlist.write(cell, path)
    if subs:
        lines = open(path).read().splitlines()
        for inst, old, new in subs:
            hit = 0
            for i, line in enumerate(lines):
                if line.split()[:1] == [inst] and old in line:
                    lines[i] = line.replace(old, new)
                    hit += 1
            if hit != 1:
                raise SystemExit(
                    "%s: expected exactly one %s line containing %r, found %d"
                    % (cell, inst, old, hit))
        open(path, "w").write("\n".join(lines) + "\n")
    return r


def ngspice(deck_text, name):
    path = os.path.join(SIMS, "_vrfy_" + name + ".spice")
    open(path, "w").write(deck_text)
    r = subprocess.run(["ngspice", "-b", path], cwd=SIMS,
                       capture_output=True, text=True)
    return r.stdout + r.stderr


def check_pump(vctrl, subs=None):
    wrap("CHARGE_PUMP", subs)
    base = """* auto-generated by analysis/loop/verify_netlists.py
.include _vrfy_CHARGE_PUMP.spice
{libs}
.param VSET={v}
X1 UP VDD VCP VBGR 0 DN SUB_ CHARGE_PUMP
V1 VDD 0 1.2
Vbgr VBGR 0 0.6
Vsub SUB_ 0 0
Vcp VCPF 0 VSET
Vsense VCPF VCP 0
VUP UP 0 {up}
VDN DN 0 {dn}
.options rshunt=1e12
.param temp=27
.control
  op
  print i(vsense)
.endc
.end
"""
    res = {}
    for tag, up, dn in (("up", "0", "0"), ("dn", "1.2", "1.2"),
                        ("both", "0", "1.2")):
        out = ngspice(base.format(libs=LIBS, v=vctrl, up=up, dn=dn),
                      "cp_" + tag)
        m = re.search(r"i\(vsense\)\s*=\s*([-\d.eE+]+)", out)
        res[tag] = float(m.group(1)) if m else float("nan")
    i_up, i_dn = abs(res["up"]), abs(res["dn"])
    icp = 0.5 * (i_up + i_dn)
    mism = (i_up - i_dn) / icp * 100.0
    print("\n  CHARGE PUMP  (DC operating point at V_CTRL = %.3f V)" % vctrl)
    print("  " + "-" * 62)
    print("    UP branch   : %8.2f uA" % (i_up * 1e6))
    print("    DN branch   : %8.2f uA" % (i_dn * 1e6))
    print("    I_CP        : %8.2f uA      %s" %
          (icp * 1e6, "PASS (>= 50)" if icp >= 50e-6 else "FAIL (< 50)"))
    print("    DC mismatch : %+8.2f %%" % mism)
    print("    net current : %8.3f uA" % (abs(res["both"]) * 1e6))
    print("\n    note: the loop runs this pump in ~1 ns pulses, where a fixed")
    print("    switching charge (0.23 pC up / 0.07 pC down) dominates the")
    print("    I_CP*t_on signal charge, so the DC mismatch above costs far")
    print("    less spur than it looks like it should. Measured, not")
    print("    estimated: going from +0.36 % back to -10.9 % moved the")
    print("    reference spur by under 1 dB in the 100 us closed-loop run")
    print("    and by 0.012 dB in the CP+LF deck. See")
    print("    analysis/loop/RESULTS_100u_asbuilt_pump.txt. The mismatch")
    print("    shows up as static phase offset, which no spur sees.")
    return icp


def check_filter(icp):
    wrap("LOOP_FILTER")
    deck = """* auto-generated by analysis/loop/verify_netlists.py
.include _vrfy_LOOP_FILTER.spice
{libs}
Iin 0 IN AC 1
Vsub SUB_ 0 0
X1 OUT IN 0 SUB_ LOOP_FILTER
.options rshunt=1e12
.param temp=27
.control
  ac dec 300 1k 100meg
  let zr = real(v(OUT))
  let zi = imag(v(OUT))
  wrdata _vrfy_lf.dat zr zi
.endc
.end
""".format(libs=LIBS)
    ngspice(deck, "lf_ac")
    d = np.loadtxt(os.path.join(SIMS, "_vrfy_lf.dat"))
    f, F = d[:, 0], d[:, 1] + 1j * d[:, 3]
    T = icp * KVCO * F / (NDIV * (2j * np.pi * f))
    mag = np.abs(T)
    above = np.flatnonzero(mag >= 1.0)
    if len(above) == 0 or above[-1] >= len(f) - 1:
        print("\n  LOOP FILTER: no unity-gain crossing found")
        return
    i = above[-1]
    lf, lm = np.log(f[i:i + 2]), np.log(mag[i:i + 2])
    fc = np.exp(lf[0] + (0.0 - lm[0]) * (lf[1] - lf[0]) / (lm[1] - lm[0]))
    ph = np.unwrap(np.angle(T)) * 180.0 / np.pi
    ph -= round((ph[0] + 180.0) / 360.0) * 360.0
    pm = 180.0 + np.interp(np.log(fc), np.log(f), ph)
    g10 = abs(F[np.argmin(np.abs(f - 10e6))])
    spur = SPUR_REF_DBC + 20 * np.log10(g10 / SPUR_REF_OHM)
    print("\n  LOOP FILTER  (AC sweep, real rppd poly resistors)")
    print("  " + "-" * 62)
    print("    I_CP used        : %8.2f uA   (from the pump check)" %
          (icp * 1e6))
    print("    loop bandwidth   : %8.1f kHz  %s" %
          (fc / 1e3, "PASS" if fc >= 150e3 else "low"))
    print("    phase margin     : %8.1f deg  %s" %
          (pm, "PASS" if pm >= 55.0 else "FAIL"))
    print("    |F(10 MHz)|      : %8.1f ohm" % g10)
    # Not a +-1.5 dB estimate, which is what this line used to claim. The
    # +-1.5 dB figure described how well three points tracked |F(10 MHz)|,
    # not how well this predicts a transient. It is a one-sided bound: the
    # filter term only, with the pump's matching ignored, so for a
    # well-matched pump it reads HIGH. On the as-built netlists it predicts
    # -60.9 dBc where the 100 us transient measures -68.2 - pessimistic by
    # 7.3 dB. Quote it as a floor, and run a transient for a number.
    print("    reference spur   : %8.1f dBc  %s  (upper bound: filter term"
          % (spur, "PASS" if spur <= -60 else "FAIL"))
    print("                                           only, so it reads up to ~7 dB high -")
    print("                                           run a transient for a number.)")


def cleanup():
    for n in os.listdir(SIMS):
        if n.startswith("_vrfy_"):
            try:
                os.remove(os.path.join(SIMS, n))
            except OSError:
                pass


def main():
    global KVCO
    ap = argparse.ArgumentParser()
    ap.add_argument("--vctrl", type=float, default=0.841,
                    help="pump operating point, default 0.841 V (v1 at"
                         " 2.448 GHz)")
    ap.add_argument("--kvco", type=float, default=KVCO/1e6,
                    help="K_VCO in MHz/V, default measured 130.8")
    ap.add_argument("--keep", action="store_true",
                    help="keep the generated _vrfy_* decks for inspection")
    ap.add_argument("--pump-v1", action="store_true",
                    help="measure the AS-FABRICATED pump (MM9 163.6u/ng20, "
                         "MM5 40.7u/ng5) instead of the revised one, without "
                         "touching the schematic")
    a = ap.parse_args()
    print("=" * 66)
    print("  netlist verification - CHARGE_PUMP and LOOP_FILTER as netlisted")
    print("  into simulations/LC_VCO_FPLL_tb.spice, the 100 us run's own deck")
    print("=" * 66)
    KVCO = a.kvco * 1e6
    if a.pump_v1:
        print("  PUMP REVERTED to the as-fabricated sizes for this run.")
        print("  The schematic is NOT modified; only the extracted copy is.")
        print()
    icp = check_pump(a.vctrl, PUMP_V1 if a.pump_v1 else None)
    check_filter(icp)
    print()
    if not a.keep:
        cleanup()


if __name__ == "__main__":
    main()

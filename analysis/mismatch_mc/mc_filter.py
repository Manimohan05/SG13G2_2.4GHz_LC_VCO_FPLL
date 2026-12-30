#!/usr/bin/env python3
"""Random-mismatch Monte Carlo on the loop filter, reported as f_c and PM.

Why this exists
---------------
`analysis/loop/corners_asbuilt.py` sweeps the loop over the five process
corners against three RC corners.  Those are *systematic* shifts: every
resistor on the die moves the same way.  Random device mismatch is a separate
axis - each resistor and capacitor lands somewhere of its own - and a corner
sweep says nothing about it.

`mc_mismatch.py` covers the bandgap and the charge pump, which are the blocks
whose mismatch the paper quotes.  It does not cover the filter, and the filter
is what sets phase margin: R1 places the stabilising zero, C1 the integrator,
and the fifth-order revision added R5 and C3 on top.  A 10 % spread on any of
them moves the margin.

Method
------
200 samples of `res_typ_mismatch` + `cap_typ_mismatch` on the committed
fifth-order netlist, the same devices and geometries as
`spice/LOOP_FILTER.spice`.  Each sample is one ngspice AC sweep of the filter's
transimpedance F(jw), driven by a 1 A current source at the pump node, exactly
as the corner script does it.

f_c and PM then come from the same open-loop expression the corner sweep uses:

    T(jw) = I_CP * K_VCO * F(jw) / (N * jw)

with I_CP = 51.08 uA and K_VCO = 130.8 MHz/V held fixed, so that every
difference between samples is a difference in the filter.  Mismatch on the
pump is a separate measurement and is in `mc_mismatch.py`.

Caveat, stated because it bounds the result: holding K_VCO fixed is the same
assumption the corner sweep makes.  No corner or per-sample K_VCO has ever
been measured for this VCO.  f_c scales linearly with it; PM depends on it
only through where f_c lands between the zero and the poles.

Run
---
    python3 analysis/mismatch_mc/mc_filter.py            # 200 samples
    python3 analysis/mismatch_mc/mc_filter.py -n 20      # quick check

Writes mc_filter_samples.csv beside this file.
"""

import argparse
import csv
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"),
                   os.environ.get("PDK", "ihp-sg13g2"), "libs.tech", "ngspice")

# The container ships /headless/.spiceinit, which shadows the PDK's own and
# never loads the OSDI modules PSP103 needs.  A complete .spiceinit written
# into the run directory takes precedence.  Same cure as mc_mismatch.py.
SPICEINIT = """set ngbehavior=hsa
set ng_nomodcheck
setcs sourcepath = ( $sourcepath {m}/models )
osdi {m}/osdi/psp103.osdi
osdi {m}/osdi/psp103_nqs.osdi
osdi {m}/osdi/r3_cmc.osdi
osdi {m}/osdi/mosvar.osdi
osdi {m}/osdi/cap_cmomi.osdi
osdi {m}/osdi/cap_cmomf.osdi
""".format(m=PDK)

# Held fixed so every difference between samples is the filter's.
I_CP = 51.08e-6         # measured, analysis/loop/verify_netlists.py
KVCO = 130.8e6          # local slope at the settled V_CTRL = 0.8387 V
NDIV = 244.8

# The committed fifth-order filter, device for device as spice/LOOP_FILTER.spice.
# mm_ok=1 on every device, otherwise the mismatch models do not apply.
FILTER = """XCP IN   0    cap_cmim w=18.63e-6 l=18.63e-6 m=4  mm_ok=1
XC1 net1 0    cap_cmim w=48.34e-6 l=48.34e-6 m=48 mm_ok=1
XR1 net1 IN   SUB_ rppd w=2e-6 l=373.9e-6  m=1 b=0 mm_ok=1
XC2 net2 0    cap_cmim w=18.63e-6 l=18.63e-6 m=2  mm_ok=1
XR2 net2 IN   SUB_ rppd w=2e-6 l=367.0e-6  m=1 b=0 mm_ok=1
XC3 OUT  0    cap_cmim w=18.63e-6 l=18.63e-6 m=1  mm_ok=1
XR5 OUT  net2 SUB_ rppd w=2e-6 l=1034.3e-6 m=1 b=0 mm_ok=1"""


def deck(seed: int, res: str, cap: str, temp: float) -> str:
    return """* Loop filter random-mismatch sample {s}, {r}/{c} at {t} C
.lib cornerRES.lib {r}
.lib cornerCAP.lib {c}
Vsub SUB_ 0 0
Iin 0 IN AC 1
{f}
.options rshunt=1e12
.temp {t}
.control
  setseed {s}
  reset
  ac dec 200 1k 100meg
  let zr = real(v(OUT))
  let zi = imag(v(OUT))
  wrdata F.dat zr zi
.endc
.end
""".format(s=seed, f=FILTER, r=res, c=cap, t=temp)


def fc_pm(freq, Fre, Fim, i_cp=I_CP):
    """Open-loop crossover and phase margin of T(jw) = I_CP*K_VCO*F/(N*jw)."""
    fc = pm = float("nan")
    mags, phases = [], []
    for f, re_, im_ in zip(freq, Fre, Fim):
        # divide by jw: (re+j im)/(j w) = (im - j re)/w
        w = 2.0 * math.pi * f
        tr = (i_cp * KVCO / NDIV) * im_ / w
        ti = -(i_cp * KVCO / NDIV) * re_ / w
        mags.append(math.hypot(tr, ti))
        phases.append(math.degrees(math.atan2(ti, tr)))
    # last crossing of |T| = 1, going down
    idx = [i for i, m in enumerate(mags) if m >= 1.0]
    if not idx or idx[-1] >= len(freq) - 1:
        return fc, pm
    i = idx[-1]
    lf0, lf1 = math.log(freq[i]), math.log(freq[i + 1])
    lm0, lm1 = math.log(mags[i]), math.log(mags[i + 1])
    fc = math.exp(lf0 + (0.0 - lm0) * (lf1 - lf0) / (lm1 - lm0))
    # unwrap, then interpolate the phase at fc
    unw, off = [], 0.0
    for k in range(len(phases)):
        if k and phases[k] - phases[k - 1] > 180.0:
            off -= 360.0
        elif k and phases[k] - phases[k - 1] < -180.0:
            off += 360.0
        unw.append(phases[k] + off)
    unw = [u - round((unw[0] + 180.0) / 360.0) * 360.0 for u in unw]
    frac = (math.log(fc) - lf0) / (lf1 - lf0)
    pm = 180.0 + unw[i] + frac * (unw[i + 1] - unw[i])
    return fc, pm


def stats(xs):
    xs = [x for x in xs if x == x]          # drop NaN
    if not xs:
        return float("nan"), float("nan")
    mean = sum(xs) / len(xs)
    if len(xs) < 2:
        return mean, 0.0
    var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
    return mean, var ** 0.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--samples", type=int, default=200)
    ap.add_argument("--outdir", default=HERE)
    ap.add_argument("--res", default="res_typ_mismatch",
                    help="RES corner section (default res_typ_mismatch)")
    ap.add_argument("--cap", default="cap_typ_mismatch",
                    help="CAP corner section (default cap_typ_mismatch)")
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--icp", type=float, default=I_CP * 1e6,
                    help="charge-pump current in uA for this corner "
                         "(default 51.08, the typical measurement)")
    ap.add_argument("--tag", default="",
                    help="suffix for the output CSV, e.g. _fs_cold_wcs")
    a = ap.parse_args()
    i_cp = a.icp * 1e-6

    d = tempfile.mkdtemp(prefix="mcfilt_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    rows = []
    print("loop filter random mismatch, %d samples, %s + %s at %g C"
          % (a.samples, a.res, a.cap, a.temp))
    print("I_CP %.2f uA and K_VCO %.1f MHz/V held fixed\n"
          % (i_cp * 1e6, KVCO / 1e6))

    for s in range(1, a.samples + 1):
        open(os.path.join(d, "s.spice"), "w").write(
            deck(s, a.res, a.cap, a.temp))
        r = subprocess.run(["ngspice", "-b", "s.spice"], cwd=d,
                           capture_output=True, text=True, timeout=600)
        out = r.stdout + r.stderr
        if "could not find a valid modelname" in out:
            sys.exit("models not resolved - .spiceinit was not picked up")
        p = os.path.join(d, "F.dat")
        if not os.path.exists(p):
            sys.exit("sample %d produced no F.dat\n%s" % (s, out[-1500:]))
        freq, Fre, Fim = [], [], []
        for ln in open(p):
            v = ln.split()
            if len(v) >= 4:
                try:
                    freq.append(float(v[0]))
                    Fre.append(float(v[1]))
                    Fim.append(float(v[3]))
                except ValueError:
                    pass
        fc, pm = fc_pm(freq, Fre, Fim, i_cp)
        rows.append((s, fc, pm))
        if s % 25 == 0 or s == a.samples:
            print("  %3d/%d" % (s, a.samples))

    out_csv = os.path.join(a.outdir, "mc_filter_samples%s.csv" % a.tag)
    with open(out_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sample", "fc_Hz", "pm_deg"])
        for s, fc, pm in rows:
            w.writerow([s, "%.6g" % fc, "%.6g" % pm])

    fcs = [r[1] for r in rows]
    pms = [r[2] for r in rows]
    mfc, sfc = stats(fcs)
    mpm, spm = stats(pms)
    good = [p for p in pms if p == p]
    print("\n  %-22s %12s %12s" % ("quantity", "mean", "std dev"))
    print("  " + "-" * 48)
    print("  %-22s %9.2f kHz %9.2f kHz" % ("loop bandwidth", mfc / 1e3,
                                           sfc / 1e3))
    print("  %-22s %11.2f deg %10.2f deg" % ("phase margin", mpm, spm))
    print("\n  phase margin min %.2f deg, max %.2f deg"
          % (min(good), max(good)))
    print("  samples below 45 deg: %d of %d"
          % (len([p for p in good if p < 45.0]), len(good)))
    print("  spread is +-%.2f %% on f_c and +-%.2f deg on PM (1 sigma)"
          % (100.0 * sfc / mfc, spm))
    print("\n  wrote %s" % out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

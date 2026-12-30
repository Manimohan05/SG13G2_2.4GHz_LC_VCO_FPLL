#!/usr/bin/env python3
"""Random-mismatch Monte Carlo on the phase-frequency detector.

Why this is harder than the other blocks
----------------------------------------
The PFD is built from PDK standard cells - two `sg13g2_dfrbp_2` and one
`sg13g2_nand2_2` - and **the shipped standard-cell netlist carries no `mm_ok`
flag on any device**:

    $ grep -c mm_ok $PDK_ROOT/$PDK/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice
    0

The SG13G2 mismatch models are written as

    delvto='agauss(0, .../sqrt(m*l*w*1e12), (mm_ok != 1 ? 0 : 1))'

so a device without the flag is simulated at its nominal size no matter which
`_mismatch` library section is loaded.  Running this Monte Carlo against the
shipped netlist would produce 200 identical samples and look like a result.
FINDINGS.md records the same trap for the charge pump, where the fix was a
copy of the netlist with the flag added.

This script does that programmatically: it reads the PDK standard-cell netlist,
appends `mm_ok=1` to every `sg13_lv_*` device line, and writes the patched copy
into the run directory.  Nothing in the repository is modified, and the patch
is a pure addition - no sizing, no topology, no parasitic changes.  The script
asserts the patched count is non-zero before it runs anything.

What is measured
----------------
Not propagation delay, which is a corner question that STA already answers.
The quantity that matters to the loop is the **UP/DN pulse-width imbalance at
zero phase error**.

With F_REF and F_DIV aligned, an ideal PFD emits two identical minimum-width
pulses, set by the delay through the NAND reset path, and the charge pump sees
no net charge.  Mismatch makes the two paths differ, so UP and DN come out
unequal, and the difference is a net charge packet injected once per reference
cycle - exactly the mechanism section 4.3 of the README describes for pump
mismatch, but originating in the detector instead.

Polarity matters for the measurement.  The pin order of the PDK flop is
`Q Q_N CLK D RESET_B VDD VSS`, and spice/PHASE_FREQ_DET.spice wires the
reference flop's **Q_N** to UP and the divider flop's **Q** to DN:

    x1 net1 UP   FREF VDD nRST VDD VSS sg13g2_dfrbp_2   <- UP = Q_N
    x2 DN   net2 FDIV VDD nRST VDD VSS sg13g2_dfrbp_2   <- DN = Q
    x3 nRST net1 DN   VDD VSS          sg13g2_nand2_2   <- reset = NAND(Q1, Q2)

That is deliberate, not a bug: UP drives the pump's PMOS source switch, which
turns on low, while DN drives the NMOS sink, which turns on high.  So UP emits
a **negative** pulse and DN a **positive** one, and the two widths are measured
as `up_r - up_f` and `dn_f - dn_r` respectively.  Measuring both as positive
pulses returns a bogus ~-680 ps imbalance.

The flops also come up with Q_N high under `uic`, which is the correct reset
state but means UP idles at VDD, so the clock edge is placed at 2 ns and every
`meas` carries `td=1.9n` to skip the start-up settle.

Reported as the width difference in picoseconds and as the equivalent static
phase error it implies at 10 MHz.

Run
---
    python3 analysis/mismatch_mc/mc_pfd.py            # 200 samples
    python3 analysis/mismatch_mc/mc_pfd.py -n 5       # smoke test

Writes mc_pfd_samples.csv beside this file.
"""

import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PDK_ROOT = os.environ.get("PDK_ROOT", "/foss/pdks")
PDK_NAME = os.environ.get("PDK", "ihp-sg13g2")
PDK = os.path.join(PDK_ROOT, PDK_NAME, "libs.tech", "ngspice")
STDCELL = os.path.join(PDK_ROOT, PDK_NAME, "libs.ref", "sg13g2_stdcell",
                       "spice", "sg13g2_stdcell.spice")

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

# The PFD as spice/PHASE_FREQ_DET.spice and the schematic carry it.
PFD = """.subckt PHASE_FREQ_DET FREF UP VDD GND FDIV DN
x1 net1 UP FREF VDD nRST VDD GND sg13g2_dfrbp_2
x2 DN net2 FDIV VDD nRST VDD GND sg13g2_dfrbp_2
x3 nRST net1 DN VDD GND sg13g2_nand2_2
.ends
"""

F_REF = 10e6
DEV = re.compile(r"^(X\S+\s+.*\bsg13_lv_[pn]mos\b.*?)(\s*)$", re.I)


def patch_stdcells(dest: str) -> int:
    """Copy the PDK standard-cell netlist with mm_ok=1 on every device."""
    if not os.path.exists(STDCELL):
        sys.exit("standard-cell netlist not found: %s" % STDCELL)
    n = 0
    with open(dest, "w") as out:
        for ln in open(STDCELL, encoding="utf-8", errors="replace"):
            m = DEV.match(ln.rstrip("\n"))
            if m and "mm_ok" not in ln:
                out.write(m.group(1) + " mm_ok=1\n")
                n += 1
            else:
                out.write(ln)
    return n


def deck(seed: int, cells: str, mos: str, temp: float) -> str:
    """One aligned edge pair: zero phase error, so UP and DN should match.

    Only one edge pair is simulated.  The reset path settles in well under a
    nanosecond, so a 5 ns window with the edge at 2 ns captures the whole
    pulse; a full 10 ns stimulus period would only repeat it.  The 5 ps
    maximum step was checked against 1 ps on seed 1 - the two agree to 0.2 ps
    on a ~340 ps pulse, against a sample-to-sample spread of order 10 ps - and
    is 4.6x faster.
    """
    return """* PFD UP/DN imbalance at zero phase error, sample {s}
.lib cornerMOSlv.lib {mos}
.lib cornerMOShv.lib {mos}
.lib cornerRES.lib res_typ_mismatch
.include {cells}
{pfd}
.global VDD GND
Vdd VDD GND 1.2
* F_REF and F_DIV aligned - the loop's locked condition
Vfref F_REF GND 0 pulse(0 1.2 2n 100p 100p 5n 10n)
Vfdiv F_DIV GND 0 pulse(0 1.2 2n 100p 100p 5n 10n)
x2 F_REF UP VDD GND F_DIV DN PHASE_FREQ_DET
.option temp = {t}
.control
  setseed {s}
  reset
  tran 5p 5n uic
  meas tran up_f when v(UP)=0.6 fall=1 td=1.9n
  meas tran up_r when v(UP)=0.6 rise=1 td=1.9n
  meas tran dn_r when v(DN)=0.6 rise=1 td=1.9n
  meas tran dn_f when v(DN)=0.6 fall=1 td=1.9n
.endc
.end
""".format(s=seed, cells=cells, pfd=PFD, mos=mos, t=temp)


FLOAT = r"[-+0-9.eE]+"


def grab1(out, name):
    m = re.search(r"%s\s*=\s*(%s)" % (name, FLOAT), out, re.I)
    return float(m.group(1)) if m else float("nan")


def stats(xs):
    xs = [x for x in xs if x == x]
    if not xs:
        return float("nan"), float("nan")
    mean = sum(xs) / len(xs)
    if len(xs) < 2:
        return mean, 0.0
    return mean, (sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--samples", type=int, default=200)
    ap.add_argument("--outdir", default=HERE)
    ap.add_argument("--mos", default="mos_tt_mismatch")
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()

    d = tempfile.mkdtemp(prefix="mcpfd_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    cells = os.path.join(d, "stdcells_mm.spice")
    npatch = patch_stdcells(cells)
    if npatch == 0:
        sys.exit("patched 0 standard-cell devices - the Monte Carlo would "
                 "vary nothing; check the device-line pattern")
    print("PFD random mismatch, %d samples, %s at %g C"
          % (a.samples, a.mos, a.temp))
    print("patched mm_ok=1 onto %d standard-cell devices (PDK copy, in a "
          "temporary directory)\n" % npatch)

    rows = []
    for s in range(1, a.samples + 1):
        open(os.path.join(d, "s.spice"), "w").write(
            deck(s, cells, a.mos, a.temp))
        r = subprocess.run(["ngspice", "-b", "s.spice"], cwd=d,
                           stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL,
                           text=True, timeout=900)
        out = r.stdout
        if "could not find a valid modelname" in out:
            sys.exit("models not resolved - .spiceinit was not picked up")
        # UP is active low (Q_N), DN active high (Q) - see the docstring.
        up = grab1(out, "up_r") - grab1(out, "up_f")
        dn = grab1(out, "dn_f") - grab1(out, "dn_r")
        rows.append((s, up, dn, up - dn))
        if s % 25 == 0 or s == a.samples:
            print("  %3d/%d" % (s, a.samples))

    out_csv = os.path.join(a.outdir, "mc_pfd_samples%s.csv" % a.tag)
    with open(out_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sample", "up_width_s", "dn_width_s", "delta_s"])
        for s, up, dn, dl in rows:
            w.writerow([s, "%.6g" % up, "%.6g" % dn, "%.6g" % dl])

    mu, su = stats([r[1] for r in rows])
    md, sd = stats([r[2] for r in rows])
    mdl, sdl = stats([r[3] for r in rows])
    good = [r[3] for r in rows if r[3] == r[3]]
    print("\n  %-26s %12s %12s" % ("quantity", "mean", "std dev"))
    print("  " + "-" * 52)
    print("  %-26s %9.2f ps %9.2f ps" % ("UP pulse width (low)",
                                         mu * 1e12, su * 1e12))
    print("  %-26s %9.2f ps %9.2f ps" % ("DN pulse width (high)",
                                         md * 1e12, sd * 1e12))
    print("  %-26s %9.2f ps %9.2f ps" % ("UP - DN imbalance",
                                         mdl * 1e12, sdl * 1e12))
    if good:
        worst = max(good, key=abs)
        print("\n  worst imbalance %.2f ps  (%.4f deg of a %g MHz period)"
              % (worst * 1e12, abs(worst) * F_REF * 360.0, F_REF / 1e6))
        print("  3 sigma imbalance +-%.2f ps" % (3 * sdl * 1e12))
    print("  valid samples: %d of %d" % (len(good), len(rows)))
    print("\n  wrote %s" % out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

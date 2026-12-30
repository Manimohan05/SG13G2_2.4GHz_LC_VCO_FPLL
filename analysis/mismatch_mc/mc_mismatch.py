"""Random-mismatch Monte Carlo on the bandgap reference and the charge pump.

README section 3.2 has long quoted a 200-sample mismatch Monte Carlo without a
script, deck or log anywhere in the repository, so the figures could not be
reproduced or checked.  This closes that gap.

What is varied
--------------
The PDK ships per-instance mismatch models.  Selecting the `_mismatch` section
of each corner library swaps every device model for one whose geometry and
threshold are drawn from a normal distribution:

    w      = agauss(w, dw_mm, ...)              dw_mm    = 4 nm
    l      = agauss(l, dl_mm, ...)              dl_mm    = 2 nm
    delvto = agauss(0, delvto_mm/sqrt(m*l*w*1e12), ...)  3.9 mV*um (nmos)
    factuo = agauss(1, factuo_mm/sqrt(m*l*w*1e12), ...)  0.5 %*um  (nmos)

The 1/sqrt(area) on the last two is Pelgrom scaling, so a big device matches
better than a small one and the answer depends on the real sizing rather than
on a blanket percentage.  Each draw is gated by the instance's `mm_ok` flag -
a device without `mm_ok=1` is simulated at its nominal size, which is why the
charge-pump deck below sets it on every device.

This is mismatch ONLY: every sample runs at the typical process corner and
27 C.  Process corners are a separate axis, swept in
`analysis/loop/corners_asbuilt.py` and `analysis/loop/kvco_corners.py`.  The
two are not combined here, and neither is the published table.

How a sample is drawn
---------------------
ngspice redraws every `agauss` on `reset`, so one process runs the whole sweep
as a `.control` loop over `setseed`.  That is far cheaper than 200 process
starts and it reproduces exactly: sample i of any run is sample i of any other,
whatever else the run contains.  The seeds deliberately run 1..n rather than
0..n-1 - `setseed 0` is not a valid seed and leaves the generator on the clock,
which made sample 0 alone differ from run to run.

Measurements
------------
Bandgap     V(VBGR) and supply current, from an operating point.  Samples whose
            startup network fails to pull the core out of its zero-current
            state are reported separately rather than averaged in - that is a
            yield result, not an outlier to discard.

Charge pump I_up and I_dn as separate operating points with the output held at
            a fixed voltage, then

                mismatch = (I_up - I_dn) / ((I_up + I_dn) / 2)

            which is the convention `analysis/cp_matching/FINDINGS.md` uses, so
            the mean here is directly comparable with the -5.8 % systematic
            figure recorded there.  Measured at two voltages: 0.600 V, which is
            where the paper quotes it, and 0.8387 V, the settled V_CTRL of the
            100 us closed-loop run, which is where this loop actually sits.

    python3 analysis/mismatch_mc/mc_mismatch.py              # 200 samples
    python3 analysis/mismatch_mc/mc_mismatch.py -n 20         # a quick check
    python3 analysis/mismatch_mc/mc_mismatch.py --block cp

Run from the repository root, inside the container.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TB_BGR = os.path.join(ROOT, "simulations", "tb_BGR.spice")

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"),
                   os.environ.get("PDK", "ihp-sg13g2"), "libs.tech", "ngspice")

# The container ships /headless/.spiceinit, which shadows the PDK's own
# libs.tech/ngspice/.spiceinit.  The OSDI modules PSP103 needs are therefore
# never loaded and `sourcepath` never gains the models directory, so every
# deck fails with "could not find a valid modelname" from any directory.  The
# cure is to write a complete .spiceinit into the run directory, which takes
# precedence; that is what SPICEINIT below is for.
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

MISMATCH_LIBS = """.lib cornerMOSlv.lib mos_tt_mismatch
.lib cornerMOShv.lib mos_tt_mismatch
.lib cornerRES.lib res_typ_mismatch
.lib cornerCAP.lib cap_typ_mismatch
"""

# Corner plus mismatch.  The PDK ships _mismatch variants of the bcs and wcs
# sections as well as typ, so a process corner and random mismatch can be
# stacked in one run - which is the combination no archived run had covered.
def mismatch_libs(mos: str, res: str, cap: str) -> str:
    return (".lib cornerMOSlv.lib %s\n.lib cornerMOShv.lib %s\n"
            ".lib cornerRES.lib %s\n.lib cornerCAP.lib %s\n"
            % (mos, mos, res, cap))

V_CP_PUBLISHED = 0.600      # where the paper quotes the mismatch
V_CP_SETTLED = 0.8387       # settled V_CTRL of the 100 us closed-loop run


# --------------------------------------------------------------- bandgap ----
def bgr_subckt() -> str:
    """The BANDGAP_REF subcircuit, lifted verbatim from the testbench.

    Taken from simulations/, never from spice/: the latter names devices MM8
    and ngspice cannot bind an M device to sg13_lv_nmos, which the PDK ships
    as a subcircuit wrapping PSP103.
    """
    txt = open(TB_BGR).read()
    m = re.search(r"^\.subckt BANDGAP_REF .*?^\.ends", txt, re.S | re.M)
    if not m:
        raise RuntimeError("BANDGAP_REF subckt not found in %s" % TB_BGR)
    sub = m.group(0)
    missing = [ln.split()[0] for ln in sub.splitlines()
               if ln[:2].upper() == "XM" and "mm_ok=1" not in ln]
    if missing:
        raise RuntimeError("devices without mm_ok=1, mismatch would be off: %s"
                           % ", ".join(missing))
    return sub


def bgr_deck(n: int) -> str:
    return """* Bandgap reference, random-mismatch Monte Carlo
{libs}
.param temp=27
.option rshunt=1.0e12

V1 VDD GND 1.2
x1 VDD GND VBGR GND BANDGAP_REF

{sub}

.GLOBAL GND
.GLOBAL VDD

.control
  let i = 0
  dowhile i < {n}
    * seeds run 1..n: setseed 0 is not a valid seed and leaves the generator
    * on the clock, which made sample 0 alone differ between runs
    let s = i + 1
    setseed $&s
    reset
    op
    print v(VBGR)
    print i(V1)
    let i = i + 1
  end
  quit
.endc
.end
""".format(libs=MISMATCH_LIBS, sub=bgr_subckt(), n=n)


# ----------------------------------------------------------- charge pump ----
# Flattened from xschem/charge-pump/CHARGE_PUMP.sch, device for device the
# as-fabricated pump: M9 163.6 um/ng20 and M5 40.7 um/ng5, the sizes that
# CHARGE_PUMP_V2.gds carries and that LVS matches.  Same topology and the same
# measurement as analysis/cp_matching/cp_dc_match.spice, with mm_ok=1 added to
# every device so the mismatch models actually apply.
CP_CORE = """.param W_PB=163.6u n_PB=20 W_PS=29.6u n_PS=5
.param W_NB=40.7u  n_NB=5  W_NS=6u    n_NS=1
.param VSUP=1.2 VB=0.6

VDDs  VDD  0 {{VSUP}}
VBGRs vbgr 0 {{VB}}

* reference leg: VBGR -> current -> PMOS diode at Vbp
XM6   Vbp  vbgr 0    0   sg13_lv_nmos w=3.9u  l=2u ng=1    m=1 mm_ok=1
XM8   net2 0    VDD  VDD sg13_lv_pmos w=W_PS l=2u ng=n_PS m=1 mm_ok=1
XM11  Vbp  Vbp  net2 VDD sg13_lv_pmos w=W_PB l=2u ng=n_PB m=1 mm_ok=1

* mirror leg: Vbp -> NMOS diode at Vbn
XM4   net1 0    VDD  VDD sg13_lv_pmos w=W_PS l=2u ng=n_PS m=1 mm_ok=1
XM3   Vbn  Vbp  net1 VDD sg13_lv_pmos w=W_PB l=2u ng=n_PB m=1 mm_ok=1
XM10  net7 VDD  0    0   sg13_lv_nmos w=W_NS l=2u ng=n_NS m=1 mm_ok=1
XM2   Vbn  Vbn  net7 0   sg13_lv_nmos w=W_NB l=2u ng=n_NB m=1 mm_ok=1

* output branches (UP is active low, DN active high)
VUP   UP 0 0
VDN   DN 0 0
XM7   net5 UP  VDD  VDD sg13_lv_pmos w=W_PS l=2u ng=n_PS m=1 mm_ok=1
XM9   VCP  Vbp net5 VDD sg13_lv_pmos w=W_PB l=2u ng=n_PB m=1 mm_ok=1
XM1   net6 DN  0    0   sg13_lv_nmos w=W_NS l=2u ng=n_NS m=1 mm_ok=1
XM5   VCP  Vbn net6 0   sg13_lv_nmos w=W_NB l=2u ng=n_NB m=1 mm_ok=1

VCPsrc VCP 0 {vcp}
"""


def cp_deck(n: int, vcp: float, libs: str = MISMATCH_LIBS,
            temp: float = 27.0) -> str:
    return """* Charge pump UP/DN matching, random-mismatch Monte Carlo at V_CP = {vcp} V
{libs}
.param temp={temp}
{core}
.options method=gear rshunt=1.0e12

.control
  let i = 0
  dowhile i < {n}
    * seeds run 1..n; see the note in the bandgap deck
    let s = i + 1
    setseed $&s
    reset
    * UP branch alone: UP low turns the PMOS on, DN low holds the NMOS off
    alter VUP = 0
    alter VDN = 0
    op
    print i(VCPsrc)
    * DN branch alone: UP high is off, DN high is on
    alter VUP = 1.2
    alter VDN = 1.2
    op
    print i(VCPsrc)
    let i = i + 1
  end
  quit
.endc
.end
""".format(libs=libs, core=CP_CORE.format(vcp=vcp),
           n=n, vcp=vcp, temp=temp)


# ------------------------------------------------------------------ run -----
def run(deck: str, tag: str, keep: str | None = None) -> str:
    d = keep or tempfile.mkdtemp(prefix="mc_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    p = os.path.join(d, tag + ".spice")
    open(p, "w").write(deck)
    r = subprocess.run(["ngspice", "-b", tag + ".spice"], cwd=d,
                       capture_output=True, text=True, timeout=7200)
    out = r.stdout + r.stderr
    open(os.path.join(d, tag + ".log"), "w").write(out)
    if "could not find a valid modelname" in out:
        raise RuntimeError("models not resolved - .spiceinit was not picked up")
    return out


FLOAT = r"[-+0-9.eE]+"


def grab(out: str, pattern: str) -> list[float]:
    return [float(x) for x in re.findall(pattern, out)]


def stats(xs: list[float]) -> tuple[float, float]:
    n = len(xs)
    if n == 0:
        return float("nan"), float("nan")
    mean = sum(xs) / n
    if n < 2:
        return mean, 0.0
    var = sum((x - mean) ** 2 for x in xs) / (n - 1)
    return mean, var ** 0.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--samples", type=int, default=200)
    ap.add_argument("--block", choices=["bgr", "cp", "both"], default="both")
    ap.add_argument("--outdir", default=HERE)
    ap.add_argument("--mos", default="mos_tt_mismatch")
    ap.add_argument("--res", default="res_typ_mismatch")
    ap.add_argument("--cap", default="cap_typ_mismatch")
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    libs = mismatch_libs(a.mos, a.res, a.cap)

    rows: dict[str, list[float]] = {}

    if a.block in ("bgr", "both"):
        print("bandgap: %d samples ..." % a.samples, flush=True)
        out = run(bgr_deck(a.samples), "mc_bgr")
        vb = grab(out, r"v\(vbgr\)\s*=\s*(%s)" % FLOAT)
        idd = grab(out, r"i\(v1\)\s*=\s*(%s)" % FLOAT)
        if len(vb) != a.samples:
            print("  WARNING: %d of %d samples returned a value"
                  % (len(vb), a.samples))
        # the startup network can fail to leave the zero-current state; that is
        # a yield number, not an outlier to quietly drop
        ok = [i for i, v in enumerate(vb) if v > 0.3]
        dead = [i for i, v in enumerate(vb) if v <= 0.3]
        rows["vbgr_V"] = [vb[i] for i in ok]
        rows["bgr_idd_A"] = [abs(idd[i]) for i in ok] if idd else []
        print("  started: %d/%d" % (len(ok), len(vb)))
        if dead:
            print("  FAILED TO START at seeds: %s" % dead[:20])

    if a.block in ("cp", "both"):
        for vcp, label in ((V_CP_PUBLISHED, "0p600"),
                           (V_CP_SETTLED, "0p8387")):
            print("charge pump at V_CP = %.4f V: %d samples ..."
                  % (vcp, a.samples), flush=True)
            out = run(cp_deck(a.samples, vcp, libs, a.temp),
                      "mc_cp_" + label)
            i = grab(out, r"i\(vcpsrc\)\s*=\s*(%s)" % FLOAT)
            if len(i) != 2 * a.samples:
                print("  WARNING: got %d currents, expected %d"
                      % (len(i), 2 * a.samples))
            # VCPsrc holds the output node, so its current is signed by which
            # branch is driving: the PMOS pushes charge in, the NMOS pulls it
            # out.  Both are reported here as positive magnitudes.
            up = [i[k] for k in range(0, len(i) - 1, 2)]
            dn = [-i[k] for k in range(1, len(i), 2)]
            if any(u < 0 for u in up) or any(d < 0 for d in dn):
                raise RuntimeError("branch current came back with the wrong "
                                   "sign - check which op belongs to which "
                                   "branch before trusting the mismatch")
            mm = [100.0 * (u - d) / ((u + d) / 2.0) for u, d in zip(up, dn)]
            rows["cp_iup_A@" + label] = up
            rows["cp_idn_A@" + label] = dn
            rows["cp_mismatch_pct@" + label] = mm

    # ---- report ----
    print("\n%-28s %12s %12s %6s" % ("quantity", "mean", "std dev", "n"))
    print("-" * 62)
    for k, v in rows.items():
        m, s = stats(v)
        print("%-28s %12.6g %12.6g %6d" % (k, m, s, len(v)))

    os.makedirs(a.outdir, exist_ok=True)
    csv_path = os.path.join(a.outdir, "mc_samples%s.csv" % a.tag)
    keys = [k for k in rows if rows[k]]
    n = max(len(rows[k]) for k in keys) if keys else 0
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sample"] + keys)
        for i in range(n):
            w.writerow([i] + [rows[k][i] if i < len(rows[k]) else ""
                              for k in keys])
    print("\nwrote %s (%d samples)" % (csv_path, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Corner sweep of the AS-BUILT loop - 5th-order filter, as-fabricated pump.

Everything previously archived for this revision is the typical corner only
(analysis/loop/RESULTS.md section 8, item 3).  The corner table in
analysis/refspur/FINDINGS.md belongs to a DIFFERENT filter - the intermediate
C_p=8 / C1=20 / R2=2x candidate - and must not be read as covering this one.
That filter fell to 39.6 deg phase margin at its fast corner, which is why
this sweep exists.

Two sweeps, combined:

  1. I_up and I_dn at each MOS corner and temperature, from a DC operating
     point of the real pump at V_CP = 0.8387 V - the voltage the 100 us
     transient actually settles to, so the mirrors sit where the loop puts
     them.  The pump subcircuit is extracted at run time from
     simulations/LC_VCO_FPLL_tb.spice so it cannot drift from the deck that
     produced the published numbers.
  2. F(s) of the filter at each RC corner and temperature, ngspice AC on the
     real rppd and cap_cmim models, values taken from spice/LOOP_FILTER.spice.

    T(s) = I_CP * K_VCO * F(s) / (N * s)
    f_c  = last downward crossing of |T| = 1
    PM   = 180 deg + arg T at f_c

K_VCO is held at the measured 130.8 MHz/V in every corner.  It is not corner
data - no corner K_VCO has ever been measured for this VCO - so the margins
below carry that assumption.  f_c scales linearly with K_VCO; PM depends on
it only weakly, through where f_c lands between the zero and the poles.

Two environment notes, both of which cost real debugging time:

  * `/headless/.spiceinit` exists in this container and SHADOWS the PDK's own
    `libs.tech/ngspice/.spiceinit`, so the OSDI modules PSP103 needs are never
    loaded and `sourcepath` never gains the models directory.  Every deck then
    dies with "could not find a valid modelname".  This script writes a
    complete `.spiceinit` into its own run directory, which takes precedence.
  * `spice/*.spice` are LVS netlists and name devices `MM9`, `RR1`.  ngspice
    cannot bind an `M` device to `sg13_lv_nmos`, which the PDK ships as a
    *subcircuit* around a PSP103 instance.  Simulation needs the `XM9` form,
    which is what `simulations/` carries.  Do not feed `spice/` to ngspice.

    python3 analysis/loop/corners_asbuilt.py

Run from the repository root, inside the container.
"""
import os
import re
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TB = os.path.join(ROOT, "simulations", "LC_VCO_FPLL_tb.spice")

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"),
                   os.environ.get("PDK", "ihp-sg13g2"), "libs.tech", "ngspice")

KVCO = 130.8e6
NDIV = 244.8
VCP_SETTLED = 0.8387

# The five process corners the specification names, TT/FF/SS/FS/SF.  The
# three symmetric ones carry the temperature that makes them worst: slow
# devices are slowest cold, fast devices leakiest hot.  The two skew corners
# have no single worst temperature - they skew NMOS against PMOS rather than
# both together - so each is run at both ends of the range and both rows are
# reported.
MOS_CORNERS = [("ss", "mos_ss", -40.0), ("tt", "mos_tt", 27.0),
               ("ff", "mos_ff", 125.0),
               ("sf", "mos_sf", -40.0), ("sf", "mos_sf", 125.0),
               ("fs", "mos_fs", -40.0), ("fs", "mos_fs", 125.0)]
RC_CORNERS = [("bcs", "res_bcs", "cap_bcs"), ("typ", "res_typ", "cap_typ"),
              ("wcs", "res_wcs", "cap_wcs")]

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


def pump_subckt():
    """CHARGE_PUMP lifted verbatim from simulations/LC_VCO_FPLL_tb.spice.

    That is the AS-FABRICATED pump.  The 2026-12-20 revision (M9 163.6 um/ng20
    -> the tb_CP.sch .param alternatives) was reverted on 2026-12-22 in the
    schematic as well, so schematic, netlist and layout agree again.  The
    mismatch this script reports, about -11 %, is the as-fabricated figure;
    the revision's was +0.4 %.  Three comments here used to say "revised" and
    described data that had not been revised since the revert.
    """
    txt = open(TB).read()
    m = re.search(r"^\.subckt CHARGE_PUMP .*?^\.ends", txt,
                  re.S | re.M)
    if not m:
        raise RuntimeError("CHARGE_PUMP subckt not found in %s" % TB)
    return m.group(0)


class Runner:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="corners_")
        open(os.path.join(self.dir, ".spiceinit"), "w").write(SPICEINIT)

    def run(self, deck, name):
        p = os.path.join(self.dir, name)
        open(p, "w").write(deck)
        r = subprocess.run(["ngspice", "-b", name], cwd=self.dir,
                           capture_output=True, text=True)
        return r.stdout + r.stderr


def icp(R, mos, temp, pump):
    """I_up and I_dn of the real pump at the settled V_CP."""
    out = {}
    for tag, vup, vdn in (("up", 0.0, 0.0), ("dn", 1.2, 1.2)):
        deck = """* as-built charge pump, {mos} {temp}C, branch {tag}
.lib cornerMOSlv.lib {mos}
.lib cornerRES.lib res_typ
{pump}
Vsub SUB_ 0 0
VDDs VDD 0 1.2
VBGRs VBGR 0 0.6
VUPs UP 0 {vup}
VDNs DN 0 {vdn}
VCPf VCP 0 {vcp}
XCP UP VDD VCP VBGR 0 DN SUB_ CHARGE_PUMP
.temp {temp}
.control
  op
  print i(VCPf)
.endc
.end
""".format(mos=mos, temp=temp, tag=tag, pump=pump, vup=vup, vdn=vdn,
           vcp=VCP_SETTLED)
        o = R.run(deck, "icp.spice")
        val = None
        for ln in o.splitlines():
            t = ln.strip().lower()
            if t.startswith("i(vcpf)") and "=" in t:
                try:
                    val = float(t.split("=")[1].strip())
                except ValueError:
                    pass
        if val is None:
            raise RuntimeError("no I_CP, %s/%s/%s:\n%s"
                               % (mos, temp, tag, o[-1200:]))
        out[tag] = val
    # VCPf runs VCP -> 0.  Positive i(VCPf) is current arriving at VCP from
    # the pump, i.e. the up branch sourcing; negative is the down branch
    # sinking.  Return both as positive magnitudes.
    return out["up"], -out["dn"]


def filt(R, res, cap, temp):
    """F(jw) of the as-built 5th-order filter on real PDK models."""
    deck = """* as-built loop filter, {res}/{cap} {temp}C
.lib cornerRES.lib {res}
.lib cornerCAP.lib {cap}
Vsub SUB_ 0 0
Iin 0 IN AC 1
XCP IN   0    cap_cmim w=18.63e-6 l=18.63e-6 m=4  mm_ok=1
XC1 net1 0    cap_cmim w=48.34e-6 l=48.34e-6 m=48 mm_ok=1
XR1 net1 IN   SUB_ rppd w=2e-6 l=373.9e-6  m=1 b=0 mm_ok=1
XC2 net2 0    cap_cmim w=18.63e-6 l=18.63e-6 m=2  mm_ok=1
XR2 net2 IN   SUB_ rppd w=2e-6 l=367.0e-6  m=1 b=0 mm_ok=1
XC3 OUT  0    cap_cmim w=18.63e-6 l=18.63e-6 m=1  mm_ok=1
XR5 OUT  net2 SUB_ rppd w=2e-6 l=1034.3e-6 m=1 b=0 mm_ok=1
.options rshunt=1e12
.temp {temp}
.control
  ac dec 300 1k 100meg
  let zr = real(v(OUT))
  let zi = imag(v(OUT))
  wrdata F.dat zr zi
.endc
.end
""".format(res=res, cap=cap, temp=temp)
    o = R.run(deck, "filt.spice")
    f = os.path.join(R.dir, "F.dat")
    if not os.path.exists(f):
        raise RuntimeError("no AC data, %s/%s/%s:\n%s"
                           % (res, cap, temp, o[-1200:]))
    a = np.loadtxt(f)
    os.remove(f)
    return a[:, 0], a[:, 1] + 1j * a[:, 3]


def loop(f, F, i_cp, kvco=KVCO):
    T = i_cp * kvco * F / (NDIV * (2j * np.pi * f))
    mag = np.abs(T)
    above = np.flatnonzero(mag >= 1.0)
    if len(above) == 0 or above[-1] >= len(f) - 1:
        return float("nan"), float("nan")
    i = above[-1]
    lf, lm = np.log(f[i:i + 2]), np.log(mag[i:i + 2])
    fc = np.exp(lf[0] + (0.0 - lm[0]) * (lf[1] - lf[0]) / (lm[1] - lm[0]))
    ph = np.unwrap(np.angle(T)) * 180.0 / np.pi
    ph -= round((ph[0] + 180.0) / 360.0) * 360.0
    return fc, 180.0 + np.interp(np.log(fc), np.log(f), ph)


def main():
    R = Runner()
    pump = pump_subckt()
    print("=" * 79)
    print("  AS-BUILT LOOP - CORNER SWEEP (TT/FF/SS/FS/SF x RC)")
    print("  5th-order filter + as-fabricated pump, K_VCO %.1f MHz/V, N %.1f"
          % (KVCO / 1e6, NDIV))
    print("=" * 79)

    pumps = {}
    print("\n  Charge pump at V_CP = %.4f V (the settled control voltage)\n"
          % VCP_SETTLED)
    print("  %-16s %10s %10s %11s" % ("corner", "I_up", "I_dn", "mismatch"))
    print("  " + "-" * 51)
    for tag, mos, t in MOS_CORNERS:
        iu, idn = icp(R, mos, t, pump)
        mean = 0.5 * (iu + idn)
        mm = 100.0 * (iu - idn) / mean if mean else float("nan")
        pumps[(tag, t)] = (mean, mm)
        print("  %-16s %8.2fuA %8.2fuA %+10.2f %%"
              % ("%s, %+.0f C" % (tag, t), iu * 1e6, idn * 1e6, mm))

    print("\n  Loop, every MOS corner against every RC corner\n")
    print("  %-11s %-5s %9s %8s %8s %11s %11s"
          % ("MOS/temp", "RC", "I_CP", "f_c", "PM", "|F(2M)|", "|F(10M)|"))
    print("  " + "-" * 72)
    worst = (1e9, None)
    rows = []
    for tag, mos, t in MOS_CORNERS:
        i_cp, _ = pumps[(tag, t)]
        for rtag, res, cap in RC_CORNERS:
            f, F = filt(R, res, cap, t)
            fc, pm = loop(f, F, i_cp)
            g2 = abs(F[np.argmin(np.abs(f - 2e6))])
            g10 = abs(F[np.argmin(np.abs(f - 10e6))])
            rows.append((tag, t, rtag, i_cp, fc, pm, g2, g10))
            if pm < worst[0]:
                worst = (pm, "%s %+.0fC / %s" % (tag, t, rtag))
            print("  %-11s %-5s %7.2fuA %6.1fk %6.1fd %9.0f oh %9.1f oh%s"
                  % ("%s %+.0fC" % (tag, t), rtag, i_cp * 1e6, fc / 1e3, pm,
                     g2, g10, "   <- below 45 deg" if pm < 45.0 else ""))

    tt = [r for r in rows if r[0] == "tt" and r[2] == "typ"][0]
    print("\n  typical (tt/typ):   PM %.1f deg, f_c %.1f kHz"
          % (tt[5], tt[4] / 1e3))
    print("  worst of %d corners: PM %.1f deg at %s"
          % (len(rows), worst[0], worst[1]))
    below = [r for r in rows if r[5] < 45.0]
    print("  corners below 45 deg: %d of %d" % (len(below), len(rows)))
    print("=" * 79)


if __name__ == "__main__":
    main()

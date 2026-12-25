#!/usr/bin/env python3
"""Measure the real PFD + charge-pump charge-transfer curve, Q(dt).

The loop model treats the detector as a constant gain, Q = I_CP * dt. This
measures it instead: the reference and feedback edges are offset by a known
amount, VCP is clamped at the settled operating point, and the charge delivered
per reference cycle is integrated.

Both subcircuits are extracted from simulations/LC_VCO_FPLL_tb.spice rather than
copied, because the copy in tb_CP_LF.spice is NOT equivalent - it drops the
n-well tap resistors `XR1`/`XR2` that tie the PMOS bulk `NW` to VDD. With NW
left floating the source-bulk junctions forward-bias and the pump delivers 4-5x
its real current, which silently invalidates any curve measured from it.

    python3 analysis/fracspur/pfd_curve.py            # generate + run the sweep
    python3 analysis/fracspur/pfd_curve.py --deck 500 # print one deck

Run from the repository root, inside the container.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")
TB = os.path.join(SIMS, "LC_VCO_FPLL_tb.spice")

VOP = 0.83922          # settled V_CTRL of the as-built 100 us run
TREF = 100e-9
# Spans both operating ranges: revision 3 sits inside +-1.1 ns, revision 1
# swings to +-2.6 ns, so the curve has to cover both to compare their gains.
DTS = [-3000, -2500, -2000, -1500, -1200, -1000, -800, -600, -500, -400,
       -300, -250, -200, -150, -100, -50, -25, 0, 25, 50, 100, 150, 200,
       250, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, 2500, 3000]


def subckt(name, text):
    m = re.search(r"(?ms)^\.subckt\s+%s\b.*?^\.ends\s*$" % re.escape(name), text)
    if not m:
        raise SystemExit("subckt %s not found in %s" % (name, TB))
    return m.group(0).rstrip()


def deck(dt_ps, cp, pfd, cycles=4, settle=400e-9):
    stop = settle + cycles * TREF
    return """* PFD + charge-pump transfer curve, feedback edge offset %(dt)s ps.
* Subcircuits extracted verbatim from simulations/LC_VCO_FPLL_tb.spice.
Vdd   VDD   GND 1.2
Vbgr  VBGR  GND 0.6
Vref  F_REF GND PULSE(0 1.2 10n 100p 100p 50n 100n)
Vdiv  F_DIV GND PULSE(0 1.2 '10n+(%(dt)sp)' 100p 100p 50n 100n)
x2 F_REF UP VDD GND F_DIV DN PHASE_FREQ_DET
x1 UP VDD VCPx VBGR GND DN GND CHARGE_PUMP
Vmeas VCPx VCP 0
Vop   VCP   GND %(vop).6f
.option temp=27
.options reltol=1e-3 abstol=1e-9 vntol=1e-6 method=gear rshunt=1.0e12
.control
save i(Vmeas) v(UP) v(DN)
tran 20p %(stop)gn
meas tran qavg integ i(Vmeas) from=%(a)gn to=%(b)gn
meas tran upavg avg v(UP) from=%(a)gn to=%(b)gn
meas tran dnavg avg v(DN) from=%(a)gn to=%(b)gn
.endc
%(pfd)s
%(cp)s
.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerHBT.lib hbt_typ
.lib cornerRES.lib res_typ
.lib cornerCAP.lib cap_typ
.include sg13g2_stdcell.spice
.GLOBAL GND
.GLOBAL VDD
.GLOBAL VBGR
.end
""" % dict(dt=dt_ps, vop=VOP, stop=stop * 1e9, a=settle * 1e9,
           b=stop * 1e9, pfd=pfd, cp=cp)


def main():
    text = open(TB, encoding="utf-8", errors="replace").read()
    cp, pfd = subckt("CHARGE_PUMP", text), subckt("PHASE_FREQ_DET", text)
    if "ntap1" not in cp:
        raise SystemExit("extracted CHARGE_PUMP has no n-well tap - wrong source")

    if len(sys.argv) > 2 and sys.argv[1] == "--deck":
        print(deck(int(sys.argv[2]), cp, pfd))
        return

    cycles = 4
    print("dt_ps,q_fC_per_cycle,up_low_ps,dn_high_ps")
    for dt in DTS:
        p = os.path.join(SIMS, "_pfd_pt.spice")
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(deck(dt, cp, pfd, cycles))
        r = subprocess.run(["ngspice", "-b", "_pfd_pt.spice"], cwd=SIMS,
                           capture_output=True, text=True)
        o = (r.stdout + r.stderr).replace("\r", "\n")
        def g(k):
            m = re.search(r"%s\s*=\s*([-0-9.eE+]+)" % k, o)
            return float(m.group(1)) if m else float("nan")
        q, u, d = g("qavg"), g("upavg"), g("dnavg")
        print("%d,%.4f,%.1f,%.1f" % (dt, q / cycles * 1e15,
                                     (1.2 - u) / 1.2 * TREF * 1e12,
                                     d / 1.2 * TREF * 1e12), flush=True)
    print("SWEEPDONE", flush=True)


if __name__ == "__main__":
    main()

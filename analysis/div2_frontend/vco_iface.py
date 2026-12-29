#!/usr/bin/env python3
"""Drive the divide-by-2 front end from the real LC-VCO, not from a PULSE.

The sweep in run_div2.py showed the cell is far more sensitive to clock
amplitude than to anything else - at 0.6 x VDD it stops dividing 2.44 GHz
altogether - so whether the front end works at all turns on what the VCO
actually delivers at its output, which a PULSE source cannot answer.

It also answers where the complementary clock comes from.  The VCO already
carries two identical output buffers:

    XM8  FOUT OUTp VDD NW   sg13_lv_pmos w=15u  ng=10
    XM9  FOUT OUTp GND SUB! sg13_lv_nmos w=1.5u
    XM10 net1 OUTn VDD NW   sg13_lv_pmos w=15u  ng=10
    XM11 net1 OUTn GND SUB! sg13_lv_nmos w=1.5u

The second one, driven from OUTn, has its output `net1` connected to nothing.
It is there so both sides of the tank see the same load.  Its output is
therefore the complement of FOUT, already generated, already paid for in area
and current, and already loading the tank symmetrically - it is simply not
brought out of the cell.  This script promotes `net1` to a port in the
*extracted copy* only, so the measurement says what routing it out would buy.
Nothing in xschem/ or gds/ is touched.

    python3 analysis/div2_frontend/vco_iface.py
    python3 analysis/div2_frontend/vco_iface.py --corner ss

Run from the repository root, inside the container.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "analysis", "loop"))
import div2_cells as C                      # noqa: E402
import blocknetlist as BN                   # noqa: E402
import run_div2 as R                         # noqa: E402

V_CTRL = 0.8387         # the settled control voltage of the 100 us closed run
V_BGR = 0.6             # the bandgap output the VCO tail mirror is biased from
IC_KICK = """
* An explicit differential preset on the tank.  A perfectly symmetric
* tank is itself a valid DC solution, so a transient started from the
* operating point can sit on it forever; presetting the two nodes apart
* separates that numerical case from a VCO that really will not start.
.ic v(Xvco.OUTp)={a:.3f} v(Xvco.OUTn)={b:.3f}"""

SIZING = ".param wn=4u wp=8u wninv=6u wpinv=12u\n"


def vco_diff_subckt():
    """LC_VCO with the already-present second buffer's output brought out.

    Only the netlist copy this script simulates is changed, and only by
    renaming the dangling node `net1` to a port.  No device is added, removed
    or resized, so the tank sees exactly the load it sees today.
    """
    lines = BN.body("LC_VCO")
    hits = [l for l in lines if " net1 " in " " + l + " "]
    if len(hits) != 2:
        sys.exit("vco_iface: expected exactly two devices on net1, found %d"
                 "\n  %s" % (len(hits), "\n  ".join(hits)))
    if not all(" OUTn " in " " + l + " " for l in hits):
        sys.exit("vco_iface: the net1 buffer is no longer driven from OUTn:"
                 "\n  %s" % "\n  ".join(hits))
    lines = [l.replace(" net1 ", " FOUTB ") for l in lines]
    ports = BN.ports("LC_VCO") + ["FOUTB"]
    return (".subckt LC_VCO_DIFF " + " ".join(ports) + "\n"
            + "\n".join(lines) + "\n.ends\n")


def deck(corner: str, cand: str = "tgdiff", tstop: float = 60e-9,
         cload: float = 20e-15, probe: bool = False,
         ic: float = 0.0, vdd_ovr: float | None = None) -> str:
    mos, res, cap, vdd, temp = R.CORNERS[corner]
    vdd = vdd if vdd_ovr is None else vdd_ovr
    return """* the real LC-VCO driving the '{cand}' divide-by-2 front end, {corner}
.lib cornerMOSlv.lib {mos}
.lib cornerMOShv.lib {mos}
.lib cornerRES.lib {res}
.lib cornerCAP.lib {cap}
.include {root}/simulations/4nH_INDUCTOR.spice

.param temp={temp}
.param vdd_v={vdd}
{params}{ic}
.option rshunt=1e12 method=gear reltol=1e-4

VDDs VDD 0 {{vdd_v}}
VSUBs SUB_ 0 0
* A perfectly symmetric tank is a valid DC solution, so a transient started
* from the operating point can simply sit there - at the slow corner it did,
* with both tank nodes pinned at 0.777 V and no oscillation at all.  The
* project's own decks break the symmetry by stepping VCTRL (see
* simulations/LC_VCO_tb.spice, "Vup VCTRL GND PULSE(0.4 0.8 10n ...)"), so
* the same step is used here.  It perturbs the bias, not the circuit.
VCTRLs VCTRL 0 PULSE({vctrl0} {vctrl} 2n 100p 100p 1 2)
VBGRs VBGR 0 {vbgr}

{vco}
{inv}
{nor2}
{nand2}
{body}

Xvco VDD VCTRL 0 FOUT VBGR SUB_ FOUTB LC_VCO_DIFF
{dut}

.control
  tran 2p {tstop:.4e} 0 2p
  write vco_div2.raw v(FOUT) v(FOUTB) v(Q) v(QB)
  quit
.endc
.end
""".format(cand=cand, corner=corner, mos=mos, res=res, cap=cap, temp=temp,
           vdd=vdd, root=ROOT, vctrl=V_CTRL, vctrl0=V_CTRL - 0.35,
           vbgr=V_BGR,
           ic=(IC_KICK.format(a=0.78 + ic / 2.0, b=0.78 - ic / 2.0)
               if ic else ""),
           params=C.COMMON_PARAMS + SIZING, vco=vco_diff_subckt(),
           inv=C.INV, nor2=C.NOR2, nand2=C.NAND2, body=C.CANDIDATES[cand],
           cload=cload, tstop=tstop,
           dut=("* probe only: both buffers loaded with the same capacitance\n"
                "CL  FOUT  0 {c:.4e}\nCLB FOUTB 0 {c:.4e}\n"
                "VQ Q 0 0\nVQB QB 0 0".format(c=cload) if probe else
                "Xdiv FOUT FOUTB Q QB VDD 0 div2\n"
                "CL  Q  0 {c:.4e}\nCLB QB 0 {c:.4e}".format(c=cload)))


def measure(d: str, vdd: float, t0: float):
    """Swing, duty and frequency of each clock, and the divider's ratio."""
    import numpy as np
    from spicelib import RawRead
    raw = RawRead(os.path.join(d, "vco_div2.raw"))
    t = np.abs(np.asarray(raw.get_trace("time").get_wave(0), dtype=float))
    m = t >= t0
    tt = t[m]
    out = {}
    for name in ("v(fout)", "v(foutb)", "v(q)", "v(qb)"):
        v = np.asarray(raw.get_trace(name).get_wave(0), dtype=float)[m]
        hi = v > vdd / 2.0
        edges = np.diff(hi.astype(np.int8))
        idx = np.flatnonzero(edges == 1)
        nr = int(idx.size)
        # duty by time above midpoint, weighted by the local step
        dt = np.diff(tt)
        duty = float(np.sum(dt[hi[:-1]]) / np.sum(dt)) * 100.0
        # Frequency from the time between the first and last rising edge, not
        # from edges per window: a count divided by a window that is not a
        # whole number of cycles is off by one at the boundary, which showed
        # up as a ratio of 2.069 on a divider that was dividing exactly.
        if nr >= 2:
            # interpolate each crossing instead of taking the sample after it
            def cross(i):
                return tt[i] + (vdd / 2.0 - v[i]) * (tt[i + 1] - tt[i]) \
                    / (v[i + 1] - v[i])
            t_first, t_last = cross(idx[0]), cross(idx[-1])
            freq = (nr - 1) / (t_last - t_first)
        else:
            freq = 0.0
        out[name] = dict(vmin=float(v.min()), vmax=float(v.max()),
                         swing=float(v.max() - v.min()), duty=duty,
                         rises=nr, freq=freq)
    return out


def run(corner: str, cand: str, tstop: float, cload: float,
        probe: bool = False, ic: float = 0.0,
        vdd_ovr: float | None = None):
    _, _, _, vdd, _ = R.CORNERS[corner]
    vdd = vdd if vdd_ovr is None else vdd_ovr
    d = tempfile.mkdtemp(prefix="vcoif_")
    open(os.path.join(d, ".spiceinit"), "w").write(R.SPICEINIT)
    open(os.path.join(d, "d.spice"), "w").write(
        deck(corner, cand, tstop, cload, probe, ic, vdd_ovr))
    r = subprocess.run(["ngspice", "-b", "d.spice"], cwd=d,
                       capture_output=True, text=True, timeout=7200)
    open(os.path.join(d, "d.log"), "w").write(r.stdout + r.stderr)
    if "could not find a valid modelname" in (r.stdout + r.stderr):
        sys.exit("models not resolved - .spiceinit not picked up")
    # skip the tank's build-up; the VCO needs tens of ns to reach full swing
    s = measure(d, vdd, 0.6 * tstop)
    fo, fb = s["v(fout)"], s["v(foutb)"]
    q = s["v(q)"]
    ratio = fo["freq"] / q["freq"] if q["freq"] else float("inf")
    print("  %-3s VDD=%.2f  VCO %.4f GHz" % (corner, vdd, fo["freq"] / 1e9))
    print("      FOUT   %.3f..%.3f V  swing %.3f V (%.0f %% of VDD)  "
          "duty %.1f %%" % (fo["vmin"], fo["vmax"], fo["swing"],
                            100.0 * fo["swing"] / vdd, fo["duty"]))
    print("      FOUTB  %.3f..%.3f V  swing %.3f V (%.0f %% of VDD)  "
          "duty %.1f %%" % (fb["vmin"], fb["vmax"], fb["swing"],
                            100.0 * fb["swing"] / vdd, fb["duty"]))
    print("      Q      %.4f GHz  swing %.3f V  duty %.1f %%   "
          "ratio %.4f  %s"
          % (q["freq"] / 1e9, q["swing"], q["duty"], ratio,
             "DIVIDES" if abs(ratio - 2.0) < 0.01 else "**FAILS**"))
    print("      raw: %s" % d)
    return ratio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corner", default=None, choices=list(R.CORNERS))
    ap.add_argument("-c", "--candidate", default="tgdiff")
    ap.add_argument("--tstop", type=float, default=60e-9)
    ap.add_argument("--cload", type=float, default=20.0, help="fF")
    ap.add_argument("--vdd", type=float, default=None,
                    help="override the corner's supply")
    ap.add_argument("--ic", type=float, default=0.0,
                    help="differential volts preset on the tank "
                         "at t=0, to tell a real startup failure "
                         "from the symmetric DC solution")
    ap.add_argument("--probe", action="store_true",
                    help="leave the divider off and load both buffers with "
                         "the same capacitance, to see the buffers alone")
    a = ap.parse_args()
    print("LC-VCO -> %s, VCTRL = %.4f V, the settled value of the 100 us run\n"
          % (a.candidate, V_CTRL))
    for corner in ([a.corner] if a.corner else list(R.CORNERS)):
        run(corner, a.candidate, a.tstop, a.cload * 1e-15,
            a.probe, a.ic, a.vdd)
    return 0


if __name__ == "__main__":
    sys.exit(main())

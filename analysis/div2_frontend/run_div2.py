"""Test the candidate divide-by-2 front ends at VCO rate, over corners.

The question each run answers is narrow: fed a clock at f, does the output
toggle at exactly f/2, and with how much margin?  A divider that fails does not
produce a wrong number, it produces a wrong *ratio* - it skips cycles, or
settles into a latched state and stops - so the measurement is the ratio of
input edges to output edges over a long window, not a delay.

    python3 analysis/div2_frontend/run_div2.py --list
    python3 analysis/div2_frontend/run_div2.py -c tspc
    python3 analysis/div2_frontend/run_div2.py -c tspc --corner ss --temp 125 --vdd 1.08
    python3 analysis/div2_frontend/run_div2.py --all --fmax

Run from the repository root, inside the container.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import div2_cells as C  # noqa: E402

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"),
                   os.environ.get("PDK", "ihp-sg13g2"), "libs.tech", "ngspice")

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

# The three sign-off corners STA_rev3.md reports, so the two sets line up.
CORNERS = {
    "ss": ("mos_ss", "res_wcs", "cap_wcs", 1.08, 125.0),
    "tt": ("mos_tt", "res_typ", "cap_typ", 1.20, 25.0),
    "ff": ("mos_ff", "res_bcs", "cap_bcs", 1.32, -40.0),
}

F_VCO = 2.44e9          # the clock the divider must take
N_CYCLES = 70           # input cycles simulated; enough to catch cycle slipping
RST_CYCLES = 8          # reset held this long, then released
SKIP_CYCLES = 14        # edge counting starts here, after release


def deck(cand: str, corner: str, freq: float, vdd: float, temp: float,
         extra: str = "", cload: float = 20e-15, swing: float = 1.0,
         duty: float = 50.0) -> str:
    mos, res, cap, _, _ = CORNERS[corner]
    per = 1.0 / freq
    # A VCO buffer output is not a square wave with zero rise time; 8 % of the
    # period each way is representative and is what the LC_VCO buffer gives.
    tr = 0.08 * per
    # A reduced-amplitude clock stays centred on VDD/2, which is what a
    # capacitively-coupled VCO buffer output looks like.
    vlo = 0.5 * vdd * (1.0 - swing)
    vhi = 0.5 * vdd * (1.0 + swing)
    # PULSE's width is the flat top, so the duty cycle measured at the
    # midpoint is width plus one edge.
    pw = per * duty / 100.0 - tr
    body = C.CANDIDATES[cand]
    params = C.COMMON_PARAMS + (C.CML_PARAMS if cand == "cml" else "")
    return """* divide-by-2 candidate '{cand}' at {fg:.4g} GHz, corner {corner}
.lib cornerMOSlv.lib {mos}
.lib cornerRES.lib {res}
.lib cornerCAP.lib {cap}

.param temp={temp}
.param vdd_v={vdd}
{params}{extra}
.option rshunt=1e12 method=gear reltol=1e-4

VDDs VDD 0 {{vdd_v}}
* the clock the VCO delivers
VCLK CLK 0 PULSE({vlo:.6f} {vhi:.6f} 0 {tr:.6e} {tr:.6e} {pw:.6e} {per:.6e})
{clkb}
{rstsrc}
{inv}
{nor2}
{nand2}
{body}
Xdut CLK {clkbn}{rstn}Q QB VDD 0 div2
* load the output with what the synthesised logic downstream presents
CL  Q  0 {cload:.4e}
CLB QB 0 {cload:.4e}

.control
  tran {step:.4e} {stop:.4e} 0 {step:.4e}
  * mean supply current, for the static-power comparison.  Edge counting is
  * done on the raw in Python: a 'meas ... rise=LAST' gives only the last
  * edge's time, which cannot tell a clean /2 from one that slips a cycle.
  meas tran idd avg i(VDDs) from={skip:.4e} to={stop:.4e}
  write div2.raw v(CLK) v(Q) v(QB)
  quit
.endc
.end
""".format(cand=cand, fg=freq / 1e9, corner=corner, mos=mos, res=res, cap=cap,
           temp=temp, vdd=vdd, params=params, extra=extra,
           clkb=("* the VCO's other output, a true complement\n"
                 "VCLKB CLKB 0 PULSE({vhi:.6f} {vlo:.6f} 0 {tr:.6e} "
                 "{tr:.6e} {pw:.6e} {per:.6e})".format(
                     tr=tr, pw=per - pw - 2 * tr, per=per, vlo=vlo, vhi=vhi)
                 if cand in C.DIFF_CLOCK else ""),
           clkbn=("CLKB " if cand in C.DIFF_CLOCK else ""),
           rstn=("RST " if cand in C.HAS_RESET else ""),
           rstsrc=("* reset held for RST_CYCLES, then released for good\n"
                   "VRST RST 0 PULSE({{vdd_v}} 0 {rel:.6e} {tr:.6e} {tr:.6e} "
                   "1 2)".format(rel=RST_CYCLES * per, tr=tr)
                   if cand in C.HAS_RESET else ""),
           inv=C.INV, nor2=C.NOR2, nand2=C.NAND2, body=body, tr=tr, per=per,
           cload=cload, vlo=vlo, vhi=vhi, pw=pw,
           step=per / 400.0, stop=N_CYCLES * per,
           skip=SKIP_CYCLES * per)


def simulate(cand: str, corner: str, freq: float, vdd: float, temp: float,
             extra: str = "", keep: str | None = None,
             cload: float = 20e-15, swing: float = 1.0,
             duty: float = 50.0):
    d = keep or tempfile.mkdtemp(prefix="div2_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    open(os.path.join(d, "d.spice"), "w").write(
        deck(cand, corner, freq, vdd, temp, extra, cload, swing, duty))
    r = subprocess.run(["ngspice", "-b", "d.spice"], cwd=d,
                       capture_output=True, text=True, timeout=1800)
    out = r.stdout + r.stderr
    open(os.path.join(d, "d.log"), "w").write(out)
    if "could not find a valid modelname" in out:
        raise RuntimeError("models not resolved - .spiceinit not picked up")
    return out, d


def ratio_from_raw(d: str, freq: float, vdd: float):
    """Input edges per output edge, counted from the written waveform.

    `meas ... rise=LAST` only gives the last edge's time, so the ratio is
    measured here by counting threshold crossings in the raw instead, which is
    what actually distinguishes "divides by 2" from "skips a cycle now and
    then".
    """
    import numpy as np
    try:
        from spicelib import RawRead
    except ImportError:
        RawRead = None
    path = os.path.join(d, "div2.raw")
    if RawRead is None or not os.path.exists(path):
        return None
    raw = RawRead(path)
    t = np.asarray(raw.get_trace("time").get_wave(0), dtype=float)
    t = np.abs(t)

    def rises(name):
        v = np.asarray(raw.get_trace(name).get_wave(0), dtype=float)
        hi = v > vdd / 2.0
        return int(np.count_nonzero(np.diff(hi.astype(np.int8)) == 1))

    per = 1.0 / freq
    skip = SKIP_CYCLES * per
    m = t >= skip
    tt = t[m]
    if tt.size < 10:
        return None

    def rises_win(name):
        v = np.asarray(raw.get_trace(name).get_wave(0), dtype=float)[m]
        hi = v > vdd / 2.0
        return int(np.count_nonzero(np.diff(hi.astype(np.int8)) == 1))

    nclk, nq = rises_win("v(clk)"), rises_win("v(q)")
    if nq == 0:
        return dict(nclk=nclk, nq=0, ratio=float("inf"), ok=False)
    ratio = nclk / nq
    return dict(nclk=nclk, nq=nq, ratio=ratio, ok=abs(ratio - 2.0) < 0.06)


def idd_from_log(out: str):
    m = re.search(r"idd\s*=\s*([-+0-9.eE]+)", out)
    return abs(float(m.group(1))) if m else float("nan")


def one(cand, corner, freq, vdd=None, temp=None, verbose=True,
        extra="", cload=20e-15, swing=1.0, duty=50.0):
    _, _, _, dv, dt = CORNERS[corner]
    vdd = dv if vdd is None else vdd
    temp = dt if temp is None else temp
    out, d = simulate(cand, corner, freq, vdd, temp, extra,
                      cload=cload, swing=swing, duty=duty)
    r = ratio_from_raw(d, freq, vdd)
    idd = idd_from_log(out)
    if verbose:
        if r is None:
            print("  %-6s %-3s %6.3f GHz  %5.2f V %6.1f C   NO RESULT"
                  % (cand, corner, freq / 1e9, vdd, temp))
        else:
            print("  %-6s %-3s %6.3f GHz  %5.2f V %6.1f C   "
                  "clk=%3d out=%3d  ratio=%6.3f  %s  Idd=%.3f mA"
                  % (cand, corner, freq / 1e9, vdd, temp, r["nclk"], r["nq"],
                     r["ratio"], "DIVIDES" if r["ok"] else "**FAILS**",
                     idd * 1e3))
    return r, idd


def reset_check(cand, corner, freq=F_VCO, vdd=None, temp=None, extra=""):
    """Does RST hold Q low while asserted, and does the cell restart after?

    The reset has to travel QB -> master transmission gate -> MXB -> slave
    transmission gate -> Q, and each of those gates is transparent for only
    half a clock period, so the state does not settle inside one cycle.  The
    window is therefore taken from the *end* of the assertion, not the start;
    a check placed early reports NOT HELD on a reset that works.
    """
    import numpy as np
    from spicelib import RawRead
    if cand not in C.HAS_RESET:
        return None
    _, _, _, dv, dt = CORNERS[corner]
    vdd = dv if vdd is None else vdd
    temp = dt if temp is None else temp
    d = tempfile.mkdtemp(prefix="rst_")
    _, d = simulate(cand, corner, freq, vdd, temp, extra, keep=d)
    raw = RawRead(os.path.join(d, "div2.raw"))
    t_ = np.abs(np.asarray(raw.get_trace("time").get_wave(0), dtype=float))
    q = np.asarray(raw.get_trace("v(q)").get_wave(0), dtype=float)
    per = 1.0 / freq
    # last two cycles of the assertion: by then the reset has propagated
    held = (t_ >= (RST_CYCLES - 2) * per) & (t_ <= RST_CYCLES * per)
    free = t_ >= SKIP_CYCLES * per
    qmax = float(q[held].max()) if held.any() else float("nan")
    swing = float(q[free].max() - q[free].min()) if free.any() else 0.0
    r = ratio_from_raw(d, freq, vdd)
    return dict(qmax=qmax, held=qmax < 0.1 * vdd, swing=swing,
                toggles=swing > 0.8 * vdd,
                ratio=(r or {}).get("ratio", float("nan")),
                ok=(r or {}).get("ok", False), dir=d)


def fmax(cand, corner, lo=1.0e9, hi=12.0e9, tol=0.1e9, extra="",
         cload=20e-15, swing=1.0, duty=50.0):
    """Highest clock the candidate still divides, by bisection."""
    kw = dict(extra=extra, cload=cload, swing=swing, duty=duty)
    r, _ = one(cand, corner, lo, verbose=False, **kw)
    if not (r and r["ok"]):
        return 0.0
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        r, _ = one(cand, corner, mid, verbose=False, **kw)
        if r and r["ok"]:
            lo = mid
        else:
            hi = mid
    return lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-c", "--candidate", default="tspc")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--corner", default=None, choices=list(CORNERS))
    ap.add_argument("--freq", type=float, default=F_VCO)
    ap.add_argument("--vdd", type=float, default=None)
    ap.add_argument("--temp", type=float, default=None)
    ap.add_argument("--fmax", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--duty", type=float, default=50.0,
                    help="input clock duty cycle in percent")
    ap.add_argument("--cload", type=float, default=20.0,
                    help="output load in fF on each of Q and QB")
    ap.add_argument("--swing", type=float, default=1.0,
                    help="clock amplitude as a fraction of VDD, centred on "
                         "VDD/2 - a VCO buffer need not reach the rails")
    ap.add_argument("--param", default="",
                    help="extra .param lines, e.g. '.param wn=6u wp=12u'")
    ap.add_argument("--reset", action="store_true",
                    help="check the asynchronous reset as well")
    a = ap.parse_args()

    if a.list:
        for k in C.CANDIDATES:
            print(k)
        return 0

    cands = list(C.CANDIDATES) if a.all else [a.candidate]
    corners = [a.corner] if a.corner else list(CORNERS)

    print("target: %.4g GHz, the VCO rate the front end must accept" % F_VCO)
    print("a ratio of 2.000 means it divides; anything else means it slips\n")
    for cand in cands:
        for corner in corners:
            one(cand, corner, a.freq, a.vdd, a.temp, extra=a.param,
                cload=a.cload * 1e-15, swing=a.swing, duty=a.duty)
        if a.reset and cand in C.HAS_RESET:
            for corner in corners:
                s = reset_check(cand, corner, a.freq, a.vdd, a.temp,
                                a.param)
                print("  %-6s %-3s  RST high: Q max %.4f V (%s) | "
                      "released: swing %.2f V (%s), ratio %.3f %s"
                      % (cand, corner, s["qmax"],
                         "HELD LOW" if s["held"] else "NOT HELD",
                         s["swing"], "TOGGLING" if s["toggles"] else "STUCK",
                         s["ratio"], "OK" if s["ok"] else "**FAILS**"))
        if a.fmax:
            for corner in corners:
                f = fmax(cand, corner, extra=a.param,
                         cload=a.cload * 1e-15, swing=a.swing, duty=a.duty)
                print("  %-6s %-3s  f_max = %.2f GHz  (%.2fx the 2.44 GHz need)"
                      % (cand, corner, f / 1e9, f / F_VCO))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

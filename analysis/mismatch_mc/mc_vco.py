#!/usr/bin/env python3
"""Random-mismatch Monte Carlo on the LC-VCO: does it start, and where?

Why this exists
---------------
`mc_mismatch.py` covers the bandgap and the charge pump; `mc_filter.py` covers
the loop filter. The VCO had none, and it is the block where mismatch has a
failure mode the others do not: a cross-coupled oscillator that does not start
produces no output at all, and the loop then has nothing to lock to.

The design's start-up margin is 2.656x at the nominal 0.6 V bias
(`simulations/startup_margin.csv`), measured deterministically. That is a
comfortable number, but it is one sample. This run asks whether device
mismatch can eat it.

Method
------
200 samples of `mos_tt_mismatch` / `cap_typ_mismatch` on the `LC_VCO` subckt
exactly as `simulations/LC_VCO_tb.spice` carries it - all fourteen devices
already have `mm_ok=1`, so the mismatch models apply without editing the
netlist. The EM-extracted `4nH_INDUCTOR` model is included unchanged; it is a
passive network from the field solver and carries no mismatch.

Each sample is a transient with the committed testbench's own stimulus: VCTRL
stepped 0.4 -> 0.8 V, which is also what kicks the oscillator out of its
unstable equilibrium in a noise-free simulation. Frequency comes from counting
rising zero crossings of the buffered output over a settled window, and swing
from the peak-to-peak of the tank node `OUTp` over the same window.

A sample counts as "did not start" if the tank swing over the settled window
is below 50 mV, which is far below the ~778 mV the design produces and far
above numerical noise.

Caveat: an ngspice transient integrates no device noise, so this measures the
deterministic effect of mismatch on an oscillator that is being started by a
voltage step. It is not a statement about start-up from thermal noise alone.

Run
---
    python3 analysis/mismatch_mc/mc_vco.py            # 200 samples, ~40 min
    python3 analysis/mismatch_mc/mc_vco.py -n 5       # smoke test

    # mismatch stacked on the slow / hot / worst-case-capacitance corner
    python3 analysis/mismatch_mc/mc_vco.py -n 200 --mos mos_ss_mismatch \
        --res res_wcs_mismatch --cap cap_wcs_mismatch --temp 125 \
        --vctrl 1.2 --tag _ss_hot_wcs_rail

Run corner sweeps ONE AT A TIME. ngspice runs this deck multi-threaded - about
6.4 threads per sample, measured - so concurrent runs oversubscribe quickly:
the first attempt at this corner appeared to hang at >800 s per sample purely
because three Monte Carlos shared a 12-thread machine (load average 17.6).

Expect the slow corner to cost far more than the typical one even run alone,
and to be very unevenly distributed: measured 10 s for the fastest sample
against a 69 s average over the first 70, because draws that land near the
start-up boundary take much longer to settle. Budget hours, not minutes.

Writes mc_vco_samples.csv beside this file.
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
SIMS = os.path.join(ROOT, "simulations")
TB = os.path.join(SIMS, "LC_VCO_tb.spice")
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

def mismatch_libs(mos: str, res: str, cap: str) -> str:
    return (".lib cornerMOSlv.lib %s\n.lib cornerMOShv.lib %s\n"
            ".lib cornerRES.lib %s\n.lib cornerCAP.lib %s\n"
            % (mos, mos, res, cap))

T_END = 400e-9          # transient length
T_WIN = 300e-9          # analyse from here to T_END: 100 ns, ~244 cycles
NO_START_V = 0.050      # tank swing below this means it never started


def vco_subckt() -> str:
    """The LC_VCO subckt as the committed testbench carries it."""
    txt = open(TB, encoding="utf-8", errors="replace").read()
    m = re.search(r"^\.subckt LC_VCO .*?^\.ends", txt, re.S | re.M)
    if not m:
        raise RuntimeError("LC_VCO subckt not found in %s" % TB)
    sub = m.group(0)
    if sub.count("mm_ok=1") < 14:
        raise RuntimeError("LC_VCO devices are missing mm_ok=1; a Monte Carlo "
                           "on this netlist would vary nothing")
    return sub


def deck(seed: int, ind: str, libs: str, temp: float,
         vctrl: float = 0.8) -> str:
    return """* LC-VCO random-mismatch sample {s}
{libs}
.include {ind}
{sub}
VBGR VBGR GND 0.6
V1 VDD GND 1.2
Vup VCTRL GND PULSE(0.4 {vc} 10n 90n 1n 1s 2s)
x1 VDD VCTRL GND FOUT VBGR GND LC_VCO
.param temp = {t}
.options method=gear rshunt=1.0e12
.control
  setseed {s}
  reset
  tran 10p {te}
  let win = v(FOUT)
  wrdata W.dat v(FOUT) v(x1.OUTp)
.endc
.end
""".format(s=seed, libs=libs, ind=ind, sub=vco_subckt(), t=temp,
           te="%gn" % (T_END * 1e9), vc="%g" % vctrl)


def measure(path):
    """Return (f_osc, swing_pp) from the settled window of one run."""
    t, fout, outp = [], [], []
    for ln in open(path):
        v = ln.split()
        if len(v) >= 4:
            try:
                tt = float(v[0])
            except ValueError:
                continue
            if tt >= T_WIN:
                t.append(tt)
                fout.append(float(v[1]))
                outp.append(float(v[3]))
    if len(t) < 100:
        return float("nan"), 0.0
    swing = max(outp) - min(outp)
    if swing < NO_START_V:
        return float("nan"), swing
    mid = 0.5 * (max(fout) + min(fout))
    xs = []
    for i in range(1, len(fout)):
        if fout[i - 1] < mid <= fout[i]:
            # linear interpolation of the crossing instant
            frac = (mid - fout[i - 1]) / (fout[i] - fout[i - 1])
            xs.append(t[i - 1] + frac * (t[i] - t[i - 1]))
    if len(xs) < 3:
        return float("nan"), swing
    return (len(xs) - 1) / (xs[-1] - xs[0]), swing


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
    ap.add_argument("--res", default="res_typ_mismatch")
    ap.add_argument("--cap", default="cap_typ_mismatch")
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--vctrl", type=float, default=0.8,
                    help="the value V_CTRL is stepped UP to (default 0.8, "
                         "what the committed testbench uses). At a slow or "
                         "worst-case-capacitance corner the band has moved "
                         "down, so 0.8 V puts the oscillator below it and an "
                         "'in band' count there measures the corner shift "
                         "rather than mismatch - rerun at 1.2 V to separate "
                         "the two.")
    ap.add_argument("--timeout", type=float, default=1800.0,
                    help="per-sample ngspice timeout in seconds "
                         "(default 1800). Samples that hit it are recorded "
                         "with status 'timeout' and scored separately from "
                         "genuine no-starts.")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    libs = mismatch_libs(a.mos, a.res, a.cap)

    d = tempfile.mkdtemp(prefix="mcvco_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    ind = os.path.join(SIMS, "4nH_INDUCTOR.spice")
    if not os.path.exists(ind):
        sys.exit("inductor model not found: %s" % ind)

    rows = []
    print("LC-VCO random mismatch, %d samples, %s + %s + %s at %g C"
          % (a.samples, a.mos, a.res, a.cap, a.temp))
    print("VCTRL stepped 0.4 -> %g V, analysed over %g-%g ns\n"
          % (a.vctrl, T_WIN * 1e9, T_END * 1e9))

    # The CSV is written sample by sample, not once at the end. A corner run
    # costs hours - 156 s a sample at mos_ss/+125 C/wcs against 12 s typical -
    # and there is no resume, so an interruption at sample 190 would otherwise
    # throw away the whole run. A partial file is still a usable result.
    out_csv = os.path.join(a.outdir, "mc_vco_samples%s.csv" % a.tag)
    fh = open(out_csv, "w", newline="")
    wr = csv.writer(fh)
    wr.writerow(["sample", "f_osc_Hz", "swing_OUTp_Vpp", "status"])
    fh.flush()

    for s in range(1, a.samples + 1):
        open(os.path.join(d, "s.spice"), "w").write(
            deck(s, ind, libs, a.temp, a.vctrl))
        try:
            r = subprocess.run(["ngspice", "-b", "s.spice"], cwd=d,
                               capture_output=True, text=True,
                               timeout=a.timeout)
        except subprocess.TimeoutExpired:
            # A timeout is NOT a failure to start. No simulation completed, so
            # there is nothing to measure and nothing to conclude. Earlier
            # versions recorded it as (nan, 0.0), which put it in the same
            # bucket as a genuine no-start and silently understated start-up
            # success. The status column exists to keep the two apart.
            rows.append((s, float("nan"), 0.0, "timeout"))
            wr.writerow([s, "nan", "0", "timeout"])
            fh.flush()
            continue
        out = r.stdout + r.stderr
        if "could not find a valid modelname" in out:
            sys.exit("models not resolved - .spiceinit was not picked up")
        w = os.path.join(d, "W.dat")
        if not os.path.exists(w):
            sys.exit("sample %d produced no W.dat\n%s" % (s, out[-1500:]))
        f, sw = measure(w)
        os.remove(w)
        if f == f:
            st = "ok"
        elif sw < NO_START_V:
            st = "nostart"
        else:
            st = "unmeasurable"      # it oscillated, the counter could not
        rows.append((s, f, sw, st))
        wr.writerow([s, "%.6g" % f, "%.5g" % sw, st])
        fh.flush()
        if s % 10 == 0 or s == a.samples:
            done = [r2[1] for r2 in rows if r2[1] == r2[1]]
            print("  %3d/%d   mean so far %.4f GHz"
                  % (s, a.samples,
                     (sum(done) / len(done) / 1e9) if done else float("nan")))
    fh.close()

    fs = [r[1] for r in rows]
    # Statistics over the samples that produced a measurement. Timeouts are
    # excluded from the swing statistics too - their 0.0 is a placeholder, not
    # a measured zero, and averaging it in would drag the mean down.
    sws = [r[2] for r in rows if r[3] != "timeout"]
    n_to = len([r for r in rows if r[3] == "timeout"])
    n_ns = len([r for r in rows if r[3] == "nostart"])
    n_ok = len([r for r in rows if r[3] == "ok"])
    mf, sf = stats(fs)
    ms, ss = stats(sws)
    print("\n  %-24s %12s %12s" % ("quantity", "mean", "std dev"))
    print("  " + "-" * 50)
    print("  %-24s %8.5f GHz %8.2f MHz" % ("oscillation frequency",
                                           mf / 1e9, sf / 1e6))
    print("  %-24s %10.4f V %10.2f mV" % ("tank swing at OUTp",
                                          ms, ss * 1e3))
    good = [f for f in fs if f == f]
    if good:
        print("\n  frequency min %.5f GHz, max %.5f GHz"
              % (min(good) / 1e9, max(good) / 1e9))
        inband = len([f for f in good if 2.40e9 <= f <= 2.48e9])
        print("  inside the 2.40-2.48 GHz band: %d of %d"
              % (inband, len(good)))
        if inband == 0:
            print("  NOTE: none in band. At a slow or worst-case-capacitance")
            print("  corner the band itself has moved - check --vctrl before")
            print("  reading this as a mismatch result.")
    # Start-up is scored against the samples that actually ran. A timeout
    # produced no simulation, so it is neither a pass nor a failure.
    ran = n_ok + n_ns
    print("\n  started:      %d of %d that ran to completion" % (n_ok, ran))
    print("  did not start: %d" % n_ns)
    print("  timed out:     %d  (no result - NOT counted as a no-start)"
          % n_to)
    print("\n  wrote %s" % out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

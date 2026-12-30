#!/usr/bin/env python3
"""Random-mismatch Monte Carlo on the DSM / frequency divider front end.

Why the front end, and why it is lifted out rather than simulated in place
--------------------------------------------------------------------------
`simulations/tb_DSM_N_FREQ_DIV_gate.spice` simulates all 542 standard cells of
the as-fabricated revision-1 divider as transistors, but it runs 1.6 us at a
20 ps step because the output period is ~100 ns and the modulus limit cycle is
five reference cycles long.  A single mismatch sample of that netlist was
measured here at **over 25 minutes**, so 200 samples is roughly 30 hours.  It
is also the wrong experiment: random mismatch does not change which modulus the
sigma-delta picks, it changes *timing*, and the only place in this block where
timing is tight is the full rate.

Revision 1 is a flat place-and-routed netlist, but the full-rate path inside it
is a small, closed subgraph.  Exactly one flop is clocked straight from the
VCO, and its output has exactly two loads:

    X_267_ _267_/Q freq_in _267_/D _240_/Y VDD GND sg13g2_dfrbpq_1
    X_214_ _267_/D _267_/Q             VDD GND sg13g2_inv_1
    X_268_ _268_/Q _267_/Q _268_/D _241_/Y VDD GND sg13g2_dfrbpq_1

(flop pin order `Q CLK D RESET_B VDD VSS`, inverter `Y A VDD VSS`).  `X_214_`
feeds Q back to D, which makes `X_267_` a toggle flop - the divide-by-2 - and
`X_268_` takes `_267_/Q` on its *clock* pin.  Grepping the netlist for
`_267_/Q` returns those three lines and nothing else, so all three cells can be
lifted out together and the result is the fabricated circuit, not a model of
it: same cells, same feedback inverter, same and only fanout.  `X_268_` is
instantiated as a real cell rather than a lumped capacitor precisely so the
clock-pin load is the real one.

Everything downstream of `_267_/Q` runs at f_VCO/2 = 1.22 GHz or slower, so
`X_267_` is the whole block's timing bottleneck and the node whose failure
stops the loop dead.  The reset `_240_/Y` is an inverter output that is
quasi-static over the measurement, and is driven directly here.

What is measured, per sample
----------------------------
  ratio   mean period of `_267_/Q` over ~100 cycles, divided by the input
          period.  Must be exactly 2.  Averaging over 100 cycles keeps the
          50 ps storage grid from limiting the measurement: the two
          interpolated endpoints contribute a few ps each, divided by 100.
  d_cq    clock-to-Q delay of the full-rate flop on one edge, in ps.  Its
          spread is the divider's mismatch contribution to output jitter.
  duty    high fraction of `_267_/Q`, which separates rise-path from
          fall-path mismatch.

The standard-cell mm_ok trap
----------------------------
The shipped PDK standard-cell netlist carries no `mm_ok` flag on any device, so
the SG13G2 mismatch models (`delvto='agauss(0, ..., (mm_ok != 1 ? 0 : 1))'`)
leave every standard cell at its nominal threshold and a Monte Carlo over them
varies nothing.  As in mc_pfd.py, this script writes a patched copy of the PDK
netlist into a temporary directory - a pure addition of `mm_ok=1`, no sizing or
topology change - and refuses to run if the patch count comes out zero.

Run
---
    python3 analysis/mismatch_mc/mc_div.py            # 200 samples
    python3 analysis/mismatch_mc/mc_div.py -n 3       # smoke test

Writes mc_div_samples.csv beside this file.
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

# tb_DSM_N_FREQ_DIV_gate.spice: 2.4458 GHz, the rate the divider sees locked.
T_IN = 408.827e-12
# Reset releases at 2 ns; 5 ns leaves seven toggle periods of settling before
# the first measured edge.
T_MEAS = 5e-9
# q267 runs at f_in/2, so one period is 817.65 ps.  Averaging the period over
# NCYC-1 of them must fit inside tstop: 50 rises span 49 * 817.65 ps = 40.1 ns
# and land at 45.5 ns, inside the 50 ns run.  NCYC = 100 needed 80.9 ns and
# silently returned nan for every sample.
NCYC = 50

DEV = re.compile(r"^(X\S+\s+.*\bsg13_lv_[pn]mos\b.*?)(\s*)$", re.I)


# Only the two cells this deck instantiates.  Emitting the whole 84-cell
# library costs about two minutes per sample before the transient even
# starts: ngspice evaluates the `agauss(...)` mismatch expression on every
# device it parses, and patching mm_ok=1 onto all 924 of them turns the
# library into 924 random draws per run.  Measured: 148 s/sample with the
# full library at a 50 ps step and 130 s at 20 ps - the step size barely
# moved it, which is what showed the cost was fixed set-up and not the
# transient.  Both cells instantiate only sg13_lv_nmos / sg13_lv_pmos, which
# come from the PDK model files, so nothing else has to come with them.
KEEP = ("sg13g2_dfrbpq_1", "sg13g2_inv_1")


def patch_stdcells(dest, keep=KEEP):
    """Write just `keep` from the PDK library, with mm_ok=1 on every device."""
    if not os.path.exists(STDCELL):
        sys.exit("standard-cell netlist not found: %s" % STDCELL)
    n, emit, found = 0, False, set()
    with open(dest, "w") as out:
        for ln in open(STDCELL, encoding="utf-8", errors="replace"):
            low = ln.strip().lower()
            if low.startswith(".subckt "):
                cell = ln.split()[1]
                emit = cell in keep
                if emit:
                    found.add(cell)
            if emit:
                m = DEV.match(ln.rstrip("\n"))
                if m and "mm_ok" not in ln:
                    out.write(m.group(1) + " mm_ok=1\n")
                    n += 1
                else:
                    out.write(ln)
            if low.startswith(".ends"):
                emit = False
    missing = set(keep) - found
    if missing:
        sys.exit("cells not found in %s: %s" % (STDCELL, ", ".join(missing)))
    return n


def deck(seed, cells, mos, temp, step, tstop):
    """The three real cells of the full-rate divide-by-2, with mismatch on."""
    return """* DSM_N_FREQ_DIV rev1 full-rate divide-by-2 under mismatch, sample {s}
.lib cornerMOSlv.lib {mos}
.include {cells}
.global VDD GND
Vdd VDD GND 1.2
* 2.4458 GHz, the VCO rate the divider sees in the closed loop; edge times and
* duty are tb_DSM_N_FREQ_DIV_gate.spice's.
V1 freq_in GND PULSE(0 1.2 0 20p 20p 184.41p {ti}p)
* _240_/Y, the gated reset: released once, then quasi-static.
Vrst nrst GND PWL 0n 0 1.9n 0 2.0n 1.2 1e3n 1.2
X_267_ q267 freq_in d267 nrst VDD GND sg13g2_dfrbpq_1
X_214_ d267 q267 VDD GND sg13g2_inv_1
X_268_ q268 q267 VDD nrst VDD GND sg13g2_dfrbpq_1
.option temp = {t}
.control
  setseed {s}
  reset
  tran {st} {ts}n uic
  meas tran q_a when v(q267)=0.6 rise=1 td={tm}n
  meas tran q_b when v(q267)=0.6 rise={nc} td={tm}n
  meas tran q_f when v(q267)=0.6 fall=1 td={tm}n
  meas tran clk_a when v(freq_in)=0.6 rise=1 td={tm}n
.endc
.end
""".format(s=seed, cells=cells, mos=mos, t=temp, st=step, ts=tstop * 1e9,
           tm=T_MEAS * 1e9, nc=NCYC, ti=T_IN * 1e12)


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


def measure(out):
    """-> (ratio, clock-to-Q delay in s, duty cycle)."""
    q_a, q_b = grab1(out, "q_a"), grab1(out, "q_b")
    q_f, clk_a = grab1(out, "q_f"), grab1(out, "clk_a")
    period = (q_b - q_a) / (NCYC - 1)
    ratio = period / T_IN
    # q267 toggles on every SECOND clock rise, so the first clock rise after
    # T_MEAS is not necessarily the one that produced the first Q rise after
    # T_MEAS - taking the raw difference gives either the delay or the delay
    # plus a whole clock period, at random per sample, and gating that to
    # (0, T_IN) threw most samples away as nan.
    #
    # clk_a is a genuine clock rise, so every clock rise sits at
    # clk_a + n*T_IN, and q_a is (some clock rise) + delay.  The difference is
    # therefore congruent to the delay modulo T_IN whichever edge each one
    # landed on, and Python's % returns it in [0, T_IN) directly.
    d_cq = (q_a - clk_a) % T_IN if (q_a == q_a and clk_a == clk_a) \
        else float("nan")
    duty = (q_f - q_a) / period if q_f > q_a else float("nan")
    return ratio, d_cq, duty


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--samples", type=int, default=200)
    ap.add_argument("--outdir", default=HERE)
    ap.add_argument("--mos", default="mos_tt_mismatch")
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--step", default="50p")
    ap.add_argument("--tstop", type=float, default=50e-9)
    ap.add_argument("--tag", default="")
    ap.add_argument("--seed0", type=int, default=0,
                    help="seed offset, for splitting a run across workers")
    a = ap.parse_args()

    d = tempfile.mkdtemp(prefix="mcdiv_")
    open(os.path.join(d, ".spiceinit"), "w").write(SPICEINIT)
    cells = os.path.join(d, "stdcells_mm.spice")
    npatch = patch_stdcells(cells)
    if npatch == 0:
        sys.exit("patched 0 standard-cell devices - the Monte Carlo would "
                 "vary nothing; check the device-line pattern")
    print("DSM_N_FREQ_DIV rev1 full-rate flop, random mismatch")
    print("%d samples, %s at %g C, step %s, %g ns"
          % (a.samples, a.mos, a.temp, a.step, a.tstop * 1e9))
    print("patched mm_ok=1 onto %d standard-cell devices (PDK copy, in a "
          "temporary directory)\n" % npatch)

    rows = []
    for s in range(a.seed0 + 1, a.seed0 + a.samples + 1):
        open(os.path.join(d, "s.spice"), "w").write(
            deck(s, cells, a.mos, a.temp, a.step, a.tstop))
        r = subprocess.run(["ngspice", "-b", "s.spice"], cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True, timeout=3600)
        out = r.stdout
        if "could not find a valid modelname" in out:
            sys.exit("models not resolved - .spiceinit was not picked up")
        rows.append((s,) + measure(out))
        if s % 10 == 0 or s == a.seed0 + a.samples:
            print("  %3d/%d" % (s - a.seed0, a.samples))

    out_csv = os.path.join(a.outdir, "mc_div_samples%s.csv" % a.tag)
    with open(out_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sample", "ratio", "clk_to_q_s", "duty"])
        for row in rows:
            w.writerow([row[0]] + ["%.8g" % v for v in row[1:]])

    mr, sr = stats([r[1] for r in rows])
    md, sd = stats([r[2] for r in rows])
    mu, su = stats([r[3] for r in rows])
    ok = [r for r in rows if abs(r[1] - 2.0) < 1e-3]
    print("\n  %-28s %14s %12s" % ("quantity", "mean", "std dev"))
    print("  " + "-" * 56)
    print("  %-28s %14.6f %12.2e" % ("divide ratio (want 2)", mr, sr))
    print("  %-28s %11.2f ps %9.2f ps" % ("clock-to-Q delay",
                                          md * 1e12, sd * 1e12))
    print("  %-28s %14.4f %12.4f" % ("duty cycle", mu, su))
    print("\n  exact /2: %d of %d samples" % (len(ok), len(rows)))
    ds = [r[2] for r in rows if r[2] == r[2]]
    if ds:
        print("  clock-to-Q spread %.2f ps (min) .. %.2f ps (max), "
              "3 sigma +-%.2f ps"
              % (min(ds) * 1e12, max(ds) * 1e12, 3 * sd * 1e12))
    print("\n  wrote %s" % out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

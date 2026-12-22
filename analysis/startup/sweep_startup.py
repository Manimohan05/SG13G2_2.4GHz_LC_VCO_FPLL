#!/usr/bin/env python3
"""LC-VCO start-up margin against tail bias - the sweep behind startup_margin.csv.

Why this exists
---------------
`simulations/LC_VCO_startup_tb.spice` documents, in its own header, a sweep over
VBGR writing `startup_margin.csv`. Its `.control` block does nothing of the kind:
one operating point at the VBGR card's value, one AC sweep, and two scratch files
(`vgs_op.txt`, `zdiff.txt`). The committed CSV was therefore not reproducible from
anything in the repository - it had to have come from a driver that was never
committed. This is that driver.

The deck is left as a single-bias deck, which is what it is good at; this script
re-emits it once per bias with the VBGR card rewritten.

What is measured
----------------
At each bias an operating point is taken and the tank plus core is driven with a
1 A differential AC current, so the differential tank voltage is Z_diff
directly. At resonance (Im Z_diff = 0) the real part is the sum of the tank's
loss and the cross-coupled pair's negative resistance:

    Re Z_diff < 0  ->  the small-signal pole pair is in the right half plane,
                       any perturbation grows, the VCO starts
    Re Z_diff > 0  ->  losses dominate and oscillation dies away

That is the Barkhausen condition, linearised about the operating point, so it
costs an op plus one AC sweep per bias instead of a transient per bias.

VBGR is the gate of the mirror PMOS XM7, so RAISING it starves the core.

A sign trap, and the reason the deck's own `zdiff.txt` must not be read directly
-------------------------------------------------------------------------------
`Iac OUTp OUTn AC 1` drives current from OUTp to OUTn *inside* the source, so
externally the network is fed at OUTn and

    Z_diff = (V_OUTp - V_OUTn) / I_into_OUTp = -(V_OUTp - V_OUTn)

The deck used to compute `zd = v(OUTp) - v(OUTn)`, which is -Z_diff, and wrote it
to `zdiff.txt` unflipped. Read at face value that says the tank has NEGATIVE
resistance with the core starved - impossible for a passive LC - and that the
VCO cannot start at any bias, which contradicts every oscillating transient in
the project. The archived CSV has the correct sign, so whatever produced it
applied the flip; the deck never did. Both now compute `v(OUTn) - v(OUTp)`.
The tank-only point is the check that settles it: Re Z must come out positive.

The gm/gcrit column
-------------------
    Y_diff = G_tank - gm_eff      ->      gm_eff / G_tank = 1 - Y_diff / G_tank

G_tank is measured in the same run at VBGR = VDD, where XM7 is fully off. With no
tail current neither the NMOS nor the PMOS cross-coupled pair has any
transconductance, so what is left at resonance is the tank loss alone. Taking
G_tank this way rather than hardcoding it is the one change from the archived CSV,
and it shifts gm/gcrit by well under a percent - see RESULTS.md.

Environment note
----------------
`/headless/.spiceinit` shadows the PDK's own, so OSDI modules never load and every
deck dies with "could not find a valid modelname". `simulations/.spiceinit`
(commit 6b2d484) is the cure, and running from `simulations/` is what picks it up -
which this script does, and which the deck's relative `.include` paths need anyway.

    python3 analysis/startup/sweep_startup.py
    python3 analysis/startup/sweep_startup.py --compare   # against the archived CSV

Run from the repository root, inside the container.
"""
import argparse
import csv
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")
DECK = os.path.join(SIMS, "LC_VCO_startup_tb.spice")
CSV_OUT = os.path.join(SIMS, "startup_margin.csv")

VDD = 1.2
BIASES = [round(0.40 + 0.05 * i, 2) for i in range(13)]   # 0.40 .. 1.00
SCRATCH = "_startup_sweep"

CONTROL = """.control
op
print v(Vgs)
ac lin 2001 1.8e9 3.2e9
let zd = v(OUTn) - v(OUTp)
let zr = real(zd)
let zi = imag(zd)
wrdata {out}.txt zr zi
.endc
"""


def deck_for(vbgr):
    """The committed deck with its control block replaced and VBGR rewritten."""
    txt = open(DECK).read()
    body, n = re.subn(r"^\.control\b.*?^\.endc\s*$",
                      CONTROL.format(out=SCRATCH).rstrip(),
                      txt, count=1, flags=re.S | re.M)
    if n != 1:
        raise RuntimeError("no .control block found in %s" % DECK)
    body, n = re.subn(r"^VBGR\s+VBGR\s+0\s+\S+\s*$",
                      "VBGR VBGR 0 %.4f" % vbgr, body, count=1, flags=re.M)
    if n != 1:
        raise RuntimeError("VBGR source card not found in %s" % DECK)
    return body


def run(vbgr):
    """Return (v_gs, f_res, re_zdiff) at the resonance of this bias point."""
    name = SCRATCH + ".spice"
    open(os.path.join(SIMS, name), "w").write(deck_for(vbgr))
    r = subprocess.run(["ngspice", "-b", name], cwd=SIMS,
                       capture_output=True, text=True)
    log = r.stdout + r.stderr

    m = re.search(r"^\s*v\(vgs\)\s*=\s*([-\d.eE+]+)", log, re.M | re.I)
    vgs = float(m.group(1)) if m else float("nan")

    path = os.path.join(SIMS, SCRATCH + ".txt")
    if not os.path.isfile(path):
        raise RuntimeError("no AC output at VBGR=%.2f\n%s" % (vbgr, log[-2000:]))
    # wrdata emits an x-column per vector: freq, zr, freq, zi
    d = np.loadtxt(path)
    f, zr, zi = d[:, 0], d[:, 1], d[:, 3]
    # The deck writes zd = v(OUTn) - v(OUTp), which IS Z_diff: `Iac OUTp OUTn`
    # drives current from OUTp to OUTn inside the source, so externally the
    # network is fed at OUTn. See the deck header.

    s = np.flatnonzero(np.sign(zi[:-1]) != np.sign(zi[1:]))
    if s.size == 0:
        raise RuntimeError("Im Z_diff never crosses zero at VBGR=%.2f" % vbgr)
    i = s[np.argmax(np.abs(zr[s]))]          # the tank resonance, not a stub
    w = zi[i] / (zi[i] - zi[i + 1])
    return vgs, f[i] + w * (f[i + 1] - f[i]), zr[i] + w * (zr[i + 1] - zr[i])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", action="store_true",
                    help="diff against the archived startup_margin.csv")
    a = ap.parse_args()

    archived = None
    if a.compare and os.path.isfile(CSV_OUT):
        archived = {r["VBGR_V"]: r for r in csv.DictReader(
            l for l in open(CSV_OUT) if not l.startswith("*"))}

    print("  measuring G_tank at VBGR = VDD = %.2f V (core starved)" % VDD)
    _, f_tank, rz_tank = run(VDD)
    g_tank = 1.0 / rz_tank
    print("  G_tank = %.6g S  (R_tank = %.1f ohm, f_res = %.4f GHz)\n"
          % (g_tank, rz_tank, f_tank / 1e9))

    rows = []
    for vb in BIASES:
        vgs, fres, rz = run(vb)
        yd = 1.0 / rz
        rows.append(dict(VBGR_V="%.2f" % vb, V_Vgs_V="%.4f" % vgs,
                         f_res_Hz="%.6g" % fres, ReZdiff_ohm="%.1f" % rz,
                         ReYdiff_S="%.6g" % yd,
                         gm_over_gcrit="%.3f" % (1.0 - yd / g_tank),
                         startup="yes" if rz < 0 else "no"))
        line = ("    VBGR %.2f  Vgs %.4f  f_res %.4f GHz  ReZ %10.1f  "
                "gm/gcrit %6.3f  %s"
                % (vb, vgs, fres / 1e9, rz, 1.0 - yd / g_tank,
                   "START" if rz < 0 else "dies"))
        if archived and "%.2f" % vb in archived:
            old = archived["%.2f" % vb]
            line += "   (was ReZ %s, gm/gcrit %s)" % (old["ReZdiff_ohm"],
                                                      old["gm_over_gcrit"])
        print(line)

    hdr = ["VBGR_V", "V_Vgs_V", "f_res_Hz", "ReZdiff_ohm", "ReYdiff_S",
           "gm_over_gcrit", "startup"]
    with open(CSV_OUT, "w", newline="\n") as fh:
        fh.write("* LC_VCO start-up margin vs tail bias. Generated by\n"
                 "* analysis/startup/sweep_startup.py from "
                 "simulations/LC_VCO_startup_tb.spice.\n"
                 "* G_tank = %.6g S, measured at VBGR = VDD = %.2f V "
                 "(R_tank = %.1f ohm).\n" % (g_tank, VDD, rz_tank))
        w = csv.DictWriter(fh, fieldnames=hdr)
        w.writeheader()
        w.writerows(rows)

    last = max((i for i, r in enumerate(rows) if r["startup"] == "yes"),
               default=None)
    print("\n  wrote %s" % os.path.relpath(CSV_OUT, ROOT))
    if last is not None:
        print("  start-up holds up to VBGR = %s V; fails from %s V"
              % (rows[last]["VBGR_V"],
                 rows[last + 1]["VBGR_V"] if last + 1 < len(rows) else "(none)"))

    for ext in (".spice", ".txt"):
        p = os.path.join(SIMS, SCRATCH + ext)
        if os.path.isfile(p):
            os.remove(p)


if __name__ == "__main__":
    sys.exit(main())

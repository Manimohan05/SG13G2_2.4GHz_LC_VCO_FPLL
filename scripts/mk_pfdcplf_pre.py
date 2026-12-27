#!/usr/bin/env python3
"""Compose a pre-layout PFD_CP_LF that matches the extracted layout.

Why this exists.  pex/PFD_CP_LF__PFD_CP_LF was extracted from
gds/blocks/PFD_CP_LF.gds, which carries the PRE-REVISION third-order loop
filter.  simulations/LC_VCO_FPLL_tb.spice today carries the REVISED
fifth-order filter.  Comparing the two directly would change the filter and
the parasitics in one step - exactly the confound that produced the
"matching is worth 10 dB" claim that had to be retracted
(analysis/loop/RESULTS.md section 3).

So the pre-layout side is taken from git, at the last commit whose netlist
still matched the layout:

    9de86e7  2026-09-26  sim: integrated PLL testbenches

At that commit all three blocks agree with gds/blocks/PFD_CP_LF.gds:
  PHASE_FREQ_DET  byte-identical to today's
  CHARGE_PUMP     as-fabricated, M9 163.6u/ng20 and M5 40.7u/ng5
  LOOP_FILTER     pre-revision, C2 m=4, C1 m=16, R1 = R2 = 407.2 um

The script re-checks every one of those before writing, against
spice/PFD_CP_LF.spice, which is the LVS netlist the layout is verified
against.  If a check fails it writes nothing.

    python3 scripts/mk_pfdcplf_pre.py            # write
    python3 scripts/mk_pfdcplf_pre.py --check    # verify, write nothing

Run from the repository root.
"""
import argparse
import os
import re
import subprocess
import sys

COMMIT = "9de86e7"
SRC = "simulations/LC_VCO_FPLL_tb.spice"
OUT = "simulations/PFD_CP_LF_pre.spice"
LVS = "spice/PFD_CP_LF.spice"

CELLS = ["PHASE_FREQ_DET", "CHARGE_PUMP", "LOOP_FILTER"]

PORTS = {
    "PHASE_FREQ_DET": "FREF UP VDD GND FDIV DN".split(),
    "CHARGE_PUMP": "UP VDD VCP VBGR GND DN SUB!".split(),
    "LOOP_FILTER": "OUT IN GND SUB!".split(),
}

# device -> (regex on the historical sim netlist, regex on the LVS netlist)
GUARDS = [
    ("CHARGE_PUMP M9", r"XM9\s+VCP\s+Vbp\s+net3\s+NW\s+sg13_lv_pmos\s+w=163\.6u\s+l=2u\s+ng=20",
                       r"MM9\s+VCP\s+Vbp\s+net3\s+NW\s+sg13_lv_pmos\s+w=163\.6u\s+l=2u\s+ng=20"),
    ("CHARGE_PUMP M5", r"XM5\s+VCP\s+Vbn\s+net4\s+SUB!\s+sg13_lv_nmos\s+w=40\.7u\s+l=2u\s+ng=5",
                       r"MM5\s+VCP\s+Vbn\s+net4\s+SUB!\s+sg13_lv_nmos\s+w=40\.7u\s+l=2u\s+ng=5"),
    ("LOOP_FILTER C2", r"XC2\s+OUT\s+GND\s+cap_cmim\s+w=18\.63e-6\s+l=18\.63e-6\s+m=4",
                       r"CC2\s+OUT\s+GND\s+cap_cmim\s+w=18\.63e-6\s+l=18\.63e-6\s+m=4"),
    ("LOOP_FILTER C1", r"XC1\s+net1\s+GND\s+cap_cmim\s+w=48\.34e-6\s+l=48\.34e-6\s+m=16",
                       r"CC1\s+net1\s+GND\s+cap_cmim\s+w=48\.34e-6\s+l=48\.34e-6\s+m=16"),
    ("LOOP_FILTER R2", r"XR2\s+OUT\s+IN\s+SUB!\s+rppd\s+w=2e-6\s+l=407\.2e-6",
                       r"RR2\s+OUT\s+IN\s+52\.81k"),
    ("LOOP_FILTER R1", r"XR1\s+net1\s+IN\s+SUB!\s+rppd\s+w=2e-6\s+l=407\.2e-6",
                       r"RR1\s+net1\s+IN\s+52\.81k"),
]

# wiring, copied from spice/PFD_CP_LF.spice
WIRING = """.subckt PFD_CP_LF_PRE CLK_IN VCTRL VDD VSS CLK_FB VBGR
x1 CLK_IN UP VDD VSS CLK_FB DN PHASE_FREQ_DET
x2 UP VDD VCP VBGR VSS DN VSS CHARGE_PUMP
x3 VCTRL VCP VSS VSS LOOP_FILTER
.ends
"""


def blob():
    try:
        return subprocess.run(["git", "show", "%s:%s" % (COMMIT, SRC)],
                              capture_output=True, check=True,
                              text=True, errors="replace").stdout
    except subprocess.CalledProcessError as exc:
        sys.exit("cannot read %s:%s - %s" % (COMMIT, SRC, exc.stderr.strip()))


def subckt(text, cell):
    """Return the .subckt..ends block for `cell`, port order checked."""
    out, keep = [], False
    for line in text.splitlines():
        if line.startswith(".subckt " + cell + " "):
            got = line.split()[2:]
            if got != PORTS[cell]:
                sys.exit("%s port order changed at %s\n  got:      %s\n  expected: %s"
                         % (cell, COMMIT, " ".join(got), " ".join(PORTS[cell])))
            keep = True
        if keep:
            out.append(line)
            if line.strip().lower().startswith(".ends"):
                break
    if not out:
        sys.exit("%s not found in %s:%s" % (cell, COMMIT, SRC))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="verify only; write nothing")
    a = ap.parse_args()

    if not os.path.exists(LVS):
        sys.exit("run from the repository root (missing %s)" % LVS)

    hist = blob()
    lvs = open(LVS, encoding="utf-8", errors="replace").read()

    bad = 0
    for name, rx_hist, rx_lvs in GUARDS:
        a_ok = re.search(rx_hist, hist) is not None
        b_ok = re.search(rx_lvs, lvs) is not None
        status = "ok" if (a_ok and b_ok) else "FAIL"
        if not (a_ok and b_ok):
            bad += 1
        print("  %-18s %s%s%s" % (name, status,
                                  "" if a_ok else "  (not in %s)" % COMMIT,
                                  "" if b_ok else "  (not in %s)" % LVS))
    if bad:
        sys.exit("\n%d guard(s) failed - the historical netlist no longer "
                 "matches the layout; nothing written" % bad)

    blocks = [subckt(hist, c) for c in CELLS]

    head = (
        "* Pre-layout PFD_CP_LF matching gds/blocks/PFD_CP_LF.gds.\n"
        "*\n"
        "* GENERATED by scripts/mk_pfdcplf_pre.py - do not hand-edit.\n"
        "*\n"
        "* The three blocks below are taken verbatim from\n"
        "*   %s:%s\n"
        "* which is the last netlist whose loop filter still matches the\n"
        "* extracted layout.  Today's integrated netlist carries the revised\n"
        "* fifth-order filter, so using it here would change the filter and the\n"
        "* parasitics in one step.\n"
        "*\n"
        "* Verified against %s on generation:\n"
        "*   CHARGE_PUMP as-fabricated, M9 163.6u/ng20 and M5 40.7u/ng5\n"
        "*   LOOP_FILTER pre-revision, C2 m=4, C1 m=16, R1 = R2 = 407.2 um\n"
        "*   PHASE_FREQ_DET byte-identical to today's\n"
        "*\n"
        "* Wiring copied from %s.\n"
        "**************************************\n\n" % (COMMIT, SRC, LVS, LVS))

    text = head + "\n".join(blocks) + "\n" + WIRING

    if a.check:
        if os.path.exists(OUT):
            cur = open(OUT, encoding="utf-8", errors="replace").read()
            print("\n%s: %s" % (OUT, "MATCHES" if cur == text else "DIFFERS"))
        else:
            print("\n%s: absent" % OUT)
        return

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("\nwrote %s  (%d lines)" % (OUT, text.count("\n")))


if __name__ == "__main__":
    main()

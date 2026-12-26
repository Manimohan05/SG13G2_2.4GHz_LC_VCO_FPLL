#!/usr/bin/env python3
"""Turn a Magic-extracted LC_VCO_NOIND netlist into one ngspice can simulate.

Magic writes the varactors as `N` device lines:

    N16 OUTn VCTRL sg13_hv_svaricap l=0.8u w=68.47u

ngspice cannot bind an `N` device to `sg13_hv_svaricap`, because the PDK ships
that as a *subcircuit*. The four N-lines (two varactors, each split across two
extracted shapes) are therefore dropped and replaced by two `X` instances
carrying the schematic's own geometry.

This transform used to exist only as the committed `.pex_sim.spice` file, with
no record of how it was made. This script is that record.

    python3 scripts/make_pex_sim.py \\
        --src pex/LC_VCO_NOIND__LC_VCO_NOIND/magic_RC/LC_VCO_NOIND.pex.spice \\
        --out pex/LC_VCO_NOIND__LC_VCO_NOIND/magic_RC/LC_VCO_NOIND.pex_sim.spice

Run from the repository root. --check compares against an existing file
instead of writing, which is how the transform was validated against the
netlist committed on 2026-12-01.
"""
import argparse
import os
import re
import sys

HEADER = ("* Simulation copy of LC_VCO_NOIND.pex.spice: the four N-lines "
          "(sg13_hv_svaricap) are replaced by two Xvar instances "
          "(G1 W G2 bn) so ngspice can bind the PDK subcircuit.\n")

VARACTORS = [
    "Xvar1 OUTp VCTRL OUTn GND sg13_hv_svaricap w=9.7814u l=0.8u Nx=7\n",
    "Xvar2 OUTp VCTRL OUTn GND sg13_hv_svaricap w=9.7814u l=0.8u Nx=7\n",
]

N_LINE = re.compile(r"^N\d+\s+\S+\s+\S+\s+sg13_hv_svaricap\b", re.I)


def transform(text):
    out, dropped = [], 0
    for line in text.splitlines(keepends=True):
        if N_LINE.match(line):
            dropped += 1
            continue
        out.append(line)
    # insert the X instances just before the final .ends
    for i in range(len(out) - 1, -1, -1):
        if out[i].strip().lower().startswith(".ends"):
            out[i:i] = VARACTORS
            break
    else:
        return None, dropped, "no .ends found"
    return HEADER + "".join(out), dropped, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out")
    ap.add_argument("--check", help="compare with this file instead of writing")
    a = ap.parse_args()

    text = open(a.src, encoding="utf-8", errors="replace").read()
    new, dropped, err = transform(text)
    if err:
        sys.exit("ERROR: " + err)
    print("dropped %d sg13_hv_svaricap N-lines, inserted %d Xvar instances"
          % (dropped, len(VARACTORS)))
    if dropped != 4:
        print("WARNING: expected 4 N-lines, found %d - check the source" % dropped)

    if a.check:
        ref = open(a.check, encoding="utf-8", errors="replace").read()
        if ref == new:
            print("MATCHES %s exactly" % a.check)
        else:
            rl, nl = ref.splitlines(), new.splitlines()
            print("DIFFERS from %s: %d vs %d lines" % (a.check, len(rl), len(nl)))
            shown = 0
            for i, (x, y) in enumerate(zip(rl, nl)):
                if x != y:
                    print("  line %d\n    ref: %s\n    new: %s" % (i + 1, x, y))
                    shown += 1
                    if shown >= 5:
                        break
        return

    if not a.out:
        sys.exit("give --out or --check")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(new)
    print("wrote %s (%d bytes)" % (a.out, os.path.getsize(a.out)))


if __name__ == "__main__":
    main()

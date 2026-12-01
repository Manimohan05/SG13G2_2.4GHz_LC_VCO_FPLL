#!/usr/bin/env python3
"""Install Magic-extracted netlists into pex/ with the interface the testbenches expect.

Magic writes the subcircuit ports in its own order and without the _PEX suffix
the post-layout testbenches instantiate.  Re-ordering a .subckt port list is
safe - the body refers to nets by name, so only the header and the matching
instantiation line care - and that is what this does.

For each block: rename <CELL> to <CELL>_PEX where the archived netlist used
that name, put the ports in the archived order so the existing testbench X
line still matches, and append any port the archived netlist did not have
(LOOP_FILTER gains SUB, which the earlier extraction could not produce).

    python3 simulations/install_pex.py --src /tmp/magicpex --dry-run
    python3 simulations/install_pex.py --src /tmp/magicpex

Run from the repo root.  --dry-run reports without writing.
"""
import argparse
import os
import re
import sys

# block -> (gds stem, cell, pex dir, published subckt name, archived port order)
BLOCKS = {
    "BANDGAP_REF":    ("BANDGAP_REF",    "BANDGAP_REF__BANDGAP_REF",
                       "BANDGAP_REF_PEX",    ["VDD", "GND", "VBGR"]),
    "CHARGE_PUMP":    ("CHARGE_PUMP_V2", "CHARGE_PUMP_V2__CHARGE_PUMP",
                       "CHARGE_PUMP_PEX",    ["UP", "VDD", "VCP", "VBGR", "GND", "DN"]),
    "DSM_N_FREQ_DIV": ("DSM_N_FREQ_DIV", "DSM_N_FREQ_DIV__DSM_N_FREQ_DIV",
                       "DSM_N_FREQ_DIV_PEX", ["freq_in", "rst", "sclk", "sdata",
                                              "en", "freq_out", "VDD", "GND"]),
    "LC_VCO_NOIND":   ("LC_VCO_NOIND",   "LC_VCO_NOIND__LC_VCO_NOIND",
                       "LC_VCO_NOIND",       ["OUTp", "OUTn", "FOUT", "VCTRL",
                                              "VBGR", "GND", "VDD"]),
    "LOOP_FILTER":    ("LOOP_FILTER",    "LOOP_FILTER__LOOP_FILTER",
                       "LOOP_FILTER_PEX",    ["OUT", "IN", "GND"]),
    "PHASE_FREQ_DET": ("PHASE_FREQ_DET", "PHASE_FREQ_DET__PHASE_FREQ_DET",
                       "PHASE_FREQ_DET_PEX", ["FREF", "UP", "VDD", "VSS", "FDIV", "DN"]),
    "PFD_CP_LF":      ("PFD_CP_LF",      "PFD_CP_LF__PFD_CP_LF",
                       "PFD_CP_LF_PEX",      ["VCTRL", "VBGR", "CLK_IN", "CLK_FB",
                                              "VDD", "VSS"]),
}


def reorder(text, newname, wanted):
    """Rewrite the .subckt header: rename, and order ports as `wanted` first."""
    m = re.search(r"^\.subckt\s+(\S+)\s+(.*)$", text, re.M | re.I)
    if not m:
        return None, None, None
    have = m.group(2).split()
    # Magic drops the trailing '!' from global names such as SUB!
    norm = {p.rstrip("!"): p for p in have}
    ordered, missing = [], []
    for w in wanted:
        key = w.rstrip("!")
        if key in norm:
            ordered.append(norm.pop(key))
        else:
            missing.append(w)
    extra = sorted(norm.values())
    ordered += extra
    header = ".subckt %s %s" % (newname, " ".join(ordered))
    return text[:m.start()] + header + text[m.end():], ordered, (missing, extra)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/tmp/magicpex")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    for cell, (stem, pexdir, newname, wanted) in sorted(BLOCKS.items()):
        src = os.path.join(a.src, stem, "%s.pex.spice" % cell)
        if not os.path.exists(src):
            print("  %-16s SOURCE MISSING  %s" % (cell, src))
            continue
        text = open(src, encoding="utf-8", errors="replace").read()
        out, ordered, note = reorder(text, newname, wanted)
        if out is None:
            print("  %-16s no .subckt header" % cell)
            continue
        missing, extra = note
        dst = os.path.join("pex", pexdir, "magic_RC", "%s.pex.spice" % cell)
        flag = ""
        if missing:
            flag += "  MISSING:" + ",".join(missing)
        if extra:
            flag += "  EXTRA:" + ",".join(extra)
        print("  %-16s -> %-22s %s%s" % (cell, newname, " ".join(ordered), flag))
        if not a.dry_run:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write(out)
            print("        wrote %s  (%.1f MB)" % (dst, os.path.getsize(dst) / 1e6))


if __name__ == "__main__":
    main()

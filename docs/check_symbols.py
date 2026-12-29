#!/usr/bin/env python3
"""Check that every symbol an Xschem schematic instantiates can be resolved.

A symbol Xschem cannot find is not an error it refuses to open on: it draws a
placeholder box with the pin stubs and carries on, so the schematic still
exports to PNG and the missing device is easy to miss in the picture. This
resolves every `C {...sym}` reference against the same library path xschemrc
builds, and reports the ones that would come out as placeholders.

    python3 docs/check_symbols.py                  # every schematic
    python3 docs/check_symbols.py a.sch b.sch      # just these

Exit status is 1 if anything is missing, so it can gate an export.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"),
                   os.environ.get("PDK", "ihp-sg13g2"))

# The same list xschemrc appends to XSCHEM_LIBRARY_PATH, in the same order.
LIB = [ROOT,
       os.path.join(ROOT, "xschem", "lc-vco"),
       os.path.join(ROOT, "xschem", "phase-freq-detector"),
       os.path.join(ROOT, "xschem", "top-pll"),
       os.path.join(ROOT, "xschem", "charge-pump"),
       os.path.join(ROOT, "xschem", "current_source"),
       os.path.join(ROOT, "xschem", "dsm", "xschem"),
       os.path.join(ROOT, "xschem", "freq_divider", "xschem"),
       os.path.join(PDK, "libs.tech", "xschem"),
       os.path.join(PDK, "libs.tech", "xschem", "sg13g2_stdcells")]

# Xschem's own device library, wherever this install keeps it.
for base in ("/foss/tools/xschem/share/xschem/xschem_library",
             "/usr/local/share/xschem/xschem_library",
             "/usr/share/xschem/xschem_library"):
    if os.path.isdir(base):
        LIB.append(base)
        for sub in sorted(os.listdir(base)):
            if os.path.isdir(os.path.join(base, sub)):
                LIB.append(os.path.join(base, sub))
        break

SKIP = re.compile(r"_PEX|_LVS|v1_original/|sg13g2_stdcells/|pdk_custom_SYM/")


def schematics():
    out = subprocess.run(["git", "ls-files", "xschem/*.sch"],
                         cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [s for s in out if not SKIP.search(s)]


def missing(sch):
    """Symbols this schematic references that no library directory provides."""
    path = sch if os.path.isabs(sch) else os.path.join(ROOT, sch)
    txt = open(path, encoding="utf-8", errors="replace").read()
    syms = re.findall(r"^C \{([^}]+?\.sym)\}", txt, re.M)
    here = os.path.dirname(path)
    out = []
    for sym in sorted(set(syms)):
        if any(os.path.isfile(os.path.join(b, sym)) for b in [here] + LIB):
            continue
        out.append(sym)
    return out


def main(argv):
    targets = argv[1:] or schematics()
    bad = 0
    for sch in sorted(targets):
        miss = missing(sch)
        if miss:
            bad += 1
            print("  MISSING SYMBOLS  %s" % sch)
            for sym in miss:
                print("      %s" % sym)
    print("  %d schematics checked, %d with missing symbols"
          % (len(targets), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

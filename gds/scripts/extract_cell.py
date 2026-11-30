#!/usr/bin/env python3
"""Copy one cell out of a GDS into a GDS of its own, with its hierarchy.

Used to DRC or LVS a single cell in isolation, and in particular to run a
CONTROL check: take a cell that is known to pass as part of a larger layout,
check it standalone, and see which rules fire purely because it is standalone.
Density and fill rules (GFil, AFil, Mx.j, TMx.c) fire for any small isolated
block, so without that control a new cell's DRC report cannot be read.

    python3 gds/scripts/extract_cell.py gds/blocks/LOOP_FILTER.gds 'rppd$1' /tmp/ref.gds

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import sys

import pya


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gds")
    ap.add_argument("cell")
    ap.add_argument("out")
    ap.add_argument("--rename", help="name the copy this instead")
    a = ap.parse_args()

    src = pya.Layout()
    src.read(a.gds)
    c = src.cell(a.cell)
    if c is None:
        sys.exit("no cell %r in %s" % (a.cell, a.gds))

    dst = pya.Layout()
    dst.dbu = src.dbu
    top = dst.create_cell(a.rename or a.cell)
    top.copy_tree(c)

    dst.write(a.out)
    print("  %s -> %s   cell %r   bbox %s"
          % (a.gds, a.out, top.name, top.dbbox()))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Dump every shape of one cell in a GDS, layer by layer, as plain text.

This exists so a hand-drawn cell can be read exactly rather than eyeballed in
KLayout's GUI.  It is the first step in parameterising a proven cell: dump it,
work out how it is built, write a generator, then diff the generator's output
against this dump to prove the generator reproduces the original.

    python3 gds/scripts/dump_cell.py gds/blocks/LOOP_FILTER.gds 'rppd$1'
    python3 gds/scripts/dump_cell.py gds/blocks/LOOP_FILTER.gds 'rppd$1' --layer 5/0

Run inside the container (needs KLayout's pya module), from the repo root.
"""
import argparse
import sys

import pya


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gds")
    ap.add_argument("cell")
    ap.add_argument("--layer", help="restrict to one layer, as 'layer/datatype'")
    ap.add_argument("--xrange", help="restrict to shapes inside x0:x1, in um")
    a = ap.parse_args()

    ly = pya.Layout()
    ly.read(a.gds)
    c = ly.cell(a.cell)
    if c is None:
        sys.exit("no cell %r in %s; cells: %s"
                 % (a.cell, a.gds, [x.name for x in ly.each_cell()]))

    x0 = x1 = None
    if a.xrange:
        x0, x1 = (float(v) for v in a.xrange.split(":"))

    print("# cell %s   bbox %s   dbu %g" % (c.name, c.dbbox(), ly.dbu))
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        tag = "%d/%d" % (info.layer, info.datatype)
        if a.layer and tag != a.layer:
            continue
        shapes = list(c.shapes(li).each())
        if not shapes:
            continue
        rows = []
        for s in shapes:
            if s.is_box():
                b = s.dbox
                if x0 is not None and not (b.left >= x0 and b.right <= x1):
                    continue
                rows.append("BOX  %9.3f %9.3f %9.3f %9.3f" % (b.left, b.bottom, b.right, b.top))
            elif s.is_polygon():
                b = s.dbbox()
                if x0 is not None and not (b.left >= x0 and b.right <= x1):
                    continue
                pts = " ".join("%.3f,%.3f" % (p.x * ly.dbu, p.y * ly.dbu)
                               for p in s.polygon.each_point_hull())
                rows.append("POLY %s" % pts)
            elif s.is_text():
                t = s.text
                if x0 is not None and not (x0 <= t.x * ly.dbu <= x1):
                    continue
                rows.append("TEXT %r at %.3f %.3f" % (t.string, t.x * ly.dbu, t.y * ly.dbu))
            elif s.is_path():
                b = s.dbbox()
                if x0 is not None and not (b.left >= x0 and b.right <= x1):
                    continue
                rows.append("PATH %9.3f %9.3f %9.3f %9.3f" % (b.left, b.bottom, b.right, b.top))
        if not rows:
            continue
        print("LAYER %s   n=%d" % (tag, len(rows)))
        for r in sorted(rows):
            print("  " + r)


if __name__ == "__main__":
    main()

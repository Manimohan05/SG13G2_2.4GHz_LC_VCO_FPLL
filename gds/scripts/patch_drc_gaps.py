#!/usr/bin/env python3
"""Close the sub-nanometre metal gaps the SG13G2 deck reports as Mx.b / M5.f.

Why these exist
---------------
The loop-filter ground network is drawn as one rail per capacitor column.
Where the column pitch is irregular - the bank has two off-pitch gaps, 52.66
and 53.845 um against a nominal 52.01 - the per-column rails do not quite
meet, leaving slivers of 0.005 to 0.120 um.  The deck reports each as a
minimum-spacing violation even though both sides are the same net (GND).

The capacitor bottom plates show the same thing against the rail: the plates
end at y=115.680 and the rail starts at y=115.695, a 0.015 um gap, repeated
once per column.

Closing the gap is the right fix, not moving the shapes apart: the two sides
ARE the same net, and bridging them also improves the ground connection.

How this works
--------------
It reads a KLayout DRC results database, takes the violation markers for the
rules listed in RULE_LAYER, and inserts a patch box over each marker grown by
GROW on every side so the two sides overlap.

It deliberately does NOT patch TM1.b, for two separate reasons:

  * One marker (top cell, x 138..158, y 60.3..61.5) sits between net2 and OUT.
    Bridging it would short the filter output to the internal node; it needs
    the geometry moved apart, which is a design decision, not a patch.
  * The other two are reported inside via_stack$3 and via_stack$4 in those
    cells' LOCAL coordinates.  A top-cell patch at those numbers lands
    somewhere else entirely - fixing them means editing the via_stack cells.

    python3 gds/scripts/patch_drc_gaps.py \
        --in gds/blocks/LOOP_FILTER.gds \
        --lyrdb /tmp/drcQ/LOOP_FILTER_LOOP_FILTER_full.lyrdb \
        --out /tmp/LF_patched.gds

Always re-run LVS afterwards: if a patch ever bridged two different nets, LVS
is what catches it.

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import collections
import re
import sys

import pya

# Only same-net ground metal.  TM1.b is excluded on purpose - see the docstring.
RULE_LAYER = {
    "M1.b": (8, 0),
    "M2.b": (10, 0),
    "M3.b": (30, 0),
    "M4.b": (50, 0),
    "M5.b": (67, 0),
    "M5.f": (67, 0),
}

# A patch must be at least minimum-width on its own, or it trades a spacing
# violation for a width one (Mx.a).  The markers are as thin as 0.005 um, so
# grow generously: 0.005 + 2*0.200 = 0.405 um, comfortably over every Mx.a
# minimum in this deck.
GROW = 0.200


# The deck also runs an off-grid check; snap every patch edge to the 5 nm grid.
GRID = 0.005


def snap(v):
    return round(round(v / GRID) * GRID, 3)


def markers(path):
    """Yield (rule, x0, y0, x1, y1) for every violation in the database."""
    text = open(path, encoding="utf-8", errors="replace").read()
    for item in re.findall(r"<item>(.*?)</item>", text, re.S):
        cat = re.search(r"<category>([^<]*)</category>", item)
        if not cat:
            continue
        rule = cat.group(1).strip().strip("'")
        pts = re.findall(r"([-0-9.]+),([-0-9.]+)", item)
        if not pts:
            continue
        xs = [float(a) for a, _ in pts]
        ys = [float(b) for _, b in pts]
        yield rule, min(xs), min(ys), max(xs), max(ys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", default="gds/blocks/LOOP_FILTER.gds")
    ap.add_argument("--lyrdb", required=True)
    ap.add_argument("--out", default="/tmp/LF_patched.gds")
    ap.add_argument("--cell", default="LOOP_FILTER")
    ap.add_argument("--grow", type=float, default=GROW)
    a = ap.parse_args()

    ly = pya.Layout()
    ly.read(a.src)
    cell = ly.cell(a.cell)
    if cell is None:
        sys.exit("no cell %r in %s" % (a.cell, a.src))

    counts = collections.Counter()
    skipped = collections.Counter()
    for rule, x0, y0, x1, y1 in markers(a.lyrdb):
        if rule not in RULE_LAYER:
            skipped[rule] += 1
            continue
        lnum, dt = RULE_LAYER[rule]
        cell.shapes(ly.layer(lnum, dt)).insert(
            pya.DBox(snap(x0 - a.grow), snap(y0 - a.grow),
                     snap(x1 + a.grow), snap(y1 + a.grow)))
        counts[rule] += 1


    print("  patched (grown %.3f um on each side):" % a.grow)
    for rule in sorted(counts):
        if rule in RULE_LAYER:
            lnum, dt = RULE_LAYER[rule]
            print("     %-6s -> %3d/%-2d   %d patch(es)" % (rule, lnum, dt, counts[rule]))
        else:
            print("     %-28s %d patch(es)" % (rule, counts[rule]))
    if skipped:
        print()
        print("  left alone:")
        for rule in sorted(skipped):
            print("     %-6s %d" % (rule, skipped[rule]))

    ly.write(a.out)
    print()
    print("  wrote %s" % a.out)


if __name__ == "__main__":
    main()

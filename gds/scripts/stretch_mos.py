#!/usr/bin/env python3
"""Add or remove fingers in a hand-drawn SG13G2 MOS cell, by whole periods.

Why this exists
---------------
The November charge-pump revision changed two device widths.  The devices are
hand-drawn interdigitated arrays, so the width is set by the finger count
times the finger width - there is no PCell to re-parameterise.

For MM9 the revision is purely a finger count: the golden netlist asks for
w=179.96u with ng=22, and 179.96/22 = 8.18 um, which is exactly the finger
width already drawn.

That makes the stretch necessary but NOT sufficient, and an earlier version of
this note claiming "nothing else" was wrong.  Two things defeat a scripted MM9
fix, both verified 2026-12-18:

  * Cell `pmos$2` is instantiated twice - `$15` is MM9, `$16` is MM11, which is
    correctly ng=20.  Stretching the cell changes both devices.  Duplicate it
    first and re-point only the MM9 instance.

  * The source/drain rails are connected by *top-level* Metal1 aligned to the
    array's present edges.  There is only 0.94 um of room above (guard-ring
    Activ) and 17.5 um below, so the array has to grow downward - and shifting
    it down leaves that routing behind.  Doing exactly that took CHARGE_PUMP_V2
    from one LVS issue to thirteen, including a GND|VCP short, and the periodic
    copy also produced a malformed L=1.828u device.

  So: this script can open the gap, but the connecting metal has to be extended
  by hand in KLayout afterwards.  Budget interactive time, not a one-liner.

How it works
------------
The array is strictly periodic along x with pitch PITCH.  To insert N periods
without disturbing the ends (which carry end-specific diffusion and dummy
poly), every shape is classified against a cut line placed on a period
boundary in the middle of the array:

    right <= cut            left alone
    left  >= cut            shifted right by N*PITCH
    spans the cut           right edge stretched by N*PITCH

That opens a gap of exactly N periods at the cut.  The gap is then filled by
copying the N periods immediately left of the cut and shifting them right by
N*PITCH, which reproduces the interior pattern exactly.

Removing periods is the same operation with a negative count, which deletes
the shapes that fall inside the collapsed span.

    python3 gds/scripts/stretch_mos.py --in gds/blocks/CHARGE_PUMP_V2.gds \
        --cell pmos --periods 2 --pitch 2.38 --out /tmp/CP.gds

Always re-run LVS and DRC afterwards: this edits device geometry, so it
changes W, the source/drain areas and perimeters, and the cell outline.

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import sys

import pya


def period_origin(cell, ly, pitch, axis="x", layer=(5, 0)):
    """Coordinate of the first periodic feature, so the cut lands on a boundary."""
    vals = sorted((s.dbox.left if axis == "x" else s.dbox.bottom)
                  for s in cell.shapes(ly.layer(*layer)).each() if s.is_box())
    if not vals:
        sys.exit("no shapes on layer %r to establish the period" % (layer,))
    return vals[0]


def lo_hi(b, axis):
    return (b.left, b.right) if axis == "x" else (b.bottom, b.top)


def rebuild(b, axis, dlo, dhi):
    """A copy of box b with its low/high edge on `axis` moved by dlo/dhi."""
    if axis == "x":
        return pya.DBox(b.left + dlo, b.bottom, b.right + dhi, b.top)
    return pya.DBox(b.left, b.bottom + dlo, b.right, b.top + dhi)


def stretch(ly, cell, pitch, periods, cut, axis="x"):
    delta = periods * pitch
    moved = stretched = copied = removed = 0

    for li in ly.layer_indexes():
        shapes = cell.shapes(li)
        originals = [s.dbox for s in shapes.each() if s.is_box()]
        texts = [(s.text.string, s.text.x * ly.dbu, s.text.y * ly.dbu)
                 for s in shapes.each() if s.is_text()]
        shapes.clear()

        for b in originals:
            blo, bhi = lo_hi(b, axis)
            if bhi <= cut + 1e-9:
                shapes.insert(rebuild(b, axis, 0.0, 0.0))
            elif blo >= cut - 1e-9:
                if delta < 0 and blo < cut - delta - 1e-9:
                    removed += 1          # falls inside the collapsed span
                    continue
                shapes.insert(rebuild(b, axis, delta, delta))
                moved += 1
            else:
                shapes.insert(rebuild(b, axis, 0.0, delta))
                stretched += 1

        # fill the opened gap by repeating the periods just below the cut
        if delta > 0:
            for b in originals:
                blo, bhi = lo_hi(b, axis)
                if cut - delta - 1e-9 <= blo and bhi <= cut + 1e-9:
                    shapes.insert(rebuild(b, axis, delta, delta))
                    copied += 1

        for s, x, y in texts:
            v = x if axis == "x" else y
            d = delta if v >= cut else 0.0
            shapes.insert(pya.DText(s, x + (d if axis == "x" else 0.0),
                                    y + (d if axis == "y" else 0.0)))

    return moved, stretched, copied, removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cell", required=True)
    ap.add_argument("--pitch", type=float, required=True)
    ap.add_argument("--periods", type=int, required=True,
                    help="periods to insert (negative removes)")
    ap.add_argument("--cut-period", type=int, default=10,
                    help="which period boundary to cut at")
    ap.add_argument("--axis", choices=("x", "y"), default="x",
                    help="array direction (x) or finger-width direction (y)")
    a = ap.parse_args()

    ly = pya.Layout()
    ly.read(a.src)
    cell = ly.cell(a.cell)
    if cell is None:
        sys.exit("no cell %r in %s" % (a.cell, a.src))

    before = cell.dbbox()
    x0 = period_origin(cell, ly, a.pitch, a.axis)
    cut = x0 + a.cut_period * a.pitch

    print("  cell %s" % a.cell)
    print("    bbox before %s" % before)
    print("    axis %s, period origin %.3f, pitch %.3f, cut at %.3f, %+d period(s)"
          % (a.axis, x0, a.pitch, cut, a.periods))

    m, s, c, r = stretch(ly, cell, a.pitch, a.periods, cut, a.axis)
    print("    shifted %d, stretched %d, copied %d, removed %d" % (m, s, c, r))
    print("    bbox after  %s" % cell.dbbox())

    ly.write(a.out)
    print("    wrote %s" % a.out)


if __name__ == "__main__":
    main()

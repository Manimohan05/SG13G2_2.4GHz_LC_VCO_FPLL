#!/usr/bin/env python3
"""Close the four remaining connectivity defects in the hand-drawn LOOP_FILTER.

This edits the DRAWN layout in place - it does not regenerate anything.  Each
edit is a single named shape, chosen from the LVS-extracted connectivity, so
the change set stays reviewable.

State it starts from (KLayout LVS, deep mode, strict ports):

    .SUBCKT LOOP_FILTER GND IN OUT SUB!
    R$20 IN  $54  l=740.9      R1 and R2 merged - the node between them is unnamed
    C$31 $40 GND  m=48         C1 top plate dangling - net1 does not exist
    C$81 GND GND  m=4          CP shorted to the ground ring

The four edits
--------------
1  DELETE  TopMetal1 tab   x[153.895 155.995] y[-93.160 -90.875]
       The only bridge from the CP riser (via_stack$4) to the ground ring.
       Removing it floats the CP bank off GND.

2  DELETE  Metal2 riser    x[111.920 113.560] y[-46.270 -31.240]
       Ties the M2 trunk at y=-40.3 to R1's lower terminal.  That terminal has
       to become net1, so the tie must go.

3  ADD     TopMetal1       x[107.000 112.000] y[-34.180 -31.240]
       Bridges R1's lower terminal to C1's right-hand top plate (which ends at
       x=107.295).  Creates net1.  guard_ring carries no TopMetal1, so this
       crosses it safely.

4  ADD     Metal2          x[154.230 155.660] y[-44.490 -38.780]
       Joins the CP corner stack up to the M2 trunk, putting CP on IN.

   plus the Metal3 path that ties that M2 trunk to the IN trunk
   (Metal3 x[111.110 111.920] y[-8.500 91.310], which is R1-top + R2-bottom):

5  ADD     Metal3          x[109.000 113.000] y[-41.780 -38.780]   landing pad
6  ADD     Metal3          x[109.000 110.400] y[-41.780  -4.000]   riser
7  ADD     Metal3          x[109.000 111.920] y[ -5.500  -4.000]   into the trunk
8  ADD     Via2            x[112.000 112.800] y[-41.200 -39.400]   M2 <-> M3

The riser sits at x 109.0-110.4: left of guard_ring (x>=111.155) and of R1's
lower terminal stack (x>=111.690), right of the C1 column (x<=108.125).

    python3 gds/scripts/fix_loop_filter.py --in gds/blocks/LOOP_FILTER.gds \
                                           --out /tmp/LF_fixed.gds

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import sys

import pya

TM1 = (126, 0)
M2 = (10, 0)
M1 = (8, 0)
M3 = (30, 0)
M4 = (50, 0)
M5 = (67, 0)
VIA2 = (29, 0)

# (layer, x0, y0, x1, y1, why)
DELETE = [
    # The tab is a SIX-layer stack, not one shape: every layer has to go or the
    # CP riser stays welded to the ground rail (via_stack$3) underneath it.
    (TM1, 153.895, -93.160, 155.995, -90.875, "CP riser -> ground rail, TopMetal1"),
    (M1, 154.225, -92.830, 155.665, -91.050, "CP riser -> ground rail, Metal1"),
    (M2, 154.230, -92.825, 155.660, -91.050, "CP riser -> ground rail, Metal2"),
    (M3, 154.230, -92.825, 155.660, -91.050, "CP riser -> ground rail, Metal3"),
    (M4, 154.230, -92.825, 155.660, -91.050, "CP riser -> ground rail, Metal4"),
    (M5, 154.215, -92.840, 155.675, -90.555, "CP riser -> ground rail, Metal5"),
    (M2, 111.920, -46.270, 113.560, -31.240, "M2 trunk -> R1 lower terminal"),
    # via_stack$4 (x 153.895-155.995) shorts EVERY layer, so wherever the CP
    # bottom-plate Metal5 strap runs under it the capacitor is shorted plate to
    # plate.  Clear the Metal5 out from under the riser.
    (M5, 154.215, -47.095, 155.675, -46.270, "M5 under the CP riser"),
    (M5, 152.725, -67.590, 154.215, -46.270, "M5 strap crossing the CP riser"),
    # via_stack$7 is the CP top-plate bar (x 113.470-151.690, y -46.590..-44.490)
    # and likewise shorts every layer; the bottom-plate strap runs under it.
    (M5, 132.895, -47.760, 152.725, -46.270, "M5 strap crossing the CP top bar"),
]
ADD = [
    (TM1, 107.000, -34.180, 112.000, -31.240, "R1 lower terminal -> C1 (net1)"),
    (M2, 154.230, -44.490, 155.660, -38.780, "CP corner -> M2 trunk"),
    (M3, 109.000, -41.780, 113.000, -38.780, "M3 landing on the M2 trunk"),
    (M3, 109.000, -41.780, 110.400, -4.000, "M3 riser"),
    (M3, 109.000, -5.500, 111.920, -4.000, "M3 into the IN trunk"),
    # SG13G2 vias are fixed 0.19 um squares on a 0.48 x 0.41 pitch - a single
    # large rectangle fails V2.a.  Lay a 2 x 4 array instead.
] + [
    (VIA2, 112.100 + ix * 0.480, -41.000 + iy * 0.410,
     112.290 + ix * 0.480, -40.810 + iy * 0.410, "Via2 array, M2 <-> M3")
    for ix in range(2) for iy in range(4)
] + [
    # put the bottom-plate strap back, stopping clear of the riser
]

# The Metal5 ground plane is ONE polygon covering the whole block, and a
# via_stack shorts every layer - so both CP via stacks short their top-plate
# signal into the plane through their own Metal5.  Cut the plane away from
# under them.  Only TOP-CELL Metal5 is cut; the capacitors' own bottom plates
# live inside the cmim cells and are left alone.
KEEPOUT = [
    (153.295, -91.650, 156.595, -46.000, "around via_stack$4, the CP riser"),
    (112.870, -47.190, 152.290, -43.890, "around via_stack$7, the CP top bar"),
]

TOL = 0.002  # um; the drawn shapes are on a 1 nm grid


def same_box(b, x0, y0, x1, y1):
    return (abs(b.left - x0) < TOL and abs(b.bottom - y0) < TOL
            and abs(b.right - x1) < TOL and abs(b.top - y1) < TOL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", default="gds/blocks/LOOP_FILTER.gds")
    ap.add_argument("--out", default="/tmp/LF_fixed.gds")
    ap.add_argument("--cell", default="LOOP_FILTER")
    a = ap.parse_args()

    ly = pya.Layout()
    ly.read(a.src)
    cell = ly.cell(a.cell)
    if cell is None:
        sys.exit("no cell %r in %s" % (a.cell, a.src))

    print("  %s  ->  %s" % (a.src, a.out))
    print("  bbox before %s" % cell.dbbox())
    print()

    failed = 0
    for (lnum, dt), x0, y0, x1, y1, why in DELETE:
        li = ly.layer(lnum, dt)
        hit = None
        for s in cell.shapes(li).each():
            if s.is_box() and same_box(s.dbox, x0, y0, x1, y1):
                hit = s
                break
        if hit is None:
            print("  DELETE  %3d/%-2d  NOT FOUND  x[%.3f %.3f] y[%.3f %.3f]  (%s)"
                  % (lnum, dt, x0, x1, y0, y1, why))
            failed += 1
        else:
            cell.shapes(li).erase(hit)
            print("  DELETE  %3d/%-2d  ok         x[%.3f %.3f] y[%.3f %.3f]  (%s)"
                  % (lnum, dt, x0, x1, y0, y1, why))

    print()
    for (lnum, dt), x0, y0, x1, y1, why in ADD:
        li = ly.layer(lnum, dt)
        cell.shapes(li).insert(pya.DBox(x0, y0, x1, y1))
        print("  ADD     %3d/%-2d  %7.3f x %7.3f  x[%.3f %.3f] y[%.3f %.3f]  (%s)"
              % (lnum, dt, x1 - x0, y1 - y0, x0, x1, y0, y1, why))

    m5 = ly.layer(*M5)
    plane = pya.Region(cell.shapes(m5))
    cut = pya.Region()
    for x0, y0, x1, y1, why in KEEPOUT:
        cut.insert(pya.DBox(x0, y0, x1, y1).to_itype(ly.dbu))
        print("  KEEPOUT %3d/%-2d  x[%.3f %.3f] y[%.3f %.3f]  (%s)"
              % (M5[0], M5[1], x0, x1, y0, y1, why))
    before = plane.area() * 1e-6
    plane = plane - cut
    cell.shapes(m5).clear()
    cell.shapes(m5).insert(plane)
    print("  top-cell Metal5 %.1f -> %.1f um2 (%.1f removed)"
          % (before, plane.area() * 1e-6, before - plane.area() * 1e-6))

    if failed:
        sys.exit("\n  %d shape(s) to delete were not found - layout has moved "
                 "since these coordinates were read.  Nothing written." % failed)

    ly.write(a.out)
    print()
    print("  bbox after  %s" % cell.dbbox())
    print("  wrote %s" % a.out)


if __name__ == "__main__":
    main()

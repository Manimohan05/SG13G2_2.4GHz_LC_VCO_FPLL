#!/usr/bin/env python3
"""Generate an SG13G2 rppd poly resistor as a serpentine of parallel fingers.

Why this exists
---------------
The IHP SG13G2 KLayout tech ships standard-cell libraries but no analog PCells,
so the resistors in this project's layouts are hand-drawn serpentines.  The
November 2026 loop-filter revision changed the resistor values (R1 48.5k,
R2 47.6k, and a new R5 at 134.1k), so new geometry is needed at lengths the
hand-drawn cell does not provide.

Rather than redraw by hand, this reproduces the construction of the existing,
DRC-clean, LVS-passing `rppd$1` cell in gds/blocks/LOOP_FILTER.gds and
parameterises it by finger length and finger count.

**The generator is validated against that cell**: `--selftest` builds it with
the original parameters (10 fingers x 40.72 um) and compares every shape on
every layer against the original.  If the construction were wrong, the selftest
would not be shape-for-shape identical.  Run it before trusting any new cell.

Construction, per finger i, with pitch P and body length L
----------------------------------------------------------
Body occupies x in [i*P, i*P + W], y in [0, L].

    5/0    GatPoly      body-end heads, 2 boxes at each end
    128/0  res body     the body itself - what the extractor measures
    52/0   rppd marker  body + a 'rppd' text at its centre
    28/0   body, x grown by 0.2
    111/0  body grown 0.2 in x, plus the two head regions grown 0.18
    14/0   as 111/0 but the body is grown 0.18
    6/0    Cont         one contact bar at each end
    8/0    Metal1       one pad at each end, plus the series straps
    8/2    Metal1 pin   the same two pads, no straps

Series connection, for n fingers:
    top straps    join fingers (0,1), (2,3), (4,5), ...
    bottom straps join fingers (1,2), (3,4), (5,6), ...
    terminals     the unstrapped bottom pads of finger 0 and finger n-1

So total drawn length is n * L, and that is the `l` KLayout's LVS reports.

Sheet resistance.  The schematic models these as 259.4 ohm/sq: 48.5k at
l=373.9um, 47.6k at l=367.0um and 134.1k at l=1034.3um all give that figure to
within 0.1%.  The drawn annotation in the original cell implies 260.9 ohm/sq,
a model-vs-annotation difference that does not affect LVS, which compares
w and l, not resistance.

    # prove the generator reproduces the hand-drawn cell
    python3 gds/scripts/rppd_resistor.py --selftest

    # make one resistor of a given total length
    python3 gds/scripts/rppd_resistor.py --length 373.9 --out /tmp/r1.gds

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import sys

import pya

# Geometry of the proven cell.  Do not change these without re-running DRC:
# they are the dimensions of a cell that passes the SG13G2 deck.
W = 2.000          # finger width, um
PITCH = 2.820      # finger pitch, um
X0 = 0.000         # x of the first finger's body
NFINGER = 10       # finger count of the original cell
LFINGER = 40.720   # finger length of the original cell, um

# Back-solved from the original cell's own annotation so --selftest is an exact
# identity: its text reads r=5312.767 for a 40.72 um finger at w=2 um, i.e.
# 20.36 squares, giving 5312.767 / 20.36 = 260.9414 ohm/sq.  Only the 63/0
# annotation text depends on this; LVS compares w and l, not resistance.
SHEET_OHM_SQ = 260.9414

# layer/datatype -> purpose, for readability only
LAYERS = {
    "poly":     (5, 0),
    "cont":     (6, 0),
    "metal1":   (8, 0),
    "m1pin":    (8, 2),
    "grow14":   (14, 0),
    "grow28":   (28, 0),
    "ann":      (63, 0),
    "marker":   (52, 0),
    "resbody":  (128, 0),
    "grow111":  (111, 0),
}


def _lay(ly, name):
    n, d = LAYERS[name]
    return ly.layer(n, d)


def build_finger(ly, cell, i, L, r_finger):
    """Lay down one finger of length L at index i."""
    xb = X0 + i * PITCH          # body left
    xe = xb + W                  # body right
    pl = xb + 0.020              # pad left   (metal/cont inset)
    pr = xe - 0.020              # pad right

    def box(name, x0, y0, x1, y1):
        cell.shapes(_lay(ly, name)).insert(
            pya.DBox(x0, y0, x1, y1))

    # --- the resistor body: this is what the extractor measures -------------
    box("resbody", xb, 0.0, xe, L)
    box("marker", xb, 0.0, xe, L)
    box("grow28", xb - 0.200, 0.0, xe + 0.200, L)
    box("grow111", xb - 0.200, 0.0, xe + 0.200, L)
    box("grow14", xb - 0.180, 0.0, xe + 0.180, L)

    # --- poly heads at both ends -------------------------------------------
    box("poly", xb, -0.200, xe, 0.0)
    box("poly", xb, -0.430, xe, -0.200)
    box("poly", xb, L, xe, L + 0.200)
    box("poly", xb, L + 0.200, xe, L + 0.430)

    # --- head regions on the grown layers ---------------------------------
    for name, g in (("grow111", 0.180), ("grow14", 0.180)):
        box(name, xb - g, -0.610, xe + g, 0.0)
        box(name, xb - g, L, xe + g, L + 0.610)

    # --- contacts ---------------------------------------------------------
    box("cont", xb + 0.070, -0.360, xe - 0.070, -0.200)
    box("cont", xb + 0.070, L + 0.200, xe - 0.070, L + 0.360)

    # --- metal1 pads, drawing and pin -------------------------------------
    for name in ("metal1", "m1pin"):
        box(name, pl, -0.430, pr, -0.130)
        box(name, pl, L + 0.130, pr, L + 0.430)

    # --- annotation -------------------------------------------------------
    cell.shapes(_lay(ly, "marker")).insert(
        pya.DText("rppd", xb + W / 2.0, L / 2.0))
    cell.shapes(_lay(ly, "ann")).insert(
        pya.DText("rppd r=%.3f" % r_finger, X0 + W / 2.0, L / 2.0))


def build(ly, cell, n, L):
    """Lay down an n-finger serpentine of finger length L."""
    r_finger = (L / W) * SHEET_OHM_SQ
    for i in range(n):
        build_finger(ly, cell, i, L, r_finger)

    m1 = _lay(ly, "metal1")
    # top straps join (0,1), (2,3), ... ; bottom straps join (1,2), (3,4), ...
    for i in range(0, n - 1, 2):
        xl = X0 + i * PITCH + 0.020
        xr = X0 + (i + 1) * PITCH + W - 0.020
        cell.shapes(m1).insert(pya.DBox(xl, L + 0.130, xr, L + 0.430))
    for i in range(1, n - 1, 2):
        xl = X0 + i * PITCH + 0.020
        xr = X0 + (i + 1) * PITCH + W - 0.020
        cell.shapes(m1).insert(pya.DBox(xl, -0.430, xr, -0.130))


def make(n, L, cellname="rppd_gen"):
    ly = pya.Layout()
    ly.dbu = 0.001
    cell = ly.create_cell(cellname)
    build(ly, cell, n, L)
    return ly, cell


def shapeset(ly, cell):
    """Every shape as a comparable tuple, so two cells can be diffed."""
    out = set()
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        tag = "%d/%d" % (info.layer, info.datatype)
        for s in cell.shapes(li).each():
            if s.is_box():
                b = s.dbox
                out.add((tag, "box", round(b.left, 3), round(b.bottom, 3),
                         round(b.right, 3), round(b.top, 3)))
            elif s.is_text():
                t = s.text
                out.add((tag, "text", t.string,
                         round(t.x * ly.dbu, 3), round(t.y * ly.dbu, 3)))
            elif s.is_polygon():
                b = s.dbbox()
                out.add((tag, "poly", round(b.left, 3), round(b.bottom, 3),
                         round(b.right, 3), round(b.top, 3)))
    return out


def selftest(ref_gds, ref_cell):
    ly_ref = pya.Layout()
    ly_ref.read(ref_gds)
    c_ref = ly_ref.cell(ref_cell)
    if c_ref is None:
        sys.exit("no cell %r in %s" % (ref_cell, ref_gds))

    ly_gen, c_gen = make(NFINGER, LFINGER)

    a = shapeset(ly_ref, c_ref)
    b = shapeset(ly_gen, c_gen)

    print("=" * 70)
    print("  SELFTEST - generator vs the hand-drawn %s" % ref_cell)
    print("=" * 70)
    print("  reference bbox  %s" % c_ref.dbbox())
    print("  generated bbox  %s" % c_gen.dbbox())
    print("  reference shapes %d   generated %d" % (len(a), len(b)))

    only_ref = sorted(a - b)
    only_gen = sorted(b - a)
    if not only_ref and not only_gen:
        print("\n  IDENTICAL - every shape on every layer matches.")
        print("=" * 70)
        return 0

    print("\n  MISMATCH")
    if only_ref:
        print("\n  in the reference but not generated (%d):" % len(only_ref))
        for r in only_ref[:25]:
            print("    %s" % (r,))
        if len(only_ref) > 25:
            print("    ... +%d more" % (len(only_ref) - 25))
    if only_gen:
        print("\n  generated but not in the reference (%d):" % len(only_gen))
        for r in only_gen[:25]:
            print("    %s" % (r,))
        if len(only_gen) > 25:
            print("    ... +%d more" % (len(only_gen) - 25))
    print("=" * 70)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true",
                    help="prove the generator reproduces the hand-drawn cell")
    ap.add_argument("--ref-gds", default="gds/blocks/LOOP_FILTER.gds")
    ap.add_argument("--ref-cell", default="rppd$1")
    ap.add_argument("--length", type=float,
                    help="TOTAL drawn length in um (what LVS compares as l)")
    ap.add_argument("--fingers", type=int, default=NFINGER)
    ap.add_argument("--cellname", default="rppd_gen")
    ap.add_argument("--out", help="write the cell to this GDS")
    a = ap.parse_args()

    if a.selftest:
        sys.exit(selftest(a.ref_gds, a.ref_cell))

    if a.length is None:
        sys.exit("give --length (total um) or --selftest")

    lf = a.length / a.fingers
    ly, cell = make(a.fingers, lf, a.cellname)
    print("  %s: %d fingers x %.4f um = %.3f um total, w=%.1f um"
          % (a.cellname, a.fingers, lf, a.fingers * lf, W))
    print("  R = %.1f ohm at %.1f ohm/sq" % ((a.length / W) * SHEET_OHM_SQ,
                                             SHEET_OHM_SQ))
    print("  bbox %s" % cell.dbbox())
    if a.out:
        ly.write(a.out)
        print("  wrote %s" % a.out)


if __name__ == "__main__":
    main()

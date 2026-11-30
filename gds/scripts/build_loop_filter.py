#!/usr/bin/env python3
"""Build the LOOP_FILTER layout to match the current schematic.

Why a generator rather than an edit
-----------------------------------
The November 2026 revision changed the filter substantially.  Comparing the
archived extraction (lvs/lvs_run_LOOP_FILTER/LOOP_FILTER_extracted.cir, 25 Sep)
against spice/LOOP_FILTER.spice:

    device        layout, as drawn           schematic, now
    resistors     2 x 407.2 um               3: 373.9, 367.0, 1034.3 um
    big MIM       48.34 um, m=16             48.34 um, m=48
    small MIM     one, m=4, on OUT           four: m=4 IN, m=2 net2, m=1 OUT

That is a different topology and three times the area on the largest
structure, so it is a redraw, not an edit.  The old layout's interconnect is a
hand-drawn serpentine whose routing intent would have to be inferred; a
generated regular structure can be reasoned about exactly instead, and LVS
checks the result.

Target netlist, from spice/LOOP_FILTER.spice
--------------------------------------------
    CCP  IN   GND  cap_cmim w=l=18.63u m=4
    CC2  net2 GND  cap_cmim w=l=18.63u m=2
    CC3  OUT  GND  cap_cmim w=l=18.63u m=1
    CC1  net1 GND  cap_cmim w=l=48.34u m=48
    RR2  net2 IN   rppd w=2u l=367.0u
    RR5  OUT  net2 rppd w=2u l=1034.3u
    RR1  net1 IN   rppd w=2u l=373.9u
    RR3  GND  SUB! ptap1
    RR4  GND  SUB! ptap1

So the topology is

    IN --R1-- net1 --C1(m=48)-- GND          the integrating branch
    IN --R2-- net2 --C2(m=2)--  GND
             net2 --R5--  OUT --C3(m=1)-- GND
    IN --CCP(m=4)-- GND

Construction
------------
Cells are reused from the existing layout wherever the device geometry is
unchanged, so their DRC cleanliness carries over:

    cmim      18.63 um MIM, bbox (-0.6,-0.6)-(19.23,19.23)
    cmim$2    48.34 um MIM, bbox (-0.6,-0.6)-(48.94,48.94)
    via_stack$13   full Metal1 <-> TopMetal1 stack, through
                   M1/Via1/M2/Via2/M3/Via3/M4/Via4/M5/TopVia1/TM1
    guard_ring$1   the ptap ring that provides RR3/RR4

The resistors come from rppd_resistor.py, which is validated shape-for-shape
against the hand-drawn rppd$1 cell - run its --selftest first.

A MIM cap is Metal5 bottom plate / MIM / TopMetal1 top plate:
    bottom plate  (-0.6,-0.6) to (48.94,48.94)   -> GND
    top plate     (0.23,0.23) to (48.11,48.11)   -> the signal net

Caps are placed on the original 52.01 um pitch, which is the pitch the drawn
layout passes DRC at.  Plates are then merged into nets by filling the gaps
between them - 2.47 um on Metal5, 4.13 um on TopMetal1 - rather than by adding
wide plates, which would risk the slotting rules.

    python3 gds/scripts/build_loop_filter.py --out /tmp/LOOP_FILTER.gds

Run inside the container (needs KLayout's pya), from the repo root.
"""
import argparse
import os
import sys

import pya

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rppd_resistor as rg                                   # noqa: E402

SRC_GDS = "gds/blocks/LOOP_FILTER.gds"
REUSE = ["cmim", "cmim$2", "via_stack$13", "guard_ring$1"]

PITCH_BIG = 52.010     # cmim$2 pitch in the drawn layout
PITCH_SML = 22.300     # cmim pitch in the drawn layout

# The plate insets are NOT the same for the two cap cells - cmim$2 insets its
# top plate by 0.230 um, cmim by 0.495 - so they are read from the cells
# themselves rather than hardcoded.  Hardcoding the big cap's value left the
# small banks' TopMetal1 fill 0.265 um short of the plate, which extracted as
# an unmerged net.

# layers
M1, M2, M3, M4, M5 = (8, 0), (10, 0), (30, 0), (50, 0), (67, 0)
TM1 = (126, 0)
LBL = {"M1": (8, 25), "M2": (10, 25), "M3": (30, 25), "M4": (50, 25),
       "M5": (67, 25), "TM1": (126, 25)}


class Builder:
    def __init__(self):
        self.ly = pya.Layout()
        self.ly.dbu = 0.001
        self.src = pya.Layout()
        self.src.read(SRC_GDS)
        self.cells = {}
        for name in REUSE:
            c = self.src.cell(name)
            if c is None:
                sys.exit("source cell %r missing from %s" % (name, SRC_GDS))
            dst = self.ly.create_cell(name)
            dst.copy_tree(c)
            self.cells[name] = dst
        self.top = self.ly.create_cell("LOOP_FILTER")

    def lay(self, lt):
        return self.ly.layer(lt[0], lt[1])

    def box(self, lt, x0, y0, x1, y1):
        self.top.shapes(self.lay(lt)).insert(pya.DBox(x0, y0, x1, y1))

    def label(self, which, text, x, y):
        lt = LBL[which]
        self.top.shapes(self.ly.layer(lt[0], lt[1])).insert(
            pya.DText(text, x, y))

    def place(self, name, x, y):
        self.top.insert(pya.DCellInstArray(
            self.cells[name].cell_index(), pya.DTrans(pya.DPoint(x, y))))

    def plate(self, name, lt):
        """The bbox of one cap cell's plate on layer lt, in its own frame."""
        c = self.cells[name]
        li = self.ly.layer(lt[0], lt[1])
        bb = c.bbox_per_layer(li)
        if bb.empty():
            sys.exit("cell %s has nothing on layer %d/%d" % (name, lt[0], lt[1]))
        d = self.ly.dbu
        return pya.DBox(bb.left * d, bb.bottom * d, bb.right * d, bb.top * d)

    # ---------------------------------------------------------------- caps
    def cap_bank(self, x0, y0, cols, rows, big=True):
        """Place a cap array and merge each plate into one net.

        The gaps between neighbouring plates are filled so the array becomes
        two nets - all bottom plates, all top plates - without introducing any
        wide metal.  The plate extents come from the cell, because the two cap
        cells do not inset their top plate by the same amount.
        """
        name = "cmim$2" if big else "cmim"
        pitch = PITCH_BIG if big else PITCH_SML
        pb = self.plate(name, M5)       # bottom plate, cell frame
        pt = self.plate(name, TM1)      # top plate, cell frame

        for r in range(rows):
            for c in range(cols):
                self.place(name, x0 + c * pitch, y0 + r * pitch)

        def fill(lt, p):
            """Fill the inter-plate gaps of a cols x rows array on layer lt."""
            span_x0 = x0 + p.left
            span_x1 = x0 + (cols - 1) * pitch + p.right
            span_y0 = y0 + p.bottom
            span_y1 = y0 + (rows - 1) * pitch + p.top
            for c in range(cols - 1):
                self.box(lt, x0 + c * pitch + p.right,
                         span_y0,
                         x0 + (c + 1) * pitch + p.left,
                         span_y1)
            for r in range(rows - 1):
                self.box(lt, span_x0,
                         y0 + r * pitch + p.top,
                         span_x1,
                         y0 + (r + 1) * pitch + p.bottom)
            return pya.DBox(span_x0, span_y0, span_x1, span_y1)

        bot = fill(M5, pb)
        topp = fill(TM1, pt)
        return bot, topp

    # ----------------------------------------------------------- resistors
    def resistor(self, name, total_um, x, y, fingers=10):
        """Add a generated rppd cell and place it. Returns the two terminals.

        Both terminals are the unstrapped bottom pads of the first and last
        finger, so they face downward and are reached from the channel below.
        """
        if name not in self.cells:
            sub = self.ly.create_cell(name)
            rg.build(self.ly, sub, fingers, total_um / fingers)
            self.cells[name] = sub
        self.place(name, x, y)
        cx_a = x + rg.X0 + rg.W / 2.0
        cx_b = x + rg.X0 + (fingers - 1) * rg.PITCH + rg.W / 2.0
        return {"a": cx_a, "b": cx_b, "y": y,
                "top": y + total_um / fingers + 0.430}

    # -------------------------------------------------------------- routing
    def riser(self, cx, y_pad, y_stack):
        """Metal1 stub from a resistor pad at y_pad down to a via stack.

        Returns the stack's pad bbox, which is the same on every layer from
        Metal1 to TopMetal1 because via_stack$13 connects all of them.
        """
        self.place("via_stack$13", cx, y_stack)
        p = self.plate("via_stack$13", M1)
        half = max(p.width(), 2.100) / 2.0
        # Metal1 from the resistor pad down over the stack
        self.box(M1, cx - half, y_stack + p.bottom, cx + half, y_pad - 0.130)
        return pya.DBox(cx + p.left, y_stack + p.bottom,
                        cx + p.right, y_stack + p.top)

    def hrail(self, lt, x0, x1, y, w=3.0):
        self.box(lt, min(x0, x1), y - w / 2.0, max(x0, x1), y + w / 2.0)

    def vrail(self, lt, x, y0, y1, w=3.0):
        self.box(lt, x - w / 2.0, min(y0, y1), x + w / 2.0, max(y0, y1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/LOOP_FILTER.gds")
    a = ap.parse_args()

    b = Builder()
    print("  reused cells: %s" % ", ".join(REUSE))

    # ---- capacitor banks ------------------------------------------------
    # C2 and C3 are deliberately at DIFFERENT x. Sharing an x put their risers
    # in one column, and because a riser shorts every layer M1..TopMetal1, the
    # net2 rail passing through that column shorted net2 to OUT - which showed
    # up as C3 extracting at m=3 and R5 splitting into 9+1 fingers.
    c1_bot, c1_top = b.cap_bank(0.0, 0.0, 8, 6, big=True)           # net1 m=48
    ccp_bot, ccp_top = b.cap_bank(-90.0, 0.0, 1, 4, big=False)      # IN   m=4
    c2_bot, c2_top = b.cap_bank(450.0, 0.0, 1, 2, big=False)        # net2 m=2
    c3_bot, c3_top = b.cap_bank(530.0, 0.0, 1, 1, big=False)        # OUT  m=1
    print("  C1 48 (8x6)  CCP 4  C2 2  C3 1")

    # ---- resistors ------------------------------------------------------
    # All three sit in a channel below the banks.  R5 is 103.4 um tall, so
    # y=-130 keeps even its top (-26.6) clear of the bank's bottom (-0.6).
    RY = -130.0
    r1 = b.resistor("rppd_373p9", 373.9, 0.0, RY)
    r2 = b.resistor("rppd_367p0", 367.0, 45.0, RY)
    r5 = b.resistor("rppd_1034p3", 1034.3, 90.0, RY)
    print("  R1 373.9  R2 367.0  R5 1034.3 um, channel at y=%.0f" % RY)

    # ---- risers, one row per net ----------------------------------------
    # A via_stack$13 connects M1, M2, M3, M4, M5 and TopMetal1 all together,
    # so it is a short to EVERY net whose wiring passes over it. Choosing a
    # different metal per net does not help. What does help is giving each net
    # its own riser row: a rail then only ever meets risers of its own net.
    #
    #   net    riser row y    rail layer   reaches
    #   IN     -145           Metal3       R1.a, R2.a, CCP top
    #   net1   -160           TopMetal1    R1.b, C1 top (no rail needed)
    #   net2   -175           Metal2       R2.b, R5.a, C2 top
    #   OUT    -190           Metal4       R5.b, C3 top
    #   GND    +12            Metal5       all bottom plates, both ptap rings
    IN_Y, N1_Y, N2_Y, OUT_Y = -145.0, -160.0, -175.0, -190.0

    p_r1a = b.riser(r1["a"], RY, IN_Y)
    p_r2a = b.riser(r2["a"], RY, IN_Y)
    p_r1b = b.riser(r1["b"], RY, N1_Y)
    p_r2b = b.riser(r2["b"], RY, N2_Y)
    p_r5a = b.riser(r5["a"], RY, N2_Y)
    p_r5b = b.riser(r5["b"], RY, OUT_Y)

    # IN: Metal3 rail along its own row, then up to the CCP top plate.
    b.hrail(M3, ccp_top.center().x, p_r2a.center().x, IN_Y)
    p_in = b.riser(ccp_top.center().x, IN_Y + 1.5, IN_Y)
    b.vrail(TM1, ccp_top.center().x, p_in.top, ccp_top.bottom + 2.0)

    # net1: no rail at all - straight up from its riser into the C1 mesh.
    b.vrail(TM1, p_r1b.center().x, p_r1b.top, c1_top.bottom + 2.0)

    # net2: Metal2 rail, then up to the C2 top plate. The rail deliberately
    # spans far enough left to cover R5.a's riser as well as R2.b's - that is
    # how R5.a joins net2, so the span is written in terms of both rather
    # than relying on it happening to reach.
    b.hrail(M2, min(p_r2b.center().x, p_r5a.center().x),
            c2_top.center().x, N2_Y)
    p_n2 = b.riser(c2_top.center().x, N2_Y + 1.5, N2_Y)
    b.vrail(TM1, c2_top.center().x, p_n2.top, c2_top.bottom + 2.0)

    # OUT: Metal4 rail, then up to the C3 top plate.
    b.hrail(M4, p_r5b.center().x, c3_top.center().x, OUT_Y)
    p_out = b.riser(c3_top.center().x, OUT_Y + 1.5, OUT_Y)
    b.vrail(TM1, c3_top.center().x, p_out.top, c3_top.bottom + 2.0)

    # GND on Metal5 - tie every bottom plate together.
    GY = 12.0
    b.hrail(M5, ccp_bot.right - 1.0, c1_bot.left + 1.0, GY, w=6.0)
    b.hrail(M5, c1_bot.right - 1.0, c2_bot.left + 1.0, GY, w=6.0)
    b.hrail(M5, c2_bot.right - 1.0, c3_bot.left + 1.0, GY, w=6.0)

    # ---- substrate taps: RR3 and RR4 ------------------------------------
    # guard_ring$1 carries the ptap1 that the schematic calls RR3/RR4. Its
    # Metal1 ring is the GND side; the substrate beneath it is SUB!, which the
    # LVS deck's tap extraction names on its own. SUB! is deliberately NOT
    # labelled onto the ring metal: doing that merged GND and SUB! into one
    # net, which is what 'GND|SUB!' in the previous extraction meant.
    # The ring's own Metal1 bars are only 0.3 um wide - narrower than a via
    # stack's 2.1 um pad - so a stack dropped on the ring centre lands in the
    # hollow middle and touches nothing. That is what left the rings on the
    # floating nets $I182/$I183 and both ptaps unmatched. Land on a wider pad
    # straddling the ring's outer bar instead.
    GRY = RY - 90.0
    gr_m1 = b.plate("guard_ring$1", M1)
    for gx in (200.0, 300.0):
        b.place("guard_ring$1", gx, GRY)
        pad_y0 = GRY + gr_m1.top - 0.300
        b.box(M1, gx - 2.0, pad_y0, gx + 2.0, pad_y0 + 5.0)
        pg = b.riser(gx, pad_y0 + 5.0, pad_y0 + 3.0)
        b.vrail(M5, gx, pg.top, GY, w=6.0)

    # ---- top-level port labels ------------------------------------------
    # The old LOOP_FILTER failed LVS on exactly this - 'VSS' against 'GND' and
    # an unlabelled substrate pin - so each port is labelled on the layer its
    # own net occupies.
    b.label("M3", "IN", p_r1a.center().x, IN_Y)
    b.label("M4", "OUT", p_r5b.center().x, OUT_Y)
    b.label("M5", "GND", c1_bot.left + 4.0, GY)

    b.ly.write(a.out)
    print("  wrote %s" % a.out)
    print("  top bbox %s  (%.1f x %.1f um)"
          % (b.top.dbbox(), b.top.dbbox().width(), b.top.dbbox().height()))


if __name__ == "__main__":
    main()

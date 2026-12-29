"""Candidate full-rate divide-by-2 front ends for the rev-3 divider.

STATUS: closed, and NOT part of the design.  The cell here answers a question
that was open - whether revision 3's divider can be built at all - and the
answer is yes.  It is not an improvement to ship.  Revision 4 is bit-exact to
revision 3 (see xschem/dsm/src/STA_rev4.md), and the README already concludes
revision 3's modulus sequence is the worse of the two once the loop is
re-tuned: TIE 11.34 ps for revision 1 against 12.62 ps for revision 3, because
the cleaner sequence pushes the phase detector into its high-gain region.
Revision 4 inherits that verdict exactly, so there is no reason to implement
it.  Nothing in xschem/, spice/, gds/ or simulations/ uses any of this.

What was open
-------------
`xschem/dsm/src/STA_rev3.md` shows the single blocker for revision 3: the bare
toggle flop in `mmd_div2_phase.v` needs 640 ps of standard-cell flop delay
against a 410 ps period at the slow corner, so it cannot divide 2.44 GHz.
`analysis/rtl_proto/FINDINGS.md` reached the same conclusion from the RTL side
and says the full-rate logic has to be custom.

The candidates
--------------
Each is a `.subckt div2` that divides its clock by two.  They are deliberately
different in kind, because the point was to find out which one this library
can actually run rather than to assume.  The failures are kept rather than
deleted, so that nobody spends the same week rediscovering them - FINDINGS.md
in this directory has the measured number for each.

  tg        Static master-slave, transmission gates, on-chip clock inverter.
            FAILS: ratio 3.125 at slow, the inverter's skew.
  tspc      True single-phase clock, three dynamic stages.  FAILS: no output.
  etspc     Extended TSPC, two stages.  FAILS: ratio 1.000.
  cml       Current-mode logic master-slave.  FAILS slow and fast: the
            internal swing measures ~1.0 V and rails the differential pairs.
  tgdiff    `tg` with the VCO's true complementary clock instead of an
            on-chip inverter.  3.58 GHz on an ideal clock, but FAILS on the
            real one - the VCO's two buffers are not exact complements.
  c2mos     Clocked-CMOS master-slave, differential clock.
  div2fb,   The loop closed on the slave's storage node, three elements
  div2fbr   instead of four.  FAILS: that node is then driven only by its
            keeper.  Three inverters is the floor.
  div2rst   `tgdiff` plus an asynchronous reset in the feedback.  Works,
            including the reset, but costs 21 % of f_max for the pin.
  div2buf   `tgdiff` plus input clock buffers.  FAILS at slow: the buffers'
            own skew is the overlap.
  div2c2b   THE ONE THAT WORKS.  `c2mos` plus input clock buffers.  3.58 GHz
            at slow, 1.47x margin, exact ratio 2 on the real VCO at every
            corner, no reset pin needed.
  div2bufr  div2buf with a reset, kept only to record the reset's cost.

Sizes are parameters so the sweep can retune them without editing topology.
The sizing the numbers above were taken at is

    .param wn=4u wp=8u wninv=6u wpinv=12u

with wnclk/wpclk left at their defaults.
"""
from __future__ import annotations

# Every candidate is written against these, so one sweep retunes all of them.
COMMON_PARAMS = """.param Lmin=0.13u
.param wn=2u  wp=4u          $ general logic devices
.param wnk=0.5u wpk=1u       $ keeper / feedback devices, deliberately weak
.param wrst=2u               $ (unused by div2rst; kept for the sweep)
.param wninv=3u wpinv=6u     $ output buffer
.param wnclk=3u wpclk=6u     $ input clock buffers (div2buf)
"""

# ---------------------------------------------------------------- inverter --
INV = """.subckt inv A Y VDD GND wp=4u wn=2u
XMP Y A VDD VDD sg13_lv_pmos w={wp} l=Lmin ng=1 m=1
XMN Y A GND GND sg13_lv_nmos w={wn} l=Lmin ng=1 m=1
.ends
"""

NOR2 = """.subckt nor2 A B Y VDD GND wp=8u wn=2u
XMPA NA A  VDD VDD sg13_lv_pmos w={wp} l=Lmin ng=1 m=1
XMPB Y  B  NA  VDD sg13_lv_pmos w={wp} l=Lmin ng=1 m=1
XMNA Y  A  GND GND sg13_lv_nmos w={wn} l=Lmin ng=1 m=1
XMNB Y  B  GND GND sg13_lv_nmos w={wn} l=Lmin ng=1 m=1
.ends
"""

NAND2 = """.subckt nand2 A B Y VDD GND wp=8u wn=4u
XMPA Y  A  VDD VDD sg13_lv_pmos w={wp} l=Lmin ng=1 m=1
XMPB Y  B  VDD VDD sg13_lv_pmos w={wp} l=Lmin ng=1 m=1
XMNA Y  A  NA  GND sg13_lv_nmos w={wn} l=Lmin ng=1 m=1
XMNB NA B  GND GND sg13_lv_nmos w={wn} l=Lmin ng=1 m=1
.ends
"""

# ------------------------------------------------------- A: static TG flop --
# Master-slave, transmission-gate based, Q fed back inverted to D.  This is
# what a standard-cell dfrbpq_1 is, minus the reset and with the devices sized
# for this one job.  Included to quantify the headroom hand-sizing alone buys.
TG = """.subckt div2 CLK Q QB VDD GND
Xclkb  CLK CLKB VDD GND inv wp='wpinv' wn='wninv'

* master transmission gate: transparent while CLK low
XTGMn MX QB   CLKB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX QB   CLK  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
* weak keeper holds the master node when the gate opens
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

* slave transmission gate: transparent while CLK high
XTGSn SX MXB CLK  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CLKB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvs SX Q   VDD GND inv wp='wpinv' wn='wninv'
Xkeeps Q SX_K VDD GND inv wp='wpk' wn='wnk'
Rks SX_K SX 1m

XinvQ Q QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# ------------------------------------------------------------- B: TSPC /2 --
# Three dynamic stages, one clock phase.  Stage 1 is an n-block (precharged
# high while CLK low, evaluates while CLK high), stage 2 a p-block
# (predischarged low while CLK high, evaluates while CLK low), stage 3 an
# n-block again.  Qbar returns to the stage-1 data input, which is what makes
# it divide rather than follow.
TSPC = """.subckt div2 CLK Q QB VDD GND
* ---- stage 1: n-block, precharge X high on CLK=0, evaluate on CLK=1 ----
XMP1 X   CLK VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN1 X   FB  NA  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN2 NA  CLK GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* ---- stage 2: p-block, predischarge Y low on CLK=1, evaluate on CLK=0 ----
XMP2 NB  X   VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMP3 Y   CLK NB  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN3 Y   CLK GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* ---- stage 3: n-block, precharge Z high on CLK=0, evaluate on CLK=1 ----
XMP4 Z   CLK VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN4 Z   Y   NC  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN5 NC  CLK GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* Three inverting stages give Z = NOT(D), so the feedback into stage 1 must
* be Z itself: D_next = Z = NOT(D), which toggles.  Returning NOT(Z) instead
* closes an even loop and the cell latches rather than divides.
XbufA Z  ZB VDD GND inv wp='wpinv' wn='wninv'
XbufB ZB FB VDD GND inv wp='wpinv' wn='wninv'
XoutQ ZB Q  VDD GND inv wp='wpinv' wn='wninv'
XoutB Q  QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# ------------------------------------------------------------ C: E-TSPC /2 --
# Two stages instead of three: each is a clocked inverter with no series
# evaluate device, so the stage has no stacked-device delay.  Faster, but when
# both transistors conduct there is a direct VDD-to-GND path, so it draws
# static current.  Worth measuring: the power may still be small against the
# PLL's 12.73 mW.
ETSPC = """.subckt div2 CLK Q QB VDD GND
* stage 1: ratioed clocked inverter
XMP1 X  CLK VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN1 X  FB  GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* stage 2
XMP2 Y  X   VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN2 Y  CLK GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* same parity correction as tspc: two inverting stages plus one buffer
XbufA Y  FB VDD GND inv wp='wpinv' wn='wninv'
XoutQ FB Q  VDD GND inv wp='wpinv' wn='wninv'
XoutB Q  QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# ---------------------------------------------------------------- D: CML /2 --
# Two current-mode latches in a master-slave ring with the feedback crossed,
# which is the classic static frequency divider.  Each latch has a clocked
# differential pair steering a tail current between a data pair and a
# cross-coupled hold pair, loaded by resistors.  Small swing, so a
# CML-to-CMOS stage follows.  Needs a differential clock, which the LC-VCO
# already provides on OUTp/OUTn.
CML = """.subckt div2 CLK Q QB VDD GND
* differential clock from the single-ended input, for the test harness
Xckb CLK CLKB VDD GND inv wp='wpinv' wn='wninv'
Xckd CLKB CLKD VDD GND inv wp='wpinv' wn='wninv'

* ---------------- master latch, samples while CLKD high ----------------
XRL1 VDD MOP sub! rppd w='rl_w' l='rl_l' m=1 b=0
XRL2 VDD MON sub! rppd w='rl_w' l='rl_l' m=1 b=0
* data pair, driven by the slave's crossed outputs
XMD1 MOP SON  MT GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XMD2 MON SOP  MT GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
* hold pair, cross-coupled
XMH1 MOP MON  MH GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XMH2 MON MOP  MH GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
* clock steering
XMC1 MT  CLKD TAIL GND sg13_lv_nmos w='wclk' l=Lmin ng=1 m=1
XMC2 MH  CLKB TAIL GND sg13_lv_nmos w='wclk' l=Lmin ng=1 m=1

* ---------------- slave latch, samples while CLKB high -----------------
XRL3 VDD SOP sub! rppd w='rl_w' l='rl_l' m=1 b=0
XRL4 VDD SON sub! rppd w='rl_w' l='rl_l' m=1 b=0
XSD1 SOP MOP SD GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XSD2 SON MON SD GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XSH1 SOP SON SH GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XSH2 SON SOP SH GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XSC1 SD  CLKB TAIL GND sg13_lv_nmos w='wclk' l=Lmin ng=1 m=1
XSC2 SH  CLKD TAIL GND sg13_lv_nmos w='wclk' l=Lmin ng=1 m=1

* tail current, mirrored from a reference so it holds over corners
IREF  VDD VB 'iref'
XMREF VB  VB GND GND sg13_lv_nmos w='wtail' l=1u ng=1 m=1
XMT   TAIL VB GND GND sg13_lv_nmos w='wtail' l=1u ng=1 m='2'

* CML to CMOS: a differential pair with a current-mirror load converts the
* few-hundred-mV differential swing to a rail-to-rail single-ended signal.
* The two-transistor version this replaced could not resolve the latch nodes
* once they sat near the rail, and pinned its output high.
XCL1 CLD CLD VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XCL2 CMO CLD VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XCD1 CLD SOP CT  GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XCD2 CMO SON CT  GND sg13_lv_nmos w='wcml' l=Lmin ng=1 m=1
XCT  CT  VB  GND GND sg13_lv_nmos w='wtail' l=1u ng=1 m=1

XoutQ CMO Q  VDD GND inv wp='wpinv' wn='wninv'
XoutB Q   QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

CML_PARAMS = """.param wcml=6u wclk=10u wtail=40u rl_w=2u rl_l=3u iref=400u
"""

# ------------------------------------------- E: TG flop, differential clock --
# Same topology as `tg`, but CLKB arrives from outside instead of being made
# by an on-chip inverter.  The LC-VCO is a differential oscillator and already
# drives OUTp and OUTn, so a true complementary clock costs nothing here, and
# it takes one inverter delay plus its skew straight out of the clock path -
# which the `tg` sweep showed is what limits the slow corner.
TGDIFF = """.subckt div2 CLK CLKB Q QB VDD GND
XTGMn MX QB   CLKB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX QB   CLK  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

XTGSn SX MXB CLK  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CLKB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvs SX Q   VDD GND inv wp='wpinv' wn='wninv'
Xkeeps Q SX_K VDD GND inv wp='wpk' wn='wnk'
Rks SX_K SX 1m

XinvQ Q QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# --------------------------------------------------- F: C2MOS master-slave --
# Clocked-CMOS: each half is a clocked inverter, so the data path is one gate
# per phase instead of a transmission gate followed by an inverter.  It holds
# state on the node capacitance while its clock phase is off, which at
# 2.44 GHz is a 200 ps hold - far too short for leakage to matter - so no
# keeper is needed and nothing fights the drive.  Takes the differential clock
# for the same reason as tgdiff.
C2MOS = """.subckt div2 CLK CLKB Q QB VDD GND
* master: clocked inverter, drives X while CLK is low
XMP1 NA  QB   VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMP2 X   CLK  NA  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN1 X   CLKB NB  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN2 NB  QB   GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* slave: clocked inverter, drives Y while CLK is high
XMP3 NC  X    VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMP4 Y   CLKB NC  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN3 Y   CLK  ND  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN4 ND  X    GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* Y = D delayed one clock; returning it inverted makes it toggle
XoutQ Y  QB VDD GND inv wp='wpinv' wn='wninv'
XoutB QB Q  VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# ------------------------------------ G: the deliverable, tgdiff with reset --
# `mmd_div2_phase.v` declares an asynchronous active-high reset on the flop it
# replaces, so the cell is only a drop-in if it has one too.  The reset devices
# hang off the two storage nodes and are driven by a signal that is static in
# operation, so they add gate capacitance to those nodes but no series device
# to the data path - the cost is a slightly slower node, not a longer path.
#
# RSTB (active low) is used internally so the forcing devices are a single
# NMOS pulldown and a single PMOS pullup rather than stacks.
DIV2RST = """.subckt div2 CLK CLKB RST Q QB VDD GND
* ---- master half-latch ------------------------------------------------
XTGMn MX QB   CLKB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX QB   CLK  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

* ---- slave half-latch -------------------------------------------------
XTGSn SX MXB CLK  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CLKB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvs SX Q   VDD GND inv wp='wpinv' wn='wninv'
Xkeeps Q SX_K VDD GND inv wp='wpk' wn='wnk'
Rks SX_K SX 1m

* ---- reset, in the feedback path rather than on a storage node --------
* Forcing MX or SX directly means the reset device has to overpower the
* inverter that drives that node, and which one wins alternates with the
* clock - measured, and it left Q toggling right through the reset window.
* Putting the reset in the feedback instead breaks the loop: with RST high
* QB is held low, the master takes that 0 in on the next transparent phase
* and the whole chain settles with Q low.  Nothing fights anything.
* With RST low, NOR(Q,0) = NOT(Q), which is exactly the inverter it replaces.
* The cost is real, not free: in a divider every element of the loop is in
* the critical path, because the state has to settle inside one clock
* period.  Measured at the slow corner, the NOR takes f_max from 3.88 GHz
* down to 3.06 GHz - a 21 % tax for the reset pin.  div2fbr below gets the
* same reset for much less by shortening the loop first.
Xnorq Q RST QB VDD GND nor2 wp='2*wpinv' wn='wninv'
.ends
"""

# ------------------------------- D: loop closed on the internal node --------
# The observation that makes this faster than everything above: in a TG
# master-slave divider the slave's storage node SX and the fed-back QB carry
# the *same logical value*.  Q = NOT(SX) and QB = NOT(Q), so QB = SX.  The
# output inverter and the feedback inverter are therefore both redundant as
# far as the loop is concerned - the master can sample SX directly.
#
# That takes the loop from four elements
#
#     SX -> inv -> Q -> inv -> QB -> TGm -> MX -> inv -> MXB -> TGs -> SX
#
# down to three
#
#     SX -> TGm -> MX -> inv -> MXB -> TGs -> SX
#
# and, just as importantly, it takes the 20 fF of downstream gate load off
# the loop: Q becomes a pure output buffer that nothing waits for.
#
# SX now has no forward inverter of its own, so it needs a real keeper - two
# weak inverters back to back - where the master half-latch gets its hold
# from invm plus one weak return device as before.
DIV2FB = """.subckt div2 CLK CLKB Q QB VDD GND
* ---- master half-latch, sampling the slave's storage node directly -----
XTGMn MX SX  CLKB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX SX  CLK  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

* ---- slave half-latch --------------------------------------------------
XTGSn SX MXB CLK  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CLKB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xkeepa SX  SXK VDD GND inv wp='wpk' wn='wnk'
Xkeepb SXK SX2 VDD GND inv wp='wpk' wn='wnk'
Rks SX2 SX 1m

* ---- output buffers, outside the loop ----------------------------------
Xbufq  SX Q  VDD GND inv wp='wpinv' wn='wninv'
Xbufqb Q  QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# The same cell with an asynchronous reset.  A divider has no stable state
# while the clock runs unless the loop is broken somewhere, so the reset has
# to sit in the loop - there is no placement that avoids it.  What can be
# chosen is *which* gate it merges into and how much that gate costs.
#
# Here it merges into the loop's one inverter as a NAND against RSTB.  With
# RSTB high the RSTB devices are a permanently-on PMOS (off) and NMOS, so the
# gate has exactly an inverter's drive: pull-up is the single MX PMOS at wp,
# pull-down is the MX NMOS at 2*wn in series with an always-on 2*wn, which is
# wn.  The reset state is self-consistent: RSTB = 0 forces MXB high, the slave
# passes that to SX, the master passes SX = 1 back to MX, and NAND(1, 0) is
# still 1 - nothing fights the clock.  Q = NOT(SX) = 0 throughout.
DIV2FBR = """.subckt div2 CLK CLKB RST Q QB VDD GND
Xrstb RST RSTB VDD GND inv wp='wp' wn='wn'

* ---- master half-latch, sampling the slave's storage node directly -----
XTGMn MX SX  CLKB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX SX  CLK  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xnandm MX RSTB MXB VDD GND nand2 wp='wp' wn='2*wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

* ---- slave half-latch --------------------------------------------------
XTGSn SX MXB CLK  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CLKB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xkeepa SX  SXK VDD GND inv wp='wpk' wn='wnk'
Xkeepb SXK SX2 VDD GND inv wp='wpk' wn='wnk'
Rks SX2 SX 1m

* ---- output buffers, outside the loop ----------------------------------
Xbufq  SX Q  VDD GND inv wp='wpinv' wn='wninv'
Xbufqb Q  QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""


# ------------------------- H: the deliverable, with its own clock buffers --
# vco_iface.py measured what the VCO actually presents, and it changes the
# cell.  The VCO's output buffer is XM8/XM9 (and its twin XM10/XM11), a
# 15 um PMOS against a 1.5 um NMOS - a 10:1 skew, sized for a high-impedance
# load, not for pass-gate inputs.  Loaded with plain capacitance both buffers
# are clean (103 % of VDD, 52 % duty, measured), but loaded with the raw
# transmission-gate inputs of `tgdiff` the complementary output only falls to
# 0.465 V.  That is above the n-channel threshold, so the master gate never
# turns off, the loop stays transparent and the divider sits at a DC point
# instead of dividing - measured, Q stuck at 0 V for the whole 60 ns run.
#
# The cure belongs in the divider, not in the VCO: one inverter on each clock,
# which restores full rails because 0.465 V is still well below the inverter's
# trip point, and which presents the VCO a plain gate instead of a pass gate.
# Both inverters invert, so CKI and CKIB stay complementary to one another;
# the absolute clock phase is immaterial to a divide-by-2.
DIV2BUF = """.subckt div2 CLK CLKB Q QB VDD GND
* ---- input clock buffers ------------------------------------------------
Xbi  CLK  CKI  VDD GND inv wp='wpclk' wn='wnclk'
Xbib CLKB CKIB VDD GND inv wp='wpclk' wn='wnclk'

* ---- master half-latch --------------------------------------------------
XTGMn MX QB   CKIB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX QB   CKI  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

* ---- slave half-latch ---------------------------------------------------
XTGSn SX MXB CKI  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CKIB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvs SX Q   VDD GND inv wp='wpinv' wn='wninv'
Xkeeps Q SX_K VDD GND inv wp='wpk' wn='wnk'
Rks SX_K SX 1m

XinvQ Q QB VDD GND inv wp='wpinv' wn='wninv'
.ends
"""

# The same, with the asynchronous reset folded into the feedback as a NOR.
# Measured cost of the reset pin at the slow corner: f_max 4.09 -> 3.06 GHz.
# `mmd_div2_phase.v` does not actually need it - the divided clock's phase at
# reset release is a don't-care for a frequency divider, and the synthesised
# core below it carries its own reset - so this variant exists for the case
# where a drop-in with the same pin list is wanted, at that price.
DIV2BUFR = """.subckt div2 CLK CLKB RST Q QB VDD GND
Xbi  CLK  CKI  VDD GND inv wp='wpclk' wn='wnclk'
Xbib CLKB CKIB VDD GND inv wp='wpclk' wn='wnclk'

XTGMn MX QB   CKIB GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGMp MX QB   CKI  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvm MX MXB VDD GND inv wp='wp' wn='wn'
Xkeepm MXB MX_K VDD GND inv wp='wpk' wn='wnk'
Rkm MX_K MX 1m

XTGSn SX MXB CKI  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XTGSp SX MXB CKIB VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
Xinvs SX Q   VDD GND inv wp='wpinv' wn='wninv'
Xkeeps Q SX_K VDD GND inv wp='wpk' wn='wnk'
Rks SX_K SX 1m

Xnorq Q RST QB VDD GND nor2 wp='2*wpinv' wn='wninv'
.ends
"""


# ---------------- I: buffered C2MOS - immune to clock-phase overlap --------
# vco_iface.py found the second thing the real clock does that a PULSE pair
# cannot show.  At the slow corner the VCO's two buffer outputs are not exact
# complements: FOUT measures 57.2 % duty against FOUTB's 50.7 %, so there is a
# window each cycle in which both are on the same side of the trip point.
#
# A transmission gate is off only when its n-gate is low *and* its p-gate is
# high, so in that window BOTH gates of a tgdiff-style cell conduct, the loop
# goes transparent and the divider stops - measured, Q stuck at 53 mV with a
# perfectly good 2.404 GHz clock on the input.
#
# C2MOS does not have that failure.  Each half is a clocked inverter, so when
# both phases sit low the p-side clock device is on and the n-side one is off:
# the stage can only pull up, it cannot short the loop.  An overlap degrades
# it to a dynamic hold for that window, which at 2.44 GHz is a couple of
# hundred picoseconds - far too short for leakage to matter.  That tolerance
# is why C2MOS, not a transmission gate, is the usual high-speed choice when
# the clock comes from an oscillator rather than from a clock tree.
DIV2C2B = """.subckt div2 CLK CLKB Q QB VDD GND
* ---- input clock buffers, for the levels (see DIV2BUF) ------------------
Xbi  CLK  CKI  VDD GND inv wp='wpclk' wn='wnclk'
Xbib CLKB CKIB VDD GND inv wp='wpclk' wn='wnclk'

* ---- master: clocked inverter, drives X while CKI is low ----------------
XMP1 NA  QB   VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMP2 X   CKI  NA  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN1 X   CKIB NB  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN2 NB  QB   GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* ---- slave: clocked inverter, drives Y while CKI is high ----------------
XMP3 NC  X    VDD VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMP4 Y   CKIB NC  VDD sg13_lv_pmos w='wp' l=Lmin ng=1 m=1
XMN3 Y   CKI  ND  GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1
XMN4 ND  X    GND GND sg13_lv_nmos w='wn' l=Lmin ng=1 m=1

* ---- output: returning Y inverted is what makes it toggle ---------------
XoutQ Y  QB VDD GND inv wp='wpinv' wn='wninv'
XoutB QB Q  VDD GND inv wp='wpinv' wn='wninv'
.ends
"""


CANDIDATES = {
    "tg": TG,
    "tspc": TSPC,
    "etspc": ETSPC,
    "cml": CML,
    "tgdiff": TGDIFF,
    "c2mos": C2MOS,
    "div2rst": DIV2RST,
    "div2fb": DIV2FB,
    "div2fbr": DIV2FBR,
    "div2buf": DIV2BUF,
    "div2bufr": DIV2BUFR,
    "div2c2b": DIV2C2B,
}

# These take an external complementary clock, so the harness wires both.
DIFF_CLOCK = {"tgdiff", "c2mos", "div2rst", "div2fb", "div2fbr",
              "div2buf", "div2bufr", "div2c2b"}

# Needs a reset pin wired as well.
HAS_RESET = {"div2rst", "div2fbr", "div2bufr"}

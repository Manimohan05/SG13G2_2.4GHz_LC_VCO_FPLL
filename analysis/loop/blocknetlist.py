#!/usr/bin/env python3
"""Pull one block's simulation netlist out of the exported PLL testbench.

Four scripts in this directory need a single block - the charge pump, the
loop filter - as a standalone includable subcircuit. They all used to read
spice/<cell>.spice. That is the wrong file, and it breaks.

The repository keeps the same circuits in two Xschem netlisting modes, and
only one of them is simulatable:

  spice/        LVS mode, which is what the archived runs in lvs/ compare
                layouts against:

                  MM9 VCP Vbp net3 NW sg13_lv_pmos w=179.96u l=2u ng=22
                  RR2 net2 IN 47.6k $SUB=SUB! $[rppd] w=2e-6 l=367.0e-6 b=0

                "$SUB=" and "$[...]" are Xschem LVS annotations; ngspice
                cannot parse them. The bare M and R device lines also ask
                for built-in models rather than the PDK's subcircuits, so
                even stripping the annotations would not make them run.

  simulations/  simulation mode, subcircuit calls into the PDK models:

                  XM9 VCP Vbp net3 NW sg13_lv_pmos w=179.96u l=2u ng=22 m=1 mm_ok=1
                  XR2 net2 IN SUB! rppd w=2e-6 l=367.0e-6 m=1 b=0 mm_ok=1

Reading simulations/LC_VCO_FPLL_tb.spice has a second advantage over keeping
a parallel per-cell export: it is the exact deck the 100 us closed-loop run
consumed, so a check against it is a check on what was actually simulated.

The netlist spells the substrate pin "SUB!", which ngspice treats as a global
node. These scripts drive it from an explicit source instead, so the "!" is
stripped on the way out and the pin becomes "SUB_".
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMS = os.path.join(ROOT, "simulations")
SRC = os.path.join(SIMS, "LC_VCO_FPLL_tb.spice")

# Port order as the schematic defines it, checked on every extraction so a
# re-netlist that reorders pins fails loudly instead of miswiring a deck.
PORTS = {
    "PHASE_FREQ_DET": "FREF UP VDD GND FDIV DN".split(),
    "CHARGE_PUMP": "UP VDD VCP VBGR GND DN SUB!".split(),
    "LOOP_FILTER": "OUT IN GND SUB!".split(),
    "LC_VCO": "VDD VCTRL GND FOUT VBGR SUB!".split(),
    "BANDGAP_REF": "VDD GND VBGR SUB!".split(),
}


def body(cell):
    """Device lines of `cell`, substrate pin renamed SUB! -> SUB_."""
    if cell not in PORTS:
        sys.exit("blocknetlist: unknown cell " + cell)
    if not os.path.exists(SRC):
        sys.exit("blocknetlist: missing " + SRC +
                 "\n  re-netlist from the repository root:"
                 "\n  xschem -n -q xschem/top-pll/LC_VCO_FPLL_tb.sch")
    lines, keep = [], False
    for raw in open(SRC):
        s = raw.rstrip("\n")
        if s.startswith(".subckt " + cell + " "):
            got = s.split()[2:]
            if got != PORTS[cell]:
                sys.exit("blocknetlist: %s port order changed in %s"
                         "\n  netlist: %s\n  expected: %s"
                         % (cell, SRC, " ".join(got), " ".join(PORTS[cell])))
            keep = True
            continue
        if keep and s.strip() == ".ends":
            break
        if keep and s.strip() and not s.startswith("*"):
            lines.append(s.replace("SUB!", "SUB_").replace("sub!", "SUB_"))
    if not lines:
        sys.exit("blocknetlist: .subckt %s not found in %s" % (cell, SRC))
    return lines


def ports(cell):
    """Port list with the substrate pin renamed, matching body()."""
    return [p.replace("SUB!", "SUB_") for p in PORTS[cell]]


def subckt(cell, lines=None):
    """`cell` as a complete, includable .subckt block."""
    lines = body(cell) if lines is None else lines
    return (".subckt " + cell + " " + " ".join(ports(cell)) + "\n"
            + "\n".join(lines) + "\n.ends\n")


def write(cell, path, lines=None):
    """Write `cell` as a .subckt to `path`; returns the path."""
    open(path, "w").write(subckt(cell, lines))
    return path


if __name__ == "__main__":
    for c in sys.argv[1:] or sorted(PORTS):
        n = len(body(c))
        print("%-16s %2d device lines   ports: %s"
              % (c, n, " ".join(ports(c))))

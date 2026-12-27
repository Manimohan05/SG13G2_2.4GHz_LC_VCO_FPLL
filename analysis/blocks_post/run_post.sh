#!/bin/bash
# Post-layout (PEX) simulation of every individual block that has an
# extracted netlist. Individual blocks only - there is no top-level PEX,
# and the integrated post-layout run is deliberately out of scope.
#
# Run from anywhere; decks are executed from simulations/ because they use
# relative .include paths.
cd "$(dirname "$0")/../../simulations" || exit 1
OUT="../analysis/blocks_post"
mkdir -p "$OUT/logs"

# tb_DSM_N_FREQ_DIV_PEX is kept for continuity but carries NO parasitics - it
# includes the LibreLane gate netlist. tb_DSM_N_FREQ_DIV_POST is the real
# post-layout deck for that block; run both, the pair is the comparison.
for d in tb_BGR_PEX tb_CP_LF_PEX tb_PHASE_FREQ_DET_PEX tb_DSM_N_FREQ_DIV_PEX \
         tb_DSM_N_FREQ_DIV_POST LC_VCO_PEX_tb; do
  [ -f "$d.spice" ] || { echo "MISSING $d.spice"; continue; }
  echo "=== $d : started $(date -Is) ==="
  /usr/bin/time -f "%e s wall, %M KB peak" \
    nice -n 15 ngspice -b "$d.spice" > "$OUT/logs/$d.log" 2> "$OUT/logs/$d.err"
  echo "=== $d : exit $?, finished $(date -Is) ==="
done
echo "ALLDONE $(date -Is)"

#!/bin/bash
# Re-run every pre-layout block deck against the netlists as they now stand.
# Decks are run from simulations/ because they use relative .include paths.
cd "$(dirname "$0")/../../simulations" || exit 1
OUT="../analysis/blocks_final"
mkdir -p "$OUT/logs"
for d in tb_BGR tb_CP tb_CP_LF tb_PHASE_FREQ_DET tb_DSM_N_FREQ_DIV_gate LC_VCO_tb; do
  [ -f "$d.spice" ] || { echo "MISSING $d.spice"; continue; }
  echo "=== $d : started $(date -Is) ==="
  /usr/bin/time -f "%e s wall, %M KB peak" \
    nice -n 15 ngspice -b "$d.spice" > "$OUT/logs/$d.log" 2> "$OUT/logs/$d.err"
  rc=$?
  echo "=== $d : exit $rc, finished $(date -Is) ==="
done
echo "ALLDONE $(date -Is)"

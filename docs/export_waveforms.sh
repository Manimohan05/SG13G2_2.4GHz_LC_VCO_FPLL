#!/bin/bash
# Export each pre-layout testbench WITH its simulated waveforms loaded.
#
# Writes images/waveforms/<CELL>.png, one per testbench.
#
# This is the companion to export_schematics.sh. That one renders the circuit;
# this one renders the circuit together with the graph widgets showing the
# result, which is what the testbench actually looks like after a run.
#
# It works because the testbenches already carry Xschem graph widgets with a
# "rawfile=$netlist_dir/<name>.raw" attribute. Xschem loads the raw when the
# schematic opens, so there is nothing to wire up here - but the raw has to
# exist. Run the simulations first:
#
#   cd simulations && ngspice -b tb_CP.spice      (and the rest)
#
# A testbench whose raw is missing is reported and skipped rather than
# exported blank.
#
# The render is the schematic canvas only - no menus, no window frame, no
# title bar - because "xschem print png" draws the canvas, not the window.
#
# Needs a working DISPLAY. If the X server is not reachable, xschem still
# exits 0 and writes an 87-byte blank, so each render goes to a staging
# directory and is only installed once it passes the size check.
#
# Run from the repository root, inside the container:
#
#   bash docs/export_waveforms.sh
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
OUT="$ROOT/images/waveforms"
TMP="$OUT/.staging"
mkdir -p "$OUT" "$TMP"
trap 'rm -rf "$TMP"' EXIT

# testbench : the raw its graphs expect
TBS=(
  "xschem/bgr/tb_BGR.sch:tb_BGR_transient.raw"
  "xschem/charge-pump/tb_CP.sch:CP_tran.raw"
  "xschem/charge-pump/tb_CP_LF.sch:tb_CP_LF_tran.raw"
  "xschem/phase-freq-detector/tb_PHASE_FREQ_DET.sch:tb_PHASE_FREQ_DET.raw"
  "xschem/lc-vco/LC_VCO_tb.sch:tb_LC_VCO_tran.raw"
  "xschem/dsm/xschem/tb_DSM_N_FREQ_DIV.sch:tb_DSM_N_FREQ_DIV.raw"
  "xschem/dsm/xschem/dsm_with_mdiv_tb.sch:test.raw"
  "xschem/top-pll/LC_VCO_FPLL_tb.sch:tb_LC_VCO_FPLL_100u_v1_244p8_rev2_view.raw"
)

echo "exporting ${#TBS[@]} testbenches with waveforms to images/waveforms/"
ok=0; bad=0; skip=0
for entry in "${TBS[@]}"; do
  s=${entry%%:*}; raw=${entry##*:}
  rel=${s#xschem/}
  name=$(basename "${rel%.sch}")     # cell name, as images/schematics and images/layouts use
  if [ ! -s "simulations/$raw" ]; then
    printf "  SKIP  %-46s no %s - run the simulation first\n" "$rel" "$raw"
    skip=$((skip+1)); continue
  fi
  png="$TMP/$name.png"
  # The waits matter: Xschem has to map the window, read the raw (the PLL one
  # is 130 MB) and draw the graphs before the canvas is worth capturing.
  timeout 300 xschem --tcl "
    after 6000 {
      catch {xschem zoom_full}
      after 3000 {
        catch {xschem print png {$png}}
        after 1500 {exit}
      }
    }
  " "$s" >/dev/null 2>&1
  sz=$(stat -c%s "$png" 2>/dev/null || echo 0)
  if [ "$sz" -gt 5000 ]; then
    printf "  ok    %-46s %6s KB\n" "$rel" "$((sz / 1024))"
    mv -f "$png" "$OUT/$name.png"
    ok=$((ok+1))
  else
    printf "  FAIL  %-46s (kept any existing PNG)\n" "$rel"
    rm -f "$png"
    bad=$((bad+1))
  fi
done
echo
echo "  $ok exported, $bad failed, $skip skipped -> images/waveforms/"
if [ "$bad" -gt 0 ] && [ "$ok" -eq 0 ]; then
  echo "  Every render failed. Check that DISPLAY ($DISPLAY) has an X server."
  exit 1
fi

#!/bin/bash
# Wait for the running PLL transient to finish, then post-process it.
#
# The ngspice deck only writes the rawfile - it does not analyse anything.
# This waits for the simulator to exit and then does, in order:
#
#   1. sanity-check the rawfile (present, non-trivial, reached the stop time)
#   2. decimate it to the _view.raw that the Xschem graph panels point at
#   3. run plot_pll_results.py  -> figures + the reference spur
#   4. append everything to analysis/loop/RESULTS_100u_rev2.txt
#
# WHAT IT DOES NOT DO: it cannot simulate phase noise. The transient
# integrates no device noise, so the spectrum it produces is deterministic -
# divider pattern, reference feedthrough, numerical floor. It is the right
# way to measure the REFERENCE SPUR, which is a deterministic tone and the
# whole reason this run exists. It is NOT a phase-noise simulation; ngspice
# has no closed-loop PLL noise analysis. Treat any L(f) number from it as an
# upper bound on the deterministic content, not as phase noise.
#
#   setsid nohup bash analysis/loop/after_run.sh >/dev/null 2>&1 &
cd "$(dirname "$0")/../.." || exit 1

RAW=simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw
VIEW=simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2_view.raw
LOG=simulations/_run100.log
OUT=analysis/loop/RESULTS_100u_rev2.txt
STOP=100e-6

say() { echo "$*" | tee -a "$OUT"; }

while pgrep -f "ngspice -b LC_VCO_FPLL_tb.spice" >/dev/null 2>&1; do sleep 60; done

{
  echo
  echo "========================================================================"
  echo "  100 us integrated PLL run - automatic post-processing"
  echo "  finished  : $(date '+%Y-%m-%d %H:%M:%S %Z')"
  echo "  deck      : simulations/LC_VCO_FPLL_tb.spice   (tran 10p 100u)"
  echo "  divider   : dsm_and_freq_divider_v1.so, N = 244.8"
  echo "  pump      : M9 179.96u/ng22, M5 35.50u/ng4   I_CP 50.79 uA, +0.36 %"
  echo "  filter    : 5th order, R5 = 1034.3 um rppd, C3 present"
  echo "  pre-run   : f_c 194.6 kHz, PM 59.4 deg, |F(10 MHz)| 314.4 ohm"
  echo "              K_VCO 130.8 MHz/V, local slope at V_CTRL 0.8387 V"
  echo "========================================================================"
} >> "$OUT"

reached=$(tr '\r' '\n' < "$LOG" 2>/dev/null \
          | grep -oE 'Reference value : +[0-9.eE+-]+' | tail -1 \
          | grep -oE '[0-9.eE+-]+$')
say ""
say "  simulated time reached : ${reached:-unknown} s  (target $STOP)"

err=$(tr '\r' '\n' < "$LOG" 2>/dev/null \
      | grep -iE 'timestep too small|trouble with node|fatal|singular|no convergence' \
      | head -3)
[ -n "$err" ] && { say "  SIMULATOR ERROR:"; say "$err"; }

if [ ! -f "$RAW" ]; then
  say ""
  say "  NO RAWFILE. ngspice stopped before the write statement."
  say "  Nothing to analyse - the run has to be repeated."
  exit 1
fi
say "  rawfile : $RAW  $(du -m "$RAW" | cut -f1) MB"

say ""
say "  ---- decimating for the Xschem graph panels -------------------------"
python3 analysis/pll/decimate_raw.py "$RAW" "$VIEW" 10 2>&1 | tee -a "$OUT"

say ""
say "  ---- plot_pll_results.py --------------------------------------------"
python3 xschem/top-pll/plots/plot_pll_results.py "$RAW" \
        -o xschem/top-pll/plots/figures 2>&1 | tee -a "$OUT"

say ""
say "  ---- reminder --------------------------------------------------------"
say "  The reference spur above is a real measurement: it is a deterministic"
say "  tone at f_ref = 10 MHz and the transient resolves it. Target -60 dBc."
say ""
say "  Any L(f) / phase-noise number above is NOT simulated phase noise."
say "  This transient contains no device noise. ngspice cannot do closed-loop"
say "  PLL phase noise; the -106.4 dBc/Hz figure rests on a Leeson estimate"
say "  for the VCO, which is still unverified."
say "========================================================================"

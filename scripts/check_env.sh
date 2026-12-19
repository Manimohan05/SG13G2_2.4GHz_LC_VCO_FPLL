#!/bin/bash
# Check that this clone can actually build and simulate before you start.
#
# Run this first, from the repository root, inside the container:
#     bash scripts/check_env.sh      (or: make check)
#
# It is read-only: it changes nothing, it only reports. Every failure says why
# it matters and what to do about it.

cd "$(dirname "$0")/.."
ROOT=$(pwd)
pass=0; fail=0; warn=0

ok()   { printf "  \033[32mOK\033[0m    %s\n" "$1"; pass=$((pass+1)); }
bad()  { printf "  \033[31mFAIL\033[0m  %s\n" "$1"; printf "        -> %s\n" "$2"; fail=$((fail+1)); }
note() { printf "  \033[33mWARN\033[0m  %s\n" "$1"; printf "        -> %s\n" "$2"; warn=$((warn+1)); }

echo
echo "Checking the environment for SG13G2_2.4GHz_LC_VCO_FPLL"
echo "repository root: $ROOT"
echo

# ---------------------------------------------------------------- repo itself
echo "Repository"
for f in spice/LC_VCO_FPLL.spice simulations/LC_VCO_FPLL_tb.spice \
         gds/LC_VCO_FPLL.gds xschem/top-pll/LC_VCO_FPLL.sch; do
  if [ -f "$f" ]; then ok "$f"
  else bad "$f is missing" "run this from the repository root, not a subdirectory"; fi
done

if [ -f simulations/4nH_INDUCTOR.spice ]; then
  ok "simulations/4nH_INDUCTOR.spice (decks .include it by bare name)"
else
  bad "simulations/4nH_INDUCTOR.spice is missing" \
      "the VCO decks will fail with 'could not find include file'"
fi
echo

# ------------------------------------------------- the co-simulated divider
# This is the one that bites a fresh clone. *.so is in .gitignore, so the
# compiled Verilator object the top-level testbench loads is NOT in the
# repository and has to be built once.
echo "Co-simulated divider"
need_v1=$(grep -ohE "simulation=\./[A-Za-z0-9_]+\.so" simulations/LC_VCO_FPLL_tb.spice 2>/dev/null \
          | head -1 | sed 's|simulation=\./||')
if [ -z "$need_v1" ]; then
  note "could not tell which .so the top-level deck wants" "check the .model dsmmod line"
elif [ -f "simulations/$need_v1" ]; then
  ok "simulations/$need_v1 present"
else
  bad "simulations/$need_v1 is missing - the top-level PLL deck cannot run" \
      "build it once with 'make cosim-v1' (see xschem/dsm/src/README_cosim.md); *.so is gitignored, so a fresh clone never has it"
fi
if command -v verilator >/dev/null 2>&1; then ok "verilator ($(verilator --version 2>&1 | head -1))"
else note "verilator not on PATH" "only needed to rebuild the divider .so"; fi
echo

# ------------------------------------------------------------------- the PDK
echo "PDK"
if [ -n "$PDK_ROOT" ] && [ -n "$PDK" ]; then ok "PDK_ROOT=$PDK_ROOT  PDK=$PDK"
else bad "PDK_ROOT and/or PDK are not set" \
         "export PDK_ROOT=/foss/pdks (or /opt/pdks on newer images); export PDK=ihp-sg13g2"; fi

[ -d "$PDK_ROOT/$PDK/libs.tech" ] && ok "$PDK_ROOT/$PDK/libs.tech exists" \
  || bad "no PDK at $PDK_ROOT/$PDK" "check PDK_ROOT - the PDK ships inside the container"

MODELS="$PDK_ROOT/$PDK/libs.tech/ngspice/models"
[ -f "$MODELS/cornerMOSlv.lib" ] && ok "device models found" \
  || bad "cornerMOSlv.lib not found under $MODELS" "the ngspice models are missing from the PDK"

# Why this matters: the testbenches ask for models by bare name
# (.lib cornerMOSlv.lib mos_tt). Nothing in this repository points at the PDK.
# It resolves because the PDK ships a .spiceinit that appends its models
# directory to ngspice's sourcepath, and the container sets SPICE_USERINIT_DIR
# to point at it. Get that wrong and EVERY simulation fails to find its models
# while the repository itself is perfectly fine.
if [ -f "$SPICE_USERINIT_DIR/.spiceinit" ]; then
  ok "SPICE_USERINIT_DIR -> $SPICE_USERINIT_DIR/.spiceinit"
elif [ -f "$HOME/.spiceinit" ] && grep -q sourcepath "$HOME/.spiceinit" 2>/dev/null; then
  ok "~/.spiceinit sets sourcepath"
else
  bad "no .spiceinit adds the PDK models to ngspice's sourcepath" \
      "export SPICE_USERINIT_DIR=$PDK_ROOT/$PDK/libs.tech/ngspice"
fi
echo

# -------------------------------------------------------------------- tools
echo "Tools"
for t in ngspice klayout magic xschem python3; do
  if command -v "$t" >/dev/null 2>&1; then ok "$t  ($($t --version 2>&1 | head -1 | cut -c1-48))"
  else bad "$t not on PATH" "start the uniccass-icdesign-tools container"; fi
done
python3 -c "import numpy, matplotlib" 2>/dev/null \
  && ok "python3 numpy + matplotlib" \
  || note "numpy/matplotlib missing" "needed by analysis/ and the plotting scripts"
echo

# ------------------------------------------------------------------ display
echo "Graphics (only needed for Xschem and interactive KLayout)"
if [ -z "$DISPLAY" ]; then
  note "DISPLAY is not set" "batch simulation, DRC, LVS and extraction still work"
elif timeout 10 xdpyinfo >/dev/null 2>&1; then
  ok "X server reachable at DISPLAY=$DISPLAY"
else
  note "DISPLAY=$DISPLAY set but no X server answers" \
       "on Windows start VcXsrv with 'Disable access control' ticked"
fi
echo

# ------------------------------------------------ does ngspice actually run?
echo "End-to-end simulation probe"
PROBE=$(mktemp -d); trap 'rm -rf "$PROBE"' EXIT
cat > "$PROBE/p.spice" <<'EOF'
.param temp=27
V1 d 0 0.6
V2 g 0 0.6
XM1 d g 0 0 sg13_lv_nmos w=1u l=0.13u ng=1 m=1 mm_ok=1
.control
op
print i(V1)
.endc
.lib cornerMOSlv.lib mos_tt
.end
EOF
OUT=$(cd "$PROBE" && timeout 120 ngspice -b p.spice 2>&1)
if echo "$OUT" | grep -qiE "i\(v1\)"; then
  ok "ngspice resolved cornerMOSlv.lib and solved an operating point"
else
  bad "the probe simulation did not run" \
      "$(echo "$OUT" | grep -iE 'error|cannot|could not' | head -2 | tr '\n' ' ')"
fi
echo

echo "----------------------------------------------------------"
printf "  %d passed, %d warnings, %d failed\n" "$pass" "$warn" "$fail"
echo "----------------------------------------------------------"
if [ "$fail" -eq 0 ]; then
  echo
  echo "Ready.  make sim-vco    a quick 500 ns VCO run"
  echo "        make drc        physical verification"
  echo "        make            list every target"
  exit 0
fi
echo
echo "Fix the FAIL lines above before running anything else."
exit 1

#!/bin/bash
# Export every pre-layout schematic to PNG, straight out of Xschem.
#
# Writes images/schematics/<CELL>.png, one per .sch, named after the cell so
# the name matches images/layouts/<CELL>.png and the netlist in spice/.
#
# Deliberately SKIPPED:
#   *_PEX*            post-layout testbenches - out of scope for this work
#   *_LVS*            layout-versus-schematic helper cells
#   v1_original/      superseded copies kept for reference
#   sg13g2_stdcells/  vendor cells
#   pdk_custom_SYM/   symbol library, not circuits
#
# Each schematic is checked for unresolvable symbols BEFORE it is rendered.
# Xschem does not fail on a symbol it cannot find: it draws a placeholder box
# with the pin stubs and carries on, so the export succeeds and the missing
# device is easy to miss in the picture. docs/check_symbols.py resolves every
# reference against the library path xschemrc builds, and anything with a
# missing symbol is reported and skipped rather than exported wrong.
#
# How it works. Xschem's "--tcl" hook does NOT run when "-q" is given: -q
# quits before the hook fires, which is why a straight
#   xschem -q --tcl "xschem print png out.png" foo.sch
# silently produces nothing. The GUI has to come up, draw, and only then can
# "xschem print png" render. Hence the "after" delays and the explicit exit.
#
# "print png" renders the window at its current size, so the window is resized
# to 2400 px first. At Xschem's default 1066x666 a transistor body is a few
# pixels across and the schematic reads as though symbols were missing.
#
# Run from the repository root, inside the container, with a working DISPLAY.
#
#   bash docs/export_schematics.sh
#
# DISPLAY MUST ACTUALLY WORK. In this container DISPLAY is
# host.docker.internal:0, i.e. an X server running on the Windows host. If that
# server is not up, xschem still starts and still exits 0, but "xschem print
# png" writes an 87-byte blank file instead of failing. Each render therefore
# goes to a temporary file first and is only moved into place once it passes
# the size check below - otherwise a run without a display would silently
# replace every good PNG in images/schematics/ with garbage.
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
OUT="$ROOT/images/schematics"
TMP="$OUT/.staging"
mkdir -p "$OUT" "$TMP"
trap 'rm -rf "$TMP"' EXIT

WIDTH=${WIDTH:-2400}
HEIGHT=${HEIGHT:-1500}

if [ "$#" -gt 0 ]; then
  SCHS=("$@")                       # re-export just these
else
  mapfile -t SCHS < <(git ls-files 'xschem/*.sch' \
    | grep -vE "_PEX|_LVS|v1_original/|sg13g2_stdcells/|pdk_custom_SYM/" \
    | sort)
fi

echo "checking symbols in ${#SCHS[@]} schematics"
python3 docs/check_symbols.py || {
  echo
  echo "  Fix the missing symbols above before exporting: a schematic that"
  echo "  renders a placeholder box is worse than no picture at all."
  echo
}

echo "exporting ${#SCHS[@]} schematics to images/schematics/ at ${WIDTH} px"
ok=0; bad=0; skip=0
for s in "${SCHS[@]}"; do
  rel=${s#xschem/}
  cell=$(basename "${s%.sch}")

  if ! python3 docs/check_symbols.py "$s" >/dev/null 2>&1; then
    printf "  SKIP  %-52s missing symbols, kept the existing PNG\n" "$rel"
    skip=$((skip+1))
    continue
  fi

  png="$TMP/$cell.png"
  # The resize has to be retried. A "wm geometry" issued before the window is
  # mapped is simply lost, and the slowest schematics - the top level and the
  # DSM testbenches - are still loading at that point, so they used to fall
  # back to Xschem's default 1066x666. This asks for the size, pumps the event
  # loop, and only renders once the window has actually reached it.
  timeout 240 xschem --tcl "
    proc shoot {path tries} {
      catch {wm geometry . ${WIDTH}x${HEIGHT}}
      catch {update}
      if {[winfo width .] < ${WIDTH} - 80 && \$tries > 0} {
        after 400 [list shoot \$path [expr {\$tries - 1}]]
        return
      }
      catch {xschem zoom_full}
      catch {update}
      catch {xschem print png \$path}
      after 900 {exit}
    }
    after 2500 {shoot {$png} 40}
  " "$s" >/dev/null 2>&1
  if [ -s "$png" ] && [ "$(stat -c%s "$png")" -gt 5000 ]; then
    printf "  ok    %-52s -> %s.png  %6s KB\n" "$rel" "$cell" \
           "$(( $(stat -c%s "$png") / 1024 ))"
    mv -f "$png" "$OUT/$cell.png"
    ok=$((ok+1))
  else
    printf "  FAIL  %s  (kept the existing PNG)\n" "$rel"
    rm -f "$png"
    bad=$((bad+1))
  fi
done
echo
echo "  $ok exported, $bad failed, $skip skipped -> images/schematics/"
if [ "$bad" -gt 0 ] && [ "$ok" -eq 0 ]; then
  echo
  echo "  Every render failed and nothing was overwritten. The usual cause is"
  echo "  that DISPLAY ($DISPLAY) has no X server behind it - start the host's"
  echo "  X server and run this again."
  exit 1
fi

echo
echo "  cropping the empty border off each export"
python3 docs/crop_schematics.py

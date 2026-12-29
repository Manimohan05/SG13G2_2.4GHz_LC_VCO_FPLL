#!/bin/bash
# Export every pre-layout schematic to PNG, straight out of Xschem.
#
# Writes images/schematics/<block>__<cell>.png, one per .sch.
#
# Deliberately SKIPPED:
#   *_PEX*            post-layout testbenches - out of scope for this work
#   *_LVS*            layout-versus-schematic helper cells
#   v1_original/      superseded copies kept for reference
#   sg13g2_stdcells/  vendor cells
#   pdk_custom_SYM/   symbol library, not circuits
#
# How it works. Xschem's "--tcl" hook does NOT run when "-q" is given: -q
# quits before the hook fires, which is why a straight
#   xschem -q --tcl "xschem print png out.png" foo.sch
# silently produces nothing. The GUI has to come up, draw, and only then can
# "xschem print png" render. Hence the "after" delays and the explicit exit.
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

mapfile -t SCHS < <(git ls-files 'xschem/*.sch' \
  | grep -vE "_PEX|_LVS|v1_original/|sg13g2_stdcells/|pdk_custom_SYM/" \
  | sort)

echo "exporting ${#SCHS[@]} schematics to images/schematics/"
ok=0; bad=0
for s in "${SCHS[@]}"; do
  rel=${s#xschem/}
  name=$(echo "${rel%.sch}" | tr '/' '-')
  png="$TMP/$name.png"
  timeout 90 xschem --tcl "
    after 3500 {
      catch {xschem zoom_full}
      catch {xschem print png {$png}}
      after 700 {exit}
    }
  " "$s" >/dev/null 2>&1
  if [ -s "$png" ] && [ "$(stat -c%s "$png")" -gt 5000 ]; then
    printf "  ok    %-52s %6s KB\n" "$rel" "$(( $(stat -c%s "$png") / 1024 ))"
    mv -f "$png" "$OUT/$name.png"
    ok=$((ok+1))
  else
    printf "  FAIL  %s  (kept the existing PNG)\n" "$rel"
    rm -f "$png"
    bad=$((bad+1))
  fi
done
echo
echo "  $ok exported, $bad failed -> images/schematics/"
if [ "$bad" -gt 0 ] && [ "$ok" -eq 0 ]; then
  echo
  echo "  Every render failed and nothing was overwritten. The usual cause is"
  echo "  that DISPLAY ($DISPLAY) has no X server behind it - start the host's"
  echo "  X server and run this again."
  exit 1
fi

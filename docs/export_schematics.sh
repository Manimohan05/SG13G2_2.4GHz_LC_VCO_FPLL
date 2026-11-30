#!/bin/bash
# Export every pre-layout schematic to PNG, straight out of Xschem.
#
# Writes docs/schematics/<block>__<cell>.png, one per .sch.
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
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
OUT="$ROOT/docs/schematics"
mkdir -p "$OUT"

mapfile -t SCHS < <(git ls-files 'xschem/*.sch' \
  | grep -vE "_PEX|_LVS|v1_original/|sg13g2_stdcells/|pdk_custom_SYM/" \
  | sort)

echo "exporting ${#SCHS[@]} schematics to docs/schematics/"
ok=0; bad=0
for s in "${SCHS[@]}"; do
  rel=${s#xschem/}
  name=$(echo "${rel%.sch}" | tr '/' '-')
  png="$OUT/$name.png"
  timeout 90 xschem --tcl "
    after 3500 {
      catch {xschem zoom_full}
      catch {xschem print png {$png}}
      after 700 {exit}
    }
  " "$s" >/dev/null 2>&1
  if [ -s "$png" ] && [ "$(stat -c%s "$png")" -gt 5000 ]; then
    printf "  ok    %-52s %6s KB\n" "$rel" "$(( $(stat -c%s "$png") / 1024 ))"
    ok=$((ok+1))
  else
    printf "  FAIL  %s\n" "$rel"
    bad=$((bad+1))
  fi
done
echo
echo "  $ok exported, $bad failed -> docs/schematics/"

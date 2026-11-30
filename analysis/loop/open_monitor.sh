#!/bin/bash
# Open the simulation window: black background, green text, showing the raw
# ngspice output of the running transient - the same stream the simulator
# prints if started in that terminal, carriage-return progress line included.
#
# Launched with setsid, so closing the window cannot touch the simulation.
#
#   bash analysis/loop/open_monitor.sh                      # 100 us run
#   bash analysis/loop/open_monitor.sh simulations/_run40.log
LOG=${1:-simulations/_run100.log}
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
setsid xterm -title "ngspice  $LOG" \
  -bg black -fg green -fa Monospace -fs 11 \
  -geometry 120x36 -sb -sl 20000 \
  -e bash -c "cd '$ROOT' && tail -n +1 -f '$LOG'" \
  >/dev/null 2>&1 &
echo "simulation window opened for $LOG"

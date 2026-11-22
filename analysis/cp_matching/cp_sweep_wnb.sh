#!/bin/bash
# sweep the NMOS sink width to re-centre up/down matching
cd "$(dirname "$0")"
for W in 36.0 37.0 38.0 38.5 39.0 40.0 40.7; do
  sed "s/^\.param W_NB=.*/.param W_NB=${W}u  n_NB=5  W_NS=6u    n_NS=1/" cp_dc_match.spice > _sw.spice
  sed -i "s/cp_up\.txt/up_${W}.txt/; s/cp_dn\.txt/dn_${W}.txt/; s/cp_net\.txt/net_${W}.txt/" _sw.spice
  ngspice -b _sw.spice >/dev/null 2>&1
done
rm -f _sw.spice

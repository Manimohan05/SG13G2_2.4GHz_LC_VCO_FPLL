#!/bin/sh
# PFD transfer characteristic around zero phase error.
# phi = t(F_DIV edge) - t(F_REF edge), in ns.
#
# Measures the PHASE_FREQ_DET subcircuit ALONE - no charge pump - so the result
# separates detector timing from pump switching charge.  Prints the two DC
# averages; convert to pulse widths with
#     t_UP(low)  = (1 - up_avg/VDD) * T_ref        UP is active low (Q_N)
#     t_DN(high) = (dn_avg/VDD)     * T_ref        DN is active high (Q)
# The 20-50 ns window is exactly three 10 ns periods, so the averages are exact.
# Writes its deck into simulations/ (gitignored _* name) and removes it after.
cd "$(dirname "$0")/../../simulations" || exit 1
echo "phi_ns up_avg dn_avg"
for PHI in -2.0 -1.0 -0.5 -0.2 -0.1 -0.05 0.0 0.05 0.1 0.2 0.5 1.0 2.0; do
  TDD=$(awk -v p="$PHI" 'BEGIN{printf "%.4f", 3.0+p}')
  cat > _pfd_pt_run.spice <<EOF
* PFD symmetry point: phi = ${PHI} ns
.param VDD = 1.2
Vdd VDD GND 'VDD'
Vfref F_REF GND 0 pulse(0 'VDD' 3n 1n 1n 5n 10n)
Vfvco F_DIV GND 0 pulse(0 'VDD' ${TDD}n 1n 1n 5n 10n)
x2 F_REF UP VDD GND F_DIV DN PHASE_FREQ_DET
.option temp = 27
.tran 20p 50n uic
.control
run
meas tran up_avg avg v(UP) from=20n to=50n
meas tran dn_avg avg v(DN) from=20n to=50n
.endc
.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerHBT.lib hbt_typ
.lib cornerRES.lib res_typ
.include sg13g2_stdcell.spice
.global VDD GND
.subckt PHASE_FREQ_DET FREF UP VDD GND FDIV DN
x1 net1 UP FREF VDD nRST VDD GND sg13g2_dfrbp_2
x2 DN net2 FDIV VDD nRST VDD GND sg13g2_dfrbp_2
x3 nRST net1 DN VDD GND sg13g2_nand2_2
.ends
.end
EOF
  nice -n 15 ngspice -b _pfd_pt_run.spice > _pfd_pt_run.log 2>/dev/null
  UA=$(awk '/^up_avg/{print $3}' _pfd_pt_run.log)
  DA=$(awk '/^dn_avg/{print $3}' _pfd_pt_run.log)
  echo "$PHI $UA $DA"
done
rm -f _pfd_pt_run.spice _pfd_pt_run.log

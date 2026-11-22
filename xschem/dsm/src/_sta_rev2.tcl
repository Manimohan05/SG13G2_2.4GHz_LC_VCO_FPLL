read_liberty /foss/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib
read_verilog _rev2_sta.v
link_design dsm_and_freq_divider
create_clock -name vco -period 0.4098 [get_ports freq_in]
report_worst_slack -max
report_tns
puts "==== worst path ===="
report_checks -path_delay max -digits 4 -group_path_count 1

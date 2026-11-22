read_liberty /foss/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib
read_verilog mmd_syn.v
link_design mmd_phase_switch
# liberty time_unit is 1 ns -> 2.44 GHz = 0.4098 ns
create_clock -name vco -period 0.4098 [get_ports clk]
set_input_delay  0.05 -clock vco [get_ports {rst m_val* s_val*}]
set_output_delay 0.05 -clock vco [all_outputs]
puts "==== worst paths, full-rate VCO domain ===="
report_checks -path_delay max -digits 4 -group_path_count 2
puts "==== summary ===="
report_worst_slack -max
report_tns

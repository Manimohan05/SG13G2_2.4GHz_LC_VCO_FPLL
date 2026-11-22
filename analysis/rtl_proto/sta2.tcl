read_liberty /foss/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib
read_verilog mmd2_syn.v
link_design mmd_div2_phase
create_clock -name vco -period 0.4098 [get_ports clk]
# the internal /2 output is a generated clock at half rate
set halfpin [get_pins -quiet -of_objects [get_cells -quiet *half*] -filter "lib_pin_name==Q"]
if {$halfpin != ""} { create_generated_clock -name half -source [get_ports clk] -divide_by 2 $halfpin }
puts "==== worst path ===="
report_checks -path_delay max -digits 4 -group_path_count 1
puts "==== summary ===="
report_worst_slack -max
report_tns

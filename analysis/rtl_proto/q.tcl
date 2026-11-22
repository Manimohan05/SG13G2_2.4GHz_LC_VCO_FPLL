read_liberty /foss/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib
puts "DFF variants available:"
foreach c [list sg13g2_dfrbpq_1 sg13g2_dfrbpq_2 sg13g2_dfrbp_1 sg13g2_dfrbp_2 sg13g2_dfrbp_4] {
  set lc [get_lib_cells -quiet $c]
  if {$lc != ""} { puts "   $c" }
}

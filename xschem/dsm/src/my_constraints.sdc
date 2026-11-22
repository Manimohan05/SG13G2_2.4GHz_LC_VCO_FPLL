# 1. Define sclk (e.g., 100MHz)
create_clock -name sclk -period 10.0 [get_ports {sclk}]

# 2. Define freq_in.
#    Revision 1 used 0.333 ns (3 GHz). The VCO actually runs at 2.44 GHz, so
#    that over-constrained the design by 23%. The real target is 0.4098 ns;
#    0.400 ns is used here to keep a small guard band without giving away the
#    77 ps that the 3 GHz figure was costing.
create_clock -name freq_in -period 0.400 [get_ports {freq_in}]

# 3. Tell the tool these clocks are independent (Asynchronous)
# This is the most important part for your area/timing!
set_clock_groups -asynchronous -group [get_clocks sclk] -group [get_clocks freq_in]

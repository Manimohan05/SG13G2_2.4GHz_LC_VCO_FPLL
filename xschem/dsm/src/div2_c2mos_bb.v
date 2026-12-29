// Blackbox declaration for the custom full-rate divide-by-2.
//
// The cell itself is transistors, not logic: analysis/div2_frontend/
// div2_cells.py, candidate `div2c2b`. Synthesis must not touch it, and must
// not try to map it, so it is declared here as a blackbox and read with
// `read_verilog -lib`.
//
// Pin list matches the SPICE subcircuit, less the supplies:
//     .subckt div2 CLK CLKB Q QB VDD GND
`default_nettype none
(* blackbox *)
module div2_c2mos (
    input  wire CLK,
    input  wire CLKB,
    output wire Q,
    output wire QB
);
endmodule
`default_nettype wire

// Behavioural stand-in for the custom divide-by-2, for RTL simulation only.
// The real cell is transistors: analysis/div2_frontend/div2_cells.py,
// candidate `div2c2b`. Synthesis reads div2_c2mos_bb.v instead, which
// declares the same pins as a blackbox.
`default_nettype none
module div2_c2mos (
    input  wire CLK,
    input  wire CLKB,
    output wire Q,
    output wire QB
);
    reg q = 1'b0;                       // the real cell self-starts; measured
    always @(posedge CLK) q <= ~q;
    assign Q  = q;
    assign QB = ~q;
endmodule
`default_nettype wire

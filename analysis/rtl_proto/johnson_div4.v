// ============================================================
// Synchronous divide-by-4 with four quadrature phases.
//
// PROTOTYPE - lives under analysis/, not in the design RTL.
//
// Two flip-flops in a Johnson (twisted-ring) configuration, both clocked by
// the full-rate VCO clock. The state sequence is
//
//     q1 q0 : 00 -> 10 -> 11 -> 01 -> 00     (period 4)
//
// so q0, q1, ~q0, ~q1 are four copies of the divided clock, each shifted from
// the next by exactly ONE VCO period. Selecting a different phase therefore
// swallows or adds a single VCO cycle - which is the whole point: it gives the
// divider a modulus step of 1 instead of the 8 the present
// Divide_by_4 -> prescaler -> Output_Div2 chain produces.
//
// A ripple divider (two toggle FFs in series, as in Divide_by_4.v) cannot do
// this: its outputs are separated by a flip-flop delay, not a defined phase.
// ============================================================
`default_nettype none

module johnson_div4 (
    input  wire       clk,      // full-rate VCO clock
    input  wire       rst,      // active-high, asynchronous
    output wire [3:0] ph,       // ph[k] leads ph[k+1] by one VCO period
    output wire       q0_o,     // raw state, for the safe-window test
    output wire       q1_o
);

    reg q0, q1;

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            q0 <= 1'b0;
            q1 <= 1'b0;
        end else begin
            q0 <= ~q1;          // twisted feedback
            q1 <=  q0;
        end
    end

    // four phases, each one VCO period apart
    assign ph[0] =  q0;
    assign ph[1] =  q1;
    assign ph[2] = ~q0;
    assign ph[3] = ~q1;

    assign q0_o = q0;
    assign q1_o = q1;

endmodule

`default_nettype wire

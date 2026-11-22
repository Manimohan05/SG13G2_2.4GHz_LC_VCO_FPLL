// ============================================================
// Step-2 multi-modulus divider: fixed /2 at full rate, phase switching below.
//
// PROTOTYPE - lives under analysis/, not in the design RTL.
//
// The step-1 version (mmd_phase_switch.v) is functionally exact but needs its
// control logic in the 2.44 GHz domain, where this standard-cell library has a
// budget of only ~49-80 ps between flip-flops - about one inverter. It cannot
// close. See FINDINGS.md.
//
// Here a single bare toggle flip-flop divides by 2 first. Nothing else runs at
// full rate, so the 2.44 GHz path is DFF -> DFF with no logic at all, exactly
// like the existing Divide_by_4.v. Everything below sees 1.22 GHz (820 ps),
// which leaves roughly 460 ps for logic - comfortable.
//
// The price is granularity: each phase advance now swallows one 1.22 GHz
// cycle = TWO VCO periods, so
//
//     N = 16*M + 2*S          S = 0..7
//
// giving a modulus step of 2 instead of 1. Worth 20*log10(4) ~ 12 dB against
// the present step of 8, rather than the 18 dB a step of 1 would give.
// ============================================================
`default_nettype none

module mmd_div2_phase #(
    parameter MW = 7
) (
    input  wire          clk,          // full-rate VCO clock
    input  wire          rst,          // active-high, asynchronous
    input  wire [MW-1:0] m_val,        // N = 16*m_val + 2*s_val
    input  wire [2:0]    s_val,        // 0..7
    output wire          div_out
);

    // ---- the only full-rate element: a bare toggle flop -------------------
    reg half;
    always @(posedge clk or posedge rst) begin
        if (rst) half <= 1'b0;
        else     half <= ~half;
    end

    // ---- everything else at 1.22 GHz --------------------------------------
    mmd_phase_switch #(.MW(MW)) u_core (
        .clk     (half),
        .rst     (rst),
        .m_val   (m_val),
        .s_val   (s_val),
        .div_out (div_out)
    );

endmodule

`default_nettype wire

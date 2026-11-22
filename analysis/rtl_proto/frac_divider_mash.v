// ============================================================
// Fractional-N divider: MASH 1-1-1 driving the step-2 phase-switching divider.
//
// PROTOTYPE - lives under analysis/, not in the design RTL.
//
// The inner divider produces N = 2*K with K = 8*M + S, so everything is
// handled in units of K (half-counts). The modulator rides on the integer
// part:
//
//     K[n]  = k_int + y[n]        y in -3 .. +4
//     M     = K >> 3     S = K[2:0]
//     N[n]  = 2 * K[n]
//
// Average output frequency is f_ref * 2 * (k_int + frac/2^9), so for a 10 MHz
// reference and k_int = 122 the loop lands at 2.44 GHz. Channel resolution is
// 2*f_ref/2^9 = 39 kHz - ample for BLE's 2 MHz spacing.
//
// Splitting K into M and S is plain combinational arithmetic in the reference
// clock domain (10 MHz), so it costs nothing in timing.
// ============================================================
`default_nettype none

module frac_divider_mash #(
    parameter W  = 9,
    parameter MW = 7
) (
    input  wire          clk,        // full-rate VCO clock
    input  wire          rst,        // active-high, asynchronous
    input  wire [7:0]    k_int,      // integer part in half-counts (e.g. 122)
    input  wire [W-1:0]  frac,       // fractional word
    output wire          div_out     // to the phase detector
);

    wire signed [3:0] y;

    // The modulator makes one decision per reference period, but it must not
    // update on the SAME edge the divider consumes m_val/s_val: the swallow
    // count is loaded at the rising edge of div_out and the counter reloads at
    // the same toggle, so a modulator clocked on posedge races both of them
    // and the applied ratio becomes a mix of the old and new words. The
    // symptom is a skewed output histogram - ratio 248 vanishing while 250
    // gets double weight - even though the mean comes out correct.
    //
    // Clocking on the falling edge moves the update to the middle of the
    // output period, so m_val and s_val are stable well before either is used.
    mash111 #(.W(W)) u_mash (
        .clk  (~div_out),
        .rst  (rst),
        .frac (frac),
        .y    (y)
    );

    // K = k_int + y, then split into the counter value and the swallow count
    wire signed [9:0] k_sum = $signed({2'b00, k_int}) + $signed({{6{y[3]}}, y});
    wire        [9:0] k     = k_sum[9:0];

    wire [MW-1:0] m_val = k[9:3];
    wire [2:0]    s_val = k[2:0];

    mmd_div2_phase #(.MW(MW)) u_div (
        .clk     (clk),
        .rst     (rst),
        .m_val   (m_val),
        .s_val   (s_val),
        .div_out (div_out)
    );

endmodule

`default_nettype wire

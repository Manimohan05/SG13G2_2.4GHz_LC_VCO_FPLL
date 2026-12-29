// STA harness, not a design file.
//
// `dsm_and_freq_divider` with the full-rate divide-by-2 lifted out, so the
// clock port IS the divided clock. That is exactly the question revision 4
// asks: with the 2.44 GHz flop gone (see mmd_div2_hard.v), does everything
// that remains close timing at 1.22 GHz?
//
// OpenSTA cannot link a design containing a blackbox with no liberty cell, so
// constraining the real rev-4 netlist directly would need a hand-written
// liberty for div2_c2mos. This harness answers the same question without one.
// The body below is copied from dsm_and_freq_divider.v unchanged apart from
// the clock.
`default_nettype none

module dsm_and_freq_divider_core (
    input  wire freq_half,    // 1.22 GHz, the custom divide-by-2's output
    input  wire rst,
    input  wire sclk,
    input  wire sdata,
    input  wire en,
    output wire freq_out
);

    wire [14:0] word;

    shift_reg_serial15 u_cfg (
        .sclk  (sclk),
        .rst   (rst),
        .en    (en),
        .sdata (sdata),
        .q     (word)
    );

    wire [7:0]  k_int = 8'd120 + {5'd0, word[14:12]};
    wire [11:0] frac  = word[11:0];

    wire dith;
    lfsr16 u_dith (
        .clk     (~freq_out),
        .rst     (rst),
        .bit_out (dith)
    );

    wire signed [3:0] y;

    mash111 #(.W(12), .ORDER(2)) u_mash (
        .clk  (~freq_out),
        .rst  (rst),
        .frac (frac),
        .dith (dith),
        .y    (y)
    );

    wire signed [9:0] k_sum = $signed({2'b00, k_int}) + $signed({{6{y[3]}}, y});
    wire        [9:0] k     = k_sum[9:0];

    mmd_phase_switch_r4 #(.MW(7)) u_core (
        .clk     (freq_half),
        .rst     (rst),
        .m_val   (k[9:3]),
        .s_val   (k[2:0]),
        .div_out (freq_out)
    );

endmodule

`default_nettype wire

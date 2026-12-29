// Revision-4 divider top, for RTL simulation. Identical to
// dsm_and_freq_divider except that the full-rate divide-by-2 is the custom
// cell (mmd_div2_hard) rather than an inferred flip-flop.
`default_nettype none

module dsm_and_freq_divider_r4 (
    input  wire freq_in,
    input  wire freq_inb,
    input  wire rst,
    input  wire sclk,
    input  wire sdata,
    input  wire en,
    output wire freq_out
);

    wire [14:0] word;

    shift_reg_serial15 u_cfg (
        .sclk (sclk), .rst (rst), .en (en), .sdata (sdata), .q (word)
    );

    wire [7:0]  k_int = 8'd120 + {5'd0, word[14:12]};
    wire [11:0] frac  = word[11:0];

    wire dith;
    lfsr16 u_dith (.clk (~freq_out), .rst (rst), .bit_out (dith));

    wire signed [3:0] y;
    mash111 #(.W(12), .ORDER(2)) u_mash (
        .clk (~freq_out), .rst (rst), .frac (frac), .dith (dith), .y (y)
    );

    wire signed [9:0] k_sum = $signed({2'b00, k_int}) + $signed({{6{y[3]}}, y});
    wire        [9:0] k     = k_sum[9:0];

    mmd_div2_hard #(.MW(7)) u_div (
        .clk (freq_in), .clkb (freq_inb), .rst (rst),
        .m_val (k[9:3]), .s_val (k[2:0]), .div_out (freq_out)
    );

endmodule

`default_nettype wire

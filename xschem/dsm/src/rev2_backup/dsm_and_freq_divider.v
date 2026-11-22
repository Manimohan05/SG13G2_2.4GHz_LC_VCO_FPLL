// ============================================================
// Fractional-N divider for the 2.4 GHz LC-VCO PLL.
//
// REVISION 2 - MASH 1-1-1 modulator driving a step-2 phase-switching divider.
// The revision-1 design (first-order modulator, {240, 248} dual-modulus) is
// preserved verbatim in v1_original/ and its modules are still present in this
// directory, unused.
//
// Why it changed
// --------------
// The revision-1 divider offered only two ratios, 8 apart, so a single modulus
// decision moved the feedback edge by 8 VCO periods (3.3 ns) against a 348 ps
// PFD reset pulse. That injected ~166x more charge per reference cycle than
// charge-pump current mismatch did, and was the dominant reference-spur
// mechanism - not the charge pump, which measures ~0 dB of influence.
//
// A first-order modulator also gives no shaping benefit here at all: the
// divider's ratio error is integrated on its way to the phase detector, which
// cancels exactly one order, leaving (1-z^-1)^0 - a flat phase-noise floor.
//
// Measured improvement (behavioural, divider quantisation noise only):
//     step 8 -> step 2        +12.0 dB  (= 20*log10(4), flat across offset)
//     + MASH 1-1-1            +28.2 dB on the worst tone
//
// Interface is UNCHANGED, so DSM_N_FREQ_DIV keeps its pin list and the
// top-level LC_VCO_FPLL schematic and netlist do not move. The configuration
// word is now 12 bits instead of 9; the serial protocol is identical, it just
// takes 12 clocks.
//
//     word[11:9] integer offset  -> k_int = 120 + offset
//     word[8:0]  fractional part
//     N_avg = 2*(k_int + frac/512) = 240 + 2*offset + frac/256
//
// giving N = 240 .. 256 with a resolution of 1/256 (39 kHz at the output),
// which covers the specified 2.40 - 2.48 GHz range.
//
// Why step 2 and not step 1: swallowing a single VCO cycle needs decision
// logic in the 2.44 GHz domain, where this standard-cell library affords only
// ~49-80 ps between flip-flops - about one inverter. A step-1 version is in
// analysis/rtl_proto/ and is functionally exact but misses timing by 394 ps.
// See analysis/rtl_proto/FINDINGS.md.
// ============================================================
`default_nettype none

module dsm_and_freq_divider (
    input  wire freq_in,      // Frequency input from VCO
    input  wire rst,          // Active-high reset
    input  wire sclk,         // Serial clock for the configuration register
    input  wire sdata,        // Serial data input (MSB first)
    input  wire en,           // Enable loading of serial data
    output wire freq_out      // Frequency output to the PFD
);

    wire [11:0] word;

    shift_reg_serial12 u_cfg (
        .sclk  (sclk),
        .rst   (rst),
        .en    (en),
        .sdata (sdata),
        .q     (word)
    );

    // integer part in half-counts: 120 .. 127  ->  N = 240 .. 254 (+ fraction)
    wire [7:0] k_int = 8'd120 + {5'd0, word[11:9]};
    wire [8:0] frac  = word[8:0];

    wire signed [3:0] y;

    // One modulus decision per reference period. Clocked on the FALLING edge
    // of freq_out: the divider loads its swallow count on the rising edge, so
    // a modulator updating on the same edge races it and the applied ratio
    // becomes a mix of the old and new words. That fault leaves the mean ratio
    // correct while corrupting the per-cycle sequence - which is precisely
    // what sets the spur - so it does not show up in an average-only check.
    mash111 #(.W(9)) u_mash (
        .clk  (~freq_out),
        .rst  (rst),
        .frac (frac),
        .y    (y)
    );

    // K = k_int + y, split into counter value and swallow count
    wire signed [9:0] k_sum = $signed({2'b00, k_int}) + $signed({{6{y[3]}}, y});
    wire        [9:0] k     = k_sum[9:0];

    mmd_div2_phase #(.MW(7)) u_div (
        .clk     (freq_in),
        .rst     (rst),
        .m_val   (k[9:3]),
        .s_val   (k[2:0]),
        .div_out (freq_out)
    );

endmodule

`default_nettype wire

// ============================================================
// Fractional-N divider for the 2.4 GHz LC-VCO PLL.
//
// REVISION 3 - dithered 12-bit MASH 1-1-1 driving a step-2 phase-switching
// divider. Revision 1 (first-order modulator, {240, 248} dual-modulus) is kept
// verbatim in v1_original/; revision 2 (undithered 9-bit MASH) in rev2_backup/.
//
// Why it changed
// --------------
// Two separate spur mechanisms were measured, and this file addresses the
// fractional one. (The reference spur turned out to be a loop-filter defect -
// no shunt capacitor on the charge-pump output - and is fixed there. See
// analysis/refspur/FINDINGS.md.)
//
// 1. Revision 1 offered only two ratios, 8 apart, dithered first-order. A
//    single modulus decision moved the feedback edge by 8 VCO periods (3.3 ns
//    against a 100 ns reference period). That is benign at exactly one channel
//    - the half-integer one, where the dither lands at f_ref/2 = 5 MHz, far
//    outside the loop bandwidth, which is the channel the paper measures. At
//    every other channel the tones fall INSIDE the loop bandwidth, where the
//    loop passes them with the full N = 244 gain. Worst channel: unusable.
//
// 2. A first-order modulator also gives no shaping benefit here: the divider's
//    ratio error is integrated on its way to the phase detector, cancelling one
//    order and leaving (1-z^-1)^0 - a flat floor.
//
// Fractional-spur performance, quoted as in-band rms phase error at the PLL
// output with the option-B loop filter (f_c = 137.5 kHz, PM 50.3 deg):
//
//     rev-1, 1st-order, step 8, N=243.98   7.898  rad   (515.2 ps)
//     rev-1, 1st-order, step 8, N=244.61   0.631  rad   ( 41.2 ps)
//     rev-3, dither at accumulator 1       0.0614 rad   (  4.0 ps)   superseded
//     rev-3, dither at accumulator 3       0.0279 rad   (  1.8 ps)   <- as built
//     rev-3, frac=0 (integer-N channel)    0.0016 rad   (  0.1 ps)
//
// A dBc spur figure is deliberately NOT quoted for the dithered cases. Dither
// replaces the coherent tones with a noise floor, and a floor's apparent "spur"
// level drops 3 dB every time the analysis window doubles - so the number would
// describe the FFT, not the circuit. Earlier revisions of this header carried
// -56.1 and -60.8 dBc from exactly that mistake. The rms phase error above is
// window-independent. See analysis/v1_ratio/inband.py.
//
// Interface is UNCHANGED, so DSM_N_FREQ_DIV keeps its pin list and the
// top-level LC_VCO_FPLL schematic and netlist do not move. The configuration
// word is now 15 bits instead of 12; the serial protocol is identical, it just
// takes 15 clocks.
//
//     word[14:12] integer offset  -> k_int = 120 + offset
//     word[11:0]  fractional part
//     N_avg = 2*(k_int + frac/4096) = 240 + 2*offset + frac/2048
//
// giving N = 240 .. 256 at a resolution of 1/2048 (4.88 kHz at the output,
// improved from 39.1 kHz), covering the specified 2.40 - 2.48 GHz range.
//
// Why step 2 and not step 1: swallowing a single VCO cycle needs decision logic
// in the 2.44 GHz domain, where this standard-cell library affords only
// ~49-80 ps between flip-flops - about one inverter. A step-1 version is in
// analysis/rtl_proto/ and is functionally exact but misses timing by 394 ps.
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

    wire [14:0] word;

    shift_reg_serial15 u_cfg (
        .sclk  (sclk),
        .rst   (rst),
        .en    (en),
        .sdata (sdata),
        .q     (word)
    );

    // integer part in half-counts: 120 .. 127  ->  N = 240 .. 254 (+ fraction)
    wire [7:0]  k_int = 8'd120 + {5'd0, word[14:12]};
    wire [11:0] frac  = word[11:0];

    // 1-LSB dither, reference rate. Breaks the modulator's limit cycles so the
    // worst-channel tones become a noise floor instead of discrete spurs.
    wire dith;
    lfsr16 u_dith (
        .clk     (~freq_out),
        .rst     (rst),
        .bit_out (dith)
    );

    wire signed [3:0] y;

    // One modulus decision per reference period. Clocked on the FALLING edge of
    // freq_out: the divider loads its swallow count on the rising edge, so a
    // modulator updating on the same edge races it and the applied ratio
    // becomes a mix of the old and new words. That fault leaves the MEAN ratio
    // correct while corrupting the per-cycle sequence - which is precisely what
    // sets the spur - so it does not show up in an average-only check.
    mash111 #(.W(12), .ORDER(2)) u_mash (
        .clk  (~freq_out),
        .rst  (rst),
        .frac (frac),
        .dith (dith),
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

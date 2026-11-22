// ============================================================
// MASH 1-1-1 delta-sigma modulator.
//
// REVISION 3 - widened from 9 to 12 bits and given a dither input.
// The 9-bit undithered version is kept in rev2_backup/mash111.v.
//
// Three cascaded first-order accumulators. The carries are recombined as
//
//     y[n] = c1[n] + (c2[n] - c2[n-1]) + (c3[n] - 2c3[n-1] + c3[n-2])
//
// giving quantisation noise shaped by (1-z^-1)^3 and an output of -3 .. +4.
//
// Why the shaping matters here: the divider's ratio error is INTEGRATED on its
// way to the phase detector, which cancels one order. A first-order modulator
// is therefore left with (1-z^-1)^0 - a flat phase-noise floor and no shaping
// benefit at all. MASH 1-1-1 leaves (1-z^-1)^2, rising at 40 dB/decade into the
// region the loop filter removes.
//
// Why 12 bits and not 9
// ---------------------
// The word width sets how finely the dither can be applied. One LSB of dither
// on a 9-bit word is 1/512 of full scale, which is a large enough perturbation
// that it becomes the dominant noise source and does not improve with loop
// tuning. At 12 bits one LSB is 1/4096 and the dither stops dominating.
//
// (The -43 / -56.1 / -60.8 dBc figures this header used to quote were
// resolution-bandwidth dependent - see dsm_and_freq_divider.v.)
//
// Widening the word alone, with no dither, changes nothing - the limit cycles
// are the same rational fractions. It is the dither that breaks them, and the
// extra bits that let the dither be small. See analysis/fracspur/FINDINGS.md.
//
// Channel resolution improves as a side effect: 39.1 kHz -> 4.88 kHz.
// ============================================================
`default_nettype none

module mash111 #(
    parameter W     = 12,
    // Cascade depth. 3 = MASH 1-1-1, 2 = MASH 1-1.
    //
    // Order 3 shapes by (1-z^-1)^3, but its output spans -3..+4, which the
    // step-2 divider turns into N = 238..252 - a +-3.02 ns phase step at the
    // PFD every reference cycle against its ~340 ps reset delay. Measured in
    // the 100 us closed-loop run, the detector leaves its linear range: UP
    // sits high for ~195 ns of a 100 ns period and phase noise lands 45 dB
    // above the small-signal prediction. Shaping is worthless if it saturates
    // the detector.
    //
    // Order 2 spans -1..+2 -> N = 242..248, a 1.39 ns step and half the
    // accumulated phase error (0.81 vs 1.53 VCO cycles rms). It gives up
    // 20 dB/decade of shaping to stay inside the detector.
    parameter ORDER = 2
) (
    input  wire              clk,      // reference-rate clock
    input  wire              rst,      // active-high, asynchronous
    input  wire [W-1:0]      frac,     // fractional word, 0 .. 2^W-1
    input  wire              dith,     // 1-LSB pseudorandom dither, from lfsr16
    output wire signed [3:0] y         // -3 .. +4
);

    reg [W-1:0] a1, a2, a3;
    reg         c1, c2, c3;
    reg         c2_d, c3_d, c3_dd;

    wire [W:0] s1 = {1'b0, a1} + {1'b0, frac};

    // Stages 2 and 3 are fed the NEW accumulator value, not the registered one.
    // This matters: with `{1'b0, a2} + {1'b0, a1}` the stages are pipelined, so
    // c1, c2 and c3 belong to different time steps and the cancellation network
    // below - which assumes a combinational cascade - no longer cancels. The
    // symptom is subtle: the MEAN output stays exactly correct while the
    // per-sample sequence is wrong, which is precisely what sets the spur. It
    // shows up as a jagged output histogram with too much weight at the
    // extremes instead of the smooth binomial shape MASH 1-1-1 should give.
    //
    // This is a 3-adder combinational chain in the 10 MHz reference domain
    // (100 ns period), so it costs nothing in timing.
    // Dither enters the THIRD accumulator, not the first.
    //
    // Injected at stage 1 it rides straight through with the same transfer as
    // `frac`, so it is NOT cancelled: the mean output becomes (frac + E[d])/2^W
    // instead of frac/2^W. With a 1-LSB LFSR, E[d] = 1/2, so every channel sits
    // half an LSB high - measured +0.5037 LSB, i.e. +2.46 kHz at a 2.44 GHz
    // output - and sum(y - frac/2^W) ramps without bound instead of staying
    // bounded. Injected at stage 3 the cancellation network applies (1-z^-1)^2
    // to it:
    //
    //     stage 1:  y = (frac + d)/2^W - (1-z^-1)^3 e3     <- d unshaped, DC
    //     stage 3:  y =  frac/2^W + (1-z^-1)^2 d/2^W
    //                            - (1-z^-1)^3 e3           <- d shaped, no DC
    //
    // so the mean ratio is exact and the dither itself is pushed out of band.
    // It still breaks the limit cycles: measured in-band phase error improves
    // from 6.14e-2 to 2.79e-2 rad. See analysis/v1_ratio/dither_place.py.
    // Dither goes into the last ACTIVE accumulator, so the cancellation
    // network shapes it and it adds no DC. Stage 3 reads the same s2 that
    // feeds a2 - an earlier revision split these and the two disagreed.
    wire [W:0] s2 = {1'b0, a2} + {1'b0, s1[W-1:0]}
                  + ((ORDER == 2) ? {{W{1'b0}}, dith} : {(W+1){1'b0}});
    wire [W:0] s3 = {1'b0, a3} + {1'b0, s2[W-1:0]}
                  + ((ORDER == 3) ? {{W{1'b0}}, dith} : {(W+1){1'b0}});

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            a1 <= 0; a2 <= 0; a3 <= 0;
            c1 <= 0; c2 <= 0; c3 <= 0;
            c2_d <= 0; c3_d <= 0; c3_dd <= 0;
        end else begin
            a1 <= s1[W-1:0];  c1 <= s1[W];
            a2 <= s2[W-1:0];  c2 <= s2[W];
            a3 <= s3[W-1:0];  c3 <= s3[W];
            c2_d  <= c2;
            c3_d  <= c3;
            c3_dd <= c3_d;
        end
    end

    // error-cancellation network
    wire signed [3:0] t1 = {3'b000, c1};
    wire signed [3:0] t2 = $signed({3'b000, c2})  - $signed({3'b000, c2_d});
    wire signed [3:0] t3 = $signed({3'b000, c3})
                         - $signed({2'b00, c3_d, 1'b0})      // 2*c3_d
                         + $signed({3'b000, c3_dd});
    assign y = (ORDER == 3) ? (t1 + t2 + t3) : (t1 + t2);

endmodule

`default_nettype wire

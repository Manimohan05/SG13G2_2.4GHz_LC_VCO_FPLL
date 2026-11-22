// ============================================================
// MASH 1-1-1 delta-sigma modulator, 9-bit.
//
// PROTOTYPE - lives under analysis/, not in the design RTL.
//
// Three cascaded first-order accumulators. The carries are recombined as
//
//     y[n] = c1[n] + (c2[n] - c2[n-1]) + (c3[n] - 2c3[n-1] + c3[n-2])
//
// which gives quantisation noise shaped by (1-z^-1)^3 and an output in the
// range -3 .. +4.
//
// Why this matters here: the divider's ratio error is INTEGRATED on its way to
// the phase detector, which cancels one order of shaping. The present
// first-order modulator is therefore left with (1-z^-1)^0 - a flat phase-noise
// floor and no shaping benefit at all. MASH 1-1-1 leaves (1-z^-1)^2, rising at
// 40 dB/decade into the region the loop filter removes.
//
// A multi-level output is only usable with a divider that offers the matching
// ratios, which is why this is paired with the step-2 phase-switching divider
// rather than the present {240, 248} pair.
// ============================================================
`default_nettype none

module mash111 #(
    parameter W = 9
) (
    input  wire              clk,      // reference-rate clock
    input  wire              rst,      // active-high, asynchronous
    input  wire [W-1:0]      frac,     // fractional word, 0 .. 2^W-1
    output wire signed [3:0] y         // -3 .. +4
);

    reg [W-1:0] a1, a2, a3;
    reg         c1, c2, c3;
    reg         c2_d, c3_d, c3_dd;

    wire [W:0] s1 = {1'b0, a1} + {1'b0, frac};
    wire [W:0] s2 = {1'b0, a2} + {1'b0, a1};
    wire [W:0] s3 = {1'b0, a3} + {1'b0, a2};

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
    assign y = t1 + t2 + t3;

endmodule

`default_nettype wire

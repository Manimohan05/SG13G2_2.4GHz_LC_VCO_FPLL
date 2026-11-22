// ============================================================
// 16-bit maximal-length LFSR, used as a 1-LSB dither source for the MASH.
//
// Why this exists
// ---------------
// A MASH modulator driven by a static fractional word settles into a periodic
// limit cycle. Its period is short whenever the word is a simple fraction of
// 2^W - frac = 2^W/8, 2^W/4, 7*2^W/8 and so on - and a short cycle concentrates
// all the quantisation energy into a few discrete tones instead of spreading it.
// Those are the channels where the fractional spur is worst.
//
// Adding one LSB of pseudorandom dither to the modulator input breaks the cycle
// and converts the tones into a noise floor the loop filter removes.
//
// 2-LSB dither was also tried and is slightly worse: the extra amplitude adds
// more noise than the extra randomisation removes. One LSB is the right amount.
//
// WHERE the dither is injected matters as much as how much. It goes into the
// THIRD accumulator - see the note in mash111.v. Injected into the first, it is
// not cancelled and shifts every channel half an LSB (+2.46 kHz).
//
// The dBc spur figures this header used to carry were resolution-bandwidth
// dependent and have been removed; see dsm_and_freq_divider.v for the
// window-independent numbers.
//
// Taps 16,14,13,11 give a maximal-length (2^16-1) sequence, so the dither
// pattern repeats every 65535 reference cycles - 6.55 ms at 10 MHz, far longer
// than any measurement window, and not a rational fraction of any channel.
//
// This runs in the reference clock domain (10 MHz), so it costs nothing in
// timing. It is one 16-bit register and a 4-input XOR.
// ============================================================
`default_nettype none

module lfsr16 (
    input  wire clk,       // reference-rate clock
    input  wire rst,       // active-high, asynchronous
    output wire bit_out    // 1-bit pseudorandom dither
);

    reg [15:0] s;

    wire fb = s[15] ^ s[13] ^ s[12] ^ s[10];

    always @(posedge clk or posedge rst) begin
        if (rst)
            s <= 16'hACE1;          // any non-zero seed
        else
            s <= {s[14:0], fb};
    end

    assign bit_out = s[0];

endmodule

`default_nettype wire

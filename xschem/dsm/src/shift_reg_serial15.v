// =============================================
// 15-bit serial configuration register.
//
// Widened from the 12-bit shift_reg_serial12.v (kept in rev2_backup/) because
// the MASH modulator went from a 9-bit to a 12-bit fractional word:
//
//     q[14:12] integer offset   -> k_int = 120 + offset
//     q[11:0]  fractional word
//
// The serial interface is unchanged - sclk, sdata, en, MSB first - so the macro
// keeps exactly the same pin list and the top-level PLL schematic does not
// move. Loading simply takes 15 clocks instead of 12.
// =============================================
`default_nettype none

module shift_reg_serial15 (
    input  wire        sclk,     // serial clock
    input  wire        rst,      // active-high reset
    input  wire        en,       // enable shifting
    input  wire        sdata,    // serial data in, MSB first
    output reg  [14:0] q         // parallel output
);

    always @(posedge sclk or posedge rst) begin
        if (rst)
            q <= 15'd0;
        else if (en)
            q <= {q[13:0], sdata};
    end

endmodule

`default_nettype wire

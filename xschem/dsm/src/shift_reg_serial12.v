// =============================================
// 12-bit serial configuration register.
//
// Widened from the 9-bit shift_reg_serial.v because the MASH 1-1-1 divider
// needs both an integer and a fractional part:
//
//     q[11:9] integer offset   -> k_int = 120 + offset
//     q[8:0]  fractional word
//
// The serial interface is unchanged - sclk, sdata, en, MSB first - so the
// macro keeps exactly the same pin list and the top-level PLL schematic does
// not move. Loading simply takes 12 clocks instead of 9.
// =============================================
`default_nettype none

module shift_reg_serial12 (
    input  wire        sclk,     // serial clock
    input  wire        rst,      // active-high reset
    input  wire        en,       // enable shifting
    input  wire        sdata,    // serial data in, MSB first
    output reg  [11:0] q         // parallel output
);

    always @(posedge sclk or posedge rst) begin
        if (rst)
            q <= 12'd0;
        else if (en)
            q <= {q[10:0], sdata};
    end

endmodule

`default_nettype wire

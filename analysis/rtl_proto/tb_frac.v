// Captures the instantaneous division ratio of the MASH + step-2 divider,
// one sample per output period, and writes it for the spur model to analyse.
`timescale 1ps/1ps
`default_nettype none

module tb_frac;

    reg        clk = 0;
    reg        rst = 0;
    reg [7:0]  k_int = 8'd122;          // 2*122 = 244 average
    reg [8:0]  frac  = 9'd0;
    wire       dout;

    always #205 clk = ~clk;             // ~2.44 GHz

    frac_divider_mash #(.W(9), .MW(7)) dut (
        .clk(clk), .rst(rst), .k_int(k_int), .frac(frac), .div_out(dout)
    );

    integer vcount = 0, last = 0, n = 0, fh;
    always @(posedge clk) vcount = vcount + 1;

    always @(posedge dout) begin
        if (last != 0 && n < 20000) begin
            $fwrite(fh, "%0d\n", vcount - last);
            n = n + 1;
        end
        last = vcount;
    end

    initial begin
        fh = $fopen("nseq173.txt", "w");
        #500 rst = 1; #2000 rst = 0;
        frac = 9'd173;             // non-trivial fraction, avoids a short limit cycle
        #1_700_000_000;                 // ~17000 output periods
        $fclose(fh);
        $display("  captured %0d output periods", n);
        $finish;
    end

endmodule

`default_nettype wire

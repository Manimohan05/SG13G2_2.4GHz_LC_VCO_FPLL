// Revision 3 against revision 4, same stimulus, same clock, side by side.
//
// Revision 4 retimes three signals in the phase-switch core and moves the
// full-rate divide-by-2 into a custom cell. None of that is supposed to
// change which division ratios the divider produces, and this checks it:
// both tops are driven from one clock and one configuration word, and the
// number of VCO cycles in each output period is written out for each.
`timescale 1ps/1ps
`default_nettype none
module tb_r4_cmp;
    reg clk = 0, rst = 0, sclk = 0, sdata = 0, en = 0;
    wire dout3, dout4;
    always #205 clk = ~clk;              // ~2.44 GHz

    dsm_and_freq_divider dut3 (
        .freq_in(clk), .rst(rst), .sclk(sclk),
        .sdata(sdata), .en(en), .freq_out(dout3));

    dsm_and_freq_divider_r4 dut4 (
        .freq_in(clk), .freq_inb(~clk), .rst(rst), .sclk(sclk),
        .sdata(sdata), .en(en), .freq_out(dout4));

    integer vcount = 0;
    integer last3 = 0, n3 = 0, fh3;
    integer last4 = 0, n4 = 0, fh4, i;

    always @(posedge clk) vcount = vcount + 1;

    always @(posedge dout3) begin
        if (last3 != 0 && n3 < 20000) begin
            $fwrite(fh3, "%0d\n", vcount - last3); n3 = n3 + 1;
        end
        last3 = vcount;
    end
    always @(posedge dout4) begin
        if (last4 != 0 && n4 < 20000) begin
            $fwrite(fh4, "%0d\n", vcount - last4); n4 = n4 + 1;
        end
        last4 = vcount;
    end

    // offset=2 (k_int=122), frac=1234 -> N = 244 + 1234/2048 = 244.6025
    localparam [14:0] WORD = {3'd2, 12'd1234};
    initial begin
        fh3 = $fopen("_nseq_r3.txt", "w");
        fh4 = $fopen("_nseq_r4.txt", "w");
        #1000 rst = 1; #2000 rst = 0; #2000;
        en = 1;
        for (i = 14; i >= 0; i = i - 1) begin
            sdata = WORD[i]; #500 sclk = 1; #500 sclk = 0;
        end
        en = 0;
        #2_000_000_000;
        $fclose(fh3); $fclose(fh4);
        $display("rev3 captured %0d periods, rev4 captured %0d", n3, n4);
        $finish;
    end
endmodule
`default_nettype wire

`timescale 1ps/1ps
`default_nettype none
module tb_rev3;
    reg clk=0, rst=0, sclk=0, sdata=0, en=0;
    wire dout;
    always #205 clk = ~clk;              // ~2.44 GHz

    dsm_and_freq_divider dut(.freq_in(clk),.rst(rst),.sclk(sclk),
                             .sdata(sdata),.en(en),.freq_out(dout));

    integer vcount=0, last=0, n=0, fh, i;
    always @(posedge clk) vcount = vcount + 1;
    always @(posedge dout) begin
        if (last!=0 && n<20000) begin $fwrite(fh,"%0d\n", vcount-last); n=n+1; end
        last = vcount;
    end

    // 15-bit word: offset=2 (k_int=122), frac=1234  -> N = 244 + 1234/2048 = 244.6025
    localparam [14:0] WORD = {3'd2, 12'd1234};
    initial begin
        fh=$fopen("nseq_rev3.txt","w");
        #1000 rst=1; #2000 rst=0; #2000;   // pulse reset so async blocks see a posedge
        en=1;
        for (i=14; i>=0; i=i-1) begin
            sdata = WORD[i]; #500 sclk=1; #500 sclk=0;
        end
        en=0;
        #2_000_000_000;                  // ~20000 output periods
        $fclose(fh);
        $display("captured %0d output periods", n);
        $finish;
    end
endmodule
`default_nettype wire

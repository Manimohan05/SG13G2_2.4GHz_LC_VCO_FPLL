// Histograms the INSTANTANEOUS division ratio of the existing divider.
// The mean alone would not reveal a modulator/divider race.
`timescale 1ps/1ps
module tb_existing;
  reg freq_in=0, rst=0, sclk=0, sdata=0, en=0;
  wire freq_out;
  always #205 freq_in = ~freq_in;          // 2.44 GHz

  dsm_and_freq_divider dut(.freq_in(freq_in),.rst(rst),.sclk(sclk),
                           .sdata(sdata),.en(en),.freq_out(freq_out));

  integer vc=0, last=0, n=0, fh;
  always @(posedge freq_in) vc = vc + 1;
  always @(posedge freq_out) begin
    if (last!=0 && n<20000) begin $fwrite(fh,"%0d\n", vc-last); n=n+1; end
    last = vc;
  end

  integer i; reg [8:0] word;
  initial begin
    fh = $fopen("nseq_existing.txt","w");
    #500 rst=1; #3000 rst=0; #5000;
    word = 9'd173;                          // same fractional word as the MASH run
    en = 1;
    for (i=8; i>=0; i=i-1) begin
      sdata = word[i]; #1000 sclk=1; #1000 sclk=0; #1000;
    end
    en = 0;
    #1_700_000_000;
    $fclose(fh); $display("  captured %0d output periods", n); $finish;
  end
endmodule

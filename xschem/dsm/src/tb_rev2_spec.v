// Spec verification for the revision-2 divider: ratio range, resolution,
// and that the serial interface still programs it.
`timescale 1ps/1ps
module tb_rev2_spec;
  reg freq_in=0, rst=0, sclk=0, sdata=0, en=0;
  wire freq_out;
  always #205 freq_in = ~freq_in;
  dsm_and_freq_divider dut(.freq_in(freq_in),.rst(rst),.sclk(sclk),
                           .sdata(sdata),.en(en),.freq_out(freq_out));
  integer vc=0,last=0,n=0; real acc; integer cnt;
  always @(posedge freq_in) vc=vc+1;
  always @(posedge freq_out) begin
    if(last!=0) begin acc=acc+(vc-last); cnt=cnt+1; end
    last=vc;
  end
  task load(input [11:0] w); integer i; begin
    en=1;
    for(i=11;i>=0;i=i-1) begin sdata=w[i]; #800 sclk=1; #800 sclk=0; #800; end
    en=0;
  end endtask
  task measure(input [11:0] w, input real expect_n); begin
    load(w); #20000000;
    acc=0; cnt=0; #60000000;
    $display("  word=%4d (off=%0d frac=%3d)  expected N=%8.3f  measured=%8.3f  %s",
             w, w[11:9], w[8:0], expect_n, acc/cnt,
             ((acc/cnt - expect_n) < 0.05 && (expect_n - acc/cnt) < 0.05) ? "OK" : "<-- CHECK");
  end endtask
  initial begin
    #500 rst=1; #3000 rst=0; #10000;
    $display("  revision-2 divider: N = 240 + 2*offset + frac/256");
    measure(12'b000_000000000, 240.0);      // 2.400 GHz
    measure(12'b001_000000000, 242.0);
    measure(12'b010_000000000, 244.0);      // 2.440 GHz, nominal
    measure(12'b010_100000000, 244.5);
    measure(12'b011_000000000, 246.0);
    measure(12'b100_000000000, 248.0);      // 2.480 GHz, top of spec
    $finish;
  end
endmodule

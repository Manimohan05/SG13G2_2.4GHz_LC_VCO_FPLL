`timescale 1ps/1ps
module _probe;
  reg clk=0, rst=0; always #205 clk=~clk;
  wire [3:0] ph; wire a,b; johnson_div4 u(.clk(clk),.rst(rst),.ph(ph),.q0_o(a),.q1_o(b));
  wire dout; reg [6:0] m=7'd30; reg [2:0] s=3'd0;
  mmd_phase_switch #(.MW(7)) d(.clk(clk),.rst(rst),.m_val(m),.s_val(s),.div_out(dout));
  integer te=0, pe=0;
  always @(posedge dout) te=te+1;
  always @(posedge ph[0]) pe=pe+1;
  initial begin
    #500 rst=1; #2000 rst=0; #500000;
    $display("  after 500 ns: ph[0] edges=%0d   dout edges=%0d", pe, te);
    $display("  ph=%b sel-driven pclk alive? dout=%b", ph, dout);
    $finish;
  end
endmodule

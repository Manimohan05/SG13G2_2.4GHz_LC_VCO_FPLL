`timescale 1ns/1ps
`default_nettype none
module tb_mash_only;
    reg clk=0, rst=0, dith=0;
    reg [11:0] frac=12'd1234;
    wire signed [3:0] y;
    integer fh,i;
    mash111 #(.W(12)) u(.clk(clk),.rst(rst),.frac(frac),.dith(dith),.y(y));
    initial begin
        fh=$fopen("y_rtl.txt","w");
        #1 rst=1; #2 rst=0; #1;
        for (i=0;i<20000;i=i+1) begin
            clk=1; #1; $fwrite(fh,"%0d\n",y); clk=0; #1;
        end
        $fclose(fh); $display("done"); $finish;
    end
endmodule
`default_nettype wire

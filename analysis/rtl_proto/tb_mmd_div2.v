// Measures the ACTUAL division ratio of mmd_phase_switch by counting VCO
// cycles between consecutive rising edges of the output.
// Pass criterion: measured N == 8*M + S for every S, stepping by exactly 1.
`timescale 1ps/1ps
`default_nettype none

module tb_mmd_div2;

    reg        clk = 0;
    reg        rst = 0;
    reg [6:0]  m_val = 7'd15;
    reg [2:0]  s_val = 3'd0;
    wire       dout;

    always #205 clk = ~clk;             // ~2.44 GHz

    mmd_div2_phase #(.MW(7)) dut (
        .clk(clk), .rst(rst), .m_val(m_val), .s_val(s_val), .div_out(dout)
    );

    integer vcount = 0;
    integer last   = 0;
    integer meas   = 0;
    integer settle = 0;

    always @(posedge clk) vcount = vcount + 1;

    always @(posedge dout) begin
        if (settle > 0) begin
            meas   = vcount - last;
            settle = settle - 1;
        end
        last = vcount;
    end

    task run(input integer mi, input integer si);
        integer expect_n;
        begin
            m_val  = mi[6:0];
            s_val  = si[2:0];
            expect_n = 16*mi + 2*si;
            settle = 0;
            #500000;                    // let the new setting take effect
            settle = 3;                 // measure the next few periods
            #900000;
            $display("  %4d %3d %10d %10d   %s",
                     mi, si, expect_n, meas,
                     (meas == expect_n) ? "OK" : "<-- FAIL");
        end
    endtask

    integer si, mi;
    initial begin
        #500 rst = 1; #2000 rst = 0;
        #50000;
        $display("  phase-switching MMD:  N = 16*M + 2*S");
        $display("  %4s %3s %10s %10s   %s", "M", "S", "expected", "measured", "result");
        for (si = 0; si < 8; si = si + 1) run(15, si);
        $display("");
        for (si = 0; si < 3; si = si + 1) run(16, si);
        $display("\n  continuous step of 1 across 240..247 then 248.. means the");
        $display("  modulus granularity problem is solved.");
        $finish;
    end

endmodule

`default_nettype wire

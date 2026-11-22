// ============================================================
// Multi-modulus divider with a modulus step of 1, by phase switching.
//
// PROTOTYPE - lives under analysis/, not in the design RTL.
//
//     N = 8*M + S        M = programmable counter, S = phase advances (0..7)
//
// The output flip-flop toggles once every M cycles of the divided clock, so a
// full output period is 2*M divided-clock cycles = 8*M VCO cycles. On top of
// that, S single-VCO-cycle swallows are applied ONCE PER OUTPUT PERIOD by
// walking the phase mux forward S positions.
//
// Applying the swallows per output period rather than per half period is the
// whole trick. Doing it per half period would double them and leave a step of
// 2 - which is the same mistake the present divider makes on a larger scale,
// where a +/-1 swallow sits between a /4 and a /2 and becomes +/-8.
//
// With M = 30, N covers 240..247; M = 31 covers 248..255. Continuous, step 1,
// which is what a MASH 1-1-1 needs (its output spans -3..+4).
//
// Glitch safety
// -------------
// Phase switching's hazard is moving the mux select too near an edge of the
// old or new phase, truncating a pulse and losing a count. Two measures:
//   1. the select register is clocked on the FALLING edge of the selected
//      phase, so updates land mid-high-time, away from both edges;
//   2. the select advances only one position at a time, so old and new phases
//      are always adjacent - one VCO period apart, never more.
// ============================================================
`default_nettype none

module mmd_phase_switch #(
    parameter MW = 7                    // width of the programmable counter
) (
    input  wire            clk,         // full-rate VCO clock
    input  wire            rst,         // active-high, asynchronous
    input  wire [MW-1:0]   m_val,       // N = 8*m_val + s_val
    input  wire [2:0]      s_val,       // 0..7 single-cycle swallows
    output wire            div_out      // divided clock to the PFD
);

    // ---- full-rate divide-by-4, four phases -------------------------------
    wire [3:0] ph;
    wire       q0, q1;
    johnson_div4 u_div4 (.clk(clk), .rst(rst), .ph(ph), .q0_o(q0), .q1_o(q1));

    // ---- phase selection ---------------------------------------------------
    reg  [1:0] sel;
    wire       pclk = ph[sel];

    // ---- programmable counter ----------------------------------------------
    reg [MW-1:0] cnt;
    reg          out_q;
    wire         period_end = (cnt == 1);

    always @(posedge pclk or posedge rst) begin
        if (rst) begin
            cnt   <= 1;
            out_q <= 1'b0;
        end else if (period_end) begin
            cnt   <= m_val;
            out_q <= ~out_q;
        end else begin
            cnt   <= cnt - 1'b1;
        end
    end

    // ---- swallow control, once per FULL output period ----------------------
    // Everything here runs in the full-rate clk domain so the switch instant
    // can be chosen precisely.
    //
    // The select may only advance while the current and the next phase hold
    // the SAME level. Each phase lags the previous by one VCO cycle out of a
    // four-cycle period, so ph[sel] and ph[sel+1] agree for exactly one cycle
    // in each half period - switching inside that window produces no edge on
    // the mux output, and the period lengthens by exactly one VCO cycle.
    //
    // Switching on the falling edge of ph[sel] instead (the obvious choice)
    // is wrong: ph[sel+1] is still high at that moment, so the mux output
    // jumps back up and the counter loses a whole divided-clock edge - worth
    // four VCO cycles, which is why a naive version measures -3 per swallow
    // instead of +1.
    reg [2:0] owed;
    reg       outq_d;
    reg       safe_r;

    // The safe-window test needs NO phase mux. Writing the phases out,
    //     ph0=q0  ph1=q1  ph2=~q0  ph3=~q1
    // the condition ph[sel]==ph[sel+1] reduces to
    //     sel[0]==0 : q0==q1      sel[0]==1 : q0!=q1
    // i.e. safe = XNOR(q0^q1, sel[0]).
    //
    // Better still, it can be computed one cycle AHEAD. The Johnson next
    // state is q0<=~q1, q1<=q0, so e=q0^q1 simply toggles every cycle:
    //     e_next = ~e   ->   safe_next = ~(~e ^ sel0) = e ^ sel0
    // so a single XOR between two registers produces the flag for the next
    // cycle. That keeps the full-rate path down to DFF -> XOR -> DFF and gets
    // the 366 ps mux4 out of the setup path entirely - it belongs in the
    // clock path to the counter, which runs four times slower.
    wire e          = q0 ^ q1;
    wire safe_next  = e ^ sel[0];
    wire outq_rise  = out_q & ~outq_d;
    wire do_advance = (owed != 3'd0) & safe_r;

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            sel    <= 2'd0;
            owed   <= 3'd0;
            outq_d <= 1'b0;
            safe_r <= 1'b0;
        end else begin
            outq_d <= out_q;
            safe_r <= safe_next;
            if (outq_rise)
                owed <= s_val;                  // new output period: reload
            else if (do_advance) begin
                sel  <= sel + 2'd1;             // +1 VCO cycle, glitch-free
                owed <= owed - 3'd1;
            end
        end
    end

    assign div_out = out_q;

endmodule

`default_nettype wire

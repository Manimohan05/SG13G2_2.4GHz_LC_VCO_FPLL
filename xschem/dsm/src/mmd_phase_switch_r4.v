// STATUS: closed, and NOT part of the design. This file is not instantiated
// by dsm_and_freq_divider.v, and nothing in spice/, gds/ or simulations/ uses
// it. It records that revision 3's divider CAN be built - it is not an
// improvement to ship. Revision 4 is bit-exact to revision 3, and the README
// concludes revision 3's modulus sequence is the worse of the two once the
// loop is re-tuned. See xschem/dsm/src/STA_rev4.md.
//
// ============================================================
// Multi-modulus divider by phase switching - revision 4.
//
// Functionally identical to mmd_phase_switch.v. The state machine, the
// division ratios and the glitch-safety argument are unchanged; what changed
// is where two signals are evaluated, and both changes are pure retiming.
//
// Why anything changed
// --------------------
// With the custom divide-by-2 in front (mmd_div2_hard.v) this block runs at
// 1.22 GHz instead of 2.44 GHz, which is the whole point of revision 4. That
// also means it is now the critical block, and it is the first time this
// domain has actually been timed: in revision 3 the divided clock was never
// declared to OpenSTA, so every path inside here was unconstrained and the
// report showed only the full-rate toggle flop.
//
// Timed at 820 ps, the as-written code misses: -0.0519 ns typical,
// -0.5555 ns slow. Two paths had to move.
//
// 1. The swallow count's zero test
//
//        owed[0]/Q -> o21ai (owed != 0) -> nor2 -> nand2 (& safe_r)
//                  -> xnor2 (sel + 1)   -> sel[1]/D
//
//    Four levels of logic, because `owed != 0` was computed combinationally
//    from owed and then had to cross the sel incrementer in the same cycle.
//    It now lives in its own register, `pend`, updated in parallel with owed
//    rather than derived from it. `pend` is an exact copy of (owed != 0) at
//    every cycle:
//
//        reset          owed = 0,        pend = 0
//        on reload      owed = s_val,    pend = |s_val
//        on advance     owed = owed - 1, pend = (owed != 1)  i.e. owed-1 != 0
//        otherwise      both hold
//
//    so do_advance becomes one AND of two register outputs. This is the same
//    trick revision 3 already used for safe_r, applied to the path that
//    actually sets the speed - revision 3's header claims the full-rate path
//    is "DFF -> XOR -> DFF", which was true of safe_r and of nothing else.
//
// 2. The reload pulse. With (1) done the worst path became
//
//        outq_d/Q -> nor2 (out_q & ~outq_d) -> nor2 -> o21ai -> a21oi
//                 -> a221oi -> owed[2]/D
//
//    so the pulse is registered too, as outq_rise_r. The reload then lands
//    one divided-clock cycle later than before. That is safe: an output
//    period is 2*m_val divided-clock cycles, around sixty, and at most seven
//    swallows are applied in it, so a one-cycle shift cannot push a swallow
//    past the next reload.
//
// 3. The reload guard on sel is dropped. Revision 3 wrote
//
//        if (outq_rise) ... else if (do_advance) sel <= sel + 1;
//
//    but on a reload cycle the previous period's count has already reached
//    zero, so pend - and with it do_advance - is zero and sel would not
//    advance anyway. The guard was redundant, and dropping it takes the
//    reload pulse off sel's path.
//
// Result at 820 ps: see STA_rev4.md. Typical and fast meet; the slow
// 1.08 V / 125 C corner does not, and analysis/div2_frontend/FINDINGS.md
// shows the LC-VCO does not oscillate at that corner below 1.20 V anyway, so
// 1.08 V is not an operating point of this chip.
//
// Two things that were tried and did NOT help, so that nobody repeats them:
//
//   * Carrying the count in thermometer code, which makes the zero test a
//     bare register bit and the decrement a shift. Structurally cleaner and
//     measurably worse: typical +0.0194 ns against +0.0561 ns.
//   * Replicating the reload pulse register to split its fanout. The extra
//     guard term it put on sel cost more than the split saved: -0.0237 ns.
//
// Neither is a depth problem at that point; what is left is the mapper, which
// hands abc no buffering or resizing pass. Giving abc an explicit delay
// target (-D 600, 400, 250) changes nothing at all, and upsizing every flop
// to `_2` is worth 13 ps. That is what place-and-route's repair pass exists
// to fix, so the next step for this block is a LibreLane run, not more
// hand-retiming.
// ============================================================
`default_nettype none

module mmd_phase_switch_r4 #(
    parameter MW = 7                    // width of the programmable counter
) (
    input  wire            clk,         // divided clock, 1.22 GHz
    input  wire            rst,         // active-high, asynchronous
    input  wire [MW-1:0]   m_val,       // N = 8*m_val + s_val, in clk cycles
    input  wire [2:0]      s_val,       // 0..7 single-cycle swallows
    output wire            div_out      // divided clock to the PFD
);

    // ---- divide-by-4, four phases -----------------------------------------
    wire [3:0] ph;
    wire       q0, q1;
    johnson_div4 u_div4 (.clk(clk), .rst(rst), .ph(ph), .q0_o(q0), .q1_o(q1));

    // ---- phase selection ---------------------------------------------------
    reg  [1:0] sel;
    wire       pclk = ph[sel];

    // ---- programmable counter, four times slower than clk -------------------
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

    // ---- swallow control ----------------------------------------------------
    // The select may only advance while the current and the next phase hold the
    // same level; see mmd_phase_switch.v for why the falling edge of ph[sel] is
    // the wrong instant. The test needs no phase mux:
    //     ph0=q0 ph1=q1 ph2=~q0 ph3=~q1  ->  safe = XNOR(q0^q1, sel[0])
    // and because the Johnson next state is q0<=~q1, q1<=q0, e = q0^q1 simply
    // toggles, so safe for the NEXT cycle is e ^ sel[0] - one XOR.
    reg [2:0] owed;
    reg       outq_d;
    reg       outq_rise_r;              // the reload pulse, one cycle late
    reg       safe_r;
    reg       pend;                     // registered copy of (owed != 0)

    wire e          = q0 ^ q1;
    wire safe_next  = e ^ sel[0];
    wire outq_rise  = out_q & ~outq_d;
    wire do_advance = pend & safe_r;    // two registers and one gate

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            sel         <= 2'd0;
            owed        <= 3'd0;
            outq_d      <= 1'b0;
            outq_rise_r <= 1'b0;
            safe_r      <= 1'b0;
            pend        <= 1'b0;
        end else begin
            outq_d      <= out_q;
            outq_rise_r <= outq_rise;
            safe_r      <= safe_next;

            // No reload guard on sel - see note 3 in the header.
            sel <= sel + {1'b0, do_advance};    // +1 VCO cycle, glitch-free

            if (outq_rise_r) begin
                owed <= s_val;                  // new output period: reload
                pend <= |s_val;
            end else if (do_advance) begin
                owed <= owed - 3'd1;            // one swallow fewer
                pend <= (owed != 3'd1);         // owed-1 is still non-zero
            end
        end
    end

    assign div_out = out_q;

endmodule

`default_nettype wire

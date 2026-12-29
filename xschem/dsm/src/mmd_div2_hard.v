// STATUS: closed, and NOT part of the design. This file is not instantiated
// by dsm_and_freq_divider.v, and nothing in spice/, gds/ or simulations/ uses
// it. It records that revision 3's divider CAN be built - it is not an
// improvement to ship. Revision 4 is bit-exact to revision 3, and the README
// concludes revision 3's modulus sequence is the worse of the two once the
// loop is re-tuned. See xschem/dsm/src/STA_rev4.md.
//
// ============================================================
// Step-2 multi-modulus divider, revision 4: the full-rate divide-by-2 is a
// custom cell, not a standard-cell flip-flop.
//
// Revision 3 (mmd_div2_phase.v) put a bare toggle flop in the 2.44 GHz domain.
// STA_rev3.md shows why that cannot work: sg13g2_dfrbpq_1 needs 360.8 ps
// clk->Q plus 79.4 ps of inverter plus 200.2 ps of setup = 640.4 ps against a
// 409.8 ps period, for -230.6 ps of slack at the slow corner. It is a cell
// library limit, so neither place-and-route nor the library's one other drive
// strength can recover it.
//
// Here that flop is replaced by `div2_c2mos`, a hand-designed buffered C2MOS
// divide-by-2 characterised in analysis/div2_frontend/. Measured there:
// f_max 3.58 GHz at the slow corner, 1.47x the 2.44 GHz need, and an exact
// ratio of 2 driven from the real LC-VCO output buffers at every corner.
// Nothing else in the design runs above 1.22 GHz, so the synthesised logic
// below sees 820 ps where it had 410 ps.
//
// Two interface facts, both measured and recorded in that directory's
// FINDINGS.md:
//
//   * The cell takes a TRUE DIFFERENTIAL clock. The LC-VCO already generates
//     it - XM10/XM11 are a second output buffer driven from OUTn whose output
//     net1 is connected to nothing, present only so both sides of the tank see
//     the same load. Loaded equally the two buffers are indistinguishable
//     (103 % of VDD, 52 % duty). Bringing net1 out of LC_VCO is a port
//     addition, and it has NOT been made - see FINDINGS.md.
//
//   * The cell has NO RESET, deliberately. The reset on revision 3's `half`
//     only pinned the first half-period; mmd_phase_switch below carries its
//     own rst and counts whatever edges arrive, so the divided clock's phase
//     at reset release is a don't-care for a frequency divider. The cell also
//     self-starts - measured from all four power-up states. A reset would cost
//     21 % of f_max, because a divider has no stable state while the clock
//     runs unless the loop is broken, and every loop element in a divider is
//     on the critical path.
// ============================================================
`default_nettype none

module mmd_div2_hard #(
    parameter MW = 7
) (
    input  wire          clk,          // full-rate VCO clock, true
    input  wire          clkb,         // full-rate VCO clock, complement
    input  wire          rst,          // active-high, asynchronous
    input  wire [MW-1:0] m_val,        // N = 16*m_val + 2*s_val
    input  wire [2:0]    s_val,        // 0..7
    output wire          div_out
);

    // ---- the only full-rate element, and it is not standard-cell logic ----
    wire half, halfb;
    div2_c2mos u_div2 (
        .CLK  (clk),
        .CLKB (clkb),
        .Q    (half),
        .QB   (halfb)
    );

    // ---- everything else at 1.22 GHz --------------------------------------
    mmd_phase_switch_r4 #(.MW(MW)) u_core (
        .clk     (half),
        .rst     (rst),
        .m_val   (m_val),
        .s_val   (s_val),
        .div_out (div_out)
    );

endmodule

`default_nettype wire

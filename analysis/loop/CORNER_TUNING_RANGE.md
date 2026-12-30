# The loop does not lock at worst-case capacitance

Run 2026-12-25.  Two experiments: a 100 µs integrated transient at the slow
corner (`simulations/_int_slow.spice`, 6 h 01 m, exit 0), and a standalone VCO
tuning sweep at four corners (`kvco_corners.py`, 13 s per point).

**Result: the PLL cannot acquire lock when the capacitance corner is at worst
case.  It runs out of VCO tuning range, not out of phase margin.**  This is a
*capacitance* limit that appears at **27 °C, inside the specified 20–50 °C
range**, with nominal transistors and nominal resistors.  It is not a
cold-corner effect; the −40 °C transient that first exposed it is itself an
over-stress well outside spec, and cold in fact helps by 4.4 MHz.

> [!IMPORTANT]
> **This study holds the layout ideal.** `kvco_corners.py` grew a `--pex` mode on
> 2026-12-27 and the same sweep on the Magic-extracted core, with the EM inductor
> attached externally, is **60-65 MHz lower at every bias point** - +56 fF of
> interconnect capacitance on the tank, constant across the range. At the typical
> corner the extracted VCO reaches only 2.4263 GHz at the 1.210 V rail, 21.7 MHz
> **short** of the 2.448019 GHz carrier. So the capacitance limit found below at
> `cap_wcs` is not the only one: nominal capacitance with the real layout is
> already insufficient, and the two stack. See "The VCO post-layout, measured as a
> tuning curve" in
> [`analysis/blocks_post/RESULTS.md`](../blocks_post/RESULTS.md).
>
> Run the post-layout sweep with `--jobs 1`; the default 6 oversubscribes an
> ordinary laptop badly.
>
> **Both sides measured on `gear`, 2026-12-27.** Frequency at the 1.210 V rail
> against the 2.448019 GHz carrier:
>
> | corner | pre-layout | margin | post-layout | margin | tank dC |
> |---|---:|---:|---:|---:|---:|
> | typ | 2.4918 GHz | +43.8 MHz | 2.4263 GHz | -21.7 MHz | +55.8 fF |
> | slow, -40 C | 2.4326 GHz | -15.4 MHz | 2.3742 GHz | -73.8 MHz | +53.3 fF |
> | slow, 27 C | 2.4282 GHz | -19.8 MHz | 2.3688 GHz | -79.2 MHz | +54.5 fF |
> | cap_wcs, 27 C | 2.4129 GHz | -35.1 MHz | 2.3531 GHz | -94.9 MHz | +56.0 fF |
>
> The table in section 2 below uses ngspice's default trapezoidal rule, which
> reads **13.0 to 14.3 MHz high at every corner** against `gear`. The offset is
> uniform, so the ranking and the sign of each corner are unaffected, but the
> absolute margins there are optimistic by about 14 MHz. The parasitic itself
> costs a near-constant 58-66 MHz whatever the corner, and +53 to +56 fF of
> tank capacitance - one fixed capacitance explains all four corners.

## 1. What the integrated run did

Deck is `simulations/LC_VCO_FPLL_tb.spice` with seven lines changed: `mos_ss`
(lv and hv), `res_wcs`, `cap_wcs`, `hbt_wcs`, `temp=-40`, and the rawfile name.
Same `tran 10p 100u`, same `method=gear`, same cosim object, same stimulus.

| | typical | slow corner |
|---|---:|---:|
| carrier | 2.448000 GHz | **2.432727 GHz** |
| settled V_CTRL | 0.83870 V | **1.20954 V** |
| CLK_FB | 10 MHz | **9.936290 MHz** |
| PFD UP duty | ~1 % | **50.5 %** |

Three independent signatures, all consistent with a loop that never closes:

- **The feedback clock never catches the reference.** `CLK_IN` is 10.000000 MHz
  exactly; `CLK_FB` is 9.936290 MHz.  Over 80–100 µs the divider delivers 198
  edges against the reference's 200 — a deficit of **2 whole cycles**.  A locked
  type-II loop has zero.
- **The detector is railed, not pulsing.** UP is asserted ~50 % of the time in
  every window from 20 µs to 100 µs while DN sits at 0.67 %.  That is permanent
  frequency acquisition.
- **The control node is at the supply.** V_CTRL 1.20954 V and VCP 1.20992 V
  against `V1 VDD GND 1.2`.  Global maximum 1.2206 V at 84.3 µs.  There is no
  voltage above VDD to give the varactor — this is the *supply* rail, not a
  charge-pump compliance limit.

V_CTRL plateauing is therefore saturation, not settling.  A cycle-mean lock
criterion reads "locked at 99.85 µs" on this run; that number is an artifact of
the rail and must not be quoted.  The ripple-derived spurs (−57.8 dBc reference,
−59.5 dBc fractional) describe an unlocked loop and are equally meaningless.

## 2. Which corner is responsible

`kvco_corners.py`, `tran 10p 400n 200n`, edge-counted.  VDD = 1.2 V, so V_CTRL
can never exceed it.

| V_CTRL | typ | capwcs | slow27 | slow40 |
|---:|---:|---:|---:|---:|
| 0.839 V | 2.4567 | 2.3806 | 2.3959 | *no osc* |
| 1.000 V | 2.4785 | 2.4006 | 2.4168 | 2.4211 |
| 1.150 V | 2.4986 | 2.4191 | 2.4353 | 2.4400 |
| 1.210 V | **2.5061** | **2.4259** | **2.4418** | **2.4462** |
| K_VCO at rail | 122.3 | 111.7 | 103.7 | 98.5 MHz/V |

`capwcs` is `mos_tt` / `res_typ` / **27 °C** / `cap_wcs` — nominal transistors,
nominal resistors, room temperature, worst-case capacitance only.

**Worst-case capacitance alone is sufficient to break lock**, and it is *worse*
than the full slow corner: 2.4259 GHz, 22.1 MHz short of the 2.448 GHz target.
Temperature is not the cause — `slow40` sits **+4.4 MHz above** `slow27`, so
−40 °C mitigates the problem slightly rather than creating it.

## 3. The divider loading offset, and the cross-check

The standalone VCO reads high because nothing loads its output; in the PLL it
drives the divider.  The offset was measured at two corners rather than assumed:

| corner | V_CTRL | standalone | integrated | offset |
|---|---:|---:|---:|---:|
| typ | 0.8387 V | 2.4567 GHz | 2.448000 GHz | **−8.7 MHz** |
| slow40 | 1.2095 V | 2.4462 GHz | 2.432727 GHz | **−13.5 MHz** |

Applying it to the frequency at the rail:

| corner | effective f at rail | margin vs 2.448000 GHz | locks? |
|---|---:|---:|:--|
| typ | ~2.497 GHz | **+49 MHz** | yes |
| capwcs | ~2.415 GHz | **−33 MHz** | **no** |
| slow27 | ~2.431 GHz | **−17 MHz** | **no** |
| slow40 | 2.4327 GHz | **−15.3 MHz** | **no** |

The `slow40` row reproduces the integrated run's shortfall exactly, which is
what makes the other three rows trustworthy.

So the finding is broader than "the slow corner fails": **typical carries
+49 MHz of tuning headroom and worst-case capacitance consumes all of it.**  The
README puts the typical VCO range at 2.3840–2.4906 GHz, which places the
2.448 GHz target in the top third of the curve.  There is nowhere to go.

## 4. K_VCO is lower than section 5a assumed

K_VCO at the rail is **98.5–111.7 MHz/V** at every corner against the
**130.8 MHz/V** that `RESULTS.md` section 5a holds fixed in all nine rows.  Loop
gain scales linearly with K_VCO, so section 5a overestimates f_c by 20–25 % on
top of presuming that a lock point exists at all.  Its "worst of nine: 53.0°" (now "worst of 21: 47.4°", see `CORNERS_5PROCESS.txt`)
has to be read in that light.

A small-signal sweep asks whether a loop is stable *about a lock point*.  It
cannot discover that no lock point exists.  Section 5a said as much — "the
remaining corner gap is K_VCO, which is held at its measured typical value in
every corner" — and that caveat turned out to be the whole story.

## 5. One result deliberately not claimed

`slow40` at V_CTRL = 0.8387 V returned no oscillation, and stayed that way out
to 4 µs (checked at 400 n, 1600 n and 4000 n).  This is **recorded as
inconclusive, not as a startup failure.**  A deterministic transient carries no
noise to nucleate oscillation and a balanced differential pair can simply sit
still; settling it needs an explicit startup kick.  The VCO oscillates normally
from 1.05 V upward at this corner.

## 6. Method notes

- **Do not run these in parallel.** Six concurrent ngspice jobs were *slower*
  than six sequential ones — ngspice is internally threaded (~180 % CPU each)
  and oversubscribes 8 cores.  The same trap as restricting ngspice to a
  subset of cores with `taskset`, which collapsed throughput 38×.  `--jobs 1`.
- **`tran 5p 1200n` is 8× wasted work.** It needs >15 min per point for a
  number `tran 10p 400n` gets in 13 s.  Frequency was verified identical at
  400 n, 800 n, 1600 n and 3200 n before the cheap deck was trusted.
- **The −40 °C in the integrated run is far outside specification.**  The spec
  table in README section 3 gives the temperature range as 20 / 27 / 50 °C, so
  that transient is an over-stress, not a qualification corner.  It does not
  weaken the conclusion, because the decisive measurement — `capwcs`, 22.1 MHz
  short — is at **27 °C, the nominal temperature**, with nominal transistors and
  nominal resistors.  The failure does not need a cold corner to appear.

## 7. What this does and does not change

No VCO device was modified; this is measurement only.  The fix is not a
simulation task — the tuning curve has to move up, by reducing fixed tank
capacitance or adding a switched-capacitor coarse band, and either is a layout
change on a die that is 99.3 % occupied.  It belongs with the other
second-tapeout items, not with the pre-layout work.

| file | what |
|---|---|
| `kvco_corners.py` | the corner tuning sweep |
| `simulations/_int_slow.spice` | the slow-corner deck (scratch, gitignored) |
| `vctrl_ripple.py` | ripple measurement, re-used here |

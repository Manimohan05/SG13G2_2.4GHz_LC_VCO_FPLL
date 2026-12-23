# Reproducing the results

Everything here is **pre-layout** - schematic netlists simulated in ngspice. The
post-layout (PEX) results in the paper are not reproduced by these steps; the
extracted netlists under `pex/` and the archived `drc/` and `lvs/` runs are
included as evidence but are not re-run here.

Two sets of numbers appear throughout the repository and they are kept
deliberately separate:

| | what it is |
|---|---|
| **Published** | the figures in the SMACD 2026 paper, post-layout with parasitic extraction |
| **Current** | this repository's latest pre-layout result, after the November 2026 loop-filter and charge-pump revision |

`README.md` §3.1 and §9.2 give both side by side. Nothing in the published
column has been altered.

---

## 1. What you need

Every tool is in the
[IIC-OSIC-TOOLS](https://github.com/iic-jku/IIC-OSIC-TOOLS) container - Xschem,
ngspice, Verilator, KLayout and the IHP SG13G2 PDK. You do not need to install
anything else, and you should not try to mix a host ngspice with the container's
PDK.

```bash
docker run -it --rm \
  -v "$(pwd)":/foss/designs/work \
  -e DISPLAY="$DISPLAY" \
  hpretl/iic-osic-tools:latest bash
```

On Windows, clone with long paths enabled or the checkout stops part-way:

```bash
git clone -c core.longpaths=true https://github.com/<owner>/SG13G2_2.4GHz_LC_VCO_FPLL.git
```

Inside the container, check the PDK is visible:

```bash
echo "$PDK_ROOT $PDK $PDKPATH"
# /foss/pdks ihp-sg13g2 /foss/pdks/ihp-sg13g2
```

Some container images put the PDK at `/opt/pdks` instead. **That is fine and
nothing needs editing** - see §6.

---

## 2. One build step before anything else

The top-level PLL testbench drives the ΔΣ modulator and divider from a compiled
Verilator model, because simulating ~550 standard cells switching at 2.4 GHz for
100 µs is not practical. `*.so` is build output and is not in git, so **a fresh
clone cannot run the top-level testbench until you build it**:

```bash
mkdir -p /tmp/cosim_v1 && cd /tmp/cosim_v1
cp /foss/designs/work/xschem/dsm/src/v1_original/*.v .
cp /foss/designs/work/xschem/dsm/src/DFF.v .
ngspice vlnggen dsm_and_freq_divider.v
cp dsm_and_freq_divider.so \
   /foss/designs/work/simulations/dsm_and_freq_divider_v1.so
```

`xschem/dsm/src/README_cosim.md` explains why `DFF.v` has to be copied
separately, how to build revision 3 instead, and gives the MD5 of both objects
so you can confirm your build matches.

---

## 3. Run the simulations

**Always run a deck from `simulations/`.** The decks use relative `.include`
paths and ngspice resolves them against the current directory.

```bash
cd /foss/designs/work/simulations
```

| Deck | What it gives | Runtime |
|---|---|---|
| `tb_PHASE_FREQ_DET.spice` | PFD UP/DN pulses and dead-zone behaviour | seconds |
| `tb_BGR.spice` | bandgap reference voltage over temperature | seconds |
| `tb_CP.spice` | charge-pump UP/DN currents and matching | ~1 min |
| `tb_CP_LF.spice` | pump driving the loop filter, V_CTRL step response | ~1 min |
| `LC_VCO_tb.spice` | VCO waveform and output spectrum | ~2 min |
| `LC_VCO_parametric.spice` | VCO tuning curve across V_CTRL | ~15 min |
| `tb_DSM_N_FREQ_DIV.spice` | divider output at the PLL's own 2.4 GHz input | ~2 min |
| `dsm_with_mdiv_tb.spice` | modulator and multi-modulus divider together | ~2 min |
| `LC_VCO_FPLL_tb.spice` | **the closed-loop 100 µs run** - lock, spur, jitter | **~6 h** |

```bash
ngspice -b tb_CP.spice
```

The closed-loop run is the one behind the headline numbers. It writes a 1.3 GB
raw file, so check you have the space:

```bash
ngspice -b LC_VCO_FPLL_tb.spice 2>&1 | tee _run100.log
```

To watch it live in a separate window:

```bash
bash analysis/loop/open_monitor.sh
```

---

## 4. Get the numbers out

### Without running anything long

These read the netlists directly and finish in seconds, so they are the quickest
way to confirm a clone is healthy:

```bash
cd /foss/designs/work

# I_CP, UP/DN matching, loop bandwidth, phase margin, |F(10 MHz)|
python3 analysis/loop/verify_netlists.py

# the published, committed and current loop filters on one consistent basis
python3 analysis/loop/compare_designs.py

# reproduce the paper's own basis
python3 analysis/loop/compare_designs.py --kvco 120
```

Expected, on the current revision:

```
I_CP            51.08 uA      DC mismatch  -10.92 %
loop bandwidth  195.6 kHz     phase margin  59.3 deg
```

### From a finished closed-loop run

```bash
# lock time, settled V_CTRL, carrier, reference spur, jitter, the three figures
python3 xschem/top-pll/plots/plot_pll_results.py \
    simulations/tb_LC_VCO_FPLL_100u_v1_244p8_rev2.raw

# ripple left on the control line, and the spur it implies
python3 analysis/loop/vctrl_ripple.py

# closed-loop noise budget from per-block ngspice .noise
python3 analysis/loop/pll_phase_noise.py
```

### Longer measurements

```bash
# VCO tuning curve by edge counting; prints the local slope at each point
python3 analysis/loop/measure_kvco.py --lo 0.60 --hi 1.00 --points 9   # ~15 min

# charge-pump switching charge vs pulse width
python3 analysis/loop/pulsed_pump.py                                    # ~10 min
```

### Seeing it in Xschem

The testbenches carry Xschem graph widgets, so once a raw file exists the
waveforms appear when you open the schematic - no extra setup:

```bash
cd /foss/designs/work && xschem xschem/charge-pump/tb_CP.sch
```

To regenerate the stored screenshots of every testbench with its waveforms:

```bash
bash docs/export_waveforms.sh      # -> docs/waveforms/
bash docs/export_schematics.sh     # -> docs/schematics/, circuits only
```

Both render the schematic canvas only - no menus or window frame - and both
skip a testbench whose raw file is missing rather than storing a blank.

`docs/measurement_methods.md` explains what each of these measures and, more
importantly, the traps - why a transient spectrum is not phase noise, why
K_VCO has to be a local slope, and why the reference spur has two design levers
rather than one.

---

## 5. Where the results live

| Path | Contents |
|---|---|
| `analysis/loop/RESULTS.md` | the three-way comparison and what changed |
| `analysis/loop/RESULTS_100u_rev2.txt` | raw output of the current closed-loop run |
| `xschem/top-pll/plots/figures/` | lock, phase-noise and spur figures |
| `docs/schematics/` | a PNG of every pre-layout schematic |
| `docs/waveforms/` | each testbench with its simulated waveforms loaded |
| `docs/measurement_methods.md` | how every number is measured |

---

## 6. Why no path needs editing

Earlier revisions of this repository hardcoded the PDK location into the
schematics, so a clone only worked if your PDK happened to sit at `/foss/pdks`.
That is fixed. The decks now name PDK files by bare filename:

```
.lib cornerMOSlv.lib mos_tt
.include sg13g2_stdcell.spice
```

and ngspice finds them through the search path the PDK's own startup file sets:

```
sourcepath = . <ngspice scripts>
             $PDKPATH/libs.tech/ngspice
             $PDKPATH/libs.tech/ngspice/models
             $PDKPATH/libs.ref/sg13g2_stdcell/spice
             $PDKPATH/libs.ref/sg13g2_io/spice
```

So the same netlist works whether the PDK is at `/foss/pdks` or `/opt/pdks`.
CI enforces this: a pull request that reintroduces an absolute path into a
schematic fails the `checks` workflow.

Two places still contain an absolute path, both deliberately:

- **`spice/*.spice`** carry `** sch_path:` and `** sym_path:` provenance
  comments pointing at the original author's directory. These are `**`
  comments - ngspice ignores them and there is not one functional `.include`
  or `.lib` among them. They sit in the LVS golden netlists that `lvs/`
  compares layouts against, so they are left untouched rather than edited
  for cosmetics.
- **`simulations/tb_*_PEX.spice`** still include the standard-cell library by
  absolute path. Their *schematics* are fixed, but regenerating a post-layout
  netlist is outside the pre-layout scope of this work, so the committed
  netlists are stale against them. Re-netlist those two from Xschem if you
  need them on a different PDK location.

Neither affects anything in this guide: **no pre-layout schematic and no
pre-layout simulation netlist contains an absolute path of any kind.**

**Launch Xschem from the repository root**, not from a block folder - schematics
reference symbols by repo-relative paths such as `xschem/lc-vco/LC_VCO.sym`:

```bash
cd /foss/designs/work && xschem
```

If you re-netlist from Xschem, note that it writes into `simulations/` and
rewrites the `** sch_path:` header to an absolute path. Put it back before
committing:

```bash
sed -i "s|^\*\* sch_path: $(pwd)/|** sch_path: ../|" simulations/*.spice
```

---

## 7. Two things that will not reproduce

**Post-layout numbers.** `gds/`, `pex/`, `drc/` and `lvs/` are from the
published design, and the layouts are stale against the current schematics by
more than the R5/C3 addition. Comparing the archived extractions against the
present netlists:

| | layout, extracted 25 Sep 2026 | current schematic |
|---|---|---|
| `LOOP_FILTER` resistors | 2, both 407.2 µm, both from IN | 3 - 373.9, 367.0, 1034.3 µm |
| `LOOP_FILTER` 48.34 µm MIM | m=16 | m=48 |
| `LOOP_FILTER` small caps | 1 (m=4, on OUT) | 4 (m=4 IN, m=2 net2, m=1 OUT) |
| `CHARGE_PUMP` devices | 11 MOS + 2 R | 11 MOS + 5 R, changed widths |

Those are topology changes, so re-verifying either block means redrawing it,
not editing it. See `lvs/lvs_run_LOOP_FILTER/LOOP_FILTER_extracted.cir` for
the extraction quoted above. A layout update has not been done, and is
outside the pre-layout scope of this work.

**Phase noise as a number.** An ngspice transient integrates no device noise, so
the spectrum of its output timing error is a line spectrum of deterministic
content, and the level you read off it depends on the FFT bin width. The figures
quoted for this design across revisions span 17 dB for exactly that reason.
`analysis/loop/pll_phase_noise.py` gives the computed noise budget instead, from
ngspice `.noise` on the real netlists - but **its answer depends on the VCO
anchor you pass**, because ngspice cannot simulate oscillator noise:

```bash
python3 analysis/loop/pll_phase_noise.py                 # -100 anchor -> L(1 MHz) = -98.5 dBc/Hz
python3 analysis/loop/pll_phase_noise.py --lvco -123.6   # -123.6     -> L(1 MHz) = -107.3 dBc/Hz
```

Quote the anchor with the number or it means nothing. Two conclusions hold at
either anchor: the charge pump's flicker noise sets −81.1 dBc/Hz at 1 kHz, and
above ~100 kHz the filter resistors are the limit, not the VCO. See
`docs/measurement_methods.md` §5.

"""
Verify the DSM + frequency divider standalone run (revision-3 RTL, dither at
accumulator 3) and plot it.

Source data : analysis/pll/dsm_fd_out.txt   (ngspice wrdata, 10.57 M rows)
Deck        : analysis/pll/dsm_fd_tb.spice  (tran 2p 20u)
Stimulus    : analysis/pll/stimuli_rev3.cir (word 0x024d2)

Drive       : freq_in  = 2.446025 GHz
Commanded   : N = 240 + 2*offset + frac/2048, offset=2, frac=1234
                = 244.602539062
Expected    : freq_out = 2.446025e9 / 244.602539 = 9.9999984 MHz
"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FIN   = 2.446025e9
NCMD  = 240 + 2*2 + 1234/2048
VTH   = 0.6            # 1.2 V logic
SRC   = "analysis/pll/dsm_fd_out.txt"
OUT   = "analysis/pll/plots"

print(__doc__)
d = pd.read_csv(SRC, sep=r"\s+", header=None, usecols=[0, 1],
                names=["t", "v"], dtype=np.float64).to_numpy()
t, v = d[:, 0], d[:, 1]
print(f"loaded {len(t):,} rows, {t[0]*1e9:.1f} ns .. {t[-1]*1e6:.3f} us")

# ---- rising-edge times by linear interpolation through VTH
a = (v[:-1] < VTH) & (v[1:] >= VTH)
i = np.flatnonzero(a)
frac = (VTH - v[i]) / (v[i+1] - v[i])
te = t[i] + frac*(t[i+1] - t[i])
print(f"rising edges: {len(te)}")

# settle: drop edges before the serial load has finished (stimulus ends 361 ns)
te = te[te > 0.5e-6]
T   = np.diff(te)
Ninst = T * FIN
print(f"edges used  : {len(te)}  (after 0.5 us settle)")

# ------------------------------------------------------------------ results
mean_T  = T.mean()
mean_f  = 1/mean_T
mean_N  = Ninst.mean()
se_N    = Ninst.std(ddof=1)/np.sqrt(len(Ninst))
print()
print("="*66)
print("VERIFICATION")
print("="*66)
print(f"  commanded N            {NCMD:.9f}")
print(f"  measured  N (mean)     {mean_N:.6f}  +/- {se_N:.6f} (1 s.e.)")
print(f"  error                  {mean_N-NCMD:+.6f}  "
      f"({(mean_N-NCMD)/NCMD*100:+.4f} %)")
print(f"  within 1 s.e.?         {'YES' if abs(mean_N-NCMD) < se_N else 'no'}"
      f"   (2 s.e.? {'YES' if abs(mean_N-NCMD) < 2*se_N else 'no'})")
print()
print(f"  expected  f_out        {FIN/NCMD/1e6:.6f} MHz")
print(f"  measured  f_out        {mean_f/1e6:.6f} MHz")
print(f"  error                  {(mean_f-FIN/NCMD)/1e3:+.3f} kHz")
print()
print(f"  instantaneous N range  {Ninst.min():.1f} .. {Ninst.max():.1f}  "
      f"(RTL allows 2*(122-3) .. 2*(122+4) = 238 .. 252)")
print(f"  distinct N values      {sorted(set(np.round(Ninst).astype(int)))}")
print(f"  all even?              "
      f"{'YES - step-2 MMD as designed' if all(int(round(x))%2==0 for x in Ninst) else 'NO'}")
print(f"  N std dev              {Ninst.std():.3f}")

# ------------------------------------------------------------------- plots
fig, ax = plt.subplots(2, 2, figsize=(13, 8))
fig.suptitle("DSM + frequency divider, revision-3 RTL (dither at accumulator 3)\n"
             f"freq_in = {FIN/1e9:.6f} GHz, commanded N = {NCMD:.6f}",
             fontsize=11)

# (a) output waveform, a few periods
m = (t > 2e-6) & (t < 2.5e-6)
ax[0,0].plot(t[m]*1e6, v[m], lw=0.8)
ax[0,0].axhline(VTH, color="r", ls=":", lw=0.8, label=f"threshold {VTH} V")
ax[0,0].set_xlabel("time (us)"); ax[0,0].set_ylabel("FREQ_OUT (V)")
ax[0,0].set_title("(a) divider output, 2.0 - 2.5 us"); ax[0,0].legend(fontsize=8)
ax[0,0].grid(alpha=.3)

# (b) instantaneous N vs time
ax[0,1].plot(te[1:]*1e6, Ninst, ".", ms=2, alpha=.5)
ax[0,1].axhline(NCMD, color="r", lw=1, label=f"commanded {NCMD:.4f}")
ax[0,1].axhline(mean_N, color="g", ls="--", lw=1, label=f"mean {mean_N:.4f}")
ax[0,1].set_xlabel("time (us)"); ax[0,1].set_ylabel("instantaneous N")
ax[0,1].set_title("(b) per-period division ratio"); ax[0,1].legend(fontsize=8)
ax[0,1].grid(alpha=.3)

# (c) histogram
vals, cnts = np.unique(np.round(Ninst).astype(int), return_counts=True)
ax[1,0].bar(vals, cnts/cnts.sum()*100, width=1.4)
ax[1,0].set_xlabel("instantaneous N"); ax[1,0].set_ylabel("occurrence (%)")
ax[1,0].set_title("(c) ratio histogram - smooth, centred, even values only")
ax[1,0].grid(alpha=.3, axis="y")

# (d) running mean convergence
run = np.cumsum(Ninst)/np.arange(1, len(Ninst)+1)
ax[1,1].plot(np.arange(1, len(run)+1), run, lw=1)
ax[1,1].axhline(NCMD, color="r", lw=1, label=f"commanded {NCMD:.6f}")
ax[1,1].fill_between([1, len(run)], NCMD-se_N, NCMD+se_N, color="r", alpha=.15,
                     label="+/- 1 s.e.")
ax[1,1].set_xlabel("edges averaged"); ax[1,1].set_ylabel("running mean N")
ax[1,1].set_ylim(NCMD-1.5, NCMD+1.5)
ax[1,1].set_title("(d) convergence of the mean ratio"); ax[1,1].legend(fontsize=8)
ax[1,1].grid(alpha=.3)

plt.tight_layout(rect=[0,0,1,0.94])
plt.savefig(f"{OUT}/dsm_fd_rev3_verify.png", dpi=140)
print(f"\nwrote {OUT}/dsm_fd_rev3_verify.png")

"""
Plot and verify the Xschem testbench xschem/dsm/xschem/dsm_with_mdiv_tb.sch,
netlisted and run manually in its own simulation directory.

  netlist : xschem -n -s -q --rcfile xschemrc <sch> -o xschem/dsm/xschem/simulations
  run     : cd xschem/dsm/xschem/simulations && ngspice -b dsm_with_mdiv_tb.spice
  data    : test.raw (2,120,399 points, 1 ms)

As shipped this testbench drives freq_in at 10 MHz (V1 PULSE 100 ns period),
not 2.4 GHz, and loads the model ../simulations/dsm_and_freq_divider.so, which
is the SEPTEMBER build = revision-1 RTL. So what runs here is the rev-1
dual-modulus divider, exercised functionally at a scaled-down input rate.
"""
import sys, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "analysis/pll")
from rawread import read_raw

FIN = 10e6                      # V1: PULSE(0 1.8 0 10n 10n 50n 100n)
names, d = read_raw("xschem/dsm/xschem/simulations/test.raw")
col = {n: i for i, n in enumerate(names)}
t = d[:, col["time"]]
fo = d[:, col["v(freq_out)"]]
fi = d[:, col["v(freq_in)"]]

print(__doc__)

# rising edges of freq_out (1.2 V logic from the dac_bridge)
VTH = 0.6
a = (fo[:-1] < VTH) & (fo[1:] >= VTH)
i = np.flatnonzero(a)
fr = (VTH - fo[i]) / (fo[i+1] - fo[i])
te = t[i] + fr*(t[i+1] - t[i])
T = np.diff(te)
Ninst = T * FIN

print("="*66)
print("RESULT")
print("="*66)
print(f"  freq_in                {FIN/1e6:.3f} MHz   (1.8 V, from V1)")
print(f"  freq_out edges         {len(te)}")
print(f"  mean output period     {T.mean()*1e6:.4f} us  "
      f"-> {1/T.mean()/1e3:.4f} kHz")
print(f"  mean division ratio    {Ninst.mean():.6f}")
print(f"  instantaneous N        {Ninst.min():.1f} .. {Ninst.max():.1f}")
print(f"  distinct N values      {sorted(set(np.round(Ninst).astype(int)))}")
print()
print("  rev-1 prediction for the all-zero word (sdata tied to 0):")
print("     N = 248 - 8*(0+128)/255 = 243.984314")
print(f"     measured {Ninst.mean():.6f}, error "
      f"{Ninst.mean()-243.984314:+.6f}")

fig, ax = plt.subplots(3, 1, figsize=(12, 9), sharex=False)
fig.suptitle("xschem/dsm/xschem/dsm_with_mdiv_tb.sch - netlisted and run manually\n"
             "(as shipped: 10 MHz drive, revision-1 .so, all-zero config word)",
             fontsize=11)

# control signals + load window
m = t < 3e-7
for n, lab in (("v(rst)","rst"), ("v(sclk)","sclk"),
               ("v(sdata)","sdata"), ("v(en)","en")):
    ax[0].plot(t[m]*1e9, d[m, col[n]], lw=1, label=lab)
ax[0].set_xlabel("time (ns)"); ax[0].set_ylabel("V")
ax[0].set_title("(a) serial-load window - rst starts HIGH so the async resets "
                "never see a rising edge; sdata is tied to 0")
ax[0].legend(fontsize=8, ncol=4); ax[0].grid(alpha=.3)

# freq_in / freq_out
m2 = (t > 50e-6) & (t < 150e-6)
ax[1].plot(t[m2]*1e6, fi[m2], lw=.6, alpha=.5, label="freq_in (10 MHz, 1.8 V)")
ax[1].plot(t[m2]*1e6, fo[m2], lw=1.2, label="freq_out (1.2 V)")
ax[1].set_xlabel("time (us)"); ax[1].set_ylabel("V")
ax[1].set_title(f"(b) divider output - period {T.mean()*1e6:.3f} us "
                f"= {1/T.mean()/1e3:.2f} kHz")
ax[1].legend(fontsize=8); ax[1].grid(alpha=.3)

# instantaneous ratio
ax[2].plot(te[1:]*1e3, Ninst, ".-", ms=4, lw=.6)
ax[2].axhline(Ninst.mean(), color="g", ls="--", lw=1,
              label=f"mean {Ninst.mean():.4f}")
ax[2].axhline(243.984314, color="r", lw=1,
              label="rev-1 theory 243.984314 (word = 0)")
ax[2].set_xlabel("time (ms)"); ax[2].set_ylabel("instantaneous N")
ax[2].set_title("(c) per-period division ratio - alternating 240/248, "
                "the rev-1 limit cycle")
ax[2].legend(fontsize=8); ax[2].grid(alpha=.3)

plt.tight_layout(rect=[0,0,1,0.94])
plt.savefig("analysis/pll/plots/dsm_with_mdiv_tb_asshipped.png", dpi=140)
print("\nwrote analysis/pll/plots/dsm_with_mdiv_tb_asshipped.png")

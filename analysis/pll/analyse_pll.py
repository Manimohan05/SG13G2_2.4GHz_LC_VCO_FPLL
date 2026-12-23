"""Lock, output frequency and reference spur from the closed-loop PLL run."""
import sys, numpy as np
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
FREF, NCMD = 10e6, 240+2*2+1234/2048
RAW = sys.argv[1] if len(sys.argv)>1 else "simulations/tb_LC_VCO_FPLL_100u_rev3.raw"
# Optional second argument: the commanded divide ratio. The default above is
# the rev-3 word (244.602539); runs driven by stimuli_v1_244p8.cir command
# 244.8 instead, and the frequency error is meaningless against the wrong one.
if len(sys.argv) > 2:
    NCMD = float(sys.argv[2])
n,d = read_raw(RAW); c={k:i for i,k in enumerate(n)}
t  = d[:,0]; vc = d[:,c['v(xpll.vctrl)']]; vcp = d[:,c['v(xpll.vcp)']]
clk= d[:,c['v(clk_out)']]
print(f"source: {RAW}\n  {len(t):,} rows, 0 .. {t[-1]*1e6:.1f} us\n")

# ---- lock: when VCTRL stays inside +-1 mV of its final mean
final = vc[t>t[-1]*0.8].mean()
inside = np.abs(vc-final) < 1e-3
idx=len(t)-1
for i in range(len(t)-1,-1,-1):
    if not inside[i]: idx=i; break
print("LOCK")
print(f"  final VCTRL          {final:.4f} V")
print(f"  settled (+-1 mV)     {t[idx]*1e6:.2f} us")
for tol,lbl in ((1e-2,"+-10 mV"),(5e-3,"+-5 mV")):
    ins=np.abs(vc-final)<tol; j=0
    for i in range(len(t)-1,-1,-1):
        if not ins[i]: j=i; break
    print(f"  settled ({lbl})      {t[j]*1e6:.2f} us")

# ---- output frequency from CLK_OUT zero crossings in the settled window
t0 = max(t[idx]*1.2, t[-1]*0.4)
m = t>t0
th=(clk[m].max()+clk[m].min())/2
cm, tm = clk[m], t[m]
a=(cm[:-1]<th)&(cm[1:]>=th); i=np.flatnonzero(a)
fr=(th-cm[i])/(cm[i+1]-cm[i]); te=tm[i]+fr*(tm[i+1]-tm[i])
fout=(len(te)-1)/(te[-1]-te[0])
print(f"\nOUTPUT  (settled window {t0*1e6:.1f} .. {t[-1]*1e6:.1f} us)")
print(f"  edges                {len(te):,}")
print(f"  f_out                {fout/1e9:.6f} GHz")
print(f"  target  N*f_ref      {NCMD*FREF/1e9:.6f} GHz   (N={NCMD:.6f})")
print(f"  error                {(fout-NCMD*FREF)/1e3:+.2f} kHz "
      f"({(fout-NCMD*FREF)/(NCMD*FREF)*1e6:+.1f} ppm)")

# ---- VCTRL ripple and the narrowband-FM spur estimate
ms = t>t0
vcs = vc[ms]; ts=t[ms]
print(f"\nVCTRL in the settled window")
print(f"  mean                 {vcs.mean():.6f} V")
print(f"  pk-pk                {(vcs.max()-vcs.min())*1e6:.1f} uV")
print(f"  VCP pk-pk            {(vcp[ms].max()-vcp[ms].min())*1e3:.2f} mV")
np.save("analysis/pll/results/vctrl_settled.npy", np.vstack([ts,vcs]))
print("\n  (settled VCTRL saved for spectral analysis)")

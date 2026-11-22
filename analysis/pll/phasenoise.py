"""
Closed-loop phase noise from the 100 us run.

ngspice has no .pnoise, so phase noise is derived by post-processing the
transient, as the README describes: take CLK_OUT rising-edge times from the
SETTLED portion only, form the phase error against an ideal uniform clock,
and take its spectrum.

    t_k            measured k-th rising edge
    t_k_ideal      t0 + k*T0 from a least-squares fit
    phi[k]         2*pi*(t_k - t_k_ideal)/T0     radians at the carrier
    L(f)           S_phi(f)/2                    dBc/Hz

phi[k] is uniform in cycle number, so its sample rate is f_out and the FFT
axis is offset frequency directly.
"""
import sys, numpy as np
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
TSTART = 20e-6
n,d = read_raw("simulations/tb_LC_VCO_FPLL_100u_rev3.raw")
c={k:i for i,k in enumerate(n)}
t=d[:,0]; clk=d[:,c['v(clk_out)']]
m=t>=TSTART; tt,cc=t[m],clk[m]
th=(cc.max()+cc.min())/2
a=(cc[:-1]<th)&(cc[1:]>=th); i=np.flatnonzero(a)
fr=(th-cc[i])/(cc[i+1]-cc[i]); te=tt[i]+fr*(tt[i+1]-tt[i])
k=np.arange(len(te))
A=np.vstack([k,np.ones_like(k)]).T
T0,t0=np.linalg.lstsq(A,te,rcond=None)[0]
fout=1/T0
resid=te-(t0+k*T0)
phi=2*np.pi*resid/T0
print(f"settled window : {tt[0]*1e6:.1f} .. {tt[-1]*1e6:.1f} us")
print(f"edges          : {len(te):,}")
print(f"f_out          : {fout/1e9:.6f} GHz   (T0 = {T0*1e12:.4f} ps)")
print(f"timing jitter  : {resid.std()*1e12:.3f} ps rms")
print(f"phase error    : {phi.std():.4f} rad rms\n")

def welch(x, fs, nfft):
    w=np.hanning(nfft); step=nfft//2
    segs=range(0,len(x)-nfft+1,step); P=np.zeros(nfft//2+1); ns=0
    for s in segs:
        seg=x[s:s+nfft]; P+=np.abs(np.fft.rfft((seg-seg.mean())*w))**2; ns+=1
    P/=ns
    return np.fft.rfftfreq(nfft,1/fs), P*2.0/(fs*(w**2).sum())

for nfft in (1<<13, 1<<15):
    f,S = welch(phi, fout, nfft)
    L = 10*np.log10(np.maximum(S/2,1e-300))
    print(f"  nfft={nfft:>6}  (resolution {f[1]/1e3:.0f} kHz)")
    print(f"    {'offset':>10}{'L(f)':>14}")
    for ft in (1e5,3e5,1e6,3e6,1e7,3e7):
        j=np.argmin(abs(f-ft))
        lbl=f"{ft/1e3:.0f} kHz" if ft<1e6 else f"{ft/1e6:.0f} MHz"
        print(f"    {lbl:>10}{L[j]:>10.1f} dBc/Hz")
    print()
    np.save(f"analysis/pll/results/pn_{nfft}.npy", np.vstack([f,L]))
print("README reference: -109 to -118 dBc/Hz at 1 MHz (window dependent)")
print("paper claim     : -100.8 dBc/Hz at 1 MHz")

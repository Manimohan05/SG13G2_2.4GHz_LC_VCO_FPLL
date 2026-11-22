"""
Three dividers, identical option-B loop filter and charge pump, identical
window and identical post-processing. Shows why the original first-order
divider is the right choice once the filter is fixed.
"""
import sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
KV=120e6; LO,HI=12e-6,19.9e-6
CASES=[("tb_LC_VCO_FPLL_100u_rev3.raw","rev-3 MASH 1-1-1","tab:red"),
       ("tb_LC_VCO_FPLL_20u_mash11.raw","rev-3 MASH 1-1","tab:orange"),
       ("tb_LC_VCO_FPLL_20u_v1cosim.raw","v1 first-order (original)","tab:green")]
fig=plt.figure(figsize=(14,9))
fig.suptitle("Divider comparison at 2.4 GHz - identical option-B loop filter and charge pump\n"
             f"settled window {LO*1e6:.0f}-{HI*1e6:.1f} us, identical post-processing",fontsize=11)
axp=fig.add_subplot(2,1,1); axs=fig.add_subplot(2,2,3); axv=fig.add_subplot(2,2,4)
tab=[]
for fn,lbl,col in CASES:
    n,d=read_raw(f"simulations/{fn}"); c={k:i for i,k in enumerate(n)}
    t=d[:,0]; m=(t>=LO)&(t<=HI); tt=t[m]
    # phase noise
    cc=d[m,c['v(clk_out)']]; th=(cc.max()+cc.min())/2
    i=np.flatnonzero((cc[:-1]<th)&(cc[1:]>=th))
    fr=(th-cc[i])/(cc[i+1]-cc[i]); te=tt[i]+fr*(tt[i+1]-tt[i])
    k=np.arange(len(te)); M=np.vstack([k,np.ones_like(k)]).T
    T0,t0=np.linalg.lstsq(M,te,rcond=None)[0]; fo=1/T0
    phi=2*np.pi*(te-(t0+k*T0))/T0
    nfft=1<<13; wn=np.hanning(nfft); P=np.zeros(nfft//2+1); ns=0
    for s in range(0,len(phi)-nfft+1,nfft//2):
        sg=phi[s:s+nfft]; P+=np.abs(np.fft.rfft((sg-sg.mean())*wn))**2; ns+=1
    P/=max(ns,1); ff=np.fft.rfftfreq(nfft,1/fo)
    L=10*np.log10(np.maximum(P*2.0/(fo*(wn**2).sum())/2,1e-300))
    kk=(ff>5e4)&(ff<1e8)
    axp.semilogx(ff[kk]/1e6,L[kk],lw=.9,color=col,label=lbl)
    # VCTRL spectrum -> equivalent spur
    vc=d[m,c['v(xpll.vctrl)']]
    fs=200e6; N=int((tt[-1]-tt[0])*fs); tu=tt[0]+np.arange(N)/fs
    vu=np.interp(tu,tt,vc); vu-=vu.mean()
    w=np.hanning(N); cg=w.sum()/N
    A=2*np.abs(np.fft.rfft(vu*w))/(N*cg); f=np.fft.rfftfreq(N,1/fs)
    sp=20*np.log10(np.maximum(KV*A,1e-30)/(2*np.maximum(f,1)))
    kk2=(f>1e5)&(f<3e7)
    axs.semilogx(f[kk2]/1e6,sp[kk2],lw=.8,color=col,label=lbl)
    # VCTRL time domain, 1 us
    m2=(t>=15e-6)&(t<16e-6)
    axv.plot((t[m2]-15e-6)*1e9,(d[m2,c['v(xpll.vctrl)']]-d[m2,c['v(xpll.vctrl)']].mean())*1e3,
             lw=.7,color=col,label=lbl)
    g=lambda x: L[np.argmin(abs(ff-x))]
    i10=np.argmin(abs(f-10e6))
    tab.append((lbl,fo,np.std(te-(t0+k*T0)),sp[i10],g(1e6),g(3e6)))
for ax,hl in ((axp,[(-100.8,"paper claim"),(-109,"README lower bound")]),):
    for y,t_ in hl: ax.axhline(y,ls=":",lw=.8,color="grey")
axp.set_xlabel("offset frequency (MHz)"); axp.set_ylabel("L(f)  dBc/Hz")
axp.set_title("(a) phase noise - the original divider is 25 dB better at 1 MHz",fontsize=10)
axp.grid(alpha=.3,which="both"); axp.legend(fontsize=9); axp.set_ylim(-150,-20)
axs.axhline(-40.2,ls=":",lw=1,color="k")
axs.text(0.12,-37,"published -40.2 dBc",fontsize=7)
axs.axvline(10,ls="--",lw=.7,color="grey"); axs.text(10.5,-15,"10 MHz\nref spur",fontsize=7)
axs.set_xlabel("offset (MHz)"); axs.set_ylabel("equivalent spur (dBc)")
axs.set_title("(b) VCTRL spectrum",fontsize=10); axs.grid(alpha=.3,which="both")
axv.set_xlabel("time (ns, from 15 us)"); axv.set_ylabel("VCTRL ripple (mV)")
axv.set_title("(c) settled VCTRL, 1 us",fontsize=10); axv.grid(alpha=.3)
plt.tight_layout(rect=[0,0,1,0.94])
plt.savefig("analysis/pll/plots/divider_comparison.png",dpi=140)
print("wrote analysis/pll/plots/divider_comparison.png\n")
print(f"  {'divider':<28}{'f_out GHz':>11}{'jitter':>10}{'spur10M':>10}{'1MHz':>9}{'3MHz':>9}")
print("  "+"-"*77)
for l,fo,j,s,p1,p3 in tab:
    print(f"  {l:<28}{fo/1e9:>11.6f}{j*1e12:>8.1f}ps{s:>+10.1f}{p1:>9.1f}{p3:>9.1f}")

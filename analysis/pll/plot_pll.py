"""Closed-loop PLL plots from the 100 us run (option-B filter + rev-3 divider)."""
import sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
KV, FREF, NCMD = 120e6, 10e6, 240+2*2+1234/2048
n,d = read_raw("simulations/tb_LC_VCO_FPLL_100u_rev3.raw")
c={k:i for i,k in enumerate(n)}
t=d[:,0]; vc=d[:,c['v(xpll.vctrl)']]; vcp=d[:,c['v(xpll.vcp)']]
clk=d[:,c['v(clk_out)']]; fb=d[:,c['v(xpll.clk_fb)']]; ref=d[:,c['v(clk_in)']]

def dec(x,y,N=6000):
    s=max(1,len(x)//N); return x[::s],y[::s]

fig=plt.figure(figsize=(14,9))
fig.suptitle("2.4 GHz LC-VCO fractional-N PLL - closed loop, 100 us\n"
             "option-B loop filter (shunt cap, C1 m=24, R2 2x) + revision-3 dithered MASH 1-1-1 divider",
             fontsize=11)

# (a) acquisition
ax=fig.add_subplot(2,2,1)
xa,ya=dec(t,vc); ax.plot(xa*1e6,ya,lw=.7)
ax.axhline(vc[t>20e-6].mean(),color='r',ls='--',lw=.8,
           label=f"settled {vc[t>20e-6].mean():.4f} V")
ax.axvspan(0,15,color='orange',alpha=.12,label="acquisition")
ax.set_xlabel("time (us)"); ax.set_ylabel("VCTRL (V)")
ax.set_title("(a) lock acquisition",fontsize=10); ax.legend(fontsize=8); ax.grid(alpha=.3)

# (b) settled VCTRL zoom
ax=fig.add_subplot(2,2,2)
m=(t>60e-6)&(t<60.5e-6)
ax.plot(t[m]*1e6,vc[m]*1e3,lw=.8,label="VCTRL")
ax.plot(t[m]*1e6,vcp[m]*1e3,lw=.5,alpha=.6,label="VCP")
ax.set_xlabel("time (us)"); ax.set_ylabel("mV")
ax.set_title("(b) settled ripple, 500 ns window",fontsize=10)
ax.legend(fontsize=8); ax.grid(alpha=.3)

# (c) spectrum of settled VCTRL
ax=fig.add_subplot(2,1,2)
m=t>=20e-6; tt,vv=t[m],vc[m]
fs=200e6; N=int((tt[-1]-tt[0])*fs); tu=tt[0]+np.arange(N)/fs
vu=np.interp(tu,tt,vv); vu-=vu.mean()
w=np.hanning(N); cg=w.sum()/N
A=2*np.abs(np.fft.rfft(vu*w))/(N*cg); f=np.fft.rfftfreq(N,1/fs)
spur=20*np.log10(np.maximum(KV*A,1e-30)/(2*np.maximum(f,1)))
k=(f>20e3)&(f<30e6)
ax.semilogx(f[k]/1e6,spur[k],lw=.7,color='tab:blue')
i10=np.argmin(abs(f-10e6))
ax.plot(10,spur[i10],'ro',ms=7)
ax.annotate(f"10 MHz reference spur\n{spur[i10]:.1f} dBc",(10,spur[i10]),
            textcoords="offset points",xytext=(-130,18),fontsize=10,color='r',
            arrowprops=dict(arrowstyle="->",color='r'))
ax.axhline(-60,color='g',ls=':',lw=1,label="-60 dBc target")
ax.axhline(-40.2,color='orange',ls=':',lw=1,label="-40.2 dBc paper baseline")
ax.axvspan(0.2,2,color='grey',alpha=.15)
ax.text(0.55,-15,"delta-sigma noise shoulder\n(noise, not a spur)",fontsize=8,
        ha='center',color='dimgrey')
ax.set_xlabel("offset frequency (MHz)"); ax.set_ylabel("equivalent spur (dBc)")
ax.set_title("(c) settled VCTRL spectrum, converted to output spur via "
             "20*log10(K_VCO*V_pk/2f)",fontsize=10)
ax.legend(fontsize=8,loc='upper right'); ax.grid(alpha=.3,which='both')
ax.set_xlim(0.02,30)
plt.tight_layout(rect=[0,0,1,0.94])
plt.savefig("analysis/pll/plots/pll_closed_loop.png",dpi=140)
print("wrote analysis/pll/plots/pll_closed_loop.png")
print(f"  10 MHz spur = {spur[i10]:.1f} dBc")

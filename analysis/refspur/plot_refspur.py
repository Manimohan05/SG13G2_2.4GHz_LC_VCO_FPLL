import os
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
TREF=100e-9
def tr(fn,nc=4):
    d=np.loadtxt(fn); t,vcp,vctrl=d[:,0],d[:,1],d[:,3]
    t0=t[-1]-nc*TREF; m=t>=t0
    return (t[m]-t0)*1e9, vcp[m], vctrl[m]
def spec(fn):
    d=np.loadtxt(fn); t,vctrl=d[:,0],d[:,3]
    t0=t[-1]-10*TREF; m=t>=t0; ts,vs=t[m],vctrl[m]
    ng=4096*32; tg=np.linspace(t0,t[-1],ng,endpoint=False)
    vg=np.interp(tg,ts,vs); vg-=np.polyval(np.polyfit(tg,vg,1),tg)
    W=np.hanning(ng); S=np.abs(np.fft.rfft(vg*W))/(W.sum()/2)
    return np.fft.rfftfreq(ng,tg[1]-tg[0]), S

fig,ax=plt.subplots(1,3,figsize=(14,4.0))
for fn,lab,c in [("cp_tran.txt","as-built","#c0392b"),("cp_tran_F.txt","with shunt $C_p$","#1f77b4")]:
    tn,vcp,vctrl=tr(fn)
    ax[0].plot(tn,vcp,c,lw=1.1,label=lab)
    ax[1].plot(tn,(vctrl-vctrl.mean())*1e3,c,lw=1.1,label=lab)
    f,S=spec(fn); k=(f>1e6)&(f<6e7)
    ax[2].semilogy(f[k]/1e6,S[k]*1e6,c,lw=1.0,label=lab)
ax[0].set(xlabel="time (ns)",ylabel="$V_{CP}$ (V)",title="charge-pump output node")
ax[1].set(xlabel="time (ns)",ylabel="$V_{CTRL}$ ripple (mV)",title="VCO control node")
ax[2].set(xlabel="offset (MHz)",ylabel="ripple (µV, peak)",title="$V_{CTRL}$ spectrum")
for a in ax: a.grid(alpha=.3); a.legend(fontsize=8)
plt.tight_layout(); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "..", "images", "results", "refspur_fix.png")
plt.savefig(OUT, dpi=160)
print("wrote", os.path.normpath(OUT))

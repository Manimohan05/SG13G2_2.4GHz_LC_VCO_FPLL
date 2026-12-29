import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fracsweep import *         # noqa: F401,F403
def spec(seq,p):
    Navg=seq.mean(); Tv=1/(Navg*FREF)
    dt=np.cumsum(seq-Navg)*Tv; dt-=dt.mean()
    PH=np.abs(np.fft.rfft(2*np.pi*dt*FREF*W)/(W.sum()/2))
    T=Tol(f,p,Navg); G=np.abs(Navg*T/(1+T))
    return f, 20*np.log10(np.maximum(PH*G/2,1e-12))
fig,ax=plt.subplots(1,2,figsize=(12,4.2))
for a,(fr,ttl) in zip(ax,[(256,"frac=256  (the channel the paper shows)"),
                          (299,"frac=299  (a typical other channel)")]):
    for seq,lab,c in [(mod_v1(fr,N),"v1 1st-order, step 8","#c0392b"),
                      (mod_mash(fr,N),"MASH 1-1-1, step 2","#1f77b4")]:
        for p,ls,fn in [(FILT["as-built"],"--","as-built filter"),(FILT["new"],"-","new filter")]:
            x,y=spec(seq,p); k=(x>2e4)&(x<5.2e6)
            a.plot(x[k]/1e6,y[k],ls,color=c,lw=1.0,alpha=.9,label=f"{lab} + {fn}")
    a.axhline(-60,color='k',ls=':',lw=.9); a.text(4.2,-58,"-60 dBc",fontsize=8)
    a.set(xlabel="offset from carrier (MHz)",ylabel="spur (dBc)",title=ttl,ylim=(-110,20))
    a.grid(alpha=.3); a.legend(fontsize=7,loc="upper right")
plt.tight_layout(); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "..", "images", "results", "fracspur.png")
plt.savefig(OUT, dpi=160); print("wrote", os.path.normpath(OUT))

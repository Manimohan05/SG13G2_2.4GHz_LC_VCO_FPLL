"""
Does MASH 1-1 fix the PFD overdrive that MASH 1-1-1 causes?

The measured failure: y in [-3,+4] with a step-2 divider gives instantaneous
N in 238..252, a +-3.3 ns phase step at the PFD every reference cycle against
its ~340 ps reset delay. The detector leaves its linear range and the loop
runs large-signal, which is why phase noise came out 45 dB above the linear
prediction.

Compared here: modulator order 1, 2 (MASH 1-1) and 3 (MASH 1-1-1), each
driving the same step-2 divider.
"""
import numpy as np
M, FVCO, FREF = 1<<12, 2.446025e9, 10e6
TV = 1/FVCO

class L:
    def __init__(s): s.s=0xACE1
    def step(s):
        b=s.s&1
        s.s=((s.s<<1)|(((s.s>>15)^(s.s>>13)^(s.s>>12)^(s.s>>10))&1))&0xFFFF
        return b

def mash(frac, n, order):
    """order 1, 2 or 3; dither into the LAST accumulator (no DC shift)"""
    a=[0,0,0]; c=[0,0,0]; c2d=c3d=c3dd=0
    lf=L(); y=np.empty(n)
    for i in range(n):
        if order==1:   y[i]=c[0]
        elif order==2: y[i]=c[0]+(c[1]-c2d)
        else:          y[i]=c[0]+(c[1]-c2d)+(c[2]-2*c3d+c3dd)
        d=lf.step()
        s0=a[0]+frac+(d if order==1 else 0)
        s1=a[1]+s0%M+(d if order==2 else 0)
        s2=a[2]+s1%M+(d if order==3 else 0)
        na=[s0%M,s1%M,s2%M]; nc=[s0//M,s1//M,s2//M]
        c2d,c3d,c3dd=c[1],c[2],c3d
        a,c=na,nc
    return y

N=1<<17; frac=1234; k_int=122
print(__doc__)
print(f"  {'order':<22}{'y range':>12}{'N range':>14}{'max step':>12}{'vs PFD':>9}")
print("  "+"-"*72)
res={}
for order,lbl in ((1,"1st order"),(2,"MASH 1-1 (2nd)"),(3,"MASH 1-1-1 (3rd)")):
    y=mash(frac,N,order)
    Ninst=2*(k_int+y); Navg=Ninst.mean()
    e=Ninst-Navg
    step=np.abs(e).max()*TV
    res[order]=(y,Ninst,e)
    print(f"  {lbl:<22}{y.min():+4.0f}..{y.max():+4.0f}  "
          f"{Ninst.min():6.0f}..{Ninst.max():<6.0f}{step*1e9:>9.2f} ns{step/340e-12:>8.1f}x")
print()
print("  accumulated phase error (what the loop must absorb):")
for order,lbl in ((1,"1st order"),(2,"MASH 1-1"),(3,"MASH 1-1-1")):
    e=res[order][2]; acc=np.cumsum(e); acc-=acc.mean()
    print(f"    {lbl:<14} pk-pk {acc.ptp():7.2f} VCO cycles = {acc.ptp()*TV*1e9:6.2f} ns"
          f"   rms {acc.std():6.2f} cyc")
print(f"""
  measured in the 100 us run (MASH 1-1-1): REF-FB offset 2.59 ns pk-pk,
  1.45 VCO cycles rms - consistent with the 3rd-order row above.""")

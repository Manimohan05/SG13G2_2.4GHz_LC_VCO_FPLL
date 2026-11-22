import numpy as np
TREF=100e-9
def ripple(fn):
    d=np.loadtxt(fn); t,vcp,vctrl=d[:,0],d[:,1],d[:,3]
    t0=t[-1]-10*TREF; m=t>=t0; ts,vs,vc=t[m],vctrl[m],vcp[m]
    ng=4096*32; tg=np.linspace(t0,t[-1],ng,endpoint=False)
    vg=np.interp(tg,ts,vs); vg-=np.polyval(np.polyfit(tg,vg,1),tg)
    W=np.hanning(ng); S=np.fft.rfft(vg*W)/(W.sum()/2)
    f=np.fft.rfftfreq(ng,tg[1]-tg[0]); k=np.argmin(abs(f-1/TREF))
    a=np.sqrt(sum(abs(S[k+j])**2 for j in (-1,0,1)))
    return a, np.ptp(vg), np.ptp(vc), np.polyfit(ts,vs,1)[0]

KV=300e6   # MHz/V, placeholder - replaced below if the repo gives a number
rows=[]
for tag,fn in [("A  as-built (R in front of both caps)","cp_tran.txt"),
               ("B  C2 as shunt on VCP","cp_tran_B.txt"),
               ("C  C2 shunt + extra R-C pole","cp_tran_C.txt")]:
    a,pp,vcpp,dr=ripple(fn); rows.append((tag,a,pp,vcpp,dr))

print(f"{'variant':38} {'10MHz pk':>10} {'VCTRL p-p':>11} {'VCP p-p':>10} {'spur@300MHz/V':>14}")
for tag,a,pp,vcpp,dr in rows:
    print(f"{tag:38} {a*1e6:8.2f}uV {pp*1e6:9.1f}uV {vcpp*1e3:8.2f}mV "
          f"{20*np.log10(KV*a/(2/TREF)):11.2f} dBc")
base=rows[0][1]
print()
for tag,a,*_ in rows[1:]:
    print(f"  {tag.split()[0]} improves the 10 MHz ripple by {20*np.log10(base/a):5.1f} dB")

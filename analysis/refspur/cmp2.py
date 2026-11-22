import numpy as np, os
TREF=100e-9; KV=120e6; MEAS=-40.2
def rip(fn):
    d=np.loadtxt(fn); t,vcp,vctrl=d[:,0],d[:,1],d[:,3]
    t0=t[-1]-10*TREF; m=t>=t0; ts,vs,vc=t[m],vctrl[m],vcp[m]
    ng=4096*32; tg=np.linspace(t0,t[-1],ng,endpoint=False)
    vg=np.interp(tg,ts,vs); vg-=np.polyval(np.polyfit(tg,vg,1),tg)
    W=np.hanning(ng); S=np.fft.rfft(vg*W)/(W.sum()/2)
    f=np.fft.rfftfreq(ng,tg[1]-tg[0]); k=np.argmin(abs(f-1/TREF))
    return np.sqrt(sum(abs(S[k+j])**2 for j in (-1,0,1))), np.ptp(vc)
cases=[("A  as-built (no shunt cap)","cp_tran.txt",0)]+[
    (f"D{m} + shunt {m}x18.63um cmim","cp_tran_D%d.txt"%m,m) for m in (2,4,8,16)]
print(f"{'variant':32} {'Cp':>7} {'10MHz pk':>10} {'VCP p-p':>9} {'spur':>9} {'vs A':>8}")
base=None; out=[]
for tag,fn,m in cases:
    if not os.path.exists(fn): continue
    a,vcpp=rip(fn); sp=20*np.log10(KV*a/(2/TREF))
    if base is None: base=a
    cp=m*18.63e-6**2*1.5e-3*1e12   # cmim ~1.5 fF/um^2 -> pF
    print(f"{tag:32} {cp:5.2f}pF {a*1e6:8.1f}uV {vcpp*1e3:7.2f}mV {sp:7.2f}dBc {20*np.log10(base/a):6.1f}dB")
    out.append((tag,sp))
print(f"\n  paper's measured reference spur: {MEAS} dBc")
print(f"  model on the as-built filter:    {out[0][1]:.1f} dBc  (model is {out[0][1]-MEAS:+.1f} dB pessimistic)")
print(f"  applying that same offset to the best variant:")
best=min(out[1:],key=lambda r:r[1])
print(f"    {best[0]}  ->  {best[1]-(out[0][1]-MEAS):.1f} dBc")

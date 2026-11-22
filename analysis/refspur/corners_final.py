import numpy as np, os
TREF=100e-9; MEAS=-40.2
def rip(fn):
    d=np.loadtxt(fn); t,vcp,vctrl=d[:,0],d[:,1],d[:,3]
    t0=t[-1]-10*TREF; m=t>=t0; ts,vs,vc=t[m],vctrl[m],vcp[m]
    ng=4096*32; tg=np.linspace(t0,t[-1],ng,endpoint=False)
    vg=np.interp(tg,ts,vs); vg-=np.polyval(np.polyfit(tg,vg,1),tg)
    W=np.hanning(ng); S=np.fft.rfft(vg*W)/(W.sum()/2)
    f=np.fft.rfftfreq(ng,tg[1]-tg[0]); k=np.argmin(abs(f-1/TREF))
    return np.sqrt(sum(abs(S[k+j])**2 for j in (-1,0,1))), np.ptp(vc)
def pmz(fn,col):
    d=np.loadtxt(fn); f=d[:,0]; Z=d[:,col]+1j*d[:,col+1]
    T=49e-6*Z*120e6/(2j*np.pi*f*244.0)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0)); w=lm[i-1]/(lm[i-1]-lm[i])
    return 180+ph[i-1]+w*(ph[i]-ph[i-1])
lbl={"ss":"ss, -40 C","tt":"tt,  27 C","ff":"ff, 125 C"}
print("FINAL  C1=20 units (70.2 pF), Cp=8 units (4.19 pF) shunt, R2=2x (105.6 k)")
print("transient 2 us + AC, real PDK devices, ngspice\n")
print(f"{'corner':12}{'as-built':>22}{'':>6}{'final':>22}")
print(f"{'':12}{'ripple':>11}{'spur':>11}{'':>6}{'ripple':>11}{'spur':>11}{'PM':>9}")
sp=[];pm=[]
for c in ("ss","tt","ff"):
    ra,_=rip(f"cp_tran_A_{c}.txt"); rg,vg=rip(f"cp_tran_G_{c}.txt")
    s=MEAS-20*np.log10(ra/rg); p=pmz(f"filt_ac_G_{c}.txt",4)
    sp.append(s); pm.append(p)
    print(f"{lbl[c]:12}{ra*1e6:9.1f}uV{MEAS:10.1f}dBc{'':>6}{rg*1e6:9.1f}uV{s:10.1f}dBc{p:7.1f}deg")
print(f"\n  reference spur: worst corner {max(sp):.1f} dBc   target -60 dBc   "
      + ("PASS at every corner" if max(sp)<=-60 else f"MISSES by {max(sp)+60:.1f} dB"))
print(f"  phase margin:   worst corner {min(pm):.1f} deg  (as-built was ~58-59 deg)")

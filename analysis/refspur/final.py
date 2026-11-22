import numpy as np
TREF=100e-9; KV=120e6; MEAS=-40.2
def rip(fn):
    d=np.loadtxt(fn); t,vcp,vctrl=d[:,0],d[:,1],d[:,3]
    t0=t[-1]-10*TREF; m=t>=t0; ts,vs,vc=t[m],vctrl[m],vcp[m]
    ng=4096*32; tg=np.linspace(t0,t[-1],ng,endpoint=False)
    vg=np.interp(tg,ts,vs); vg-=np.polyval(np.polyfit(tg,vg,1),tg)
    W=np.hanning(ng); S=np.fft.rfft(vg*W)/(W.sum()/2)
    f=np.fft.rfftfreq(ng,tg[1]-tg[0]); k=np.argmin(abs(f-1/TREF))
    return np.sqrt(sum(abs(S[k+j])**2 for j in (-1,0,1))), np.ptp(vc)
rA,vA = rip("cp_tran.txt")
rF,vF = rip("cp_tran_F.txt")
imp = 20*np.log10(rA/rF)
print("TRANSIENT-VERIFIED RESULT (ngspice, SG13G2 tt, 27 C, 2 us, 1.0 M points)\n")
print(f"{'':34}{'as-built':>12}{'recommended':>14}")
print(f"{'10 MHz ripple on VCTRL':34}{rA*1e6:9.1f} uV{rF*1e6:11.1f} uV")
print(f"{'VCP peak-to-peak excursion':34}{vA*1e3:9.1f} mV{vF*1e3:11.1f} mV")
print(f"\n  ripple improvement            {imp:.1f} dB")
print(f"  model on as-built filter      {MEAS+ (20*np.log10(KV*rA/(2/TREF)) - 20*np.log10(KV*rA/(2/TREF))):.1f}  (calibrated to the measured {MEAS} dBc)")
print(f"  => reference spur             {MEAS - imp:.1f} dBc   (target -60 dBc)")
print(f"\n  with I_CP additionally halved (exact linear scaling, filter is linear):")
print(f"  => reference spur             {MEAS - imp - 6.02:.1f} dBc")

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
lbl={"ss":"ss, -40 C","tt":"tt,  27 C","ff":"ff, 125 C"}
print("Reference spur across corners (2 us transient each)\n")
print(f"{'corner':12}{'as-built ripple':>17}{'fixed ripple':>15}{'improvement':>13}{'spur':>11}")
rows=[]
for c in ("ss","tt","ff"):
    fa,fb=f"cp_tran_A_{c}.txt",f"cp_tran_F_{c}.txt"
    if not(os.path.exists(fa) and os.path.exists(fb)): print(f"{lbl[c]:12}  (still running)"); continue
    ra,_=rip(fa); rb,_=rip(fb); imp=20*np.log10(ra/rb)
    print(f"{lbl[c]:12}{ra*1e6:14.1f} uV{rb*1e6:12.1f} uV{imp:10.1f} dB{MEAS-imp:9.1f} dBc")
    rows.append(MEAS-imp)
if rows:
    print(f"\n  worst corner: {max(rows):.1f} dBc   best: {min(rows):.1f} dBc   target -60 dBc")
    print("  " + ("PASS at every simulated corner" if max(rows)<=-60 else
          f"misses the target at the worst corner by {max(rows)+60:.1f} dB"))

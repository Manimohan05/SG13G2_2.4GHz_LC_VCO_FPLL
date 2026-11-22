import numpy as np
ICP=49e-6; KV=120e6; N=244.0
Cu=0.5236e-12                  # one 18.63um cmim  (C2 = 4 units)
Cb=56.20e-12/16                # one 48.34um cmim  (C1 = 16 units)
Ru=52815.0                     # one 407.22um rppd
MEAS=-40.2                     # measured spur on the as-built filter
f=np.logspace(2,8,200001); s=2j*np.pi*f
F0=10e6; s0=2j*np.pi*F0

def ana(nR1,nC1,nCp,nR2,nC2):
    R1,C1,Cp,R2,C2 = Ru*nR1, Cb*nC1, Cu*nCp, Ru*nR2, Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1)) + 1/(R2+1/(x*C2)) + x*Cp
    Zx=1/Y(s); Zeff=Zx/(1+s*R2*C2)
    T=ICP*Zeff*KV/(s*N); mag=np.abs(T); ph=np.unwrap(np.angle(T))*180/np.pi
    i=np.argmin(np.abs(mag-1.0)); fc=f[i]; pm=180+ph[i]
    ripple=np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2))
    return fc,pm,ripple
# calibrate: as-built ripple metric == measured -40.2 dBc
fc0,pm0,r0 = ana(1,16,0,1,4)
def spur(r): return MEAS - 20*np.log10(r0/r)

best=[]
for nC1 in (16,20,24,32):
  for nCp in range(0,41):
    for nC2 in (4,8,16):
      for nR2 in (1,2,4):
        fc,pm,r=ana(1,nC1,nCp,nR2,nC2); sp=spur(r)
        area=nC1*48.34**2+nCp*18.63**2+nC2*18.63**2
        if sp<=-60 and pm>=50 and fc>=80e3:
            best.append((area,sp,pm,fc,nC1,nCp,nC2,nR2))
best.sort()
print(f"as-built: f_c {fc0/1e3:.1f} kHz, PM {pm0:.1f} deg, spur {MEAS} dBc (calibration point)\n")
print(f"{'C1':>4}{'Cp':>5}{'C2':>4}{'R2':>4} {'spur':>9} {'PM':>7} {'f_c':>10} {'cap area':>11}")
seen=set()
for area,sp,pm,fc,nC1,nCp,nC2,nR2 in best[:14]:
    print(f"{nC1:4d}{nCp:5d}{nC2:4d}{nR2:4d} {sp:7.1f}dBc {pm:5.1f}deg {fc/1e3:7.1f}kHz {area/1e6:8.4f}mm2")
print(f"\n  {len(best)} configurations meet spur<=-60 dBc, PM>=50 deg, f_c>=80 kHz")
print(f"  as-built cap area: {(16*48.34**2+4*18.63**2)/1e6:.4f} mm2")

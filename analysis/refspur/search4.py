import numpy as np
KV=120e6; N=244.0; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0; MEAS=-40.2
f=np.logspace(3,7,2001); lf=np.log(f); s=2j*np.pi*f; s0=2j*np.pi*10e6
def ana(icp,nR1,nC1,nCp,nR2,nC2):
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1))+1/(R2+1/(x*C2))+x*Cp
    T=icp*(1/Y(s))/(1+s*R2*C2)*KV/(s*N)
    mag=np.abs(T); ph=np.unwrap(np.angle(T))*180/np.pi
    lm=np.log(mag)
    i=int(np.argmax(lm<0.0))
    if i==0 or lm[0]<0: return 0,-999,1e9
    w=lm[i-1]/(lm[i-1]-lm[i])
    fc=np.exp(lf[i-1]+w*(lf[i]-lf[i-1]))
    pm=180+(ph[i-1]+w*(ph[i]-ph[i-1]))
    return fc,pm, icp*np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2))
fc0,pm0,r0=ana(49e-6,1,16,0,1,4)
spur=lambda r: MEAS-20*np.log10(r0/r)
A0=(16*48.34**2+4*18.63**2)/1e6
res=[]
for icpd in (1,):
  for nR1 in (1,2,3,4,6,8):
   for nC1 in (16,20,24,32):
    for nCp in range(0,81):
     for nC2 in (4,8,16,32):
      for nR2 in (1,2,4):
        fc,pm,r=ana(49e-6/icpd,nR1,nC1,nCp,nR2,nC2); sp=spur(r)
        if sp<=-60 and 50<=pm<=75 and 120e3<=fc<=260e3:   # keep f_c near the original 196 kHz
            res.append(((nC1*48.34**2+nCp*18.63**2+nC2*18.63**2)/1e6,-pm,sp,fc,icpd,nR1,nC1,nCp,nR2,nC2))
res.sort()
print(f"as-built: f_c {fc0/1e3:.1f}kHz  PM {pm0:.1f}deg  spur {MEAS}dBc  cap area {A0:.4f}mm2")
print(f"constraints: spur<=-60dBc, 45<=PM<=75deg, f_c in 120-260kHz\n")
print(f"{'Icp':>6}{'R1':>4}{'C1':>4}{'Cp':>4}{'R2':>4}{'C2':>4} {'spur':>9} {'PM':>7} {'f_c':>9} {'area':>10} {'vs now':>7}")
shown=set()
for area,npm,sp,fc,icpd,nR1,nC1,nCp,nR2,nC2 in res:
    k=(icpd,nR1,nC1,nR2,nC2)
    if k in shown: continue
    shown.add(k)
    print(f"{49/icpd:5.1f}u{nR1:4d}{nC1:4d}{nCp:4d}{nR2:4d}{nC2:4d} {sp:7.1f}dBc {-npm:5.1f}deg {fc/1e3:6.1f}kHz {area:8.4f}mm2 {area/A0:5.2f}x")
    if len(shown)>=10: break
print(f"\n  {len(res)} configs pass")

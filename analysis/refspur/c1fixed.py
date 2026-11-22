import numpy as np
KV=120e6; N=244.0; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0; MEAS=-40.2
f=np.logspace(3,7,4001); lf=np.log(f); s=2j*np.pi*f; s0=2j*np.pi*10e6
def ana(icp,nR1,nC1,nCp,nR2,nC2):
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1))+1/(R2+1/(x*C2))+x*Cp
    T=icp*(1/Y(s))/(1+s*R2*C2)*KV/(s*N)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0.0))
    if i==0: return 0,-999,1e9
    w=lm[i-1]/(lm[i-1]-lm[i])
    return (np.exp(lf[i-1]+w*(lf[i]-lf[i-1])), 180+ph[i-1]+w*(ph[i]-ph[i-1]),
            icp*np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2)))
_,_,r0=ana(49e-6,1,16,0,1,4)
spur=lambda r: MEAS-20*np.log10(r0/r)
print("C1 held at 16 units (no new row -> cell height unchanged)\n")
print(f"{'R1':>3}{'Cp':>4}{'R2':>3}{'C2':>3} {'spur':>9} {'PM':>7} {'f_c':>9}")
best=[]
for nR1 in (1,2,3,4):
 for nCp in range(1,25):
  for nR2 in (1,2,3,4):
   for nC2 in (4,8):
    fc,pm,r=ana(49e-6,nR1,16,nCp,nR2,nC2); sp=spur(r)
    if sp<=-60 and pm>=45 and 100e3<=fc<=300e3: best.append((-pm,sp,fc,nR1,nCp,nR2,nC2))
best.sort()
for npm,sp,fc,nR1,nCp,nR2,nC2 in best[:8]:
    fits = "fits free area" if nCp<=6 else ""
    print(f"{nR1:3d}{nCp:4d}{nR2:3d}{nC2:3d} {sp:7.1f}dBc {-npm:5.1f}deg {fc/1e3:6.1f}kHz  {fits}")
print(f"\n  {len(best)} options with C1 unchanged")

import numpy as np
KV=120e6; N=244.0; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0
f=np.logspace(3,7,4001); lf=np.log(f); s=2j*np.pi*f; s0=2j*np.pi*10e6
def ana(nR1,nC1,nCp,nR2,nC2=4,icp=49e-6):
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1))+1/(R2+1/(x*C2))+x*Cp
    T=icp*(1/Y(s))/(1+s*R2*C2)*KV/(s*N)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0)); w=lm[i-1]/(lm[i-1]-lm[i])
    return (np.exp(lf[i-1]+w*(lf[i]-lf[i-1])), 180+ph[i-1]+w*(ph[i]-ph[i-1]),
            icp*np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2)))
_,_,r0=ana(1,16,0,1)
# corner spread measured in ngspice on the C1=20/Cp=8 point:
PM_FF=-4.7   # ff is 4.7 deg below tt
SS_SPUR=+1.8 # ss spur is 1.8 dB worse than tt
A0=(16*48.34**2+4*18.63**2)
res=[]
for nC1 in range(20,45):
 for nCp in range(4,25):
  for nR2 in (1,2,3):
   for nR1 in (1,2):
    fc,pm,r=ana(nR1,nC1,nCp,nR2); sp=-40.2-20*np.log10(r0/r)
    if sp+SS_SPUR<=-60 and pm+PM_FF>=45 and 120e3<=fc<=260e3:
        res.append(((nC1*48.34**2+nCp*18.63**2+4*18.63**2)/A0,sp,pm,fc,nR1,nC1,nCp,nR2))
res.sort()
print("Configs meeting -60 dBc AND PM>=45 deg at EVERY corner")
print("(tt design point must carry PM>=49.7 deg and spur<=-61.8 dBc)\n")
print(f"{'R1':>3}{'C1':>4}{'Cp':>4}{'R2':>3} {'spur tt':>10}{'spur ss':>10}{'PM tt':>8}{'PM ff':>8}{'f_c':>9}{'area':>8}")
seen=set()
for area,sp,pm,fc,nR1,nC1,nCp,nR2 in res:
    k=(nR1,nR2,nCp//3)
    if k in seen: continue
    seen.add(k)
    rows = "%dx%d"%(4,nC1//4) if nC1%4==0 else "%d units"%nC1
    print(f"{nR1:3d}{nC1:4d}{nCp:4d}{nR2:3d} {sp:8.1f}dBc{sp+SS_SPUR:8.1f}dBc{pm:6.1f}deg{pm+PM_FF:6.1f}deg{fc/1e3:7.1f}kHz{area:6.2f}x")
    if len(seen)>=8: break
print(f"\n  {len(res)} configs pass all corners")

print("\n\nHALF I_CP (24.5 uA) under the same all-corner constraint")
print(f"{'R1':>3}{'C1':>4}{'Cp':>4}{'R2':>3} {'spur tt':>10}{'spur ss':>10}{'PM tt':>8}{'PM ff':>8}{'f_c':>9}{'area':>8}")
res2=[]
for nC1 in range(16,33):
 for nCp in range(2,21):
  for nR2 in (1,2,3):
   for nR1 in (1,2,3,4):
    fc,pm,r=ana(nR1,nC1,nCp,nR2,icp=24.5e-6); sp=-40.2-20*np.log10(r0/r)
    if sp+SS_SPUR<=-60 and pm+PM_FF>=45 and 120e3<=fc<=260e3:
        res2.append(((nC1*48.34**2+nCp*18.63**2+4*18.63**2)/A0,sp,pm,fc,nR1,nC1,nCp,nR2))
res2.sort(); seen=set()
for area,sp,pm,fc,nR1,nC1,nCp,nR2 in res2:
    k=(nC1,nR1)
    if k in seen: continue
    seen.add(k)
    print(f"{nR1:3d}{nC1:4d}{nCp:4d}{nR2:3d} {sp:8.1f}dBc{sp+SS_SPUR:8.1f}dBc{pm:6.1f}deg{pm+PM_FF:6.1f}deg{fc/1e3:7.1f}kHz{area:6.2f}x")
    if len(seen)>=6: break
print(f"\n  {len(res2)} configs pass all corners with I_CP halved")

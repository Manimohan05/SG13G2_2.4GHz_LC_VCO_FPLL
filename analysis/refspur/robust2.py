import numpy as np
KV=120e6; N=244.0; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0
f=np.logspace(3,7,3001); lf=np.log(f); s=2j*np.pi*f; s0=2j*np.pi*10e6
def ana(nR1,nC1,nCp,nR2,nC2,icp=49e-6):
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1))+1/(R2+1/(x*C2))+x*Cp
    T=icp*(1/Y(s))/(1+s*R2*C2)*KV/(s*N)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0))
    if i==0: return 0,-999,1e9
    w=lm[i-1]/(lm[i-1]-lm[i])
    return (np.exp(lf[i-1]+w*(lf[i]-lf[i-1])), 180+ph[i-1]+w*(ph[i]-ph[i-1]),
            icp*np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2)))
_,_,r0=ana(1,16,0,1,4)
PM_FF=-4.7; SS_SPUR=1.8
A0=(16*48.34**2+4*18.63**2)
res=[]
for nR1 in (1,2,3,4,6):
 for nC1 in range(16,41):
  for nCp in range(4,33):
   for nR2 in (1,2,3):
    for nC2 in (2,4,6,8):
     fc,pm,r=ana(nR1,nC1,nCp,nR2,nC2); sp=-40.2-20*np.log10(r0/r)
     if sp+SS_SPUR<=-60 and pm+PM_FF>=45 and 120e3<=fc<=260e3:
        res.append(((nC1*48.34**2+(nCp+nC2)*18.63**2)/A0,sp,pm,fc,nR1,nC1,nCp,nR2,nC2))
res.sort()
print("ALL-CORNER robust, wider sweep (R1 and C2 now free)\n")
print(f"{'R1':>3}{'C1':>4}{'Cp':>4}{'R2':>3}{'C2':>4} {'spur tt':>10}{'spur ss':>10}{'PM tt':>7}{'PM ff':>7}{'f_c':>9}{'area':>7}")
seen=set()
for area,sp,pm,fc,nR1,nC1,nCp,nR2,nC2 in res:
    k=(nR1,nR2,nC2)
    if k in seen: continue
    seen.add(k)
    print(f"{nR1:3d}{nC1:4d}{nCp:4d}{nR2:3d}{nC2:4d} {sp:8.1f}dBc{sp+SS_SPUR:8.1f}dBc{pm:5.1f}deg{pm+PM_FF:5.1f}deg{fc/1e3:7.1f}kHz{area:6.2f}x")
    if len(seen)>=10: break
print(f"\n  {len(res)} pass. Cheapest: area {res[0][0]:.2f}x")

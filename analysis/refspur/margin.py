import numpy as np
KV=120e6; N=244.0; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0
f=np.logspace(3,7,4001); lf=np.log(f); s=2j*np.pi*f; s0=2j*np.pi*10e6
def ana(nR1,nC1,nCp,nR2,nC2,icp=49e-6):
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    def Y(x): return 1/(R1+1/(x*C1))+1/(R2+1/(x*C2))+x*Cp
    T=icp*(1/Y(s))/(1+s*R2*C2)*KV/(s*N)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0)); w=lm[i-1]/(lm[i-1]-lm[i])
    return (np.exp(lf[i-1]+w*(lf[i]-lf[i-1])), 180+ph[i-1]+w*(ph[i]-ph[i-1]),
            icp*np.abs(1/Y(s0))*np.abs(1/(1+s0*R2*C2)))
_,_,r0=ana(1,16,0,1,4)
# measured: the recommended (1,20,6,2,4) gives -60.8 tt and -59.0 ss, so ss costs 1.8 dB
SS_PEN=1.8
print("Need >=1.8 dB extra so the SLOW corner clears -60 dBc.\n")
print(f"{'R1':>3}{'C1':>4}{'Cp':>4}{'R2':>3} {'spur tt':>10}{'spur ss':>10}{'PM':>8}{'f_c':>9}{'area':>8}")
A0=(16*48.34**2+4*18.63**2)
for nR1,nC1,nCp,nR2 in [(1,20,6,2),(1,20,8,2),(1,20,10,2),(1,24,8,2),(1,24,10,2),
                        (1,20,8,3),(1,22,8,2),(1,20,12,1),(1,24,12,1)]:
    fc,pm,r=ana(nR1,nC1,nCp,nR2,4); sp=-40.2-20*np.log10(r0/r)
    area=(nC1*48.34**2+nCp*18.63**2+4*18.63**2)
    flag="  <- clears ss" if sp+SS_PEN<=-60 and pm>=45 else ("  PM too low" if pm<45 else "")
    print(f"{nR1:3d}{nC1:4d}{nCp:4d}{nR2:3d} {sp:8.1f}dBc{sp+SS_PEN:8.1f}dBc{pm:6.1f}deg{fc/1e3:7.1f}kHz{area/A0:6.2f}x{flag}")

print("\n\nHALF I_CP route (24.5 uA) - C1 stays at 16 units, cell does not grow in Y")
print(f"{'R1':>3}{'C1':>4}{'Cp':>4}{'R2':>3} {'spur tt':>10}{'spur ss':>10}{'PM':>8}{'f_c':>9}{'area':>8}")
for nR1,nC1,nCp,nR2 in [(2,16,3,2),(2,16,5,2),(2,16,6,2),(2,16,8,2),(4,16,5,2),
                        (4,16,6,2),(2,16,6,1),(4,16,8,1),(3,16,6,2)]:
    fc,pm,r=ana(nR1,nC1,nCp,nR2,4,icp=24.5e-6); sp=-40.2-20*np.log10(r0/r)
    area=(nC1*48.34**2+nCp*18.63**2+4*18.63**2)
    ok = sp+SS_PEN<=-60 and pm>=45 and 120e3<=fc<=260e3
    print(f"{nR1:3d}{nC1:4d}{nCp:4d}{nR2:3d} {sp:8.1f}dBc{sp+SS_PEN:8.1f}dBc{pm:6.1f}deg{fc/1e3:7.1f}kHz{area/A0:6.2f}x"
          + ("  <- clears ss, C1 unchanged" if ok else ""))

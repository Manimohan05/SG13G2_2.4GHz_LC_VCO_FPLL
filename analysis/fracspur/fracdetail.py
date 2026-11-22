import numpy as np
exec(open("fracsweep.py").read().split("print(\"Worst")[0])
def detail(seq,p):
    Navg=seq.mean(); Tv=1/(Navg*FREF)
    dt=np.cumsum(seq-Navg)*Tv; dt-=dt.mean()
    phi=2*np.pi*dt*FREF
    PH=np.abs(np.fft.rfft(phi*W)/(W.sum()/2))
    T=Tol(f,p,Navg); G=np.abs(Navg*T/(1+T))
    o=PH*G; k=(f>20e3)&(f<5.2e6)
    i=np.argmax(o[k])
    return o[k][i], f[k][i], np.ptp(dt)
print("Detail: peak output phase deviation (narrowband FM is only valid when << 1 rad)\n")
print(f"{'case':34}{'tone':>10}{'phase dev':>12}{'edge jitter':>13}{'spur':>11}{'valid?':>8}")
for nm,seq in [("v1   frac=256 (paper's channel)",mod_v1(256,N)),
               ("v1   frac=299 (another channel)",mod_v1(299,N)),
               ("MASH frac=256",mod_mash(256,N)),
               ("MASH frac=173",mod_mash(173,N))]:
    for fn,p in FILT.items():
        a,fo,jit=detail(seq,p)
        ok="yes" if a<0.3 else ("marginal" if a<1 else "NO")
        print(f"{nm+' + '+fn:34}{fo/1e3:8.0f}kHz{a:10.3f}rad{jit*1e12:10.0f}ps{20*np.log10(a/2):8.1f}dBc{ok:>8}")
print("\n'NO' means the spur is so large the small-angle formula understates it;")
print("the qualitative conclusion (that channel is unusable) still holds.\n")
# loop bandwidth sweep for the MASH, worst channel
print("MASH 1-1-1 worst-case spur vs loop bandwidth (scaling I_CP to move f_c):")
print(f"{'I_CP scale':>12}{'f_c approx':>13}{'worst spur over 10 channels':>30}")
for sc in (1.0,0.5,0.25,0.125):
    worstv=-999
    for fr in (1,16,64,128,171,256,299,384,448,511):
        seq=mod_mash(fr,N); Navg=seq.mean(); Tv=1/(Navg*FREF)
        dt=np.cumsum(seq-Navg)*Tv; dt-=dt.mean()
        PH=np.abs(np.fft.rfft(2*np.pi*dt*FREF*W)/(W.sum()/2))
        s=2j*np.pi*np.maximum(f,1.0); nR1,nC1,nCp,nR2,nC2=FILT["new"]
        R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
        Y=1/(R1+1/(s*C1))+1/(R2+1/(s*C2))+s*Cp
        T=ICP*sc*(1/Y)/(1+s*R2*C2)*KV/(s*Navg)
        G=np.abs(Navg*T/(1+T)); o=PH*G; k=(f>20e3)&(f<5.2e6)
        worstv=max(worstv,20*np.log10(o[k].max()/2))
    print(f"{sc:12.3f}{177*sc:10.0f}kHz{worstv:26.1f} dBc")

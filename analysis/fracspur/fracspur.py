import numpy as np
# ---------------- loop transfer ----------------
KV=120e6; ICP=49e-6; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0
def Tol(f,nR1,nC1,nCp,nR2,nC2,N,icp=ICP):
    s=2j*np.pi*np.asarray(f,dtype=complex)
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    Y=1/(R1+1/(s*C1))+1/(R2+1/(s*C2))+s*Cp
    return icp*(1/Y)/(1+s*R2*C2)*KV/(s*N)

FILT={"as-built":(1,16,0,1,4),"new (Cp=8)":(1,20,8,2,4)}

# ---------------- modulators ----------------
def mod_v1(frac,n,W=9):          # first-order, dual-modulus 240/248 (step 8)
    acc=0; out=np.empty(n,dtype=float)
    for i in range(n):
        acc+=frac; c=acc>>W; acc&=(1<<W)-1
        out[i]=240+8*c
    return out
def mod_mash(frac,n,k_int=122,W=9):   # MASH 1-1-1 -> N = 2*(k_int + y)
    M=(1<<W)-1+1
    a1=a2=a3=0; c2p=c3p=c3pp=0; out=np.empty(n,dtype=float)
    for i in range(n):
        s1=a1+frac; c1=s1>>W; a1=s1&(M-1)
        s2=a2+a1;   c2=s2>>W; a2=s2&(M-1)
        s3=a3+a2;   c3=s3>>W; a3=s3&(M-1)
        y=c1+(c2-c2p)+(c3-2*c3p+c3pp)
        c3pp=c3p; c3p=c3; c2p=c2
        out[i]=2*(k_int+y)
    return out

FREF=10e6; NSAMP=1<<18
cases={"v1 (1st-order, step 8)":mod_v1(299,NSAMP),
       "rev-2 (MASH 1-1-1, step 2)":mod_mash(173,NSAMP)}

print(f"{'divider':28}{'N_avg':>10}{'filter':>14}{'worst frac spur':>18}{'at offset':>12}")
res={}
for dname,Nseq in cases.items():
    Navg=Nseq.mean(); Tvco=1/(Navg*FREF)
    dt=np.cumsum(Nseq-Navg)*Tvco          # divided-edge timing error
    dt-=dt.mean()
    phi=2*np.pi*dt*FREF                   # phase error at the PFD input, rad
    W=np.hanning(NSAMP); PH=np.fft.rfft(phi*W)/(W.sum()/2)
    f=np.fft.rfftfreq(NSAMP,1/FREF)
    for fname,p in FILT.items():
        T=Tol(np.maximum(f,1.0),*p,Navg)
        G=np.abs(Navg*T/(1+T))            # divider phase -> output phase
        out=np.abs(PH)*G
        k=(f>20e3)&(f<5e6)                # ignore DC/very low offset
        i=np.argmax(out[k]); fo=f[k][i]; lvl=20*np.log10(out[k][i]/2)
        res[(dname,fname)]=lvl
        print(f"{dname:28}{Navg:10.3f}{fname:>14}{lvl:14.1f} dBc{fo/1e3:10.0f} kHz")
print()
b=res[("v1 (1st-order, step 8)","as-built")]
for k,v in res.items():
    if k!=("v1 (1st-order, step 8)","as-built"):
        print(f"  {k[0]:28} + {k[1]:12} : {v-b:+6.1f} dB vs the shipped design")

import numpy as np
KV=120e6; ICP=49e-6; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0; FREF=10e6
FILT={"as-built":(1,16,0,1,4),"new":(1,20,8,2,4)}
def Tol(f,p,N,sc=1.0):
    s=2j*np.pi*np.asarray(np.maximum(f,1.0),dtype=complex)
    nR1,nC1,nCp,nR2,nC2=p
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    Y=1/(R1+1/(s*C1))+1/(R2+1/(s*C2))+s*Cp
    return ICP*sc*(1/Y)/(1+s*R2*C2)*KV/(s*N)

def lfsr_seq(n,seed=0xACE1,taps=(16,14,13,11)):
    s=seed; o=np.empty(n,dtype=np.int64)
    for i in range(n):
        b=0
        for t in taps: b^=(s>>(t-1))&1
        s=((s<<1)|b)&0xFFFF
        o[i]=s&1
    return o

def mash(frac,n,W=9,k=122,dith=None,order=3):
    M=1<<W; a1=a2=a3=0; c2p=c3p=c3pp=0; o=np.empty(n)
    for i in range(n):
        x=frac+(int(dith[i]) if dith is not None else 0)
        s1=a1+x;  c1=s1>>W; a1=s1&(M-1)
        s2=a2+a1; c2=s2>>W; a2=s2&(M-1)
        s3=a3+a2; c3=s3>>W; a3=s3&(M-1)
        if order==3: y=c1+(c2-c2p)+(c3-2*c3p+c3pp)
        else:        y=c1+(c2-c2p)
        c3pp=c3p; c3p=c3; c2p=c2
        o[i]=2*(k+y)
    return o

N=1<<16; Wd=np.hanning(N); f=np.fft.rfftfreq(N,1/FREF)
def worst(seq,p,sc=1.0):
    Na=seq.mean(); Tv=1/(Na*FREF)
    dt=np.cumsum(seq-Na)*Tv; dt-=dt.mean()
    PH=np.abs(np.fft.rfft(2*np.pi*dt*FREF*Wd)/(Wd.sum()/2))
    T=Tol(f,p,Na,sc); G=np.abs(Na*T/(1+T)); o=PH*G
    k=(f>20e3)&(f<5.2e6)
    return 20*np.log10(o[k].max()/2)


# Only run the sweep when invoked directly, so the definitions above can
# be imported by the other scripts in this directory.
if __name__ == "__main__":
    CH=(1,16,64,128,171,256,299,384,448,511)
    d=lfsr_seq(N)
    print("Worst fractional spur over 10 channels, new filter\n")
    print(f"{'modulator':42}{'worst':>10}{'vs plain MASH':>16}")
    base=None
    for lbl,kw in [("MASH 1-1-1, 9-bit (current rev-2)",dict()),
                   ("MASH 1-1-1, 9-bit + 1-LSB LFSR dither",dict(dith=d)),
                   ("MASH 1-1-1, 12-bit word",dict(W=12)),
                   ("MASH 1-1-1, 12-bit + dither",dict(W=12,dith=d)),
                   ("MASH 1-1-1, 16-bit word",dict(W=16)),
                   ("MASH 1-1-1, 16-bit + dither",dict(W=16,dith=d))]:
        W=kw.get("W",9)
        w=max(worst(mash(fr*(1<<(W-9)) if W>9 else fr, N, **kw), FILT["new"]) for fr in CH)
        if base is None: base=w
        print(f"{lbl:42}{w:7.1f}dBc{w-base:13.1f} dB")

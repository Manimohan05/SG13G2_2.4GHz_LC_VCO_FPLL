import numpy as np
KV=120e6; ICP=49e-6; Cu=0.5236e-12; Cb=56.20e-12/16; Ru=52815.0; FREF=10e6
def Tol(f,p,N):
    s=2j*np.pi*np.asarray(np.maximum(f,1.0),dtype=complex)
    nR1,nC1,nCp,nR2,nC2=p
    R1,C1,Cp,R2,C2=Ru*nR1,Cb*nC1,Cu*nCp,Ru*nR2,Cu*nC2
    Y=1/(R1+1/(s*C1))+1/(R2+1/(s*C2))+s*Cp
    return ICP*(1/Y)/(1+s*R2*C2)*KV/(s*N)
FILT={"as-built":(1,16,0,1,4),"new":(1,20,8,2,4)}
def mod_v1(frac,n,W=9):
    acc=0; o=np.empty(n)
    for i in range(n):
        acc+=frac; c=acc>>W; acc&=(1<<W)-1; o[i]=240+8*c
    return o
def mod_mash(frac,n,k=122,W=9):
    M=1<<W; a1=a2=a3=0; c2p=c3p=c3pp=0; o=np.empty(n)
    for i in range(n):
        s1=a1+frac; c1=s1>>W; a1=s1&(M-1)
        s2=a2+a1;   c2=s2>>W; a2=s2&(M-1)
        s3=a3+a2;   c3=s3>>W; a3=s3&(M-1)
        y=c1+(c2-c2p)+(c3-2*c3p+c3pp); c3pp=c3p; c3p=c3; c2p=c2
        o[i]=2*(k+y)
    return o
N=1<<16; W=np.hanning(N); f=np.fft.rfftfreq(N,1/FREF)
def worst(seq,p):
    Navg=seq.mean(); Tv=1/(Navg*FREF)
    dt=np.cumsum(seq-Navg)*Tv; dt-=dt.mean()
    PH=np.abs(np.fft.rfft(2*np.pi*dt*FREF*W)/(W.sum()/2))
    T=Tol(f,p,Navg); G=np.abs(Navg*T/(1+T))
    o=PH*G; k=(f>20e3)&(f<5.2e6)
    i=np.argmax(o[k]); return 20*np.log10(o[k][i]/2), f[k][i]

# Only run the sweep when invoked directly, so the definitions above can
# be imported by the other scripts in this directory.
if __name__ == "__main__":
    print("Worst fractional spur vs channel (9-bit frac word)\n")
    print(f"{'frac':>6}{'':3}{'v1 as-built':>14}{'v1 new':>12}{'':4}{'MASH as-built':>15}{'MASH new':>12}")
    rows=[]
    for fr in (1,16,64,128,171,256,299,384,448,511):
        a,_=worst(mod_v1(fr,N),FILT["as-built"]); b,_=worst(mod_v1(fr,N),FILT["new"])
        c,_=worst(mod_mash(fr,N),FILT["as-built"]); d,_=worst(mod_mash(fr,N),FILT["new"])
        rows.append((fr,a,b,c,d))
        tag="  <- the channel the paper shows" if fr==256 else ""
        print(f"{fr:6d}{'':3}{a:11.1f}dBc{b:9.1f}dBc{'':4}{c:12.1f}dBc{d:9.1f}dBc{tag}")
    r=np.array([x[1:] for x in rows])
    print(f"\n{'':9}{'worst over channels:':>22}")
    for j,n in enumerate(["v1 as-built","v1 new","MASH as-built","MASH new"]):
        print(f"   {n:16}{r[:,j].max():7.1f} dBc")

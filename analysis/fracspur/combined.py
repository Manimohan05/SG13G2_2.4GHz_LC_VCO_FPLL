import numpy as np
exec(open("dither.py").read().split("CH=(1,")[0])
f2=np.logspace(3,7,4001); lf=np.log(f2)
def pm_fc(p,sc):
    T=Tol(f2,p,244.0,sc); lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0)); w=lm[i-1]/(lm[i-1]-lm[i])
    return np.exp(lf[i-1]+w*(lf[i]-lf[i-1])), 180+ph[i-1]+w*(ph[i]-ph[i-1])
d1=lfsr_seq(N)
CH12=sorted(set([1,2,3,8,16,32,64,128,171,256,299,341,384,448,511,512,1024,1365,
                 2048,2731,3072,3413,4095]+list(np.linspace(5,4090,25).astype(int))))
print("Operating point sweep: new filter (C1=20, Cp=8, R2=2x) + 12-bit MASH + 1-LSB dither\n")
print(f"{'I_CP':>8}{'f_c':>10}{'PM(tt)':>9}{'ref spur':>11}{'frac spur (worst of 48 ch)':>29}")
for sc in (1.0,0.8,0.7,0.6,0.5,0.4):
    fc,pm=pm_fc(FILT["new"],sc)
    ref=-63.1-20*np.log10(1/sc)      # ripple is exactly proportional to I_CP
    fr=max(worst(mash(int(x),N,W=12,dith=d1),FILT["new"],sc) for x in CH12 if int(x)%4096)
    ok="  <-" if (fr<=-60 and ref<=-60 and pm>=45) else ""
    print(f"{49*sc:6.1f}uA{fc/1e3:8.1f}kHz{pm:7.1f}deg{ref:8.1f}dBc{fr:21.1f}dBc{ok}")

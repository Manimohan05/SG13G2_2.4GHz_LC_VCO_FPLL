import numpy as np
exec(open("dither.py").read().split("CH=(1,")[0])
d1=lfsr_seq(N); d2=lfsr_seq(N,seed=0x1234)
dit2=d1+d2                      # 0..2, i.e. ~2-LSB dither
# 48 channels spread across the word, including the nasty simple fractions
CH12=sorted(set([1,2,3,8,16,32,64,128,171,256,299,341,384,448,511,512,
                 1024,1365,2048,2731,3072,3413,4095]+
                list(np.linspace(5,4090,25).astype(int))))
def sweep(W,dith,sc,chans):
    out=[]
    for fr in chans:
        fr=int(fr)%(1<<W)
        if fr==0: continue
        out.append(worst(mash(fr,N,W=W,dith=dith),FILT["new"],sc))
    return max(out), float(np.mean(out))
print(f"{len(CH12)} channels, 12-bit word, new filter\n")
print(f"{'configuration':46}{'worst':>9}{'mean':>9}")
for lbl,W,dd,sc in [("12-bit, no dither",12,None,1.0),
                    ("12-bit, 1-LSB dither",12,d1,1.0),
                    ("12-bit, 2-LSB dither",12,dit2,1.0),
                    ("12-bit, 1-LSB dither, I_CP x0.7 (f_c 124k)",12,d1,0.7),
                    ("12-bit, 2-LSB dither, I_CP x0.7",12,dit2,0.7),
                    ("12-bit, 1-LSB dither, I_CP x0.5 (f_c 88k)",12,d1,0.5),
                    ("12-bit, 2-LSB dither, I_CP x0.5",12,dit2,0.5)]:
    w,m=sweep(W,dd,sc,CH12)
    flag="  <- meets -60 dBc" if w<=-60 else ""
    print(f"{lbl:46}{w:6.1f}dBc{m:6.1f}dBc{flag}")

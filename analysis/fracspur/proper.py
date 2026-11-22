import numpy as np
exec(open("dither.py").read().split("CH=(1,")[0])
d=lfsr_seq(1<<17)
CH=sorted(set([1,2,3,8,16,32,64,128,171,256,299,341,384,448,511,512,1024,1365,
               2048,2731,3072,3413,4095]+list(np.linspace(5,4090,25).astype(int))))
SC=0.557   # I_CP ~28 uA

def analyse(frac,dith,L1=1<<15,L2=1<<17):
    """A coherent tone reads the same at both window lengths; noise drops 3 dB
       per doubling. Report the tone level only if it is window-independent."""
    lv=[]
    for L in (L1,L2):
        Wd=np.hanning(L); fq=np.fft.rfftfreq(L,1/FREF)
        x=mash(frac,L,W=12,dith=(d[:L] if dith else None))
        Na=x.mean(); dt=np.cumsum(x-Na)/(Na*FREF); dt-=dt.mean()
        PH=np.abs(np.fft.rfft(2*np.pi*dt*FREF*Wd)/(Wd.sum()/2))
        T=Tol(fq,FILT["new"],Na,SC); G=np.abs(Na*T/(1+T)); o=PH*G
        k=(fq>20e3)&(fq<5.2e6)
        lv.append((20*np.log10(o[k].max()/2), fq[k][np.argmax(o[k])], o[k], fq[k], L))
    drop=lv[0][0]-lv[1][0]              # dB fall for a 4x longer window
    tone = lv[1][0] if drop < 3.0 else None   # <3 dB over 4x => coherent
    # phase-noise floor in dBc/Hz from the long window
    amp,fqs,L = lv[1][2], lv[1][3], lv[1][4]
    rbw = FREF/L*1.5                     # Hann equivalent noise bandwidth
    band=(fqs>100e3)&(fqs<1e6)
    pn = 10*np.log10(np.mean((amp[band]/2)**2)/rbw)
    return tone, pn

print("Fractional spur, done properly: coherent tones separated from noise floor")
print("new filter, I_CP ~28 uA, 12-bit MASH\n")
print(f"{'':6}{'UNDITHERED':>26}{'':6}{'DITHERED':>26}")
print(f"{'frac':>6}{'spur':>13}{'PN 100k-1M':>13}{'':6}{'spur':>13}{'PN 100k-1M':>13}")
wu=[]; wd=[]; pnu=[]; pnd=[]
for fr in CH[:14]:
    tu,pu=analyse(int(fr),False); td,pd=analyse(int(fr),True)
    wu.append(tu if tu is not None else -999); pnu.append(pu)
    wd.append(td if td is not None else -999); pnd.append(pd)
    su = f"{tu:8.1f}dBc" if tu is not None else "    none"
    sd = f"{td:8.1f}dBc" if td is not None else "    none"
    print(f"{int(fr):6d}{su:>13}{pu:9.1f}dBc/Hz{'':6}{sd:>13}{pd:9.1f}dBc/Hz")
print()
print(f"  undithered: worst coherent spur {max(wu):.1f} dBc")
print(f"  dithered:   {'no coherent spur at any channel tested' if max(wd)==-999 else 'worst coherent spur %.1f dBc'%max(wd)}")
print(f"  dithered phase-noise floor, worst channel: {max(pnd):.1f} dBc/Hz (100 kHz - 1 MHz)")

import numpy as np
from dither import *            # noqa: F401,F403
d1=lfsr_seq(N)
def chans(W,n=40):
    base=[1,2,3,8,16,32,64,128,171,256,299,341,384,448,511]
    s=set(int(x*(1<<(W-9))) for x in base)|set(int(x) for x in np.linspace(3,(1<<W)-3,25))
    return [c for c in sorted(s) if 0<c<(1<<W)]
print("Does the existing 9-bit MASH word suffice, or is 12-bit needed?\n")
print(f"{'I_CP':>8}{'':3}{'9-bit + dither':>18}{'12-bit + dither':>19}")
for sc in (1.0,0.8,0.6,0.5):
    w9 =max(worst(mash(c,N,W=9, dith=d1),FILT["new"],sc) for c in chans(9))
    w12=max(worst(mash(c,N,W=12,dith=d1),FILT["new"],sc) for c in chans(12))
    print(f"{49*sc:6.1f}uA{'':3}{w9:15.1f}dBc{w12:16.1f}dBc")
print("\nchannel resolution:")
print(f"  9-bit  MASH: N step 2/512  = 3.906e-3  -> {2/512*10e6/1e3:.1f} kHz")
print(f"  12-bit MASH: N step 2/4096 = 4.883e-4  -> {2/4096*10e6/1e3:.2f} kHz")

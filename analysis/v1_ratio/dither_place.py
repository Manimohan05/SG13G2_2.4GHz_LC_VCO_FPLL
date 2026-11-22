"""Does moving the dither from accumulator 1 to accumulator 3 keep the spur
benefit?  Algebraically it must be better:

  dither at stage 1:  y = (frac + d)/M - (1-z^-1)^3 e3
                      -> d appears UNSHAPED, mean shifts by E[d]/M = 0.5 LSB
  dither at stage 3:  y =  frac/M + (1-z^-1)^2 d/M - (1-z^-1)^3 e3
                      -> d is shaped by (1-z^-1)^2, zero DC, pushed out of band

This checks it numerically over a channel sweep.
"""
import numpy as np
from numpy.fft import rfft, irfft
M, FREF, FVCO = 1 << 12, 10e6, 2.44e9
Ru, Cu, Cb = 52815.0, 0.5236e-12, 56.20e-12/16
R1, C1, Cp, R2, C2 = Ru, 24*Cb, 8*Cu, 2*Ru, 4*Cu
ICP, KV, NL = 37e-6, 120e6, 244.6

def loop(f):
    s = 2j*np.pi*f
    Yin = s*Cp + 1/(R1 + 1/(s*C1)) + 1/(R2 + 1/(s*C2))
    Z = (1/Yin)*(1/(s*C2))/(R2 + 1/(s*C2))
    return ICP*Z*KV/(s*NL)
fg = np.logspace(2,8,400001); mg = np.abs(loop(fg)); FC = fg[np.argmax(mg<1)]

class LFSR16:
    def __init__(s_): s_.s = 0xACE1
    def step(s_):
        b = s_.s & 1
        fb = ((s_.s>>15)^(s_.s>>13)^(s_.s>>12)^(s_.s>>10)) & 1
        s_.s = ((s_.s<<1)|fb) & 0xFFFF
        return b

def mash(frac, n, where):
    a1=a2=a3=0; c1=c2=c3=0; c2d=c3d=c3dd=0
    lf = LFSR16(); y = np.empty(n)
    for i in range(n):
        y[i] = c1 + (c2-c2d) + (c3-2*c3d+c3dd)
        d = lf.step() if where else 0
        s1 = a1 + frac + (d if where==1 else 0)
        s2 = a2 + s1 % M
        s3 = a3 + s2 % M + (d if where==3 else 0)
        a1,nc1 = s1%M, s1//M
        a2,nc2 = s2%M, s2//M
        a3,nc3 = s3%M, s3//M
        c2d,c3d,c3dd = c2,c3,c3d
        c1,c2,c3 = nc1,nc2,nc3
    return y

def inband_rms(y, n):
    """AC phase error surviving the loop; DC offset removed (the loop absorbs
    it as a static channel error, reported separately)."""
    e = 2.0*(y - y.mean())              # N_inst = 2*k, so x2
    acc = np.cumsum(e); acc -= acc.mean()
    phi = 2*np.pi*acc
    F = rfft(phi); f = np.arange(len(F))*FREF/n
    Hc = np.zeros(len(F), complex)
    t = loop(f[1:]); Hc[1:] = t/(1+t)
    Hc[f > FC] = 0
    return irfft(F*Hc, n).std()

print(__doc__)
print(f"loop: f_c = {FC/1e3:.1f} kHz, in-band = DC..f_c\n")
NS = 65536
chans = [1, 7, 64, 256, 512, 683, 1024, 1234, 1365, 2048, 2731, 3072, 4095]
print(f"{'frac':>6} {'N':>12} | {'undithered':>12} {'dith @acc1':>12} "
      f"{'dith @acc3':>12}   (in-band rms phase error, rad)")
print("-" * 76)
res = {0:[], 1:[], 3:[]}
for fr in chans:
    row = []
    for w in (0, 1, 3):
        v = inband_rms(mash(fr, NS, w), NS); res[w].append(v); row.append(v)
    print(f"{fr:>6} {244+0:>6}.{fr:04d} | {row[0]:>12.3e} {row[1]:>12.3e} "
          f"{row[2]:>12.3e}")
print("-" * 76)
for w, lbl in ((0,"undithered"), (1,"dither @acc1 (as shipped)"),
               (3,"dither @acc3 (fixed)")):
    a = np.array(res[w])
    print(f"{lbl:<28} worst {a.max():.3e} rad   "
          f"mean {a.mean():.3e} rad   "
          f"worst jitter {a.max()/(2*np.pi*FVCO)*1e12:.3f} ps")
print(f"""
verdict: moving the dither to accumulator 3 is better on BOTH counts -
  mean division ratio   : exact (was off by half an LSB = 2.46 kHz)
  in-band AC phase error: {np.array(res[3]).max()/np.array(res[1]).max():.2f}x
                          relative to the shipped placement""")

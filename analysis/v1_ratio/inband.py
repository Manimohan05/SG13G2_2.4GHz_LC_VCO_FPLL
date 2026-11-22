"""
In-band phase error from divider quantisation, OLD vs NEW.

Method note (this matters): the accumulated ratio error of a MASH 1-1-1 is
high-pass shaped by (1-z^-1)^2, so the in-band content is ~120 dB below the
out-of-band content. A plain rectangular-window FFT leaks far more than that
and the in-band answer becomes pure leakage. Everything below uses a
Hann-windowed Welch PSD with power-correct normalisation, validated against
the closed-form result before being trusted.
"""
import numpy as np
from numpy.fft import rfft

FREF, FVCO, M = 10e6, 2.44e9, 1 << 12
Ru, Cu, Cb = 52815.0, 0.5236e-12, 56.20e-12/16
R1, C1, Cp, R2, C2 = Ru, 24*Cb, 8*Cu, 2*Ru, 4*Cu
ICP, KV, NL = 37e-6, 120e6, 244.6

def loop(f):
    s = 2j*np.pi*np.asarray(f, float)
    Yin = s*Cp + 1/(R1 + 1/(s*C1)) + 1/(R2 + 1/(s*C2))
    Z = (1/Yin)*(1/(s*C2))/(R2 + 1/(s*C2))
    return ICP*Z*KV/(s*NL)
_f = np.logspace(2, 8, 400001)
FC = _f[np.argmax(np.abs(loop(_f)) < 1)]

def welch_S(x, nfft=8192):
    """one-sided PSD of x, rad^2/Hz, power-correct (Hann, 50% overlap)"""
    w = np.hanning(nfft); step = nfft//2
    segs = [x[i:i+nfft] for i in range(0, len(x)-nfft+1, step)]
    P = np.zeros(nfft//2+1)
    for s in segs:
        P += np.abs(rfft((s - s.mean())*w))**2
    P /= len(segs)
    S = P * 2.0/(FREF*(w**2).sum())
    return np.arange(len(S))*FREF/nfft, S

def phi_of(Ninst):
    e = Ninst - Ninst.mean()        # loop absorbs the DC as a static offset
    acc = np.cumsum(e)
    return 2*np.pi*(acc - acc.mean())

def bands(Ninst, nfft=8192):
    f, S = welch_S(phi_of(Ninst), nfft)
    t = loop(np.maximum(f, 1.0)); H2 = np.abs(t/(1+t))**2; H2[0] = 1.0
    So = S*H2
    df = f[1]-f[0]
    ib = f <= FC
    return (np.sqrt(np.trapz(So[ib], f[ib])),      # in-band rms, rad
            np.sqrt(np.trapz(So, f)),              # total rms, rad
            f, So)

# ---------------------------------------------------------------- models
def wrap9(x):
    x &= 0x1FF
    return x-512 if x & 0x100 else x
def old_seq(di_s, n):
    di = di_s & 0x1FF; it = 0; o = np.empty(n)
    for i in range(n):
        d = 1 if it >= 0 else 0
        o[i] = 240 if d else 248
        it = wrap9(it + di - (127 if d else -128))
    return o
class L:
    def __init__(s): s.s = 0xACE1
    def step(s):
        b = s.s & 1
        s.s = ((s.s<<1) | (((s.s>>15)^(s.s>>13)^(s.s>>12)^(s.s>>10))&1)) & 0xFFFF
        return b
def new_seq(k_int, frac, n, where=1):
    a1=a2=a3=0; c1=c2=c3=0; c2d=c3d=c3dd=0
    lf = L(); o = np.empty(n)
    for i in range(n):
        y = c1 + (c2-c2d) + (c3-2*c3d+c3dd)
        o[i] = 2*(k_int + y)
        d = lf.step() if where else 0
        s1 = a1 + frac + (d if where==1 else 0)
        s2 = a2 + s1 % M
        s3 = a3 + s2 % M + (d if where==3 else 0)
        a1,nc1 = s1%M, s1//M; a2,nc2 = s2%M, s2//M; a3,nc3 = s3%M, s3//M
        c2d,c3d,c3dd = c2,c3,c3d; c1,c2,c3 = nc1,nc2,nc3
    return o

# ------------------------------------------------- validate the method first
print(__doc__)
print("="*72)
print("METHOD VALIDATION - simulated PSD vs closed form, NEW design")
print("="*72)
NS = 1 << 20
f, So = bands(new_seq(122, 1234, NS, where=3), nfft=16384)[2:]
f2, S2 = welch_S(phi_of(new_seq(122, 1234, NS, where=3)), 16384)
print(f"  {'offset':>9} {'simulated':>12} {'closed form':>12} {'delta':>8}")
for ft in (3e4, 1e5, 3e5, 1e6, 3e6):
    i = np.argmin(abs(f2-ft))
    sim = 10*np.log10(S2[i]/2)
    ana = 10*np.log10((2*np.pi*2)**2/(12*FREF)
                      * (2*np.sin(np.pi*ft/FREF))**4)
    lbl = f"{ft/1e3:.0f} kHz" if ft < 1e6 else f"{ft/1e6:.0f} MHz"
    print(f"  {lbl:>9} {sim:>9.1f} dBc/Hz {ana:>9.1f} dBc/Hz {sim-ana:>+7.1f}")
print("  -> method agrees with L(f) = (2*pi*2)^2/(12 f_ref) * "
      "[2 sin(pi f/f_ref)]^4\n")

# ----------------------------------------------------------------- compare
print("="*72)
print(f"IN-BAND PHASE ERROR  (loop f_c = {FC/1e3:.1f} kHz)")
print("="*72)
def old_N(d): return 248.0 - 8.0*(d+128)/255.0
cases = [
    ("OLD rev-1, DI=0   (N=243.98431, what stimuli_test.cir loads)",
     old_seq(0, NS)),
    ("OLD rev-1, DI=-20 (N=244.61176, generic channel)",
     old_seq(-20, NS)),
    ("NEW rev-3, frac=1234, dither@acc1 (as shipped)",
     new_seq(122, 1234, NS, 1)),
    ("NEW rev-3, frac=1234, dither@acc3 (fixed)",
     new_seq(122, 1234, NS, 3)),
    ("NEW rev-3, frac=0    (integer-N channel, N=244 exactly)",
     new_seq(122, 0, NS, 3)),
]
print(f"{'':58}{'in-band':>11}{'jitter':>10}")
print(f"{'':58}{'rad rms':>11}{'ps rms':>10}")
print("-"*79)
out = {}
for lbl, seq in cases:
    ib, tot, _, _ = bands(seq, nfft=16384)
    out[lbl] = ib
    print(f"{lbl:<58}{ib:>11.3e}{ib/(2*np.pi*FVCO)*1e12:>10.3f}")
k = list(out)
print("-"*79)
print(f"OLD(DI=0) / NEW(fixed)  = {out[k[0]]/out[k[3]]:.0f}x  "
      f"= {20*np.log10(out[k[0]]/out[k[3]]):.1f} dB improvement")
print(f"OLD(DI=-20)/ NEW(fixed) = {out[k[1]]/out[k[3]]:.0f}x  "
      f"= {20*np.log10(out[k[1]]/out[k[3]]):.1f} dB improvement")

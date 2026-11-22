"""
"Is the new one still delta-sigma?"  Yes - it is a THIRD-order one.

An accumulator with a carry-out IS a first-order digital delta-sigma modulator
in error-feedback form. Nothing else is needed:

    a[n] = a[n-1] + x - M*c[n]          (accumulator, c = carry 0/1)
    let e[n] = a[n]/M                   (normalised residue = quantiser error)
    =>  c[n] = x/M - (1 - z^-1) e[n]
              ^^^^   ^^^^^^^^^^^^^^
              signal  error, shaped by (1-z^-1)  -> 1st-order noise shaping

MASH 1-1-1 cascades three of these, feeding each stage the previous stage's
residue, and recombines the carries through (1-z^-1) differentiators:

    y = c1 + (1-z^-1) c2 + (1-z^-1)^2 c3
      = frac/M - (1-z^-1)^3 e3          -> 3rd-order noise shaping

OLD dsm_9bit.v is the textbook single-loop 1st-order form (explicit integrator,
+-full-scale feedback, 1-bit quantiser). Same family, one third the order.

This script measures the shaping slope of each, so the claim is not taken on
faith.
"""
import numpy as np
from numpy.fft import rfft

FREF, M = 10e6, 1 << 12

class L:
    def __init__(s): s.s = 0xACE1
    def step(s):
        b = s.s & 1
        s.s = ((s.s<<1)|(((s.s>>15)^(s.s>>13)^(s.s>>12)^(s.s>>10))&1)) & 0xFFFF
        return b

def mash_y(frac, n):
    """NEW: mash111.v, dither at accumulator 3 (as now fixed)"""
    a1=a2=a3=0;c1=c2=c3=0;c2d=c3d=c3dd=0;lf=L();y=np.empty(n)
    for i in range(n):
        y[i]=c1+(c2-c2d)+(c3-2*c3d+c3dd)
        d=lf.step()
        s1=a1+frac; s2=a2+s1%M; s3=a3+s2%M+d
        a1,nc1=s1%M,s1//M; a2,nc2=s2%M,s2//M; a3,nc3=s3%M,s3//M
        c2d,c3d,c3dd=c2,c3,c3d; c1,c2,c3=nc1,nc2,nc3
    return y

def wrap9(x):
    x &= 0x1FF
    return x-512 if x & 0x100 else x

def old_do(di_s, n, dith=True):
    """OLD: dsm_9bit.v. Dither added so a SLOPE is measurable at all - the
    undithered version is a pure limit cycle (discrete tones, no slope)."""
    di = di_s & 0x1FF; it = 0; lf = L(); o = np.empty(n)
    for i in range(n):
        d = 1 if it >= 0 else 0
        o[i] = d
        it = wrap9(it + di + (lf.step() if dith else 0) - (127 if d else -128))
    return o

def slope(x, flo, fhi, nfft=8192):
    w = np.hanning(nfft); step = nfft//2
    P = np.zeros(nfft//2+1); k = 0
    for i in range(0, len(x)-nfft+1, step):
        P += np.abs(rfft((x[i:i+nfft]-x[i:i+nfft].mean())*w))**2; k += 1
    S = P/k * 2.0/(FREF*(w**2).sum())
    f = np.arange(len(S))*FREF/nfft
    m = (f >= flo) & (f <= fhi) & (S > 0)
    p = np.polyfit(np.log10(f[m]), 10*np.log10(S[m]), 1)
    return p[0], f, S

N = 1 << 20
print(__doc__)
print("="*72)
print("MEASURED NOISE-SHAPING SLOPE   (fit over 30 kHz .. 1 MHz)")
print("="*72)
print(f"{'':44}{'dB/decade':>12}{'order':>8}")
print("-"*66)

sy, _, _ = slope(mash_y(1234, N), 3e4, 1e6)
print(f"{'NEW  modulator output y[n]':<44}{sy:>12.1f}{sy/20:>8.1f}")
yc = np.cumsum(mash_y(1234, N) - mash_y(1234, N).mean())
sp, _, _ = slope(yc, 3e4, 1e6)
print(f"{'NEW  after divider integration (phase)':<44}{sp:>12.1f}{sp/20:>8.1f}")
print()
so, _, _ = slope(old_do(-20, N), 3e4, 1e6)
print(f"{'OLD  modulator output DO[n]':<44}{so:>12.1f}{so/20:>8.1f}")
oc = np.cumsum(old_do(-20, N) - old_do(-20, N).mean())
sop, _, _ = slope(oc, 3e4, 1e6)
print(f"{'OLD  after divider integration (phase)':<44}{sop:>12.1f}{sop/20:>8.1f}")
print("-"*66)
print(f"""
Both are delta-sigma. The order is the difference:

   OLD   1st-order ->  20 dB/dec shaping, which the divider's integration
                       cancels exactly, leaving a FLAT phase-noise floor
   NEW   3rd-order ->  60 dB/dec shaping, leaving 40 dB/dec after the same
                       cancellation - noise pushed out where the filter kills it

That one cancelled order is the whole reason a 1st-order modulator is the wrong
choice in a fractional-N divider, and it is why rev-3 went to MASH 1-1-1.""")

"""
Reference spur from the settled portion of the closed-loop run.

VCTRL is sampled on ngspice's non-uniform timebase, so it is resampled onto a
uniform grid before the FFT. The spur follows from narrowband FM:

    spur(dBc) = 20*log10( K_VCO * V_peak / (2 * f_offset) )

with K_VCO = 120 MHz/V. The 10 MHz line is the reference spur; the lines
below it come from the fractional modulation of the divider.
"""
import sys, numpy as np
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
KV, FREF = 120e6, 10e6
RAW = sys.argv[1]; TSTART = float(sys.argv[2])*1e-6
n,d = read_raw(RAW); c={k:i for i,k in enumerate(n)}
t=d[:,0]; vc=d[:,c['v(xpll.vctrl)']]
m = t>=TSTART; t,vc = t[m], vc[m]
print(f"source  : {RAW}")
print(f"settled : {t[0]*1e6:.1f} .. {t[-1]*1e6:.1f} us  ({len(t):,} raw points)\n")

fs = 200e6                      # 20x the 10 MHz line, plenty
N  = int((t[-1]-t[0])*fs)
tu = t[0] + np.arange(N)/fs
vu = np.interp(tu, t, vc)
vu -= vu.mean()
w  = np.hanning(N); cg = w.sum()/N
V  = np.fft.rfft(vu*w)
f  = np.fft.rfftfreq(N, 1/fs)
amp= 2*np.abs(V)/(N*cg)         # peak amplitude per bin, volts
print(f"resampled: {N:,} points at {fs/1e6:.0f} MS/s, resolution {f[1]/1e3:.2f} kHz\n")

def spur_at(f0, halfwin=60e3):
    k=(f>f0-halfwin)&(f<f0+halfwin)
    if k.sum()==0: return None
    i=np.argmax(amp[k]); a=amp[k][i]; ff=f[k][i]
    return ff, a, 20*np.log10(KV*a/(2*ff))

print(f"  {'line':>12}{'V_peak':>13}{'spur':>12}")
print("  "+"-"*38)
for f0,lbl in ((FREF,"10 MHz REF"),(FREF/2,"5 MHz"),(FREF/4,"2.5 MHz")):
    r=spur_at(f0)
    if r: print(f"  {lbl:>12}{r[1]*1e6:>10.2f} uV{r[2]:>+9.1f} dBc")

# worst line anywhere below 20 MHz, excluding DC
k=(f>20e3)&(f<20e6)
i=np.argmax(amp[k]); fw, aw = f[k][i], amp[k][i]
print(f"\n  worst line below 20 MHz: {fw/1e3:.1f} kHz, {aw*1e6:.2f} uV peak"
      f"  -> {20*np.log10(KV*aw/(2*fw)):+.1f} dBc")
print(f"\n  paper / README baseline: -40.2 dBc")
np.save("analysis/pll/results/vctrl_spec.npy", np.vstack([f,amp]))

import numpy as np

d = np.loadtxt("cp_tran.txt")
t, vcp, vctrl, idd = d[:,0], d[:,1], d[:,3], d[:,5]

TREF = 100e-9
print(f"span {t[-1]*1e9:.1f} ns, {len(t)} samples")

# ---- settle: use the last 10 reference cycles ----
t0 = t[-1] - 10*TREF
m = t >= t0
ts, vs, vc = t[m], vctrl[m], vcp[m]

# drift of the control node = net charge per cycle / C_total
Ctot = None
# cap_cmim is ~1.5 fF/um^2 in sg13g2; take the real value from the sim instead:
#   dV/dt over a whole number of cycles gives net current directly
slope = np.polyfit(ts, vs, 1)[0]           # V/s
print(f"\nVCTRL mean {vs.mean()*1e3:.3f} mV, drift {slope:.4e} V/s")

# ---- ripple on VCTRL at the reference ----
# resample uniformly, one cycle grid, then FFT
NC = 32
ng = 4096*NC
tg = np.linspace(t0, t[-1], ng, endpoint=False)
vg = np.interp(tg, ts, vs)
vg = vg - np.polyval(np.polyfit(tg, vg, 1), tg)   # strip drift
W  = np.hanning(ng)
S  = np.fft.rfft(vg*W)/ (W.sum()/2)
f  = np.fft.rfftfreq(ng, tg[1]-tg[0])
k  = np.argmin(abs(f-1/TREF))
# Hann spreads energy over 3 bins - sum them
amp10 = np.sqrt(sum(abs(S[k+j])**2 for j in (-1,0,1)))
print(f"VCTRL p-p ripple        {np.ptp(vg)*1e6:.2f} uV")
print(f"VCTRL 10 MHz amplitude  {amp10*1e6:.3f} uV peak")
for h in (2,3,4):
    kk = np.argmin(abs(f-h/TREF))
    a  = np.sqrt(sum(abs(S[kk+j])**2 for j in (-1,0,1)))
    print(f"   harmonic {h} ({h*10} MHz)   {a*1e6:.3f} uV peak")

# ---- net charge per reference cycle, straight from the CP output node ----
# integrate the current the pump delivers into the filter: i = C1*dvnz/dt ...
# easier: the drift of VCTRL at DC is set by net charge into C1+C2
print(f"\nVCP  p-p excursion      {np.ptp(vc)*1e3:.3f} mV")
np.save("ripple.npy", np.array([amp10, slope]))

# ---- spur from narrowband FM ----
print("\n  spur = 20*log10(Kvco*Vpk/(2*fref))")
for kv in (100e6, 200e6, 300e6, 400e6):
    print(f"   Kvco {kv/1e6:5.0f} MHz/V -> {20*np.log10(kv*amp10/(2/TREF)):7.2f} dBc")

import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from asbuilt_channel import FREF, ICP, KVCO, filter_response, loop_fc_pm
from modulus import modulus
from predict import predict, loop_gain, BAND, FOUT_NOM

f, F = filter_response()
_, s1, _, _ = modulus("simulations/_pred_rev1_400u.raw")
_, s3, _, _ = modulus("simulations/_pred_rev3_400u.raw")

# ---- solve for the effective gain that puts f_c at 200 kHz -------------
def fc_of(icp_u, Fx=None):
    return loop_fc_pm(f, Fx if Fx is not None else F, icp_u * 1e-6)

lo, hi = 5.0, 600.0
for _ in range(60):
    mid = 0.5 * (lo + hi)
    if fc_of(mid)[0] < 200e3: lo = mid
    else: hi = mid
icp200 = 0.5 * (lo + hi)
fc, pm = fc_of(icp200)
print("  TARGET OPERATING POINT")
print("    effective detector gain : %.1f uA" % icp200)
print("    f_c / PM                : %.1f kHz / %.1f deg" % (fc / 1e3, pm))
print("    (nominal I_CP = %.2f uA; measured small-signal 286, asymptotic 49.2)"
      % (ICP * 1e6))
print()

print("  AT THAT FIXED OPERATING POINT")
print("    %-34s %10s" % ("divider", "TIE rms"))
for name, seq in (("revision 1 (ships)", s1), ("revision 3", s3)):
    r = predict(seq, f, F, icp=icp200 * 1e-6)
    print("    %-34s %7.2f ps" % (name, r["tie_rms"] * 1e12))
print()

# ---- levers that do NOT move f_c: extra pole, and a notch at 2 MHz -----
def with_pole(fp):
    return F / (1 + 1j * f / fp)

def with_notch(f0, Q):
    x = f / f0
    return F * (1 - x ** 2) / (1 - x ** 2 + 1j * x / Q)

print("  LEVERS THAT KEEP f_c = 200 kHz (gain re-solved for each)")
print("    %-30s %9s %7s %10s %9s" % ("filter change", "f_c", "PM", "TIE rms", "vs now"))
base = predict(s1, f, F, icp=icp200 * 1e-6)["tie_rms"] * 1e12
cases = [("none (as built)", F)]
for fp in (2e6, 4e6, 8e6):
    cases.append(("extra pole at %.0f MHz" % (fp / 1e6), with_pole(fp)))
for Q in (2.0, 5.0, 20.0):
    cases.append(("notch at 2 MHz, Q = %.0f" % Q, with_notch(2e6, Q)))
cases.append(("notch 2 MHz Q=5 + pole 8 MHz", with_notch(2e6, 5.0) / (1 + 1j * f / 8e6)))
for name, Fx in cases:
    lo, hi = 5.0, 900.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if loop_fc_pm(f, Fx, mid * 1e-6)[0] < 200e3: lo = mid
        else: hi = mid
    g = 0.5 * (lo + hi)
    fcx, pmx = loop_fc_pm(f, Fx, g * 1e-6)
    t = predict(s1, f, Fx, icp=g * 1e-6)["tie_rms"] * 1e12
    print("    %-30s %6.1f kHz %6.1f %7.2f ps %+8.1f dB"
          % (name, fcx / 1e3, pmx, t, 20 * np.log10(t / base)))
print()

# ---- what a 2x reference would give, at the same f_c -------------------
g2 = np.abs(loop_gain(np.array([2e6, 4e6]), 244.8, f, F, icp200 * 1e-6, KVCO))
print("  REFERENCE FREQUENCY")
print("    |N.T/(1+T)| at 2 MHz : %.4f      at 4 MHz : %.4f" % (g2[0], g2[1]))
print("    moving the tone 2 -> 4 MHz is worth %.1f dB of filtering"
      % (20 * np.log10(g2[0] / g2[1])))
print("    halving N (244.8 -> 122.4) is worth a further %.1f dB" % (20 * np.log10(2.0)))
print("    total if f_ref goes 10 -> 20 MHz : %.1f dB"
      % (20 * np.log10(g2[0] / g2[1]) + 20 * np.log10(2.0)))

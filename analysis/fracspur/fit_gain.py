import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from asbuilt_channel import FREF, ICP, KVCO, filter_response
from modulus import modulus
from predict import predict

rows = [l for l in open(os.path.join(HERE, "pfd_curve.csv"))
        if l.strip() and l[0] in "-0123456789"]
d = np.array([[float(x) for x in l.split(",")] for l in rows])
d = dict(dt_ps=d[:, 0], q_fC_per_cycle=d[:, 1])
dt, q = d["dt_ps"], d["q_fC_per_cycle"]

# lock point: where net charge is zero
i = int(np.argmin(np.abs(q)))
op = float(np.interp(0.0, q, dt))
print("  lock point (Q = 0)        : %+.1f ps" % op)
print("  nominal I_CP (DC switch)  : %.2f uA" % (ICP * 1e6))

sl = np.gradient(q, dt)          # fC/ps == uA/1e-6... 1 fC/ps = 1e-3 A
print("  small-signal gain at lock : %.1f uA  (%.2fx nominal)"
      % (np.interp(op, dt, sl) * 1e3, np.interp(op, dt, sl) * 1e3 / (ICP * 1e6)))
print("  asymptotic gain at +-3 ns : %.1f uA  (%.2fx nominal)"
      % (sl[-1] * 1e3, sl[-1] * 1e3 / (ICP * 1e6)))
print()

f, F = filter_response()
print("  %-6s %10s %10s %12s %12s" % ("rev", "pk-pk ps", "chord uA", "TIE pred", "TIE meas"))
meas = {"rev1": 15.43, "rev3": 120.51}
for raw, tag in [("simulations/_pred_rev1_400u.raw", "rev1"),
                 ("simulations/_pred_rev3_400u.raw", "rev3")]:
    _, s, tvco, _ = modulus(raw)
    e = np.cumsum(s - s.mean()) * tvco * 1e12        # ps, zero-mean
    lo, hi = op + e.min(), op + e.max()
    chord = (np.interp(hi, dt, q) - np.interp(lo, dt, q)) / (hi - lo) * 1e3
    r = predict(s, f, F, icp=chord * 1e-6)
    print("  %-6s %10.0f %10.1f %9.2f ps %9.2f ps"
          % (tag, hi - lo, chord, r["tie_rms"] * 1e12, meas[tag]))

print()
print("  I_CP needed to reproduce the measured TIE:")
for raw, tag in [("simulations/_pred_rev1_400u.raw", "rev1"),
                 ("simulations/_pred_rev3_400u.raw", "rev3")]:
    _, s, _, _ = modulus(raw)
    best, bi = None, None
    for icp_u in np.arange(30.0, 320.0, 2.0):
        t = predict(s, f, F, icp=icp_u * 1e-6)["tie_rms"] * 1e12
        if best is None or abs(t - meas[tag]) < abs(best - meas[tag]):
            best, bi = t, icp_u
    print("    %-6s needs %6.0f uA  -> TIE %7.2f ps (target %.2f)"
          % (tag, bi, best, meas[tag]))

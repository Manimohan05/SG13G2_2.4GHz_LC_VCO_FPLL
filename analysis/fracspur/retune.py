import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from asbuilt_channel import FREF, ICP, KVCO, filter_response, loop_fc_pm
from modulus import modulus
from predict import predict

f, F = filter_response()
_, s1, _, _ = modulus("simulations/_pred_rev1_400u.raw")
_, s3, _, _ = modulus("simulations/_pred_rev3_400u.raw")

print("  Effective detector gain fitted to the two closed-loop runs:")
print("    rev 1  ->  72 uA    rev 3  -> 318 uA   (ratio 4.4x)")
print()
print("  %-46s %9s %7s %11s" % ("case", "f_c", "PM", "TIE rms"))
print("  " + "-" * 78)
rows = [
    ("rev 1, as it ships (effective 72 uA)",            s1,  72.0),
    ("rev 3, as run (effective 318 uA)",                s3, 318.0),
    ("rev 3, loop re-tuned to rev 1's bandwidth",       s3,  72.0),
    ("rev 3, re-tuned and halved again",                s3,  36.0),
    ("rev 3, re-tuned and quartered",                   s3,  18.0),
    ("rev 1, for reference at 36 uA",                   s1,  36.0),
]
for name, seq, icp_u in rows:
    fc, pm = loop_fc_pm(f, F, icp_u * 1e-6)
    r = predict(seq, f, F, icp=icp_u * 1e-6)
    print("  %-46s %6.1f kHz %6.1f%s %8.2f ps"
          % (name, fc / 1e3, pm, chr(176), r["tie_rms"] * 1e12))
print()
print("  measured: rev 1 = 15.43 ps at f_c = 195.6 kHz / PM 59.3 deg")

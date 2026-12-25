#!/usr/bin/env python3
"""Predict a divider's closed-loop fractional performance from its REAL output.

Why this exists
---------------
Two oracles were available and both were bad. A closed-loop ngspice run is the
truth and costs seven hours. `isolate.py` costs seconds and missed revision 3 by
45 dB. This is the third: drive the COMPILED RTL open loop, measure the modulus
sequence it actually emits, and push that through the same validated loop
transfer `isolate.py` uses. Nothing about the modulator is re-implemented, so
there is nothing about it left to get wrong.

Where isolate.py's 45 dB went
-----------------------------
Two separate effects, and neither is a physics error in `spur()`:

1. **Resolution bandwidth, ~25 dB.** `spur()` takes the single worst FFT bin of
   a 65536-point sequence - a 152.6 Hz bin. `settled_tones.py` measures the
   closed-loop run in a 50 kHz bin. For a DISCRETE tone that makes no
   difference, which is why revision 1 agreed to 2.7 dB. For the dithered
   revision-3 FLOOR it is 10*log10(50e3/152.6) = 25.2 dB on its own.
2. **Dither shaping, the rest.** `isolate.py`'s `modulator()` shapes dither by
   (1-z^-1)^2, following the derivation in `mash111.v`'s header. That
   derivation is for `ORDER == 3`. The compiled object is `ORDER(2)`, where
   dither enters accumulator 2 and the network applies only (1-z^-1) - one
   order less suppression in band.

So the metric is reported two ways here. `tie_rms` is window-independent and is
the number to compare between configurations. The dBc figure is quoted at an
explicit, declared resolution bandwidth so it can be set beside a closed-loop
measurement made the same way.

    python3 analysis/fracspur/predict.py simulations/_pred_rev1_400u.raw

Run from the repository root, inside the container.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asbuilt_channel import FREF, ICP, KVCO, filter_response   # noqa: E402
from modulus import modulus                                     # noqa: E402

FOUT_NOM = 2.448e9
BAND = (20e3, 5.2e6)


def loop_gain(fb, navg, f, F, icp=ICP, kvco=KVCO):
    """|N.T/(1+T)|, the transfer from divider phase error to output phase."""
    T = icp * kvco * (np.interp(fb, f, F.real) + 1j * np.interp(fb, f, F.imag))
    T = T / (navg * 2j * np.pi * np.maximum(fb, 1.0))
    return navg * T / (1 + T)


def predict(seq, f, F, rbw=50e3, icp=ICP, kvco=KVCO):
    """Output excess phase from a modulus sequence sampled at the reference rate."""
    navg = seq.mean()
    tvco = 1.0 / (navg * FREF)
    dt = np.cumsum(seq - navg) * tvco
    dt = dt - dt.mean()
    ph = 2 * np.pi * dt * FREF                 # rad at the PFD
    n = len(ph)

    # --- band-limited rms, from a Welch PSD ---
    # A bare rfft over the whole record is WRONG here and the error is large.
    # The revision-1 sequence is exactly periodic with period 5, so it has no
    # content at all below 2 MHz - but 3597 samples is 5*719 + 2, so an
    # unwindowed transform leaks the 2 MHz line across the whole axis, and the
    # loop gain then multiplies that leakage by N = 244.8 where it is in band.
    # It put 81.5 % of the predicted power below 100 kHz and inflated TIE from
    # ~15 ps to 57 ps. Welch with a Hanning window and NOISE-power
    # normalisation (sum(w^2), not sum(w)/2) fixes it and is correct for a
    # floor and a tone alike.
    seg_p = min(n, 1 << int(np.floor(np.log2(max(64, n // 4)))))
    hop = seg_p // 2
    wp = np.hanning(seg_p)
    fb = np.fft.rfftfreq(seg_p, 1.0 / FREF)
    G2 = np.abs(loop_gain(fb, navg, f, F, icp, kvco)) ** 2
    psd = np.zeros(seg_p // 2 + 1)
    nseg_p = 0
    for i in range(0, n - seg_p + 1, hop):
        x = ph[i:i + seg_p]
        X = np.fft.rfft((x - x.mean()) * wp)
        psd += np.abs(X) ** 2
        nseg_p += 1
    psd *= 2.0 / (nseg_p * (wp ** 2).sum() * FREF)      # one-sided, V^2/Hz
    df = fb[1]
    band = (fb >= BAND[0]) & (fb <= BAND[1])
    phi_rms = float(np.sqrt(np.sum(psd[band] * G2[band]) * df))
    tie_rms = phi_rms / (2 * np.pi * FOUT_NOM)

    # --- declared-RBW path: segment so one bin is ~rbw wide, then peak-pick ---
    seg = max(8, int(round(FREF / rbw)))
    nseg = n // seg
    if nseg >= 1:
        w = np.hanning(seg)
        acc = np.zeros(seg // 2 + 1)
        for i in range(nseg):
            x = ph[i * seg:(i + 1) * seg]
            acc += np.abs(np.fft.rfft((x - x.mean()) * w) / (w.sum() / 2)) ** 2
        amp = np.sqrt(acc / nseg)
        fs = np.fft.rfftfreq(seg, 1.0 / FREF)
        o = amp * np.abs(loop_gain(fs, navg, f, F, icp, kvco))
        k = (fs >= BAND[0]) & (fs <= BAND[1])
        i = int(np.argmax(o[k]))
        worst_dbc = 20 * np.log10(o[k][i] / 2)
        worst_f = fs[k][i]
        actual_rbw = fs[1]
    else:
        worst_dbc, worst_f, actual_rbw = float("nan"), float("nan"), float("nan")

    return dict(navg=navg, phi_rms=phi_rms, tie_rms=tie_rms,
                worst_dbc=worst_dbc, worst_f=worst_f, rbw=actual_rbw,
                accum_rms=float(np.std(np.cumsum(seq - navg))))


def report(label, seq, f, F, **kw):
    r = predict(seq, f, F, **kw)
    print("  %-34s N=%.6f  TIE %8.2f ps   %+7.1f dBc @ %6.3f MHz  (RBW %.1f kHz)"
          % (label, r["navg"], r["tie_rms"] * 1e12, r["worst_dbc"],
             r["worst_f"] / 1e6, r["rbw"] / 1e3))
    return r


if __name__ == "__main__":
    f, F = filter_response()
    print("=" * 100)
    print("  CLOSED-LOOP PREDICTION FROM THE COMPILED RTL's OWN MODULUS SEQUENCE")
    print("  I_CP = %.2f uA, K_VCO = %.1f MHz/V, f_ref = %.0f MHz, band %.0f kHz - %.1f MHz"
          % (ICP * 1e6, KVCO / 1e6, FREF / 1e6, BAND[0] / 1e3, BAND[1] / 1e6))
    print("=" * 100)
    for raw in sys.argv[1:]:
        _, seq, _, _ = modulus(raw)
        report(os.path.basename(raw).replace(".raw", ""), seq, f, F)

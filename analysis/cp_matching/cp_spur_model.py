"""Behavioural model: charge-pump mismatch -> reference spur.

Builds the charge-pump output current waveform over one reference period under
the lock condition (net charge per cycle = 0), takes its Fourier component at
f_ref, pushes that through the loop-filter transimpedance to V_CTRL, and
converts the resulting ripple into an FM sideband level in dBc.

Inputs that are measured, not assumed:
  I_up(V_CP), I_dn(V_CP)   ngspice DC sweep   -> cp_up.txt / cp_dn.txt
  t_reset(UP), t_reset(DN) ngspice transient  -> pfd_ton.spice

    python cp_spur_model.py
    python cp_spur_model.py --vctrl 0.6 --budget -60
"""
from __future__ import annotations

import argparse
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- design constants ------------------------------------------------------
F_REF = 10e6
N_DIV = 244.0
KVCO = 120.42e6            # Hz/V
R1 = R2 = 259.4 * (407.2 / 2.0)        # rppd, 203.6 squares
C1 = 48.34 ** 2 * 16 * 1.5e-15         # cap_cmim at 1.5 fF/um^2
C2 = 18.63 ** 2 * 4 * 1.5e-15

# measured PFD reset-path widths at zero phase error
T_RUP = 348.4e-12
T_RDN = 331.0e-12


def z_ctrl(f):
    """Transimpedance from charge-pump current to V_CTRL [ohm]."""
    s = 2j * np.pi * np.asarray(f, float)
    zin = ((R1 + 1 / (s * C1)) * (R2 + 1 / (s * C2))
           / ((R1 + 1 / (s * C1)) + (R2 + 1 / (s * C2))))
    div = (1 / (s * C2)) / (R2 + 1 / (s * C2))     # V_CTRL sits on the C2 node
    return zin * div


def lock_waveform(iup, idn, t_rup=T_RUP, t_rdn=T_RDN, n=200_000):
    """Current waveform over one reference period in the locked state.

    The loop settles to whatever static phase offset makes the net charge per
    cycle zero; that offset is solved for here rather than assumed.
    """
    # UP leads by dt  ->  UP high [0, dt+t_rup], DN high [dt, dt+t_rdn]
    dt = (idn * t_rdn) / iup - t_rup
    lead_up = dt >= 0
    if not lead_up:                      # DN leads instead
        dt = (iup * t_rup) / idn - t_rdn
    T = 1.0 / F_REF
    t = np.linspace(0, T, n, endpoint=False)
    i = np.zeros_like(t)
    if lead_up:
        up = (t >= 0) & (t < dt + t_rup)
        dn = (t >= dt) & (t < dt + t_rdn)
    else:
        dn = (t >= 0) & (t < dt + t_rdn)
        up = (t >= dt) & (t < dt + t_rup)
    i[up] += iup
    i[dn] -= idn
    return t, i, dt, lead_up


def spur_dbc(iup, idn, **kw):
    """Reference spur level in dBc, plus the intermediate quantities."""
    t, i, dt, lead_up = lock_waveform(iup, idn, **kw)
    n = len(t)
    spec = np.fft.rfft(i) / n
    k = int(round(1.0))                      # f_ref is bin 1 of a one-period FFT
    i1 = 2 * abs(spec[k])                    # peak amplitude of the f_ref tone
    vrip = i1 * abs(z_ctrl(F_REF))           # peak ripple on V_CTRL
    dfpk = KVCO * vrip                       # peak frequency deviation
    spur = 20 * np.log10(dfpk / (2 * F_REF))
    return dict(spur=spur, i1=i1, vrip=vrip, dfpk=dfpk, dt=dt,
                lead="UP" if lead_up else "DN",
                qnet=np.trapz(i, t))


def load_sweep():
    up = np.loadtxt(os.path.join(HERE, "cp_up.txt"))
    dn = np.loadtxt(os.path.join(HERE, "cp_dn.txt"))
    return up[:, 0], up[:, 1], -dn[:, 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vctrl", type=float, default=0.6)
    ap.add_argument("--budget", type=float, default=-60.0)
    a = ap.parse_args()

    v, iup, idn = load_sweep()
    print(f"loop filter: R={R1/1e3:.1f}k  C1={C1*1e12:.1f}p  C2={C2*1e12:.2f}p")
    print(f"|Z_ctrl| at {F_REF/1e6:.0f} MHz = {abs(z_ctrl(F_REF)):.1f} ohm")
    print(f"PFD reset widths: UP {T_RUP*1e12:.1f} ps, DN {T_RDN*1e12:.1f} ps\n")

    print("  V_CP    I_up     I_dn    dI/I     phase off   predicted spur")
    print("   (V)    (uA)     (uA)     (%)        (ps)         (dBc)")
    for tv in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        j = int(np.argmin(abs(v - tv)))
        r = spur_dbc(iup[j], idn[j])
        mm = (iup[j] - idn[j]) / ((iup[j] + idn[j]) / 2) * 100
        print(f"  {v[j]:4.2f} {iup[j]*1e6:8.2f} {idn[j]*1e6:8.2f} {mm:7.2f} "
              f"{r['dt']*1e12:11.2f}  ({r['lead']} leads) {r['spur']:8.1f}")

    j = int(np.argmin(abs(v - a.vctrl)))
    r = spur_dbc(iup[j], idn[j])
    print(f"\nat V_CTRL = {v[j]:.2f} V")
    print(f"  I_cp            = {(iup[j]+idn[j])/2*1e6:.2f} uA")
    print(f"  mismatch        = {(iup[j]-idn[j])/((iup[j]+idn[j])/2)*100:.2f} %")
    print(f"  f_ref tone      = {r['i1']*1e9:.3f} nA")
    print(f"  V_CTRL ripple   = {r['vrip']*1e6:.3f} uV peak")
    print(f"  freq deviation  = {r['dfpk']/1e3:.3f} kHz peak")
    print(f"  reference spur  = {r['spur']:.1f} dBc")

    # what mismatch would the budget allow, holding everything else fixed?
    lo, hi = 0.0, 0.5
    base = (iup[j] + idn[j]) / 2
    for _ in range(60):
        mid = (lo + hi) / 2
        s = spur_dbc(base * (1 + mid / 2), base * (1 - mid / 2))["spur"]
        if s > a.budget:
            hi = mid
        else:
            lo = mid
    print(f"\n  to reach {a.budget:.0f} dBc the up/down mismatch must be "
          f"below {lo*100:.2f} %  (currently "
          f"{abs((iup[j]-idn[j])/base)*100:.2f} %)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Parametrised analytic model of the fifth-order LOOP_FILTER.

Topology, read off the subckt in simulations/LC_VCO_FPLL_tb.spice:

    IN  --+-- Ccp --GND
          |
          +-- R1 -- C1 --GND          (the stabilising zero)
          |
          +-- R2 --+-- net2 --+-- R5 --+-- OUT
                   |                   |
                  C2                  C3
                   |                   |
                  GND                 GND

F(s) = V_OUT / I_IN, the transimpedance the loop gain uses.

Validated against the ngspice sweep of the real netlist in main(); the model is
only used where ngspice cannot go, i.e. varying the component values.
"""
import numpy as np

# PDK unit values, from the geometries in the netlist.
CMIM_SMALL = 0.5235e-12       # one 18.63 x 18.63 um cap_cmim
CMIM_LARGE = 3.5125e-12       # one 48.34 x 48.34 um cap_cmim
RPPD_PER_UM = 129.65          # ohm/um for a 2 um wide rppd

AS_BUILT = dict(ccp=4 * CMIM_SMALL,                 # 2.094 pF
                r1=373.9 * RPPD_PER_UM,             # 48.49 kohm
                c1=48 * CMIM_LARGE,                 # 168.6 pF
                r2=367.0 * RPPD_PER_UM,             # 47.58 kohm
                c2=2 * CMIM_SMALL,                  # 1.047 pF
                r5=1034.3 * RPPD_PER_UM,            # 134.1 kohm
                c3=1 * CMIM_SMALL)                   # 0.524 pF


def response(f, p):
    """F(f) = V_OUT/I_IN for component dict p, on frequency grid f."""
    s = 2j * np.pi * f
    # Ladder seen looking right from net2: R5 in series with C3 to ground.
    z_c3 = 1.0 / (s * p["c3"])
    z_right = p["r5"] + z_c3                    # load on net2
    z_c2 = 1.0 / (s * p["c2"])
    z_net2 = z_c2 * z_right / (z_c2 + z_right)  # net2 to ground
    z_branch2 = p["r2"] + z_net2                # IN to ground via R2
    z_ccp = 1.0 / (s * p["ccp"])
    z_zero = p["r1"] + 1.0 / (s * p["c1"])      # IN to ground via R1+C1
    # Parallel of the three branches hanging off IN
    y_in = 1.0 / z_ccp + 1.0 / z_zero + 1.0 / z_branch2
    v_in = 1.0 / y_in                           # V_IN per unit injected current
    # Divide down IN -> net2 -> OUT
    v_net2 = v_in * z_net2 / z_branch2
    v_out = v_net2 * z_c3 / z_right
    return v_out


def main():
    import os, sys
    HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
    from asbuilt_channel import filter_response
    f, F = filter_response()
    M = response(f, AS_BUILT)
    print("  Model vs ngspice sweep of the real netlist, as-built values")
    print("  %-12s %14s %14s %10s" % ("frequency", "ngspice |F|", "model |F|", "error"))
    for ft in (1e3, 10e3, 100e3, 200e3, 1e6, 2e6, 4e6, 10e6, 50e6):
        i = int(np.argmin(np.abs(f - ft)))
        a, b = abs(F[i]), abs(M[i])
        print("  %-12s %12.1f O %12.1f O %8.2f %%"
              % ("%g Hz" % f[i], a, b, 100 * (b - a) / a))
    err = np.abs(np.abs(M) - np.abs(F)) / np.abs(F)
    k = f < 20e6
    print()
    print("  worst relative error below 20 MHz: %.2f %%" % (100 * err[k].max()))


if __name__ == "__main__":
    main()

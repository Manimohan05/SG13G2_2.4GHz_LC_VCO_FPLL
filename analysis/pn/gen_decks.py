"""
Generate the phase-noise study decks.

(1) tank Q   - three variants, to split inductor loss from capacitor loss
(2) tail sweep - LC_VCO core at several tail currents, measuring swing and
                 supply current.  In the current-limited regime
                     L(df) ~ 1/(I^2 Q^3 L_tank)   and   P_sig = Vpk^2/(2 Rp)
                 so the measured swing gives the phase-noise gain directly:
                     dL = -20*log10(Vpk_new / Vpk_ref)
                 The sweep also shows where the swing stops growing, which is
                 the point past which extra current buys nothing.
"""
import io, os
os.makedirs("analysis/pn", exist_ok=True)
HDR = """.include 4nH_INDUCTOR.spice
.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerRES.lib res_typ
.lib cornerCAP.lib cap_typ
"""

# ---------------------------------------------------------------- tank Q
TANKS = {
 "full":   """x1  OUTn OUTp 4nH_INDUCTOR
XC1 OUTn OUTp SUB! cap_rfcmim w=21.9e-6 l=21.9e-6 wfeed=10.0e-6 m=1
XC3 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7
XC2 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7""",
 "novar":  """x1  OUTn OUTp 4nH_INDUCTOR
XC1 OUTn OUTp SUB! cap_rfcmim w=21.9e-6 l=21.9e-6 wfeed=10.0e-6 m=1
Cmake OUTn OUTp 0.70p""",
 "ideal":  """x1  OUTn OUTp 4nH_INDUCTOR
Cid OUTn OUTp 1.064p""",
}
for name, body in TANKS.items():
    io.open(f"analysis/pn/tankq_{name}.spice","w",newline="\n").write(
f"""* tank Q, variant: {name}
{HDR}Vsub  sub! 0 0
VCTRL VCTRL 0 0.6
Iac   OUTn OUTp AC 1
{body}
.control
  ac lin 40001 1.0e9 4.0e9
  let zmag = abs(v(OUTp)-v(OUTn))
  wrdata tankq_{name}.txt zmag
.endc
.end
""")
    print(f"  wrote analysis/pn/tankq_{name}.spice")

# ------------------------------------------------------------- tail sweep
CORE = """x1 OUTn OUTp 4nH_INDUCTOR
XM5 Vx Vgs GND SUB! sg13_lv_nmos  w={w5} l=1u    ng={n5}
XM4 OUTp OUTn VDD NW sg13_lv_pmos w=36u   l=0.13u ng=5
XM3 OUTn OUTp VDD NW sg13_lv_pmos w=36u   l=0.13u ng=5
XM2 OUTp OUTn Vx SUB! sg13_lv_nmos w=21.99u l=0.13u ng=3
XM1 OUTn OUTp Vx SUB! sg13_lv_nmos w=21.99u l=0.13u ng=3
XM6 Vgs Vgs GND SUB! sg13_lv_nmos w=64u   l=1u    ng=8
XC1 OUTn OUTp SUB! cap_rfcmim w=21.9e-6 l=21.9e-6 wfeed=10.0e-6 m=1
XC3 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7
XC2 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7
XM7 Vgs VBGR VDD NWa sg13_lv_pmos w=38u l=1u ng=5"""

for tag, mult in (("1p0",1),("1p5",1.5),("2p0",2),("3p0",3),("4p0",4)):
    n5 = int(round(48*mult)); w5 = f"{8.0*n5:.0f}u"     # 8 um per finger, unchanged
    io.open(f"analysis/pn/tail_{tag}.spice","w",newline="\n").write(
f"""* LC-VCO core, tail current x{mult} (MM5 = {w5}/{n5} fingers)
{HDR}Vsub  sub!  0 0
VNW   NW    0 1.2
VNWa  NWa   0 1.2
VDDs  VDD   0 1.2
VBG   VBGR  0 0.6
VC    VCTRL 0 0.6
{CORE.format(w5=w5,n5=n5)}
.ic v(OUTp)=0.9 v(OUTn)=0.7
.options reltol=1e-4 abstol=1e-13 vntol=1e-7 method=gear
.control
  tran 2p 60n uic
  meas tran vpp_p  pp  v(OUTp) from=40n to=60n
  meas tran vpp_n  pp  v(OUTn) from=40n to=60n
  meas tran idd    avg i(VDDs) from=40n to=60n
  meas tran vx_avg avg v(Vx)   from=40n to=60n
  print vpp_p vpp_n idd vx_avg
.endc
.end
""")
    print(f"  wrote analysis/pn/tail_{tag}.spice   (MM5 {w5}/{n5})")

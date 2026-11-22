import io
HDR=""".include 4nH_INDUCTOR.spice
.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerRES.lib res_typ
.lib cornerCAP.lib cap_typ
"""
cases={
 "rfonly":"XC1 OUTn OUTp SUB! cap_rfcmim w=21.9e-6 l=21.9e-6 wfeed=10.0e-6 m=1",
 "varonly":"""XC3 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7
XC2 OUTp VCTRL OUTn sub! sg13_hv_svaricap w=9.74u l=0.8u Nx=7""",
}
for tag,body in cases.items():
    for vc in ("0.0","0.6","1.2"):
        io.open(f"analysis/pn/cs_{tag}_{vc.replace('.','p')}.spice","w",newline="\n").write(
f"""* capacitance split: {tag} at VCTRL={vc}
{HDR}Vsub sub! 0 0
VCTRL VCTRL 0 {vc}
Iac OUTn OUTp AC 1
x1 OUTn OUTp 4nH_INDUCTOR
{body}
.control
  ac lin 60001 1.0e9 6.0e9
  let zmag = abs(v(OUTp)-v(OUTn))
  wrdata cs_{tag}_{vc.replace('.','p')}.txt zmag
.endc
.end
""")
print("decks written")

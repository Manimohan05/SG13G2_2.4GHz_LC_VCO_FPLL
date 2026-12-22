v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
L 4 1600 -690 1750 -690 {}
L 4 1750 -750 1750 -690 {}
L 4 1180 -890 1380 -890 {}
L 4 620 -360 820 -360 {}
L 4 820 -360 820 -300 {}
B 2 1580 -180 2380 220 {flags=graph
y1=-0.1
y2=1.4
ypos1=-0.1
ypos2=1.4
divy=5
subdivy=1
unity=1
x1=0
x2=6e-06
divx=5
subdivx=1
xlabmag=1.0
ylabmag=1.0
dataset=-1
unitx=1
logx=0
logy=0
autoload=1
color="7 12 21 11"
node="up
dn
vcp
ctrl"
hilight_wave=-1
rawfile=$netlist_dir/CP_tran.raw}
B 2 2380 -980 3180 -580 {flags=graph
y1=0
y2=1.4
ypos1=0
ypos2=1.4
divy=5
subdivy=1
unity=1
x1=0
x2=6e-06
divx=5
subdivx=1
xlabmag=1.0
ylabmag=1.0
dataset=-1
unitx=1
logx=0
logy=0
autoload=1
color="7"
node="ctrl"
hilight_wave=-1
rawfile=$netlist_dir/CP_tran.raw}
B 2 2380 -180 3180 220 {flags=graph
y1=-4e-05
y2=6e-05
ypos1=-4e-05
ypos2=6e-05
divy=5
subdivy=1
unity=1
x1=0
x2=6e-06
divx=5
subdivx=1
xlabmag=1.0
ylabmag=1.0
dataset=-1
unitx=1
logx=0
logy=0
autoload=1
color="7"
node="i(vloop)"
hilight_wave=-1
rawfile=$netlist_dir/CP_tran.raw}
B 2 2380 -580 3180 -180 {flags=graph
y1=0.2
y2=0.9
ypos1=0.2
ypos2=0.9
divy=5
subdivy=1
unity=1
x1=0
x2=6e-06
divx=5
subdivx=1
xlabmag=1.0
ylabmag=1.0
dataset=-1
unitx=1
logx=0
logy=0
autoload=1
color="7 12"
node="vbp
vbn"
hilight_wave=-1
rawfile=$netlist_dir/CP_tran.raw}
P 4 5 1600 -750 2040 -750 2040 -300 1600 -300 1600 -750 {}
P 4 5 1180 -950 1380 -950 1380 -300 1180 -300 1180 -950 {}
P 4 5 620 -890 1100 -890 1100 -300 620 -300 620 -890 {}
T {Bias Generator} 640 -340 0 0 0.4 0.4 {}
T {Charge Pump} 1210 -930 0 0 0.4 0.4 {}
T {Loop Filter} 1620 -730 0 0 0.4 0.4 {}
N 960 -370 960 -350 {lab=GND}
N 960 -730 960 -690 {lab=#net1}
N 1000 -520 1040 -520 {lab=Vbn}
N 1140 -420 1230 -420 {lab=DN}
N 1270 -520 1330 -520 {lab=GND}
N 1270 -810 1270 -790 {lab=VDD}
N 1140 -760 1230 -760 {lab=UP}
N 1270 -660 1330 -660 {lab=VDD}
N 740 -730 740 -690 {lab=#net2}
N 1940 -460 1940 -350 {lab=GND}
N 1000 -420 1040 -420 {lab=VDD}
N 1000 -660 1230 -660 {lab=Vbp}
N 780 -660 820 -660 {lab=Vbp}
N 960 -590 960 -550 {lab=Vbn}
N 1760 -590 1760 -550 {lab=#net3}
N 1760 -490 1760 -450 {lab=#net4}
N 1760 -390 1760 -350 {lab=GND}
N 1760 -590 1820 -590 {lab=#net3}
N 1940 -590 1940 -520 {lab=CTRL}
N 1880 -590 1940 -590 {lab=CTRL}
N 1940 -590 2100 -590 {lab=CTRL}
N 1270 -760 1330 -760 {lab=VDD}
N 1330 -810 1330 -760 {lab=VDD}
N 1270 -810 1330 -810 {lab=VDD}
N 1270 -830 1270 -810 {lab=VDD}
N 1270 -730 1270 -690 {lab=#net5}
N 1270 -490 1270 -450 {lab=#net6}
N 1270 -370 1270 -350 {lab=GND}
N 1330 -760 1330 -660 {lab=VDD}
N 1270 -370 1330 -370 {lab=GND}
N 1330 -420 1330 -370 {lab=GND}
N 1270 -420 1330 -420 {lab=GND}
N 1270 -390 1270 -370 {lab=GND}
N 1330 -520 1330 -420 {lab=GND}
N 1270 -590 1270 -550 {lab=VCP}
N 1140 -420 1140 -360 {lab=DN}
N 1140 -820 1140 -760 {lab=UP}
N 1040 -450 1040 -420 {lab=VDD}
N 900 -520 960 -520 {lab=GND}
N 900 -370 960 -370 {lab=GND}
N 900 -420 900 -370 {lab=GND}
N 900 -420 960 -420 {lab=GND}
N 900 -520 900 -420 {lab=GND}
N 960 -390 960 -370 {lab=GND}
N 1040 -590 1040 -520 {lab=Vbn}
N 960 -590 1040 -590 {lab=Vbn}
N 1000 -760 1040 -760 {lab=GND}
N 1040 -760 1040 -730 {lab=GND}
N 900 -760 960 -760 {lab=VDD}
N 900 -810 900 -760 {lab=VDD}
N 900 -810 960 -810 {lab=VDD}
N 900 -760 900 -660 {lab=VDD}
N 900 -660 960 -660 {lab=VDD}
N 960 -810 960 -790 {lab=VDD}
N 960 -830 960 -810 {lab=VDD}
N 960 -630 960 -590 {lab=Vbn}
N 1040 -520 1230 -520 {lab=Vbn}
N 1610 -880 1670 -880 {lab=VDD}
N 1610 -900 1610 -880 {lab=VDD}
N 1610 -840 1670 -840 {lab=GND}
N 1610 -840 1610 -820 {lab=GND}
N 820 -660 820 -590 {lab=Vbp}
N 740 -590 820 -590 {lab=Vbp}
N 740 -630 740 -590 {lab=Vbp}
N 960 -490 960 -450 {lab=#net7}
N 780 -760 820 -760 {lab=GND}
N 820 -760 820 -730 {lab=GND}
N 740 -810 740 -790 {lab=VDD}
N 680 -760 740 -760 {lab=VDD}
N 680 -810 680 -760 {lab=VDD}
N 680 -810 740 -810 {lab=VDD}
N 680 -760 680 -660 {lab=VDD}
N 680 -660 740 -660 {lab=VDD}
N 740 -830 740 -810 {lab=VDD}
N 1790 -900 1790 -880 {lab=VDD}
N 1790 -820 1790 -800 {lab=GND}
N 1900 -820 1900 -800 {lab=GND}
N 1710 -590 1760 -590 {lab=#net3}
N 1270 -590 1650 -590 {lab=VCP}
N 1270 -630 1270 -590 {lab=VCP}
N 2210 -940 2210 -910 {lab=UP}
N 1900 -910 1900 -880 {lab=DN}
N 740 -470 740 -450 {lab=GND}
N 740 -470 800 -470 {lab=GND}
N 800 -520 800 -470 {lab=GND}
N 740 -520 800 -520 {lab=GND}
N 740 -490 740 -470 {lab=GND}
N 740 -590 740 -550 {lab=Vbp}
N 560 -520 560 -490 {lab=#net8}
N 560 -430 560 -400 {lab=GND}
N 560 -520 700 -520 {lab=#net8}
N 2210 -850 2210 -800 {lab=GND}
C {opin.sym} 2100 -590 0 0 {name=p4 lab=CTRL}
C {ipin.sym} 1140 -820 1 0 {name=p12 lab=UP
}
C {ipin.sym} 1670 -880 2 0 {name=p1 lab=VDD}
C {ipin.sym} 1140 -360 3 0 {name=p20 lab=DN
}
C {sg13g2_pr/sg13_lv_nmos.sym} 980 -520 0 1 {name=M2
l=2u
w=W_NB
ng=n_NB
m=1
nrd="expr('0.29 / @W ')" nrs="expr('0.29 / @W ')"
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 760 -760 0 1 {name=M8
l=2u
w=W_PS
ng=n_PS
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1140 -520 1 1 {name=p11 sig_type=std_logic lab=Vbn}
C {ipin.sym} 1670 -840 0 1 {name=p3 lab=GND}
C {gnd.sym} 1940 -350 0 0 {name=l2 lab=GND}
C {gnd.sym} 1270 -350 0 0 {name=l3 lab=GND}
C {gnd.sym} 960 -350 0 0 {name=l5 lab=GND}
C {vdd.sym} 740 -830 0 0 {name=l12 lab=VDD}
C {vdd.sym} 960 -830 0 0 {name=l6 lab=VDD}
C {vdd.sym} 1270 -830 0 0 {name=l7 lab=VDD}
C {gnd.sym} 1760 -350 0 0 {name=l4 lab=GND}
C {lab_pin.sym} 1560 -590 3 1 {name=p6 sig_type=std_logic lab=VCP}
C {lab_pin.sym} 1140 -660 1 0 {name=p16 sig_type=std_logic lab=Vbp}
C {sg13g2_pr/sg13_lv_pmos.sym} 760 -660 0 1 {name=M11
l=2u
w=W_PB
ng=n_PB
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 980 -660 0 1 {name=M3
l=2u
w=W_PB
ng=n_PB
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 980 -760 0 1 {name=M4
l=2u
w=W_PS
ng=n_PS
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 1250 -760 0 0 {name=M7
l=2u
w=W_PS
ng=n_PS
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 1250 -660 0 0 {name=M9
l=2u
w=W_PO
ng=n_PO
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 980 -420 0 1 {name=M10
l=2u
w=W_NS
ng=n_NS
m=1
nrd="expr('0.29 / @W ')" nrs="expr('0.29 / @W ')"
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 1250 -420 0 0 {name=M1
l=2u
w=W_NS
ng=n_NS
m=1
nrd="expr('0.29 / @W ')" nrs="expr('0.29 / @W ')"
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 1250 -520 0 0 {name=M5
l=2u
w=W_NO
ng=n_NO
m=1
nrd="expr('0.29 / @W ')" nrs="expr('0.29 / @W ')"
model=sg13_lv_nmos
spiceprefix=X
}
C {vdd.sym} 1040 -450 0 0 {name=l10 lab=VDD}
C {gnd.sym} 1040 -730 0 0 {name=l11 lab=GND}
C {gnd.sym} 1610 -820 0 0 {name=l13 lab=GND}
C {vdd.sym} 1610 -900 0 0 {name=l14 lab=VDD}
C {gnd.sym} 820 -730 0 0 {name=l15 lab=GND}
C {vsource.sym} 1790 -850 0 0 {name=V1 value=1.2 savecurrent=false}
C {vdd.sym} 1790 -900 0 0 {name=l1 lab=VDD}
C {gnd.sym} 1790 -800 0 0 {name=l8 lab=GND}
C {simulator_commands.sym} 2220 -430 0 0 {name=OP only_toplevel=true 
value="
.include tb_CP.save
.param temp=27
.option method=gear rshunt=1.0e12
.control
save all 
op
write tb_CP.raw
.endc
"
}
C {launcher.sym} 2150 -720 0 0 {name=h1
descr="OP annotate" 
tclcommand="xschem annotate_op"
}
C {simulator_commands.sym} 2070 -430 0 0 {name=MODEL only_toplevel=true
format="tcleval( @value )"
value="
.lib cornerMOSlv.lib mos_tt
.lib cornerMOShv.lib mos_tt
.lib cornerRES.lib res_typ
.lib cornerCAP.lib cap_typ
"}
C {vsource.sym} 1900 -850 0 0 {name=V2 value="PULSE(0 1.2 3.1u 1n 1n 49n 100n 29)" savecurrent=false}
C {gnd.sym} 1900 -800 0 0 {name=l16 lab=GND}
C {lab_pin.sym} 1900 -910 3 1 {name=p7 sig_type=std_logic lab=DN}
C {simulator_commands.sym} 2220 -620 0 0 {name=TRAN only_toplevel=true 
value="
.param temp = 27
.options method=gear rshunt=1.0e12

.control

* Save required signals
save v(UP) v(DN) v(VCP) v(CTRL)

* Long transient simulation
tran 1n 6u

* Save raw waveform
write CP_tran.raw

* Plot transient waveform
plot v(UP) v(DN) v(VCP) v(CTRL)
plot v(CTRL)
plot i(Vloop)
plot v(vbp) v(vbn)

.endc
"
}
C {ammeter.sym} 1680 -590 3 0 {name=Vloop savecurrent=true spice_ignore=0}
C {vsource.sym} 2210 -880 0 1 {name=V3 value="PULSE(1.2 0 20n 1n 1n 49n 100n 29)" savecurrent=false}
C {gnd.sym} 2210 -800 0 1 {name=l19 lab=GND}
C {lab_pin.sym} 2210 -940 1 0 {name=p8 sig_type=std_logic lab=UP}
C {sg13g2_pr/annotate_fet_params.sym} 1420 -920 0 0 {name=annot1 ref=M4}
C {sg13g2_pr/annotate_fet_params.sym} 1420 -750 0 0 {name=annot2 ref=M3}
C {sg13g2_pr/annotate_fet_params.sym} 1420 -550 0 0 {name=annot3 ref=M2}
C {sg13g2_pr/annotate_fet_params.sym} 1420 -380 0 0 {name=annot4 ref=M10}
C {gnd.sym} 740 -450 0 1 {name=l17 lab=GND}
C {sg13g2_pr/sg13_lv_nmos.sym} 720 -520 0 0 {name=M6
l=2u
w=3.9u
ng=1
m=1
nrd="expr('0.29 / @W ')" nrs="expr('0.29 / @W ')"
model=sg13_lv_nmos
spiceprefix=X
}
C {vsource.sym} 560 -460 0 1 {name=VBGR value=0.6 savecurrent=false}
C {gnd.sym} 560 -400 0 0 {name=l20 lab=GND}
C {lab_pin.sym} 820 -590 2 0 {name=p2 sig_type=std_logic lab=Vbp}
C {sg13g2_pr/rppd.sym} 1850 -590 1 1 {name=R2
w=2e-6
l=814.4e-6
model=rppd
body=sub!
spiceprefix=X
b=0
m=1
}
C {sg13g2_pr/cap_cmim.sym} 1940 -490 0 1 {name=C2
model=cap_cmim
w=18.63e-6
l=18.63e-6
m=4
spiceprefix=X}
N 1710 -590 1710 -520 {lab=#net3}
N 1710 -460 1710 -430 {lab=GND}
C {gnd.sym} 1710 -430 0 0 {name=lcp lab=GND}
C {sg13g2_pr/cap_cmim.sym} 1710 -490 0 0 {name=CP
model=cap_cmim
w=18.63e-6
l=18.63e-6
m=8
spiceprefix=X}
C {sg13g2_pr/rppd.sym} 1760 -520 2 0 {name=R1
w=2e-6
l=407.22e-6
model=rppd
body=sub!
spiceprefix=X
b=0
m=1
}
C {sg13g2_pr/cap_cmim.sym} 1760 -420 0 0 {name=C1
model=cap_cmim
w=48.34e-6
l=48.34e-6
m=24
spiceprefix=X}
C {simulator_commands.sym} 520 -1020 0 0 {name=PARAMS1 only_toplevel=true 
value="
.param W_PB=163.6u n_PB=20 W_PS=29.6u n_PS=5
.param W_NB=40.7u n_NB=5 W_NS=6u n_NS=1
* M9 and M5 are the OUTPUT devices. These are the as-fabricated sizes,
* equal to their mirrors. A revision that sized them to match at the
* settled 0.841 V instead (W_PO=179.96u n_PO=22, W_NO=35.50u n_NO=4)
* was explored and reverted: it cuts DC mismatch from -10.9 % to
* +0.4 % but the fabricated CHARGE_PUMP_V2.gds carries these sizes,
* and the layout is what LVS and the chip agree on. Set the two
* params below to the revised values to re-measure that option.
.param W_PO=163.6u n_PO=20
.param W_NO=40.7u n_NO=5
"}

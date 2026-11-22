import numpy as np
ICP=49e-6; KV=120e6; N=244.0
def pm(fn,col):
    d=np.loadtxt(fn); f=d[:,0]; Z=d[:,col]+1j*d[:,col+1]
    T=ICP*Z*KV/(2j*np.pi*f*N)
    lm=np.log(np.abs(T)); ph=np.unwrap(np.angle(T))*180/np.pi
    i=int(np.argmax(lm<0)); w=lm[i-1]/(lm[i-1]-lm[i])
    fc=np.exp(np.log(f[i-1])+w*(np.log(f[i])-np.log(f[i-1])))
    k=np.argmin(abs(f-10e6))
    return fc, 180+ph[i-1]+w*(ph[i]-ph[i-1]), abs(Z[k])
lbl={"tt":"tt,  27 C","ss":"ss, -40 C","ff":"ff, 125 C"}
print("Phase margin and 10 MHz rejection, ngspice AC with real PDK devices")
print("final config: C1=20 units, Cp=8 units (4.19 pF), R2=2x\n")
print(f"{'corner':12}{'as-built PM':>13}{'final PM':>11}{'f_c':>10}{'|Z|10M as-built':>17}{'|Z|10M final':>14}{'rejection':>11}")
for c in ("ss","tt","ff"):
    fa,pa,za = pm(f"filt_ac_G_{c}.txt",1)
    fb,pb,zb = pm(f"filt_ac_G_{c}.txt",4)
    print(f"{lbl[c]:12}{pa:10.1f} deg{pb:8.1f} deg{fb/1e3:7.1f}kHz{za:14.0f} ohm{zb:11.0f} ohm{20*np.log10(za/zb):8.1f} dB")

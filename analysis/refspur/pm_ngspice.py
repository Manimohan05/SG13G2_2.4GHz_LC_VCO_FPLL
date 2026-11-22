import numpy as np
d=np.loadtxt("filt_ac.txt")
f=d[:,0]; ZA=d[:,1]+1j*d[:,2]; ZB=d[:,4]+1j*d[:,5]
ICP=49e-6; KV=120e6; N=244.0
print("Phase margin from the REAL PDK devices (ngspice AC), vs my Python RC model\n")
print(f"{'filter':16}{'f_c':>11}{'PM (ngspice)':>15}{'PM (python)':>13}")
for tag,Z,pyfc,pypm in [("as-built",ZA,195.8,60.0),("recommended",ZB,177.5,47.6)]:
    T = ICP*Z*KV/(2j*np.pi*f*N)
    mag=np.abs(T); ph=np.unwrap(np.angle(T))*180/np.pi
    lm=np.log(mag); i=int(np.argmax(lm<0))
    w=lm[i-1]/(lm[i-1]-lm[i])
    fc=np.exp(np.log(f[i-1])+w*(np.log(f[i])-np.log(f[i-1])))
    pm=180+ph[i-1]+w*(ph[i]-ph[i-1])
    print(f"{tag:16}{fc/1e3:8.1f}kHz{pm:12.1f} deg{pypm:11.1f} deg   (python f_c {pyfc} kHz)")
# ripple rejection at 10 MHz
k=np.argmin(abs(f-10e6))
print(f"\n  |Z| at 10 MHz:  as-built {abs(ZA[k]):.1f} ohm   recommended {abs(ZB[k]):.1f} ohm"
      f"   -> {20*np.log10(abs(ZA[k])/abs(ZB[k])):.1f} dB rejection")

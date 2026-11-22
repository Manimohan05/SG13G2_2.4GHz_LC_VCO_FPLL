import numpy as np
R1=R2=52815.0; C1=56.20e-12; C2=2.0944e-12
ICP=49e-6; KV=120e6; N=244.0
Cu=2.0944e-12/4      # one 18.63um cmim unit = 0.5236 pF

f=np.logspace(2,8,400001); s=2j*np.pi*f
def T(Cp):
    Y = 1/(R1+1/(s*C1)) + 1/(R2+1/(s*C2))
    if Cp>0: Y = Y + s*Cp
    Zx = 1/Y
    Zeff = Zx/(1+s*R2*C2)            # VCO sits on the C2 node
    return ICP*Zeff*KV/(s*N)
def margins(Cp):
    t=T(Cp); mag=np.abs(t); ph=np.unwrap(np.angle(t))*180/np.pi
    i=np.argmin(np.abs(mag-1.0))
    fc=f[i]; pm=180+ph[i]
    # ripple rejection of the filter at 10 MHz, VCP->VCTRL and Zx
    k=np.argmin(np.abs(f-10e6))
    return fc,pm,np.abs(1/(1+2j*np.pi*10e6*R2*C2)),np.abs(1/ (1/(R1+1/(2j*np.pi*10e6*C1))+1/(R2+1/(2j*np.pi*10e6*C2))+(2j*np.pi*10e6*Cp if Cp>0 else 0)))

print(f"{'Cp':>9} {'f_c':>10} {'phase margin':>13} {'|Zx| @10MHz':>13}")
rows=[]
for m in (0,2,4,8,16):
    Cp=m*Cu; fc,pm,pf,zx=margins(Cp)
    rows.append((m,Cp,fc,pm))
    lbl="none (as-built)" if m==0 else f"{m}x = {Cp*1e12:.2f} pF"
    print(f"{lbl:>9s}" if m==0 else f"{Cp*1e12:7.2f}pF", end="")
    if m==0: print(f" {fc/1e3:8.1f}kHz {pm:11.1f} deg {zx/1e3:10.2f}k  <- as-built")
    else:    print(f" {fc/1e3:8.1f}kHz {pm:11.1f} deg {zx/1e3:10.2f}k")
print("\n  rule of thumb Cp <= C1/10 = %.2f pF"%(C1/10*1e12))
for m,Cp,fc,pm in rows[1:]:
    ok = "OK" if Cp<=C1/10 else "exceeds C1/10"
    print(f"   {m:2d}x ({Cp*1e12:5.2f} pF): PM {pm:5.1f} deg, f_c {fc/1e3:6.1f} kHz   {ok}")

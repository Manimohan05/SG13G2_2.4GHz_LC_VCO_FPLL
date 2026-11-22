"""
Quantitative comparison of the OLD (revision-1) and NEW (revision-3) divider.

OLD  xschem/dsm/src/v1_original/
       dsm_9bit.v                   1st-order DSM, 9-bit, +-127/-128 feedback
       Frequency_Divider_240_248.v  dual-modulus 240/248  (select=1 -> 240)

NEW  xschem/dsm/src/
       mash111.v                    MASH 1-1-1, 12-bit, 1-LSB dither
       mmd_div2_phase.v             step-2 phase-switching MMD, N_inst = 2k
       dsm_and_freq_divider.v       N = 240 + 2*offset + frac/2048

Both models are cycle-exact re-implementations of the Verilog. The NEW one was
checked bit-exact against Verilator (0 mismatches / 20000 samples).
"""
import numpy as np

FREF  = 10e6
FVCO  = 2.44e9

# ----------------------------------------------------------------- OLD model
def wrap9(x):
    x &= 0x1FF
    return x - 512 if x & 0x100 else x

def old_seq(di_signed, n):
    """returns instantaneous division ratio per reference period"""
    di = di_signed & 0x1FF
    integ = 0
    out = np.empty(n)
    for i in range(n):
        do = 1 if integ >= 0 else 0        # DO = (integrator >= 0)
        out[i] = 240 if do else 248        # select_in=1 -> 240
        integ = wrap9(integ + di - (127 if do else -128))
    return out

def old_N(di_signed):
    return 248.0 - 8.0 * (di_signed + 128) / 255.0

# ----------------------------------------------------------------- NEW model
class LFSR16:
    def __init__(self):
        self.s = 0xACE1
    def step(self):
        b = self.s & 1
        fb = ((self.s >> 15) ^ (self.s >> 13) ^ (self.s >> 12) ^ (self.s >> 10)) & 1
        self.s = ((self.s << 1) | fb) & 0xFFFF
        return b

def new_seq(k_int, frac, n, dither=True, W=12):
    """mash111.v + mmd_div2_phase.v -> instantaneous division ratio"""
    M = 1 << W
    a1 = a2 = a3 = 0
    c1 = c2 = c3 = 0
    c2d = c3d = c3dd = 0
    lf = LFSR16()
    out = np.empty(n)
    for i in range(n):
        # error-cancellation network uses the CURRENT registered carries
        y = c1 + (c2 - c2d) + (c3 - 2 * c3d + c3dd)
        out[i] = 2 * (k_int + y)                      # N_inst = 2*k
        d = lf.step() if dither else 0
        s1 = a1 + frac + d                            # combinational cascade
        s2 = a2 + (s1 % M)
        s3 = a3 + (s2 % M)
        a1, nc1 = s1 % M, s1 // M
        a2, nc2 = s2 % M, s2 // M
        a3, nc3 = s3 % M, s3 // M
        c2d, c3d, c3dd = c2, c3, c3d
        c1, c2, c3 = nc1, nc2, nc3
    return out

def new_N(k_int, frac, W=12):
    return 2.0 * (k_int + frac / (1 << W))

# ----------------------------------------------------- phase-error machinery
def phase_stats(Ninst, Navg, label):
    """
    e[n] = N_inst[n] - N_avg  is the per-reference-period ratio error in VCO
    cycles. It ACCUMULATES into the divider edge position:
        dt[n] = T_vco * sum(e)      ->   phi[n] = 2*pi*sum(e)  rad at the VCO
    """
    e = Ninst - Navg
    acc = np.cumsum(e)
    acc -= acc.mean()
    dt = acc / FVCO
    phi = 2 * np.pi * acc
    return dict(label=label, e=e, acc=acc,
                e_min=e.min(), e_max=e.max(),
                dt_pp=(acc.max() - acc.min()) / FVCO,
                dt_rms=acc.std() / FVCO,
                phi_rms=phi.std(), phi=phi)

def psd_dbc(phi, nfft=16384):
    """one-sided S_phi, then L(f) = S_phi/2, in dBc/Hz, at offsets f"""
    from numpy.fft import rfft
    w = np.hanning(nfft)
    nseg = len(phi) // nfft
    acc = np.zeros(nfft // 2 + 1)
    for k in range(nseg):
        seg = phi[k * nfft:(k + 1) * nfft]
        acc += np.abs(rfft((seg - seg.mean()) * w)) ** 2
    acc /= nseg
    norm = 2.0 / (FREF * (w ** 2).sum())        # one-sided PSD, rad^2/Hz
    S = acc * norm
    f = np.arange(len(S)) * FREF / nfft
    return f, 10 * np.log10(np.maximum(S / 2, 1e-300))

def analytic_L(f, delta, m):
    """L(f) = (2*pi*delta)^2/(12*f_ref) * [2 sin(pi f/f_ref)]^(2(m-1))"""
    sh = (2 * np.sin(np.pi * f / FREF)) ** (2 * (m - 1))
    return 10 * np.log10((2 * np.pi * delta) ** 2 / (12 * FREF) * sh)

# =====================================================================  (1)
print(__doc__)
print("=" * 72)
print("1.  CHANNEL GRID  (what each design can actually be programmed to)")
print("=" * 72)
rows = [
    ("instantaneous ratios available", "240, 248  (2 values)", "238 .. 252, even  (8 values)"),
    ("ratio step  delta",              "8",                    "2"),
    ("word width",                     "9 bit",                "15 bit (3 int + 12 frac)"),
    ("N grid",                         "240 + 8k/255",         "240 + 2*off + frac/2048"),
    ("N resolution",                   f"{8/255:.6f}",         f"{1/2048:.6f}"),
    ("channel step at 2.44 GHz",       f"{8/255*FREF/1e3:.1f} kHz",
                                       f"{1/2048*FREF/1e3:.3f} kHz"),
    ("N coverage",                     "240.000 .. 248.000",   "240.000 .. 254.9995"),
    ("f_out coverage",                 "2.400 .. 2.480 GHz",   "2.400 .. 2.550 GHz"),
    ("N = 244.000000 reachable?",      "NO (needs DI=-0.5)",   "YES (off=2, frac=0)"),
]
print(f"{'':34}{'OLD (rev-1)':<24}{'NEW (rev-3)'}")
print("-" * 72)
for a, b, c in rows:
    print(f"{a:<34}{b:<24}{c}")
print(f"\nresolution improvement: {(8/255)/(1/2048):.1f}x "
      f"({8/255*FREF/1e3:.1f} kHz -> {1/2048*FREF/1e3:.3f} kHz)")

# =====================================================================  (2)
print()
print("=" * 72)
print("2.  PHASE ERROR PRESENTED TO THE PFD   (common channel, N ~ 244.6)")
print("=" * 72)
N_TGT = 244.602539           # NEW: offset=2, frac=1234  (word 0x024d2)

# OLD: nearest reachable word
best = min(range(-128, 128), key=lambda d: abs(old_N(d) - N_TGT))
N_old = old_N(best)
print(f"OLD nearest word : DI_signed = {best}  ->  N = {N_old:.9f} "
      f"(target {N_TGT:.6f}, error {(N_old-N_TGT)*FREF/1e3:+.1f} kHz)")
print(f"NEW exact word   : off=2, frac=1234 (0x024d2) -> N = {new_N(122,1234):.9f} "
      f"(error 0.0 kHz)")

NS = 131072
o = phase_stats(old_seq(best, NS),        N_old,          "OLD rev-1")
n = phase_stats(new_seq(122, 1234, NS),   new_N(122,1234), "NEW rev-3")

print()
print(f"{'':40}{'OLD (rev-1)':<18}{'NEW (rev-3)'}")
print("-" * 72)
def row(lbl, fo, fn):
    print(f"{lbl:<40}{fo:<18}{fn}")
row("instantaneous N range",
    f"{o['e_min']+N_old:.0f} .. {o['e_max']+N_old:.0f}",
    f"{n['e_min']+new_N(122,1234):.0f} .. {n['e_max']+new_N(122,1234):.0f}")
row("per-cycle ratio error e[n] range",
    f"{o['e_min']:+.2f} .. {o['e_max']:+.2f}",
    f"{n['e_min']:+.2f} .. {n['e_max']:+.2f}")
row("accumulated error  sum(e)  range",
    f"{o['acc'].max()-o['acc'].min():.2f} cyc",
    f"{n['acc'].max()-n['acc'].min():.2f} cyc")
row("edge displacement  pk-pk",
    f"{o['dt_pp']*1e12:.0f} ps",
    f"{n['dt_pp']*1e12:.0f} ps")
row("edge displacement  rms",
    f"{o['dt_rms']*1e12:.1f} ps",
    f"{n['dt_rms']*1e12:.1f} ps")
row("phase error at VCO  rms",
    f"{o['phi_rms']:.3f} rad",
    f"{n['phi_rms']:.3f} rad")
row("as fraction of T_ref (pk-pk)",
    f"{o['dt_pp']*FREF*100:.2f} %",
    f"{n['dt_pp']*FREF*100:.2f} %")

print("""
Read this carefully - the NEW design is WORSE on raw excursion and that is
deliberate. MASH 1-1-1 trades a larger instantaneous swing for 3rd-order
spectral shaping: the extra energy sits at high offset frequencies where the
loop filter removes it, while the in-band content collapses. Section 3 is the
number that actually matters.""")

# =====================================================================  (3)
print()
print("=" * 72)
print("3.  WHAT REACHES THE OUTPUT  (actual closed-loop response applied)")
print("=" * 72)

Ru = 52815.0            # one rppd unit, l=407.2 um
Cu = 0.5236e-12         # one 18.63 um cap_cmim
Cb = 56.20e-12 / 16     # one 48.34 um cap_cmim
R1, C1 = 1 * Ru, 24 * Cb
Cp     = 8 * Cu
R2, C2 = 2 * Ru, 4 * Cu
ICP, KV, NL = 37e-6, 120e6, 244.6

def loop(f):
    s = 2j * np.pi * f
    Yin = s * Cp + 1 / (R1 + 1 / (s * C1)) + 1 / (R2 + 1 / (s * C2))
    Zeff = (1 / Yin) * (1 / (s * C2)) / (R2 + 1 / (s * C2))
    return ICP * Zeff * KV / (s * NL)

fg = np.logspace(2, 8, 400001)
Tg = loop(fg); mg = np.abs(Tg); pg = np.unwrap(np.angle(Tg)) * 180 / np.pi
iX = np.argmax(mg < 1); FC, PM = fg[iX], 180 + pg[iX]
print(f"filter now in the schematic (option B): R1=1x C1=24u Cp=8u R2=2x "
      f"C2=4u, I_CP={ICP*1e6:.0f} uA")
print(f"  crossover f_c = {FC/1e3:.1f} kHz,  phase margin = {PM:.1f} deg\n")

def thru_loop(phi):
    """apply H(s)=T/(1+T) to the output-referred divider phase error"""
    from numpy.fft import rfft, irfft
    n = len(phi)
    F = rfft(phi - phi.mean())
    f = np.arange(len(F)) * FREF / n
    Hc = np.zeros(len(F), complex)
    t = loop(f[1:]); Hc[1:] = t / (1 + t)
    out = irfft(F * Hc, n)
    inb = Hc.copy(); inb[f > FC] = 0
    return out, irfft(F * inb, n)

print("""Phase swings here reach many radians, so a 'spur in dBc' number is not
meaningful (it assumes phi << 1 rad). The valid measures are the rms phase
error that survives the loop, the jitter it corresponds to, and - for the OLD
design - the frequency deviation the loop is forced to track.
""")

def report(Ninst, Navg, label, note=""):
    e = Ninst - Navg
    acc = np.cumsum(e); acc -= acc.mean()
    phi = 2 * np.pi * acc
    out, inb = thru_loop(phi)
    print(f"{label}{note}")
    print(f"    ratio error e[n]            {e.min():+6.2f} .. {e.max():+6.2f} "
          f"VCO cycles")
    print(f"    divider edge wander  pk-pk  {acc.ptp():8.3f} cycles "
          f"= {acc.ptp()/FVCO*1e12:8.0f} ps")
    print(f"    output phase error   rms    {out.std():8.3f} rad "
          f"= {out.std()/(2*np.pi*FVCO)*1e12:7.2f} ps jitter")
    print(f"    ... of which in-band        {inb.std():8.3f} rad "
          f"= {inb.std()/(2*np.pi*FVCO)*1e12:7.2f} ps")
    return out.std(), inb.std()

NS = 130560                 # 512 x 255, integer number of OLD limit cycles
o_t, o_i = report(old_seq(0, NS), old_N(0),
    f"OLD rev-1, DI_signed=0, N={old_N(0):.6f}",
    "   <-- what stimuli_test.cir loads")
print()
o2_t, o2_i = report(old_seq(best, NS), N_old,
    f"OLD rev-1, DI_signed={best}, N={N_old:.6f}", "   (generic channel)")
print()
n_t, n_i = report(new_seq(122, 1234, NS), new_N(122, 1234),
    f"NEW rev-3, off=2 frac=1234, N={new_N(122,1234):.6f}", "   (dithered)")
print()
print(f"{'':44}{'OLD':>12}{'NEW':>12}{'gain':>10}")
print("-" * 72)
print(f"{'in-band rms phase error (rad)':<44}{o_i:>12.4f}{n_i:>12.6f}"
      f"{20*np.log10(o_i/n_i):>+9.1f} dB")
print(f"{'total rms phase error (rad)':<44}{o_t:>12.4f}{n_t:>12.6f}"
      f"{20*np.log10(o_t/n_t):>+9.1f} dB")

print(f"""
Why the OLD number is so large - the physical mechanism
-------------------------------------------------------
244.000000 is not on the OLD design's channel grid, so the loop cannot simply
sit there. The modulator holds a clean 240/248 alternation (average exactly
244) for 254 reference periods, then inserts one extra 240 to pull the average
down to the 243.984314 the word actually commands. Between slips the divider
edge ramps away by ~4 VCO cycles and then snaps back:

    sawtooth rate      f_ref/255           = {FREF/255/1e3:.2f} kHz   (INSIDE f_c = {FC/1e3:.0f} kHz)
    ramp amplitude     ~4 VCO cycles       = {4/FVCO*1e12:.0f} ps
    frequency deviation {8/255*FREF/1e3/2:.1f} kHz  = the channel error of 156.8 kHz
    FM modulation index beta = 157/39.2    = {157/39.2:.1f}   (narrowband needs beta << 1)

With beta = 4 the carrier is not a carrier with sidebands any more - the energy
is spread across +-157 kHz in 39.2 kHz steps. That is the real cost of a
313.7 kHz channel grid, and it is unavoidable in the OLD topology at any
channel that is not exactly on its grid.

NEW rev-3 puts 244.000000 exactly on grid (offset=2, frac=0), where frac=0
makes it a pure integer-N channel with NO quantisation noise at all; and at a
genuinely fractional channel the dithered MASH 1-1-1 leaves {n_i:.2e} rad in-band.""")

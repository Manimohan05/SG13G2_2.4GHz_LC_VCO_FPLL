"""
What average division ratio could the ORIGINAL (revision-1) divider actually
produce?

RTL under test: xschem/dsm/src/v1_original/
  dsm_9bit.v                  first-order delta-sigma, +-127/-128 feedback
  Frequency_Divider_240_248.v  dual-modulus, select_in=1 -> 240, 0 -> 248

Verilog semantics that matter:
  integrator is `reg signed [8:0]`, so it wraps mod 512 and the comparison
  `integrator >= 0` is a signed test on the stored 9-bit pattern, i.e. !bit[8].
  DI is `input wire [8:0]` (UNSIGNED), so `DI - feedback_value` is evaluated
  unsigned - but add/sub bit patterns are identical mod 512 either way, so the
  only consequence is that the usable word range is split: DI 0..127 means
  DI_signed 0..127, and DI 384..511 means DI_signed -128..-1.
"""

def wrap9(x):
    x &= 0x1FF
    return x - 512 if x & 0x100 else x

def run(di_word, n=200000, settle=2000):
    di = di_word & 0x1FF
    integ = 0
    ones = 0
    total = 0
    seq = []
    for i in range(n):
        do = 1 if integ >= 0 else 0          # DO = (integrator >= 0)
        fb = 127 if do else -128             # POS_LEVEL / NEG_LEVEL
        if i >= settle:
            ones += do
            total += 1
            if len(seq) < 64:
                seq.append(do)
        integ = wrap9(integ + di - fb)
    p = ones / total
    return p, 248 - 8 * p, seq           # select_in=1 -> 240, so N = 248 - 8p

print(__doc__)
print("word(hex) DI_signed      p(DO=1)      N_avg        f_out @10MHz")
print("-" * 68)
for dis in (-128, -4, -3, -2, -1, 0, 1, 2, 3, 4, 127):
    w = dis & 0x1FF
    p, N, seq = run(w)
    print(f"  0x{w:03x}   {dis:>8}   {p:.9f}   {N:.9f}   {N*10e6/1e9:.9f} GHz")

print()
print("Is N = 244.000000 reachable at all?")
print("  N = 248 - 8*p  and  p = (DI_signed + 128)/255")
print("  N = 244  ->  p = 0.5  ->  DI_signed = 255*0.5 - 128 = -0.5")
print("  -0.5 is not an integer, so NO integer configuration word gives 244.")
print()
print("  nearest below/above:")
for dis in (0, -1):
    p, N, _ = run(dis & 0x1FF)
    err_n = N - 244.0
    print(f"    DI_signed={dis:>4}: N={N:.9f}  error={err_n:+.9f}  "
          f"= {err_n*10e6/1e3:+.1f} kHz at the output")
print()
step = 8/255
print(f"  channel step of the rev-1 divider = 8/255 = {step:.9f} in N")
print(f"                                    = {step*10e6/1e3:.1f} kHz at the output")

print()
print("limit-cycle check - DO sequence for the two words nearest 244:")
for dis in (0, -1):
    p, N, seq = run(dis & 0x1FF)
    print(f"  DI_signed={dis:>4}: {''.join(str(b) for b in seq)}")

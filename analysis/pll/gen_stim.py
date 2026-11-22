"""Generate a 15-bit serial configuration stimulus at 1.2 V for the rev-3 divider."""
import sys, io
word = int(sys.argv[1], 0); out = sys.argv[2]
bits = [(word >> (14-i)) & 1 for i in range(15)]
V = 1.2
# rst 0->1->0 so the async resets see a rising edge; en spans the 15 clocks
rst  = "Vrst   rst   0 PWL 0n 0 5n 0 6n 1.2 20n 1.2 21n 0 1e+05n 0"
en   = "Ven    en    0 PWL 0n 0 30n 0 31n 1.2 360n 1.2 361n 0 1e+05n 0"
sc, sd = ["Vsclk  sclk  0 PWL 0n 0"], ["Vsdata sdata 0 PWL 0n 0"]
t = 49
for i, b in enumerate(bits):
    # data settles before the rising clock edge
    sd.append(f" {t-3}n {V*bits[i-1] if i else 0} {t-2}n {V*b} {t+17}n {V*b}")
    sc.append(f" {t}n 0 {t+1}n {V} {t+10}n {V} {t+11}n 0")
    t += 20
sc.append(" 1e+05n 0"); sd.append(" 1e+05n 0")
io.open(out,"w",newline="\n").write(
f"""* 15-bit configuration stimulus, word = 0x{word:04x} = {''.join(map(str,bits))}
*   offset = {word>>12}, frac = {word & 0xFFF}
*   N = 240 + 2*{word>>12} + {word & 0xFFF}/2048 = {240 + 2*(word>>12) + (word & 0xFFF)/2048:.6f}
{rst}
{en}
{''.join(sc)}
{''.join(sd)}
""")
print(f"  wrote {out}")
print(f"  word 0x{word:04x}  offset={word>>12}  frac={word & 0xFFF}  "
      f"N={240 + 2*(word>>12) + (word & 0xFFF)/2048:.6f}")

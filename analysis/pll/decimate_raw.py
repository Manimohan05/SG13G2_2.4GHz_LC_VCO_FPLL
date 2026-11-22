"""Write a smaller ngspice binary rawfile so Xschem's viewer can load it.

Keeps every Nth point. CLK_OUT at 2.44 GHz aliases under decimation and is
only meaningful zoomed in, so the reduced file is for viewing the slow loop
nodes (VCTRL, VCP, UP, DN, CLK_FB) across the whole run.
"""
import sys, numpy as np
sys.path.insert(0,"analysis/pll")
from rawread import read_raw
src,dst,step = sys.argv[1], sys.argv[2], int(sys.argv[3])
names,d = read_raw(src)
d = d[::step]
hdr = ("Title: decimated from " + src + "\n"
       "Date: generated\nPlotname: Transient Analysis\nFlags: real\n"
       f"No. Variables: {len(names)}\nNo. Points: {d.shape[0]}\nVariables:\n")
for i,n in enumerate(names):
    typ = "time" if i==0 else ("current" if n.startswith("i(") else "voltage")
    hdr += f"\t{i}\t{n}\t{typ}\n"
hdr += "Binary:\n"
with open(dst,"wb") as f:
    f.write(hdr.encode("latin-1"))
    f.write(np.ascontiguousarray(d, dtype=np.float64).tobytes())
import os
print(f"  {src}  {os.path.getsize(src)/1048576:.0f} MB, {len(d)*step:,} pts")
print(f"  -> {dst}  {os.path.getsize(dst)/1048576:.0f} MB, {d.shape[0]:,} pts (every {step})")

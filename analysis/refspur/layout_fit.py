# Geometry taken from the shipped LOOP_FILTER.gds instance placement.
CM_W, CM_PX, CM_PY = 19.84, 22.31, 22.30     # 18.63um cmim cell + array pitch
CB_W, CB_P        = 49.54, 52.02             # 48.34um cmim cell + pitch
cell_h0, cell_w0  = 216.41, 262.58
free = dict(x0=110.59, x1=155.32, y0=-7.88, y1=88.94)   # between the two rppd blocks
print("Free region between the rppd instances: "
      f"{free['x1']-free['x0']:.2f} x {free['y1']-free['y0']:.2f} um\n")
print("Cp as a 2-column array on the existing C2 pitch:")
for n in (6,7,8,10,14):
    rows=(n+1)//2
    w=CM_W+CM_PX*(2-1); h=CM_W+CM_PY*(rows-1)
    fits = w<=free['x1']-free['x0'] and h<=free['y1']-free['y0']
    print(f"  {n:2d} units ({rows} rows): {w:5.2f} x {h:5.2f} um  "
          + ("fits, cell unchanged" if fits else "DOES NOT FIT"))
print("\nC1 growth (4 columns, add rows below/above the existing 4x4):")
for n in (16,20,24,25,28):
    rows=-(-n//4)
    h=CB_W+CB_P*(rows-1)
    grow=max(0.0,h-(CB_W+CB_P*3))
    print(f"  {n:2d} units ({rows} rows): array {h:6.2f} um tall, cell height "
          f"{cell_h0+grow:6.2f} um (+{grow:5.1f}, {100*grow/cell_h0:4.1f}%)")
print("\nThe loop filter sits rotated inside PFD_CP_LF (219.1 x 260.3 um), whose")
print("left edge is already on the die boundary, so LF height grows PFD_CP_LF WIDTH:")
for n,lbl in ((20,"C1=20"),(25,"C1=25"),(28,"C1=28")):
    rows=-(-n//4); grow=CB_W+CB_P*(rows-1)-(CB_W+CB_P*3)
    print(f"  {lbl}: PFD_CP_LF {219.1:.1f} -> {219.1+grow:.1f} um")

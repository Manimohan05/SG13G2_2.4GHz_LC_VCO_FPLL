import pya, sys
for f,cell in [("gds/blocks/DSM_N_FREQ_DIV.gds","DSM_N_FREQ_DIV"),("gds/LC_VCO_FPLL.gds","LC_VCO_FPLL")]:
    ly=pya.Layout(); ly.read(f)
    c=ly.cell(cell)
    if c is None: c=ly.top_cell()
    b=c.dbbox()
    print("  %-16s %9.2f x %9.2f um   area %12.1f um2" % (c.name, b.width(), b.height(), b.width()*b.height()))

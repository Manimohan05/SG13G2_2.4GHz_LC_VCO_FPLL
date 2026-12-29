# Render a GDS cell to a PNG, with the PDK's own layer colours.
#
# KLayout's image export needs a LayoutView, which needs Qt, so this runs
# under `klayout -zz` (Qt loaded, no window shown) rather than `-b`.
#
#   klayout -zz -r gds/scripts/render_layout.rb \
#     -rd gds=gds/blocks/LOOP_FILTER.gds \
#     -rd cell=LOOP_FILTER \
#     -rd out=images/layouts/LOOP_FILTER.png \
#     -rd lyp=$PDK_ROOT/$PDK/libs.tech/klayout/tech/sg13g2.lyp \
#     -rd w=1600 -rd h=1200
#
# Run from the repository root, inside the container.

gds  = $gds
cell = $cell
out  = $out
lyp  = $lyp
w    = ($w || "1600").to_i
h    = ($h || "1200").to_i

raise "need -rd gds=... -rd cell=... -rd out=..." if gds.nil? || cell.nil? || out.nil?

view = RBA::LayoutView.new
view.load_layout(gds, 0)
view.max_hier

# The PDK layer properties give the familiar per-layer colours and fills.
# Without them every layer renders in an arbitrary auto-assigned colour.
if lyp && File.exist?(lyp)
  view.load_layer_props(lyp)
end

idx = nil
view.cellview(0).layout.each_cell do |c|
  idx = c.cell_index if c.name == cell
end
raise "no cell #{cell} in #{gds}" if idx.nil?
view.cellview(0).cell_index = idx

view.zoom_fit
view.save_image(out, w, h)

bb = view.cellview(0).layout.cell(idx).dbbox
printf("  %-22s %-28s %8.1f x %8.1f um -> %s\n",
       cell, File.basename(gds), bb.width, bb.height, out)

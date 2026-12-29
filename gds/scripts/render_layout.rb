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
#     -rd maxdim=1800
#
# Image size. By default the long side is `maxdim` px and the short side
# follows the cell's own aspect ratio, so a tall narrow cell such as
# CHARGE_PUMP (45 x 93 um) comes out tall and narrow instead of stranded in
# the middle of a 4:3 frame. Passing -rd w=... -rd h=... forces a fixed size
# instead; the viewport is then widened or heightened to that exact aspect so
# the cell still ends up centred and filling the frame.
#
# zoom_fit alone is not enough: it fits the cell to whatever aspect the view
# currently has, and save_image then re-renders at w x h, so unless the two
# agree the result is letterboxed and off centre. The viewport is therefore
# set explicitly from the cell's bounding box, expanded to the output aspect.
#
# Run from the repository root, inside the container.

gds  = $gds
cell = $cell
out  = $out
lyp  = $lyp

raise "need -rd gds=... -rd cell=... -rd out=..." if gds.nil? || cell.nil? || out.nil?

MARGIN = 0.04          # fraction of the cell size left as background
MIN_PX = 420           # a very elongated cell still gets a usable short side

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

bb = view.cellview(0).layout.cell(idx).dbbox
raise "cell #{cell} is empty" if bb.empty?

# Decide the output size.
if $w && $h
  w = $w.to_i
  h = $h.to_i
else
  maxdim = ($maxdim || "1800").to_i
  if bb.width >= bb.height
    w = maxdim
    h = [(maxdim * bb.height / bb.width).round, MIN_PX].max
  else
    h = maxdim
    w = [(maxdim * bb.width / bb.height).round, MIN_PX].max
  end
end

# Expand the bounding box to the output aspect ratio, so the cell is centred
# and fills the frame in the direction that binds.
mx = bb.width  * MARGIN
my = bb.height * MARGIN
box = RBA::DBox.new(bb.left - mx, bb.bottom - my, bb.right + mx, bb.top + my)

want = w.to_f / h.to_f
have = box.width / box.height
if have < want                       # too tall: widen it
  grow = (box.height * want - box.width) / 2.0
  box = RBA::DBox.new(box.left - grow, box.bottom, box.right + grow, box.top)
else                                 # too wide: heighten it
  grow = (box.width / want - box.height) / 2.0
  box = RBA::DBox.new(box.left, box.bottom - grow, box.right, box.top + grow)
end

view.zoom_box(box)
view.save_image(out, w, h)

printf("  %-22s %-28s %8.1f x %8.1f um -> %s (%dx%d)\n",
       cell, File.basename(gds), bb.width, bb.height, out, w, h)

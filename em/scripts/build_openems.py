"""Build an OpenEMS/CSXCAD model of a spiral inductor from its GDS layout.

Reads the polygons of the metal and via layers, extrudes each into the z-range
the SG13G2 stackup gives it, adds the dielectric stack and substrate, meshes,
and attaches lumped ports.

Requires the openEMS python bindings (``openEMS``/``CSXCAD``); everything up to
the point where they are needed runs without them so the geometry can be
inspected on a machine that has no solver installed.
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gds_geometry import bounds, read_gds          # noqa: E402
from sg13g2_stackup import load_stackup            # noqa: E402

__all__ = ["collect_layers", "build", "PORT_LAYER"]

PORT_LAYER = "TopMetal2"


def collect_layers(gds, topcell=None, stackup=None, layer_names=None):
    """Return {layer_name: [polygon, ...]} for the layers the model needs."""
    st = stackup or load_stackup()
    names = layer_names or ["TopMetal2", "TopMetal1", "TopVia2"]
    wanted = {}
    for n in names:
        if n not in st.layers:
            raise KeyError(f"{n} not in stackup")
        # datatype 0 is the drawing purpose; other datatypes on the same GDS
        # layer number carry pins, labels or fill-exclusion/boundary markers,
        # not real metal (e.g. SG13G2's full-cell marker shares its layer
        # number with TopMetal1/TopMetal2 on a different datatype).
        wanted[(st.layers[n].gds_layer, 0)] = n

    top, polys = read_gds(gds, topcell, layers=wanted.keys())
    out = {n: [] for n in names}
    for p in polys:
        out[wanted[(p.layer, p.datatype)]].append(p.points)
    return top, out, st


def _mesh_lines(lo, hi, coarse, refine_at=(), refine=0.5, pad=0.0):
    """Graded mesh: `coarse` everywhere, `refine` near the listed coordinates.

    Every line - background and refinement window alike - is placed on one
    global grid of step `refine`, held as integer multiples so there is no
    floating-point drift. Two lines are therefore either identical or a full
    `refine` apart.

    That matters because the FDTD timestep follows the *smallest* cell in the
    whole domain (Courant), not the average. The background grid and each
    vertex's refinement window used to be anchored independently - the
    background at lo-pad, each window at vertex-3*refine - so a background
    line and a refinement line could land a few nanometres apart purely by
    where the two grids happened to fall. Merging only pairs closer than
    refine/10 left a floor of exactly refine/10, i.e. cells ten times finer
    than anyone asked for, and with them a timestep ten times shorter: 3.3e-16 s
    for a 0.5 um mesh, which needs ~3e6 timesteps to cover a nanosecond and so
    cannot finish. Snapping to a shared grid removes the near-duplicates
    outright instead of trying to clean them up afterwards.
    """
    refine = float(refine)
    if refine <= 0:
        raise ValueError("refine must be positive")

    def idx(v):
        return np.rint(np.asarray(v, dtype=float) / refine).astype(np.int64)

    klo, khi = int(idx(lo - pad)), int(idx(hi + pad))
    if khi <= klo:
        khi = klo + 1
    kcoarse = max(1, int(round(float(coarse) / refine)))

    keep = set(range(klo, khi + 1, kcoarse))
    keep.add(khi)                                    # always close the domain
    at = np.atleast_1d(np.asarray(list(refine_at), dtype=float))
    if at.size:
        for kx in idx(at):
            keep.update(range(int(kx) - 3, int(kx) + 4))

    ks = np.array(sorted(k for k in keep if klo <= k <= khi), dtype=np.int64)
    return ks.astype(float) * refine


def _merge_z(mandatory, optional, min_gap):
    """Combine z lines, keeping every `mandatory` one and dropping any
    `optional` line that would sit closer than `min_gap` to a kept line.

    The metal z-boundaries come straight from the PDK stackup (6.4303,
    8.4303, 11.2303, 14.2303 um) and are not multiples of the cell size, so
    they cannot be snapped to a grid without misreporting conductor thickness
    - they are mandatory and exact. The background and the +-refine lines
    around them are optional, and get dropped when they crowd a boundary. The
    old code took the union of both and rounded to 6 decimals, which left a
    0.0697 um gap where the background line at z = 8 fell beside the
    7.9303 um line bracketing TopMetal1.
    """
    out = sorted(float(v) for v in set(mandatory))
    for v in sorted(float(v) for v in optional):
        if all(abs(v - m) >= min_gap - 1e-12 for m in out):
            out.append(v)
            out.sort()
    return np.array(out)


def build(cfg):
    """Construct the FDTD model. Returns (FDTD, CSX, port_list)."""
    try:
        from CSXCAD import ContinuousStructure
        from openEMS import openEMS
    except ImportError as exc:                       # pragma: no cover
        raise SystemExit(
            "openEMS python bindings not found.\n"
            "Install openEMS with python bindings, or run the pipeline with\n"
            "--stage fit to use an existing Touchstone file instead."
        ) from exc

    g = cfg["geometry"]
    sim = cfg["simulation"]
    top, layers, st = collect_layers(g["gds"], g.get("topcell"),
                                     layer_names=g.get("layers"))

    fmax = float(sim["f_stop"])
    fdtd = openEMS(NrTS=int(sim.get("max_timesteps", 60000)),
                   EndCriteria=float(sim.get("end_criteria", 1e-5)))
    fdtd.SetGaussExcite((float(sim["f_start"]) + fmax) / 2.0,
                        (fmax - float(sim["f_start"])) / 2.0)
    fdtd.SetBoundaryCond(sim.get("boundary", ["MUR"] * 6))

    csx = ContinuousStructure()
    fdtd.SetCSX(csx)
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-6)                          # model is in micrometres

    # --- conductors -----------------------------------------------------
    all_pts = [p for v in layers.values() for p in v]
    xmin, ymin, xmax, ymax = bounds_of(all_pts)
    for name, polys in layers.items():
        if not polys:
            continue
        lay = st.layers[name]
        sigma = st.materials[lay.material].conductivity
        mat = csx.AddMaterial(name, kappa=sigma)
        for pts in polys:
            mat.AddLinPoly(points=np.asarray(pts).T, norm_dir="z",
                           elevation=lay.zmin, length=lay.thickness, priority=10)

    # --- dielectric stack and substrate ---------------------------------
    pad = float(sim.get("air_padding_um", 200.0))
    zt = max(st.layers[n].zmax for n in layers)
    for d in cfg.get("dielectrics", []):
        m = csx.AddMaterial(d["name"], epsilon=d["epsilon"],
                            kappa=d.get("kappa", 0.0))
        m.AddBox([xmin - pad, ymin - pad, d["zmin"]],
                 [xmax + pad, ymax + pad, d["zmax"]], priority=1)

    # --- mesh ------------------------------------------------------------
    fine = float(sim.get("refined_cellsize_um", 0.5))
    coarse = float(sim.get("cellsize_um", 8.0))
    edges_x, edges_y = edge_coords(all_pts)
    port_x = [float(p[k]) for p in cfg["ports"] for k in ("x0", "x1")]
    port_y = [float(p[k]) for p in cfg["ports"] for k in ("y0", "y1")]
    edges_x = np.concatenate([edges_x, port_x])
    edges_y = np.concatenate([edges_y, port_y])
    grid.AddLine("x", _mesh_lines(xmin, xmax, coarse, edges_x, fine, pad))
    grid.AddLine("y", _mesh_lines(ymin, ymax, coarse, edges_y, fine, pad))
    zs = sorted({st.layers[n].zmin for n in layers} | {st.layers[n].zmax for n in layers})
    z_bg = list(np.arange(-float(sim.get("substrate_um", 280.0)), zt + pad, coarse * 2))
    z_bracket = [z + d for z in zs for d in (-fine, fine)]
    grid.AddLine("z", _merge_z(zs, z_bracket + z_bg, fine))
    grid.SmoothMeshLines("all", coarse, 1.4)

    # --- ports ------------------------------------------------------------
    ports = []
    lay = st.layers[PORT_LAYER]
    for i, p in enumerate(cfg["ports"], start=1):
        start = [p["x0"], p["y0"], lay.zmin]
        stop = [p["x1"], p["y1"], lay.zmax]
        ports.append(fdtd.AddLumpedPort(i, float(p.get("z0", 50.0)), start, stop,
                                        p.get("direction", "y"),
                                        excite=1.0 if i == 1 else 0.0,
                                        priority=50))
    return fdtd, csx, ports, top


def bounds_of(polys):
    a = np.vstack([np.asarray(p) for p in polys])
    return a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()


def edge_coords(polys, tol=2):
    """Unique x and y coordinates of polygon vertices, for mesh refinement.

    `tol` is decimal places in micrometres, so the default (2) snaps to
    10 nm - coarser than any refined mesh cell used here, but fine enough
    to keep every real feature distinct. The old default (6, i.e. 1 pm)
    treated floating-point rotation noise from angled edges as if it were
    real geometry a few nanometres apart, creating phantom near-duplicate
    refinement windows with a near-zero gap between them. OpenEMS then had
    to resolve that gap, driving the timestep down to the attosecond range
    and making the run impossibly slow.
    """
    a = np.vstack([np.asarray(p) for p in polys])
    return np.unique(np.round(a[:, 0], tol)), np.unique(np.round(a[:, 1], tol))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="inspect the GDS geometry an EM run would use")
    ap.add_argument("gds")
    ap.add_argument("--topcell")
    a = ap.parse_args()
    top, layers, st = collect_layers(a.gds, a.topcell)
    print(f"top cell: {top}")
    for n, p in layers.items():
        lay = st.layers[n]
        if p:
            b = bounds_of(p)
            print(f"  {n:<10} {len(p):5d} polys  z {lay.zmin:8.4f}..{lay.zmax:8.4f} um  "
                  f"extent {b[2]-b[0]:7.1f} x {b[3]-b[1]:7.1f} um  "
                  f"sigma {st.materials[lay.material].conductivity:.3g}")
        else:
            print(f"  {n:<10}     0 polys")

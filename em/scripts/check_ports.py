"""Check that each configured lumped port actually lands on conductor.

A lumped port placed in empty space excites nothing: the solver reports
|S11| ~ 1 with no energy decay, and the extracted S-parameters are garbage.
That failure is silent -- openEMS does not warn about it -- so this check
exists to catch it before a multi-hour run.

    python scripts/check_ports.py --config config/inductor_4nH.yaml

Exit status is non-zero if any port misses the metal, so it can gate a run.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_openems import collect_layers                      # noqa: E402
from run_pipeline import _p, load_cfg                         # noqa: E402

__all__ = ["point_in_polygon", "check_ports"]


def point_in_polygon(px, py, pts):
    """Ray-casting test: is (px, py) inside the polygon?"""
    a = np.asarray(pts, dtype=float)
    n = len(a)
    inside = False
    j = n - 1
    for i in range(n):
        if ((a[i, 1] > py) != (a[j, 1] > py)) and (
            px < (a[j, 0] - a[i, 0]) * (py - a[i, 1]) / (a[j, 1] - a[i, 1] + 1e-30) + a[i, 0]
        ):
            inside = not inside
        j = i
    return inside


def _bbox_overlaps(pts, box):
    a = np.asarray(pts, dtype=float)
    x0, y0, x1, y1 = box
    return not (a[:, 0].max() < x0 or a[:, 0].min() > x1
                or a[:, 1].max() < y0 or a[:, 1].min() > y1)


def check_ports(cfg, verbose=True):
    """Return True if every port sits on metal. Prints a per-port report."""
    g = cfg["geometry"]
    _top, layers, _st = collect_layers(_p(cfg, g["gds"]), g.get("topcell"),
                                       layer_names=g.get("layers"))
    metal = [n for n in layers if n.startswith("TopMetal")]
    ok = True
    for i, p in enumerate(cfg["ports"], start=1):
        box = (min(p["x0"], p["x1"]), min(p["y0"], p["y1"]),
               max(p["x0"], p["x1"]), max(p["y0"], p["y1"]))
        cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
        inside = {n: sum(point_in_polygon(cx, cy, q) for q in layers[n]) for n in metal}
        touch = {n: sum(_bbox_overlaps(q, box) for q in layers[n]) for n in metal}
        hit = any(inside.values())
        ok &= hit
        if verbose:
            state = "on metal" if hit else ("TOUCHES BBOX ONLY" if any(touch.values())
                                            else "IN EMPTY SPACE")
            print(f"  port {i}: x {box[0]:8.2f}..{box[2]:8.2f}  "
                  f"y {box[1]:8.2f}..{box[3]:8.2f}  centre ({cx:.2f}, {cy:.2f})  -> {state}")
            for n in metal:
                print(f"           {n:<10} centre-inside {inside[n]:3d}   bbox-overlap {touch[n]:3d}")
    return bool(ok)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = load_cfg(a.config)
    cfg["_dir"] = os.path.dirname(os.path.abspath(a.config))
    print(f"port check: {a.config}")
    ok = check_ports(cfg)
    print("RESULT:", "PASS" if ok else "FAIL - a port misses the conductor")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

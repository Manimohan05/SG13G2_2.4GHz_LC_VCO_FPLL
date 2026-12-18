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
    """Return True if every port bridges a gap in the conductor.

    A lumped port is a source in series with a resistor. For current to flow it
    needs conductor on *both* faces normal to its excitation direction, and the
    span between them has to be a gap - on solid metal the port is shorted out
    (observed: port voltage ~1e-8 V against ~1 V excitation, energy static at
    ~1e-23 with no decay), and in free space it is an open circuit. openEMS
    warns about neither case.
    """
    g = cfg["geometry"]
    _top, layers, _st = collect_layers(_p(cfg, g["gds"]), g.get("topcell"),
                                       layer_names=g.get("layers"))
    metal = [n for n in layers if n.startswith("TopMetal")]

    def in_metal(px, py):
        return {n: sum(point_in_polygon(px, py, q) for q in layers[n]) for n in metal}

    ok = True
    for i, p in enumerate(cfg["ports"], start=1):
        x0, x1 = sorted((float(p["x0"]), float(p["x1"])))
        y0, y1 = sorted((float(p["y0"]), float(p["y1"])))
        d = p.get("direction", "y").lower()
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        eps = 0.05                                   # 50 nm outside each face

        if d == "x":
            a, b = (x0 - eps, cy), (x1 + eps, cy)
        elif d == "y":
            a, b = (cx, y0 - eps), (cx, y1 + eps)
        else:
            raise ValueError(f"port {i}: direction {d!r} must be x or y")

        fa, fb, mid = in_metal(*a), in_metal(*b), in_metal(cx, cy)
        hit_a, hit_b = any(fa.values()), any(fb.values())
        shorted = any(mid.values())
        good = hit_a and hit_b and not shorted
        ok &= good

        if verbose:
            if not (hit_a and hit_b):
                state = "NO CONDUCTOR on %s face - open circuit" % (
                    "neither" if not (hit_a or hit_b) else ("low" if not hit_a else "high"))
            elif shorted:
                state = "SPANS SOLID METAL - port is short-circuited"
            else:
                state = "bridges a gap, conductor on both faces"
            print(f"  port {i} ({d}): x {x0:8.2f}..{x1:8.2f}  y {y0:8.2f}..{y1:8.2f}"
                  f"  -> {state}")
            print(f"           face {a[0]:8.2f},{a[1]:8.2f} metal={sum(fa.values()):2d}   "
                  f"face {b[0]:8.2f},{b[1]:8.2f} metal={sum(fb.values()):2d}   "
                  f"centre metal={sum(mid.values()):2d}")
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

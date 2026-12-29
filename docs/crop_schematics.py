#!/usr/bin/env python3
"""Trim the empty black border off the Xschem schematic exports.

Xschem's "print png" renders the whole canvas, so most exports carry a
wide band of pure background around the circuit - on some cells more than
half the image. This finds the bounding box of everything that is not the
background colour and crops to it, leaving a small margin.

Operates in place on images/schematics/*.png. Safe to re-run: an already
cropped image has no border left to find, so it is left alone.

    python3 docs/crop_schematics.py            # all of images/schematics
    python3 docs/crop_schematics.py a.png b.png
"""
import os
import sys

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEFAULT_DIR = os.path.join(ROOT, "images", "schematics")

MARGIN = 12          # px of background to leave on each side
MIN_TRIM = 8         # skip if it would save less than this many px


def crop_one(path: str) -> str:
    im = Image.open(path)
    rgb = im.convert("RGB")

    # background = the corner pixel; Xschem uses a uniform canvas colour
    bg = rgb.getpixel((0, 0))
    diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg))
    box = diff.getbbox()

    if box is None:
        return "blank, skipped"

    l, t, r, b = box
    w, h = rgb.size
    l = max(0, l - MARGIN)
    t = max(0, t - MARGIN)
    r = min(w, r + MARGIN)
    b = min(h, b + MARGIN)

    if (w - (r - l)) < MIN_TRIM and (h - (b - t)) < MIN_TRIM:
        return f"{w}x{h} already tight"

    im.crop((l, t, r, b)).save(path)
    return f"{w}x{h} -> {r-l}x{b-t}  ({100*(1-((r-l)*(b-t))/(w*h)):.0f}% less area)"


def main() -> None:
    args = sys.argv[1:]
    if args:
        files = [os.path.abspath(a) for a in args]
    else:
        files = sorted(
            os.path.join(DEFAULT_DIR, f)
            for f in os.listdir(DEFAULT_DIR)
            if f.lower().endswith(".png"))

    for p in files:
        print(f"  {os.path.basename(p):52s} {crop_one(p)}")
    print(f"{len(files)} image(s)")


if __name__ == "__main__":
    main()

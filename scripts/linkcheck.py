#!/usr/bin/env python3
"""Check every relative link and anchor in this repository's markdown files.

The README's own claims drift from the archived runs, and a link that quietly
stops resolving is the cheapest version of that problem to catch. This walks
every tracked .md file, resolves each relative link against the file's own
directory, and checks each `#anchor` against the headings and `<a name=...>`
tags of the file it points into.

Handles both heading styles: ATX (`## Title`) and Setext (`Title` over
`=====`). The vendored wrapper documentation uses Setext, so a checker that
only knows ATX reports five anchors broken that are in fact fine.

    python3 scripts/linkcheck.py            # from anywhere in the repo
    python3 scripts/linkcheck.py --root .   # or point it explicitly

Exit status is 1 if anything is broken, so it can gate a commit.
"""
import argparse
import os
import re
import subprocess
import sys

LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
ANCHOR_HTML = re.compile(r'<a\s+name="([^"]+)"', re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$", re.M)
SETEXT = re.compile(r"^(?!\s*$)(.+)\n(?:=+|-+)\s*$", re.M)
SKIP_DIRS = {".git", "runs", "obj_dir", "backups", "node_modules"}


def slug(text):
    """GitHub's heading-to-anchor rule, near enough for our files."""
    t = re.sub(r"<[^>]+>", "", text.strip().lower())
    t = re.sub(r"[^\w\s-]", "", t)
    return re.sub(r"\s+", "-", t).strip("-")


def find_root(start):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                             cwd=start, capture_output=True, text=True)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except OSError:
        pass
    return os.path.abspath(start)


def anchors_of(text):
    a = set(ANCHOR_HTML.findall(text))
    for m in HEADING.finditer(text):
        a.add(slug(m.group(2)))
    for m in SETEXT.finditer(text):
        a.add(slug(m.group(1)))
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = find_root(a.root)

    files = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        files += [os.path.join(dp, f) for f in fn if f.endswith(".md")]

    cache, bad_path, bad_anchor, total = {}, [], [], 0
    for path in sorted(files):
        rel = os.path.relpath(path, root)
        text = open(path, encoding="utf-8", errors="replace").read()
        cache[os.path.abspath(path)] = anchors_of(text)
        base = os.path.dirname(path)
        for label, target in LINK.findall(text):
            total += 1
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                if target[1:] not in cache[os.path.abspath(path)]:
                    bad_anchor.append((rel, label[:40], target))
                continue
            p, _, frag = target.partition("#")
            if not p:
                continue
            full = os.path.normpath(os.path.join(base, p))
            if not os.path.exists(full):
                bad_path.append((rel, label[:40], target))
                continue
            if frag and full.endswith(".md"):
                key = os.path.abspath(full)
                if key not in cache:
                    cache[key] = anchors_of(
                        open(full, encoding="utf-8", errors="replace").read())
                if frag not in cache[key]:
                    bad_anchor.append((rel, label[:40], target))

    print("markdown files: %d, links checked: %d" % (len(files), total))
    for name, items in (("BROKEN PATHS", bad_path), ("BROKEN ANCHORS", bad_anchor)):
        print()
        if items:
            print("%s (%d):" % (name, len(items)))
            for r, l, t in items:
                print("  %-44s [%s] -> %s" % (r, l, t))
        else:
            print("%s: none" % name)
    return 1 if (bad_path or bad_anchor) else 0


if __name__ == "__main__":
    sys.exit(main())

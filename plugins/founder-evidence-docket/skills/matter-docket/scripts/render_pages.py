#!/usr/bin/env python3
"""OPTIONAL. Turn each page of a PDF into a PNG image so a reader can look at the original.

Usage:
  python render_pages.py PDF OUT_DIR [--dpi 130] [--prefix D004]

Needs the PyMuPDF package (imported as fitz). This helper never installs anything and never goes on
the network. If PyMuPDF is absent it says so and exits 2: take a screenshot or photo of each page
instead and put it in the same folder.

Output: OUT_DIR/<prefix>-p01.png ... and one line per page on stdout.
Exit codes: 0 ok; 2 dependency or file missing.
"""
import argparse
import importlib.util
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("out_dir")
    ap.add_argument("--dpi", type=int, default=130)
    ap.add_argument("--prefix", default="page")
    a = ap.parse_args(argv)
    if not os.path.isfile(a.pdf):
        print(f"PDF not found: {a.pdf}", file=sys.stderr)
        return 2
    try:
        found = importlib.util.find_spec("fitz") is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        print("The optional PDF library (PyMuPDF) is not installed on this computer. Nothing was installed. "
              "Take a screenshot of each page instead.", file=sys.stderr)
        return 2
    import fitz
    os.makedirs(a.out_dir, exist_ok=True)
    try:
        with fitz.open(a.pdf) as doc:
            for k, pg in enumerate(doc, 1):
                out = os.path.join(a.out_dir, f"{a.prefix}-p{k:02d}.png")
                pg.get_pixmap(dpi=a.dpi).save(out)
                print(out)
    except Exception as exc:  # not a PDF, or unreadable
        print(f"Could not read the PDF {a.pdf}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

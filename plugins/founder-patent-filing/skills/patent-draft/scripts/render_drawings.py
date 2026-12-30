#!/usr/bin/env python3
"""Render figure SVGs to one PDF, one A4 page per figure, with a headless browser.

NEEDS A PROGRAM BEYOND PYTHON: a Chromium-family browser (Google Chrome, Microsoft Edge or
Chromium) installed on this computer. Pass its path with --browser, or the script looks in the
usual install places. If none is found it stops with exit code 2 and a clear message; then draw
the figures in any drawing tool and export them as one PDF yourself.

Why a browser: figure SVGs often use a style block and arrow markers. A PDF library that reads
SVG itself has been seen to draw every page solid black. The browser prints them as drawn.

Reads SVG_DIR/fig-*.svg in name order (fig-01.svg, fig-02.svg ...). Each page keeps blank margins
(25 mm top and left, 20 mm right and bottom) and carries a centred sheet number ("1/3") at the
top of the usable area, not in the margin. Writes OUT_PDF. Then checks
the PDF without extra libraries: page count equals figure count, and the PDF carries the A4 page
size. It cannot see the pages: open the PDF and look at every page before freezing (black
sheets, cut-off labels, missing numerals). If an office's upload refuses the PDF, re-export it
as a plain greyscale PDF (one page per sheet, no layers, no transparency), compare every page with
the original, and record both hashes in the register.

The browser is started with networking features off and reads only local files in a temporary
folder that is removed afterwards. Standard library only otherwise. Writes only OUT_PDF.
Exit codes: 0 ok, 2 bad input or no browser, 3 refused by a check (page count or size wrong,
or the browser made no file).
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"]


def envelope(digest):
    return {
        "run_id": "draw-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def find_browser(explicit=None):
    if explicit:
        return explicit if pathlib.Path(explicit).is_file() else None
    for c in CANDIDATES:
        if pathlib.Path(c).is_file():
            return c
    for n in NAMES:
        p = shutil.which(n)
        if p:
            return p
    return None


# Blank page margins in mm (top, right, bottom, left). They meet the UK drawing minimum
# (Patents Rules 2007 Schedule 2 paragraph 11: at least 20 top and left, 15 right, 10 bottom)
# and the 20 mm general minimum. Usable area 165 x 252 mm. The sheet number ("1/3") is centred at the top INSIDE the
# usable area, never in the margin.
MARGIN_MM = (25, 20, 20, 25)
SHEET_NO_MM = 8


def print_html(names):
    top, right, bottom, left = MARGIN_MM
    w, h = 210 - left - right, 297 - top - bottom
    head = ("<!doctype html><html><head><meta charset='utf-8'><style>"
            "@page{size:210mm 297mm;margin:%dmm %dmm %dmm %dmm}" % (top, right, bottom, left) +
            "html,body{margin:0;padding:0;background:#fff}"
            ".p{width:%dmm;height:%dmm;page-break-after:always;overflow:hidden}" % (w, h) +
            ".p:last-child{page-break-after:auto}"
            ".n{height:%dmm;line-height:%dmm;text-align:center;font:12pt Arial,sans-serif;color:#000}"
            % (SHEET_NO_MM, SHEET_NO_MM) +
            "img{width:%dmm;height:%dmm;display:block;object-fit:contain}" % (w, h - SHEET_NO_MM) +
            "</style></head><body>")
    total = len(names)
    pages = "".join("<div class='p'><div class='n'>%d/%d</div><img src='%s'></div>" % (i, total, n)
                    for i, n in enumerate(names, 1))
    return head + pages + "</body></html>"


def pdf_facts(data):
    """Count page objects and read the first MediaBox from raw PDF bytes (no library)."""
    pages = len(re.findall(rb"/Type\s*/Page(?!s)", data))
    m = re.search(rb"/MediaBox\s*\[\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\]", data)
    box = [float(x) for x in m.groups()] if m else None
    return pages, box


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("svg_dir")
    ap.add_argument("out_pdf")
    ap.add_argument("--browser", help="path to a Chromium-family browser")
    ap.add_argument("--timeout", type=int, default=180)
    a = ap.parse_args(argv)

    svgs = sorted(pathlib.Path(a.svg_dir).glob("fig-*.svg"))
    if not svgs:
        print(json.dumps({"error": "no fig-*.svg files found"}))
        return 2
    digest = hashlib.sha256(b"".join(s.read_bytes() for s in svgs)).hexdigest()
    res = envelope(digest)
    res["figures"] = len(svgs)
    browser = find_browser(a.browser)
    if not browser:
        res["error"] = ("no Chromium-family browser found; install Chrome, Edge or Chromium and pass --browser, "
                        "or draw the figures in any tool and export one PDF")
        print(json.dumps(res))
        return 2
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="figs-"))
    try:
        for s in svgs:
            shutil.copy(s, tmp / s.name)
        (tmp / "print.html").write_text(print_html([s.name for s in svgs]), encoding="utf-8")
        prof = tmp / "profile"
        prof.mkdir()
        out_tmp = tmp / "out.pdf"
        cmd = [browser, "--headless", "--disable-gpu", "--no-first-run", "--disable-background-networking",
               "--disable-component-update", "--disable-sync", "--disable-extensions", "--no-pdf-header-footer",
               "--user-data-dir=%s" % prof, "--print-to-pdf=%s" % out_tmp, (tmp / "print.html").as_uri()]
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            res["error"] = "browser did not run: %s" % type(e).__name__
            print(json.dumps(res))
            return 3
        if not out_tmp.is_file():
            res["error"] = "browser made no PDF"
            print(json.dumps(res))
            return 3
        out = pathlib.Path(a.out_pdf)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out_tmp, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    data = out.read_bytes()
    pages, box = pdf_facts(data)
    a4 = bool(box) and abs(box[2] - box[0] - 595) <= 3 and abs(box[3] - box[1] - 842) <= 3
    res.update({"pages": pages, "media_box": box, "a4": a4, "bytes": len(data),
                "output_sha256": hashlib.sha256(data).hexdigest(),
                "next": "open the PDF and look at every page before freezing; if the office's upload "
                        "refuses it, re-export as a plain greyscale PDF, compare every page and "
                        "record both hashes"})
    if pages != len(svgs) or not a4:
        res["error"] = "page count or page size does not match"
        print(json.dumps(res))
        return 3
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

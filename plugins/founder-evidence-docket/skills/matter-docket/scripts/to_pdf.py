#!/usr/bin/env python3
"""OPTIONAL. Print the docket page to an A4 PDF with page numbers, using a browser already on this computer.

Usage:
  python to_pdf.py DOCKET_HTML OUT_PDF [--title "Docket title"] [--channel msedge|chrome|chromium]

Needs the playwright package and an installed browser. This helper never installs anything and opens
only the local file you give it. If playwright is absent it says so and exits 2: open the page in any
browser and use Print, Save as PDF instead; the result is the same.

Exit codes: 0 ok; 2 dependency or file missing.
"""
import argparse
import html
import importlib.util
import os
import pathlib
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docket_html")
    ap.add_argument("out_pdf")
    ap.add_argument("--title", default="Docket")
    ap.add_argument("--channel", default="msedge")
    a = ap.parse_args(argv)
    if not os.path.isfile(a.docket_html):
        print(f"Page not found: {a.docket_html}", file=sys.stderr)
        return 2
    try:
        found = importlib.util.find_spec("playwright") is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        print("The optional browser driver (playwright) is not installed on this computer. Nothing was "
              "installed. Open the page in your browser and choose Print, then Save as PDF.", file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright
    src = pathlib.Path(a.docket_html).resolve().as_uri()
    title = html.escape(a.title)
    out_dir = os.path.dirname(os.path.abspath(a.out_pdf))
    os.makedirs(out_dir, exist_ok=True)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel=a.channel)
            pg = b.new_page()
            pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
            pg.goto(src, wait_until="load")
            pg.pdf(path=a.out_pdf, format="A4", print_background=True,
                   margin={"top": "12mm", "bottom": "14mm", "left": "10mm", "right": "10mm"},
                   display_header_footer=True, header_template="<span></span>",
                   footer_template=f'<div style="font-size:8px;width:100%;text-align:center;color:#777">{title}'
                                   ' · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
            b.close()
    except Exception as exc:
        print(f"No browser could be started ({exc}). Use the browser's own Print, Save as PDF.", file=sys.stderr)
        return 2
    print(f"PDF written: {a.out_pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Write the upload files as DOCX and estimate their page counts.

Reads the output of assemble.py (description.md, claims.md, abstract.txt) from IN_DIR and writes
DOCX files into OUT_DIR, laid out for one office:

  --office uk   description.docx (no title in the description; the title goes in the form),
                claims.docx.
                The abstract is typed into the online form as free text: abstract.txt is copied.
  --office sg   description-and-claims.docx ("Description" heading, then "Title of the Invention:
                <title>", the description, a page break, then the claims), abstract.docx.

Layout: A4 portrait, white page, black text, Times New Roman 12 pt, headings bold on their own
line, margins top 2.0 cm, left 2.5 cm, right 2.0 cm, bottom 3.3 cm. The page number is centred
in a footer placed 2.1 cm from the bottom edge, so it sits above the 2.0 cm minimum margin, which
stays blank (IPOS Practice Direction No. 1 of 2025 s.5(9)-(10) and s.6(20)). Line spacing 1.5
unless --line-spacing.

Page numbers run on from the first file to the second, because both offices want one series: the UK
over description and claims (Patents Rules 2007 Schedule 2 para 4), Singapore over description,
claims and abstract. The second file starts after the first file's page count: the estimate, or the
count your word processor shows when you pass it with --first-file-pages.

The page count printed is an ESTIMATE (grade: inferred) from characters per line and lines per
page. The office counts the pages as laid out: open each DOCX in a word processor, read its page
count, and use that figure for fees (grade it confirmed only then).

Written with the Python standard library only (zipfile and XML text); no DOCX library is needed.
If you prefer, export the same text from your own word processor as DOCX instead.
Deterministic: the same input gives byte-identical files. No network. Writes only inside OUT_DIR.
Exit codes: 0 ok, 2 bad input (missing files, unknown office), 3 refused (description empty).
"""
import argparse
import datetime
import hashlib
import json
import math
import pathlib
import shutil
import sys
import zipfile
from xml.sax.saxutils import escape

FIXED_TIME = (2000, 1, 1, 0, 0, 0)
CM = 567  # twips per centimetre (1440 per inch / 2.54, rounded)
MARGINS = {"top": round(2.0 * CM), "left": round(2.5 * CM), "right": round(2.0 * CM), "bottom": round(3.3 * CM)}
FOOTER_DISTANCE = round(2.1 * CM)  # page number above the blank 2.0 cm minimum margin
HEADER_DISTANCE = round(1.0 * CM)
FONT = "Times New Roman"
SIZE_HALF_PT = 24  # 12 pt

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
    '</Types>'
)
ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '</Relationships>'
)
DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rIdF1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
    '</Relationships>'
)
W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" ' \
       'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
FOOTER = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:ftr ' + W_NS + '><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
    '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
    '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
    '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r>'
    '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'
)
PAGE_BREAK = "\f"  # internal marker for a page break in a block list


def envelope(digest):
    return {
        "run_id": "docx-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def blocks_from_markdown(text):
    """Return a list of (kind, text): kind is 'h' heading, 'p' paragraph, or PAGE_BREAK."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            out.append(("h", s.lstrip("#").strip()))
        else:
            out.append(("p", s))
    return out


def run_xml(text, bold=False):
    rpr = '<w:rPr><w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/>%s<w:sz w:val="%d"/></w:rPr>' % (
        FONT, FONT, FONT, "<w:b/>" if bold else "", SIZE_HALF_PT)
    return '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, escape(text))


def document_xml(blocks, line_spacing, first_page=1):
    line = int(round(240 * line_spacing))
    body = []
    for kind, text in blocks:
        if kind == PAGE_BREAK:
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            continue
        after = 240 if kind == "h" else 120
        ppr = '<w:pPr><w:spacing w:after="%d" w:line="%d" w:lineRule="auto"/></w:pPr>' % (after, line)
        body.append("<w:p>%s%s</w:p>" % (ppr, run_xml(text, bold=(kind == "h"))))
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdF1"/>'
            '<w:pgSz w:w="11906" w:h="16838" w:orient="portrait"/>'
            '<w:pgMar w:top="%d" w:right="%d" w:bottom="%d" w:left="%d" w:header="%d" w:footer="%d" w:gutter="0"/>'
            '<w:pgNumType w:start="%d"/>'
            '</w:sectPr>') % (MARGINS["top"], MARGINS["right"], MARGINS["bottom"], MARGINS["left"],
                              HEADER_DISTANCE, FOOTER_DISTANCE, first_page)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document ' + W_NS + '><w:body>'
            + "".join(body) + sect + "</w:body></w:document>")


def write_docx(path, blocks, line_spacing, first_page=1):
    parts = [("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", ROOT_RELS),
             ("word/_rels/document.xml.rels", DOC_RELS), ("word/document.xml", document_xml(blocks, line_spacing, first_page)),
             ("word/footer1.xml", FOOTER)]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts:
            zi = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data.encode("utf-8"))


def estimate_pages(blocks, chars_per_line=88, lines_per_page=34):
    """Estimated laid-out pages. A heading counts as 2 lines; each paragraph rounds up to whole
    lines; a page break starts a new page. Defaults fit A4, the margins above, 12 pt, 1.5 spacing.
    Known answer: 68 paragraphs of 176 characters = 136 lines = 4 pages exactly."""
    pages, lines = 0, 0
    for kind, text in blocks:
        if kind == PAGE_BREAK:
            if lines:
                pages += math.ceil(lines / lines_per_page)
            lines = 0
            continue
        lines += 2 if kind == "h" else max(1, math.ceil(len(text) / chars_per_line))
    if lines:
        pages += math.ceil(lines / lines_per_page)
    return pages


def page_count(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("in_dir", help="folder with description.md, claims.md, abstract.txt (from assemble.py)")
    ap.add_argument("out_dir")
    ap.add_argument("--office", required=True, choices=["uk", "sg"])
    ap.add_argument("--line-spacing", type=float, default=1.5)
    ap.add_argument("--first-file-pages", type=page_count, metavar="N",
                    help="pages your word processor shows for the first file; the second file's numbers start after it")
    a = ap.parse_args(argv)

    src = pathlib.Path(a.in_dir)
    need = ["description.md", "claims.md", "abstract.txt"]
    missing = [f for f in need if not (src / f).is_file()]
    if missing:
        print(json.dumps({"error": "missing input files", "missing": missing}))
        return 2
    texts = {f: (src / f).read_text(encoding="utf-8") for f in need}
    counted = "%d|" % a.first_file_pages if a.first_file_pages else ""
    digest = hashlib.sha256(("%s|%s|%s" % (a.office, a.line_spacing, counted) + "".join(texts[f] for f in need)).encode("utf-8")).hexdigest()
    res = envelope(digest)
    desc_blocks = blocks_from_markdown(texts["description.md"])
    if not any(k == "p" for k, _ in desc_blocks):
        res["error"] = "description has no paragraphs"
        print(json.dumps(res))
        return 3
    title = desc_blocks[0][1] if desc_blocks and desc_blocks[0][0] == "h" else ""
    body = desc_blocks[1:] if title else desc_blocks
    claim_blocks = [("h", "Claims")] + [b for b in blocks_from_markdown(texts["claims.md"]) if b[0] == "p"]
    abstract = texts["abstract.txt"].strip()

    out = pathlib.Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    if a.office == "uk":
        made["description.docx"] = body
        made["claims.docx"] = claim_blocks
        shutil.copyfile(src / "abstract.txt", out / "abstract.txt")
    else:
        head = [("h", "Description"), ("p", "Title of the Invention: %s" % title)] if title else [("h", "Description")]
        made["description-and-claims.docx"] = head + body + [(PAGE_BREAK, "")] + claim_blocks
        made["abstract.docx"] = [("h", "Abstract"), ("p", abstract)]
    res["office"] = a.office
    res["files"] = []
    starts = [1, 1 + (a.first_file_pages or estimate_pages(next(iter(made.values()))))]
    for (name, blocks), first_page in zip(made.items(), starts):
        p = out / name
        write_docx(p, blocks, a.line_spacing, first_page)
        res["files"].append({"name": name, "bytes": p.stat().st_size,
                             "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                             "pages_estimate": estimate_pages(blocks), "grade": "inferred",
                             "first_page_number": first_page})
    first, second = res["files"]
    res["page_numbers"] = {
        "second_file": second["name"], "starts_at": second["first_page_number"],
        "grade": "confirmed" if a.first_file_pages else "inferred",
        "check": "both offices want one run of page numbers over the two files. " + (
            "The start follows the page count you gave for %s." % first["name"] if a.first_file_pages else
            "The start follows the estimate for %s: open it in a word processor, and if it does not show %d page(s) "
            "build again with --first-file-pages and the count it shows." % (first["name"], first["pages_estimate"]))}
    res["description_pages_estimate"] = estimate_pages([("h", "Description")] + body)
    res["abstract_words"] = len(abstract.split())
    res["note"] = "page counts are estimates; open each DOCX in a word processor and use its count for fees"
    res["confidence"] = {
        "level": "medium",
        "reason": "files built and their contents confirmed; the page count is inferred from an estimate",
        "weight_by_grade": 0.75,
        "oldest_reading_days": None,
        "moves_most": "page-count",
    }
    res["what_would_make_this_real"] = [{
        "rank": 1, "id": "page-count", "grade": "inferred",
        "settles_with": "the page count shown when the description file is opened in a word processor",
        "hand_over": "paste the number or a screenshot of the status bar",
        "changes": "excess-page fee at examination, and the page number the second file starts at"}]
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

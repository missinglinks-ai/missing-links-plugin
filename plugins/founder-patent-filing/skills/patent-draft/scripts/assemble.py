#!/usr/bin/env python3
"""Assemble the application from its section files, once, after the last fix.

Reads from WORK_DIR:
  09-abstract.md                 first line "Title: <title>", then the abstract paragraph(s)
  05-background.md               technical field and background
  06-summary.md                  summary (aspects and embodiments)
  07a-brief-drawings.md          one line per figure (optional; omit when filing without drawings)
  07-detailed-description.md     detailed description
  08-claims.md                   claims, each starting "1. " or "Claim 1:" on a new line

Writes to OUT_DIR:
  description.md      title, sections in office order, every body paragraph numbered [0001]...
  claims.md           the claims, unchanged
  abstract.txt        the abstract paragraph (typed or uploaded separately)
  paragraph-map.tsv   final number, source file, line number (to trace a finding back)

Every non-blank line that is not a heading is one paragraph. A marker already at the start of
a line ("[P] ", "[D0001] ", "[0001] ") is replaced by the final number.

Prints a JSON summary (paragraphs, claims, words, abstract words, sha256 of each output). It never
prints the draft text. Standard library only. No network. Writes only inside OUT_DIR.
Exit codes: 0 ok, 2 bad input (missing section or title), 3 refused (abstract over the word
limit, or no claims found).
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

MARK_RE = re.compile(r"^\[(?:P|D\d{4}[a-z]?|\d{4}[a-z]?)\]\s*")
CLAIM_RE = re.compile(r"(?m)^(?:\d+\.\s|Claim\s+\d+\s*:)")
SECTIONS = [
    ("05-background.md", None),
    ("06-summary.md", "Summary"),
    ("07a-brief-drawings.md", "Brief Description of the Drawings"),
    ("07-detailed-description.md", "Detailed Description"),
]


def envelope(digest):
    return {
        "run_id": "assemble-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def parse_abstract(text):
    title, body = None, []
    for line in text.splitlines():
        if title is None and line.lower().startswith("title:"):
            title = line.split(":", 1)[1].strip()
        elif line.strip() and not line.startswith("#"):
            body.append(line.strip())
    return title, " ".join(body)


def number_section(lines, src, start, pmap):
    """lines: (line number in the source file, text) pairs, so the map still points at the right line
    after the section's own heading has been taken out."""
    out, n = [], start
    for i, line in lines:
        if not line.strip() or line.startswith("#"):
            out.append(line)
            continue
        n += 1
        out.append("[%04d] %s" % (n, MARK_RE.sub("", line)))
        pmap.append("%04d\t%s\t%d" % (n, src, i))
    return out, n


def build(texts, heading_titles=True):
    """texts: dict filename -> text. Returns (description, claims, abstract, pmap, title)."""
    title, abstract = parse_abstract(texts["09-abstract.md"])
    if not title:
        raise ValueError("09-abstract.md has no 'Title:' line")
    doc, n, pmap = ["# " + title, ""], 0, []
    for name, heading in SECTIONS:
        if name not in texts:
            continue
        lines = list(enumerate(texts[name].rstrip("\n").splitlines(), 1))
        if heading:
            lines = [(i, l) for i, l in lines if not re.match(r"#+\s*" + re.escape(heading) + r"\s*$", l, re.I)]
            doc += ["## " + heading, ""]
        body, n = number_section(lines, name, n, pmap)
        doc += body + [""]
    description = "\n".join(doc).rstrip() + "\n"
    claims = texts["08-claims.md"].rstrip() + "\n"
    return description, claims, abstract + "\n", pmap, title


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--abstract-limit", type=int, default=150, help="maximum abstract words (default 150)")
    a = ap.parse_args(argv)

    w = pathlib.Path(a.work_dir)
    need = ["09-abstract.md", "05-background.md", "06-summary.md", "07-detailed-description.md", "08-claims.md"]
    missing = [f for f in need if not (w / f).is_file()]
    if missing:
        print(json.dumps({"error": "missing section files", "missing": missing}))
        return 2
    names = need + (["07a-brief-drawings.md"] if (w / "07a-brief-drawings.md").is_file() else [])
    texts = {f: (w / f).read_text(encoding="utf-8") for f in names}
    digest = hashlib.sha256("".join(texts[f] for f in sorted(texts)).encode("utf-8")).hexdigest()
    res = envelope(digest)
    try:
        description, claims, abstract, pmap, title = build(texts)
    except ValueError as e:
        res["error"] = str(e)
        print(json.dumps(res))
        return 2
    n_claims = len(CLAIM_RE.findall(claims))
    abs_words = len(abstract.split())
    res.update({"paragraphs": len(pmap), "claims": n_claims, "description_words": len(description.split()),
                "abstract_words": abs_words, "title_words": len(title.split()),
                "with_drawings_section": "07a-brief-drawings.md" in texts})
    if n_claims == 0:
        res["error"] = "no claims found (each claim must start '1. ' or 'Claim 1:' on its own line)"
        print(json.dumps(res))
        return 3
    if abs_words > a.abstract_limit:
        res["error"] = "abstract has %d words, over the limit of %d" % (abs_words, a.abstract_limit)
        print(json.dumps(res))
        return 3
    o = pathlib.Path(a.out_dir)
    o.mkdir(parents=True, exist_ok=True)
    files = {"description.md": description, "claims.md": claims, "abstract.txt": abstract,
             "paragraph-map.tsv": "final\tsource\tline\n" + "\n".join(pmap) + "\n"}
    res["outputs"] = {}
    for name, body in files.items():
        (o / name).write_text(body, encoding="utf-8")
        res["outputs"][name] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    res["confidence"] = {
        "level": "high",
        "reason": "paragraph, claim and abstract word counts are read from the assembled text (confirmed)",
        "weight_by_grade": 1.0,
        "oldest_reading_days": None,
        "moves_most": None,
    }
    res["what_would_make_this_real"] = []
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

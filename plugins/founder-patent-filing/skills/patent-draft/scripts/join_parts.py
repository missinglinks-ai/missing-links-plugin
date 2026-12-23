#!/usr/bin/env python3
"""Stitch the parts of a detailed description into one file.

Reads every file named NN-*.md in PARTS_DIR (NN is a number giving the order), joins them in
number order, and renumbers each paragraph that starts with the marker "[P] " as [D0001],
[D0002] and so on across all parts. Headings (lines starting with #) are kept as they are.

Writes OUT_FILE and prints a JSON summary: parts read, paragraphs numbered, words, lines that
carry text but no [P] marker (a sign a writer forgot the marker), and the sha256 of the output.
It never prints the draft text.

Standard library only. No network. Writes only OUT_FILE.
Exit codes: 0 ok, 2 bad input (no parts, unreadable folder), 3 refused (a gap in part numbers
unless --allow-gaps).
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

PART_RE = re.compile(r"^(\d+)-.*\.md$")


def envelope(inputs_digest):
    return {
        "run_id": "join-" + inputs_digest[:12],
        "inputs_sha256": inputs_digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def join(parts):
    """parts: list of (number, text). Returns (joined_text, stats)."""
    out, n, words, unmarked, per = [], 0, 0, 0, []
    for num, text in parts:
        n0, w0 = n, words
        for line in text.splitlines():
            if line.startswith("[P] "):
                n += 1
                body = line[4:]
                words += len(body.split())
                line = "[D%04d] %s" % (n, body)
            elif line.strip() and not line.startswith("#"):
                unmarked += 1
                words += len(line.split())
            out.append(line)
        out.append("")
        per.append({"part": num, "paragraphs": n - n0, "words": words - w0})
    joined = "\n".join(out).rstrip() + "\n"
    return joined, {"paragraphs": n, "words": words, "lines_without_marker": unmarked, "per_part": per}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts_dir", help="folder holding NN-*.md part files")
    ap.add_argument("out_file", help="where to write the joined description")
    ap.add_argument("--allow-gaps", action="store_true", help="do not refuse when part numbers skip")
    a = ap.parse_args(argv)

    d = pathlib.Path(a.parts_dir)
    if not d.is_dir():
        print(json.dumps({"error": "parts_dir is not a folder"}))
        return 2
    found = []
    for p in d.iterdir():
        m = PART_RE.match(p.name)
        if m and p.is_file():
            found.append((int(m.group(1)), p))
    if not found:
        print(json.dumps({"error": "no NN-*.md part files found"}))
        return 2
    found.sort(key=lambda t: (t[0], t[1].name))
    nums = [n for n, _ in found]
    gaps = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
    texts = [(n, p.read_text(encoding="utf-8")) for n, p in found]
    digest = hashlib.sha256("".join(t for _, t in texts).encode("utf-8")).hexdigest()
    result = envelope(digest)
    result["parts"] = len(found)
    result["missing_part_numbers"] = gaps
    if gaps and not a.allow_gaps:
        result["error"] = "part numbers have gaps; add the missing parts or pass --allow-gaps"
        print(json.dumps(result))
        return 3
    joined, stats = join(texts)
    out = pathlib.Path(a.out_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(joined, encoding="utf-8")
    result.update(stats)
    result["output_sha256"] = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

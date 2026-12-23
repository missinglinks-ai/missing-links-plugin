#!/usr/bin/env python3
"""Count the words the drafting and lodging rules ban, and say where they are.

Checks each FILE given:
  LA1   "the invention", "the present invention", "preferred", "preferably"
  LA2   absolutes and emphasis: always, never, only, must, critical, essential, key, necessarily,
        crucial, vital, solely, exclusively; and words in capitals of four or more letters
        (FIG and FIGS are allowed)
  LA4   drafting notes: TODO, FIXME, TBD, square-bracket placeholders that are not paragraph or
        claim markers, backticks, file names ending .md .py .json .txt
  OWN   statements of the applicant's own earlier use or measured results: "has been deployed",
        "was released", "in production", "since 2025", "our users", "in our tests".
        Text that is filed must not say the invention was already used, released or shown, and
        states a result only when the record behind it is in the working folder. Hits in the
        background, where earlier work by others is described, are expected; a person reads them
        and keeps them.

Prints counts and locations (file, line number, nearest paragraph marker) only, never the text.
A person reads every hit: some LA2 words are correct where the point is a real absolute.

Standard library only. No network. Writes nothing.
Exit codes: 0 ok (counts printed), 2 bad input (a file is missing), 3 refused with --strict when
any LA1 or LA4 hit is found (those must be zero before lodging).
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

PATTERNS = {
    "LA1": (re.compile(r"\b(the\s+(present\s+)?invention|preferred|preferably)\b", re.I), None),
    "LA2": (re.compile(r"\b(always|never|only|must|critical|essential|key|necessarily|crucial|vital|solely|exclusively)\b", re.I), None),
    "LA2caps": (re.compile(r"\b[A-Z]{4,}\b"), {"FIGS"}),
    "OWN": (re.compile(r"\b((has|have|had) been (deployed|released|launched|running|used|in use|in production|available)|(was|were) (deployed|released|launched|shown|demonstrated|published)|in production|since (19|20)\d\d|(our|existing|current) users|in our (tests|trials|deployment))\b", re.I), None),
    "LA4": (re.compile(r"(TODO|FIXME|TBD|`|\[(?!\d{4}[a-z]?\]|D\d{4}[a-z]?\]|P\]|Claim\s+\d+\]|Fig\.?\s*\d+\])[^\]]*\]|\b\w+\.(?:md|py|json|txt)\b)"), None),
}
MARK = re.compile(r"^\[(\d{4}[a-z]?|D\d{4}[a-z]?|P)\]")
CLAIM = re.compile(r"^(\d+)\.\s|^Claim\s+(\d+)\s*:")


def envelope(digest):
    return {
        "run_id": "wording-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def scan(text, name):
    res = {k: {"n": 0, "where": []} for k in PATTERNS}
    cur = "-"
    for i, line in enumerate(text.splitlines(), 1):
        m = MARK.match(line)
        if m:
            cur = m.group(1)
        else:
            c = CLAIM.match(line)
            if c:
                cur = "claim " + (c.group(1) or c.group(2))
        for k, (pat, allow) in PATTERNS.items():
            hits = [h for h in pat.finditer(line) if not (allow and h.group(0) in allow)]
            if hits:
                res[k]["n"] += len(hits)
                if len(res[k]["where"]) < 200:
                    res[k]["where"].append("%s:%d (%s)" % (name, i, cur))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--strict", action="store_true", help="exit 3 if any LA1 or LA4 hit")
    a = ap.parse_args(argv)

    paths = [pathlib.Path(f) for f in a.files]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        print(json.dumps({"error": "files not found", "missing": missing}))
        return 2
    texts = [(p.name, p.read_text(encoding="utf-8")) for p in paths]
    res = envelope(hashlib.sha256("".join(t for _, t in texts).encode("utf-8")).hexdigest())
    res["files"] = {name: scan(text, name) for name, text in texts}
    totals = {k: sum(f[k]["n"] for f in res["files"].values()) for k in PATTERNS}
    res["totals"] = totals
    print(json.dumps(res, indent=1))
    if a.strict and (totals["LA1"] or totals["LA4"]):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

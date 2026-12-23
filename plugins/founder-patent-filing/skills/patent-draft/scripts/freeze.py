#!/usr/bin/env python3
"""Freeze the filing pack with a sha256 baseline, and verify it before lodging.

  freeze.py baseline PACK_DIR BASELINE_FILE   hash every file under PACK_DIR, write the baseline
  freeze.py verify   PACK_DIR BASELINE_FILE   re-hash and compare; any change, addition or
                                              missing file is refused

The baseline file uses the same line format as `sha256sum` ("<hash>  <relative/path>"), so it
can also be checked with that tool. The baseline file itself is skipped if it sits inside the
pack folder. Use it twice: after the last fix passes (freeze), and immediately before the user
uploads (verify), so only the reviewed files are lodged.

Standard library only. No network. Writes only BASELINE_FILE (baseline mode).
Exit codes: 0 ok, 2 bad input (folder or baseline missing, empty pack), 3 refused (verify found
a difference).
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import sys


def envelope(digest):
    return {
        "run_id": "freeze-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }


def hash_tree(root, skip=None):
    rows = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and (skip is None or p.resolve() != skip.resolve()):
            rows[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return rows


def combined(rows):
    return hashlib.sha256("".join("%s  %s\n" % (h, n) for n, h in sorted(rows.items())).encode("utf-8")).hexdigest()


def read_baseline(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, name = line.split("  ", 1)
            rows[name.lstrip("*")] = h
    return rows


def compare(base, now):
    changed = sorted(n for n in base if n in now and base[n] != now[n])
    missing = sorted(n for n in base if n not in now)
    added = sorted(n for n in now if n not in base)
    return changed, missing, added


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["baseline", "verify"])
    ap.add_argument("pack_dir")
    ap.add_argument("baseline_file")
    a = ap.parse_args(argv)

    root = pathlib.Path(a.pack_dir)
    bfile = pathlib.Path(a.baseline_file)
    if not root.is_dir():
        print(json.dumps({"error": "pack_dir is not a folder"}))
        return 2
    now = hash_tree(root, skip=bfile)
    if not now:
        print(json.dumps({"error": "pack folder is empty"}))
        return 2
    res = envelope(combined(now))
    res["files"] = len(now)
    if a.mode == "baseline":
        bfile.parent.mkdir(parents=True, exist_ok=True)
        bfile.write_text("".join("%s  %s\n" % (h, n) for n, h in sorted(now.items())), encoding="utf-8")
        res["baseline"] = str(bfile)
        res["pack_sha256"] = combined(now)
        print(json.dumps(res, indent=1))
        return 0
    if not bfile.is_file():
        res["error"] = "baseline file not found"
        print(json.dumps(res))
        return 2
    base = read_baseline(bfile)
    changed, missing, added = compare(base, now)
    res.update({"changed": changed, "missing": missing, "added": added,
                "match": not (changed or missing or added)})
    diff = changed + missing + added
    res["confidence"] = {
        "level": "high" if res["match"] else "low",
        "reason": ("every file matches the frozen baseline (confirmed)" if res["match"]
                   else "%d file(s) differ from the frozen baseline" % len(diff)),
        "weight_by_grade": 1.0 if res["match"] else 0.0,
        "oldest_reading_days": None,
        "moves_most": diff[0] if diff else None,
    }
    res["what_would_make_this_real"] = [] if res["match"] else [{
        "rank": 1, "id": "frozen-pack", "grade": "open",
        "settles_with": "re-run the final gate on the changed files, then freeze again",
        "hand_over": "ask Claude to re-check the changed lines only",
        "changes": "whether the reviewed files are the ones lodged"}]
    print(json.dumps(res, indent=1))
    return 0 if res["match"] else 3


if __name__ == "__main__":
    sys.exit(main())

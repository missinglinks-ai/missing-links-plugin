#!/usr/bin/env python3
"""Inventory an evidence folder: fingerprint every file, merge copies, and give each unique file an ID
that never changes.

Usage:
  python inventory_dedupe.py EVIDENCE_DIR REGISTER_JSON [--now 2033-01-31T09:00:00Z]

What it does:
  * Reads every file under EVIDENCE_DIR and takes its SHA-256 fingerprint.
  * The same bytes saved under several names (chat exports and phone captures do this) become one
    row that lists every path.
  * IDs are append-only. A file already in REGISTER_JSON keeps its ID. New files get the next number,
    in order of their relative path. Audio gets a V number (V001), a WhatsApp chat export ("WhatsApp
    Chat ....txt" or "_chat.txt") a C number (C1), everything else a D number (D001). A missing
    output folder is created.
  * A file that has disappeared stays in the register with "missing": true. Rows are never deleted,
    and any field you added by hand (title, restricted, notes) is kept.

Output: the updated REGISTER_JSON, and a JSON summary on stdout with run_id, inputs_sha256 and
generated_at. Standard library only; no network.

Exit codes: 0 ok; 2 bad input (folder missing, register unreadable).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

AUDIO = {".ogg", ".opus", ".m4a", ".mp3", ".aac", ".wav", ".amr"}


def is_chat(path):
    n = path.rsplit("/", 1)[-1]
    return (n.startswith("WhatsApp Chat") and n.endswith(".txt")) or n == "_chat.txt"
SKIP_NAMES = {"Thumbs.db", ".DS_Store", "desktop.ini"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(root):
    """Return {sha: {"paths": [...], "size": n, "ext": ".pdf"}} for every file under root."""
    found = {}
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            if f in SKIP_NAMES:
                continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            sha = sha256_file(p)
            row = found.setdefault(sha, {"paths": [], "size": os.path.getsize(p),
                                         "ext": os.path.splitext(f)[1].lower()})
            row["paths"].append(rel)
    for row in found.values():
        row["paths"].sort()
    return found


def next_number(rows, prefix):
    nums = [int(r["id"][1:]) for r in rows if r.get("id", "").startswith(prefix) and r["id"][1:].isdigit()]
    return max(nums + [0]) + 1


def update_register(register, found):
    """Merge a scan into the register. Returns (register, added_ids, missing_ids)."""
    by_sha = {r["sha"]: r for r in register}
    added, missing = [], []
    for r in register:
        if r["sha"] in found:
            r["paths"] = found[r["sha"]]["paths"]
            r["copies"] = len(r["paths"])
            r.pop("missing", None)
        elif not r.get("missing"):
            r["missing"] = True
            missing.append(r["id"])
    new = [(v["paths"][0], sha, v) for sha, v in found.items() if sha not in by_sha]
    new.sort()
    counters = {k: next_number(register, k) for k in ("D", "V", "C")}
    for first_path, sha, v in new:
        prefix = "V" if v["ext"] in AUDIO else "C" if is_chat(first_path) else "D"
        rid = f"{prefix}{counters[prefix]}" if prefix == "C" else f"{prefix}{counters[prefix]:03d}"
        counters[prefix] += 1
        register.append({"id": rid, "sha": sha, "name": os.path.basename(first_path), "ext": v["ext"],
                         "size": v["size"], "paths": v["paths"], "copies": len(v["paths"]),
                         "kind": {"V": "voice", "C": "chat"}.get(prefix, "document")})
        added.append(rid)
    return register, added, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("evidence_dir")
    ap.add_argument("register_json")
    ap.add_argument("--now", help="timestamp to record (ISO, UTC); default: the current time")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.evidence_dir):
        print(f"Evidence folder not found: {a.evidence_dir}", file=sys.stderr)
        return 2
    register = []
    if os.path.exists(a.register_json):
        try:
            with open(a.register_json, encoding="utf-8") as fh:
                register = json.load(fh)
            if not (isinstance(register, list) and all(
                    isinstance(r, dict) and isinstance(r.get("sha"), str) and isinstance(r.get("id"), str)
                    and re.fullmatch(r"[DVC]\d+", r["id"]) and isinstance(r.get("paths", []), list)
                    and all(isinstance(x, str) for x in r.get("paths", [])) for r in register)):
                raise ValueError("a row lacks a sha, an id like D001 or a list of paths")   # not assert: -O drops it
        except (OSError, ValueError) as exc:
            print(f"Register is not a JSON list of register rows: {a.register_json} ({exc})", file=sys.stderr)
            return 2
    try:
        found = scan(a.evidence_dir)
        files_seen = sum(len(v["paths"]) for v in found.values())
        register, added, missing = update_register(register, found)
        register.sort(key=lambda r: (r["id"][0], int(r["id"][1:])))
        folder = os.path.dirname(os.path.abspath(a.register_json))
        os.makedirs(folder, exist_ok=True)
        with open(a.register_json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(register, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
    except (OSError, KeyError, ValueError) as exc:
        print(f"Could not build the register: {exc}", file=sys.stderr)
        return 2
    inputs = hashlib.sha256("\n".join(sorted(found)).encode()).hexdigest()
    now = a.now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(json.dumps({"run_id": inputs[:12], "inputs_sha256": inputs, "generated_at": now,
                      "files_seen": files_seen, "unique": len(found), "added": added,
                      "now_missing": missing, "register_rows": len(register)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

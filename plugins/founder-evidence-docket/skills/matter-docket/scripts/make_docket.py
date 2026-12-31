#!/usr/bin/env python3
"""Build every docket file in ONE command: register, chat tables and the dated page.

Usage:
  python make_docket.py EVIDENCE_DIR DOCKET_JSON OUT_DIR --date-order dmy|mdy|ymd
                        [--today 2033-04-20] [--stale-days 14] [--tokens THEIR_COLOURS.css]

What it does, each step on its own (one failing step never stops the others):
  1. register: fingerprints every file under EVIDENCE_DIR into OUT_DIR/register.json. IDs already
     there are kept; new files get the next free number (papers D001.., voice notes V001.., in the
     order of their paths). Duplicates share one ID.
  2. chats: every WhatsApp export under EVIDENCE_DIR ("WhatsApp Chat ....txt" or "_chat.txt") becomes
     OUT_DIR/chats/<name>.tsv (time, speaker, media type, file, text).
  3. page: DOCKET_JSON becomes OUT_DIR/docket-<today>.html. An older docket-*.html in OUT_DIR moves to
     OUT_DIR/earlier/ (kept, never deleted).
  4. ID check: a paper in DOCKET_JSON that names its "file" is compared with the register; any
     difference is listed (nothing is renumbered).

OUT_DIR and its sub-folders are created. A short plain summary is printed first, then the full JSON
summary is written to OUT_DIR/build-summary.json (run_id, inputs_sha256, generated_at, confidence,
the ranked "what would make this real" list, warnings).

Pass --today: the page's stale banner and passed-date banners are worked out from it.
Standard library only; no network. Exit codes: 0 page built (warnings may be listed); 2 bad input
or the page could not be built; 3 the page was refused by a check (the reason is printed).
"""
import argparse
import contextlib
import datetime as dt
import glob
import importlib.util
import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def call(mod, argv):
    """Run a sibling script's main(argv); return (exit code, stdout text, stderr text)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = mod.main(argv)
        except SystemExit as exc:  # argparse errors
            code = exc.code if isinstance(exc.code, int) else 2
        except Exception as exc:  # never a traceback to the user
            print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
            code = 2
    return code, out.getvalue(), err.getvalue().strip()


def chat_files(evidence_dir):
    found = []
    for p in glob.glob(os.path.join(evidence_dir, "**", "*.txt"), recursive=True):
        n = os.path.basename(p)
        if n.startswith("WhatsApp Chat") or n == "_chat.txt":
            found.append(p)
    return sorted(found)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("evidence_dir")
    ap.add_argument("docket_json")
    ap.add_argument("out_dir")
    ap.add_argument("--date-order", required=True, choices=["dmy", "mdy", "ymd"])
    ap.add_argument("--today", help="date to build as (YYYY-MM-DD); default: today")
    ap.add_argument("--stale-days", type=int, default=14)
    ap.add_argument("--tokens", help="the person's own colours for the page: a CSS file that sets colours, nothing else (see look.py)")
    a = ap.parse_args(argv)
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        print(f"--today must be YYYY-MM-DD, got {a.today!r}", file=sys.stderr)
        return 2
    if a.tokens:  # before anything is written or moved: a colours file that is refused leaves the folder as it was
        try:
            load("look").tokens(a.tokens)
        except (OSError, ValueError) as exc:
            print(f"Bad input: {exc}", file=sys.stderr)
            return 2
    try:
        os.makedirs(os.path.join(a.out_dir, "chats"), exist_ok=True)
    except OSError as exc:
        print(f"Could not create the output folder: {exc}", file=sys.stderr)
        return 2
    warnings, summary = [], {"steps": {}}

    # 1. register
    reg_path = os.path.join(a.out_dir, "register.json")
    code, out, err = call(load("inventory_dedupe"), [a.evidence_dir, reg_path])
    summary["steps"]["register"] = {"exit": code, "file": reg_path if code == 0 else None}
    if code:
        warnings.append(f"register not built: {err or 'exit ' + str(code)}")
    register = []
    if code == 0:
        with open(reg_path, encoding="utf-8") as fh:
            register = json.load(fh)

    # 2. chats
    chats = []
    parser = load("parse_chat_export")
    for p in (chat_files(a.evidence_dir) if os.path.isdir(a.evidence_dir) else []):
        tsv = os.path.join(a.out_dir, "chats", os.path.splitext(os.path.basename(p))[0] + ".tsv")
        c, o, e = call(parser, [p, "--date-order", a.date_order, "--media-dir", os.path.dirname(p), "--tsv", tsv])
        row = {"chat": os.path.relpath(p, a.evidence_dir), "exit": c}
        if c == 0:
            info = json.loads(o)
            row.update(tsv=tsv, messages=info["messages"], attachments_missing=info["attachments_missing"])
        else:
            warnings.append(f"chat not read ({row['chat']}): {e}")
        chats.append(row)
    summary["steps"]["chats"] = chats

    # 3. page (older pages kept under earlier/)
    page = os.path.join(a.out_dir, f"docket-{today.isoformat()}.html")
    moved = []
    for old in glob.glob(os.path.join(a.out_dir, "docket-*.html")):
        if os.path.abspath(old) != os.path.abspath(page):
            os.makedirs(os.path.join(a.out_dir, "earlier"), exist_ok=True)
            shutil.move(old, os.path.join(a.out_dir, "earlier", os.path.basename(old)))
            moved.append(os.path.basename(old))
    code, out, err = call(load("build_docket"), [a.docket_json, page, "--today", today.isoformat(),
                                                 "--stale-days", str(a.stale_days),
                                                 "--evidence-dir", os.path.abspath(a.evidence_dir),
                                                 *(["--tokens", a.tokens] if a.tokens else [])])
    summary["steps"]["page"] = {"exit": code, "file": page if code == 0 else None, "earlier_moved": moved}
    built = json.loads(out) if code == 0 else {}

    # 4. ID check
    if code == 0 and register:
        by_path = {os.path.normcase(os.path.normpath(p)): r["id"] for r in register for p in r.get("paths", [])}
        with open(a.docket_json, encoding="utf-8-sig") as fh:
            d = json.load(fh)
        for doc in d.get("documents", []) + d.get("voice", []):
            f = doc.get("file")
            if f:
                rel = os.path.relpath(f, a.evidence_dir) if os.path.isabs(f) or os.path.exists(f) else f
                rid = by_path.get(os.path.normcase(os.path.normpath(f))) or \
                    by_path.get(os.path.normcase(os.path.normpath(rel)))
                if rid is None:
                    warnings.append(f"{doc.get('id')}: file {f!r} is not in the register")
                elif rid != doc.get("id"):
                    warnings.append(f"{doc.get('id')}: the register calls {f!r} {rid}")

    summary.update({k: built.get(k) for k in ("run_id", "inputs_sha256", "confidence", "banners",
                                              "what_would_make_this_real") if built})
    summary.update({"generated_at": today.isoformat(), "warnings": warnings})
    with open(os.path.join(a.out_dir, "build-summary.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
        fh.write("\n")

    print(f"Register: {'built' if summary['steps']['register']['exit'] == 0 else 'NOT built'}; "
          f"chats read: {sum(1 for c in chats if c['exit'] == 0)} of {len(chats)}")
    if code == 0:
        conf = built["confidence"]
        print(f"Page: {page}")
        print(f"How sure: {conf['level']} ({conf['reason']})")
        for b in built.get("banners", []):
            print(f"Banner: {b}")
        for g in built.get("what_would_make_this_real", [])[:3]:
            print(f"Would make it real #{g['rank']}: {g['item']} (moves {g['effect']} line(s); {g.get('who') or ''})")
    else:
        print(("Page refused: " if code == 3 else "Page not built: ") + (err or f"exit {code}"))
    for w in warnings:
        print(f"Warning: {w}")
    print(f"Summary: {os.path.join(a.out_dir, 'build-summary.json')}")
    return 0 if code == 0 else (3 if code == 3 else 2)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

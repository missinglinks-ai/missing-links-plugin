#!/usr/bin/env python3
"""Parse a WhatsApp "Export chat" text file into one row per message.

Usage:
  python parse_chat_export.py CHAT_TXT --date-order dmy|mdy|ymd [--media-dir DIR]
                              [--chat LABEL] [--number-last4 1234] [--tsv OUT.tsv] [--now ISO]

Both common line shapes are read:
  [21/03/2033, 14:05:09] Name: text          (bracketed, with seconds; usual on iPhone)
  21/03/2033, 14:05 - Name: text             (date, time - name; usual on Android)
Times may carry am/pm. Lines that do not start a new message are joined to the one before
(multi-line messages). Lines with no "Name:" part are system lines (security notices, "X added Y")
and are kept with speaker "" and system true.

Attachments are recognised in the forms "<attached: FILE>", "FILE (file attached)" and
"<Media omitted>". The media type comes from the file extension. With --media-dir, each row says
whether the attached file is really there.

The day-month order is never guessed: you must say --date-order. If a date cannot be read in the
order you gave (a month above 12, for example), the script stops with exit code 2 and names the line.

Output: JSON on stdout {run_id, inputs_sha256, generated_at, chat, rows:[{n, time, speaker,
media_type, file, media_found, text, system}]}. With --tsv, also a tab-separated file with the
columns time, speaker, media_type, file, text. Standard library only; no network.

Exit codes: 0 ok; 2 bad input (file missing, no message lines, a date that does not fit the order).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

INVISIBLE = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\ufeff"
SPACES = "\u202f\u00a0"
DATE = r"(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})"
TIME = r"(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([aApP])\.?\s*[mM]\.?)?"
SHAPE_BRACKET = re.compile(r"^\[" + DATE + r",?\s+" + TIME + r"\]\s(.*)$")
SHAPE_DASH = re.compile(r"^" + DATE + r",?\s+" + TIME + r"\s[-\u2013]\s(.*)$")
ATTACHED = re.compile(r"<attached:\s*([^>]+)>")
FILE_ATTACHED = re.compile(r"^(.+?\.[A-Za-z0-9]{2,5})\s+\(file attached\)", re.M)
OMITTED = re.compile(r"<\s*Media omitted\s*>|^(image|audio|video|document|sticker|GIF) omitted$", re.I | re.M)
KINDS = {
    "image": {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"},
    "audio": {".opus", ".ogg", ".m4a", ".mp3", ".aac", ".amr", ".wav"},
    "video": {".mp4", ".mov", ".3gp", ".avi"},
    "document": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".rtf", ".odt"},
    "contact": {".vcf"},
}


class BadInput(Exception):
    pass


def media_type_of(name):
    ext = os.path.splitext(name)[1].lower()
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    return "file"


def to_iso(a, b, c, hh, mm, ss, ampm, order, lineno):
    a, b, c = int(a), int(b), int(c)
    if order == "dmy":
        day, month, year = a, b, c
    elif order == "mdy":
        month, day, year = a, b, c
    else:
        year, month, day = a, b, c
    if year < 100:
        year += 2000
    h = int(hh)
    if ampm:
        if h > 12:
            raise BadInput(f"line {lineno}: hour {h} with am/pm")
        h = h % 12 + (12 if ampm.lower() == "p" else 0)
    try:
        t = dt.datetime(year, month, day, h, int(mm), int(ss or 0))
    except ValueError as exc:
        raise BadInput(f"line {lineno}: date does not fit --date-order {order} ({exc})")
    return t.strftime("%Y-%m-%dT%H:%M:%S")


def clean(line):
    for ch in INVISIBLE:
        line = line.replace(ch, "")
    for ch in SPACES:
        line = line.replace(ch, " ")
    return line.rstrip("\r\n")


def parse(text, order):
    rows = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = clean(raw)
        m = SHAPE_BRACKET.match(line) or SHAPE_DASH.match(line)
        if m:
            g = m.groups()
            rest = g[7]
            row = {"n": len(rows) + 1, "time": to_iso(*g[:7], order, lineno), "speaker": "", "text": rest,
                   "system": True}
            sm = re.match(r"^([^:]{1,80}?):\s(.*)$", rest) or re.match(r"^([^:]{1,80}?):$", rest)
            if sm:
                row["speaker"] = sm.group(1).strip()
                row["text"] = sm.group(2) if sm.lastindex and sm.lastindex >= 2 else ""
                row["system"] = False
            rows.append(row)
        elif rows:
            rows[-1]["text"] += "\n" + line
        elif line.strip():
            raise BadInput(f"line {lineno}: text before the first message line; is this a chat export?")
    for row in rows:
        row["text"] = row["text"].strip()
        f = ATTACHED.search(row["text"]) or FILE_ATTACHED.search(row["text"])
        if f:
            row["file"] = f.group(1).strip()
            row["media_type"] = media_type_of(row["file"])
            row["text"] = (row["text"][:f.start()] + row["text"][f.end():]).strip()
        elif OMITTED.search(row["text"]):
            row["file"], row["media_type"] = "", "omitted"
        else:
            row["file"], row["media_type"] = "", "text" if not row["system"] else "system"
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chat_txt")
    ap.add_argument("--date-order", required=True, choices=["dmy", "mdy", "ymd"],
                    help="day-month-year, month-day-year or year-month-day, as the phone wrote it")
    ap.add_argument("--media-dir", help="folder that holds the exported media files")
    ap.add_argument("--chat", help="label for this chat, e.g. 'site manager, number ending 4417'")
    ap.add_argument("--number-last4", help="last four digits of the number this chat came from")
    ap.add_argument("--tsv", help="also write a tab-separated file here")
    ap.add_argument("--now", help="timestamp to record (ISO, UTC); default: the current time")
    a = ap.parse_args(argv)
    if not os.path.isfile(a.chat_txt):
        print(f"Chat file not found: {a.chat_txt}", file=sys.stderr)
        return 2
    if a.number_last4 and not re.fullmatch(r"\d{4}", a.number_last4):
        print("--number-last4 takes exactly four digits", file=sys.stderr)
        return 2
    try:
        with open(a.chat_txt, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        print(f"Could not read the chat: {exc}", file=sys.stderr)
        return 2
    try:
        rows = parse(data.decode("utf-8-sig", errors="replace"), a.date_order)
    except BadInput as exc:
        print(f"Cannot read the chat: {exc}", file=sys.stderr)
        return 2
    if not rows:
        print("No message lines found. Is this a WhatsApp chat export?", file=sys.stderr)
        return 2
    for row in rows:
        if a.media_dir and row["file"]:
            row["media_found"] = os.path.isfile(os.path.join(a.media_dir, row["file"]))
        else:
            row["media_found"] = None
    digest = hashlib.sha256(data + a.date_order.encode()).hexdigest()
    now = a.now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {"run_id": digest[:12], "inputs_sha256": digest, "generated_at": now,
           "chat": a.chat or os.path.basename(a.chat_txt), "number_last4": a.number_last4 or "",
           "date_order": a.date_order, "messages": len(rows),
           "attachments": sum(1 for r in rows if r["file"]),
           "attachments_missing": [r["file"] for r in rows if r["media_found"] is False],
           "rows": rows}
    if a.tsv:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(a.tsv)), exist_ok=True)
            with open(a.tsv, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("time\tspeaker\tmedia_type\tfile\ttext\n")
                for r in rows:
                    txt = r["text"].replace("\t", " ").replace("\n", " / ")
                    fh.write(f"{r['time']}\t{r['speaker']}\t{r['media_type']}\t{r['file']}\t{txt}\n")
        except OSError as exc:
            print(f"Could not write the table: {exc}", file=sys.stderr)
            return 2
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

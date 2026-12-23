#!/usr/bin/env python3
"""Keep the court side of a docket current: hearing-log rows, dates to check with counsel, sweep dates.

Every name, date and quoted message in the examples below is made up (fictional), including the 2033 dates.

Usage:
  python hearing_log.py DOCKET_JSON add-evidence --kind chat|document --title T --received-from R
         [--number-last4 NNNN] [--date D] [--received-on D] [--file PATH] [--read-on D]
         [--basis record --record-kind order|cause-list]
  python hearing_log.py DOCKET_JSON add-ask --ask TEXT --to WHO --channel C --sent-on D --follow-up-by D
  python hearing_log.py DOCKET_JSON answer-ask --row N --answered-on D --answer TEXT   (the answer text is required)
  python hearing_log.py DOCKET_JSON add-hearing --case C --court CT --event-date D --event E
         --source S --basis record|document|message|user-stated|estimate --grade confirmed|inferred|open
         [--next-date D] [--owed TEXT] [--entered-on D]
  python hearing_log.py DOCKET_JSON add-date --what W --event E --event-date D
         --period "21 days" --given-by lawyer|court --period-source "lawyer's written message C3, 2033-04-14"
  python hearing_log.py DOCKET_JSON confirm-date --row N --confirmed-by "lawyer's letter D031"
  python hearing_log.py DOCKET_JSON mark-swept --swept D --next-check-by D

add-date computes the date as event date + period, where the period is one your own lawyer gave
("N days", "N weeks", "N months" or "N years"; months end on the last day of a shorter month).
It refuses (exit 3) a row with no period, a period not given by the user's lawyer or the court, or a
source that does not cite their written word held in the record (a D or C id; a voice note, a ruling,
the user's memory or anyone's own knowledge of the law is not a source). This tool never supplies a
limitation period, appeal window or filing deadline. The new row is graded open; only confirm-date,
naming the lawyer's written confirmation, makes it confirmed.

add-ask records an ask the user sent to a helper or lawyer (the plugin sends nothing), with the date
it was sent and the date the user plans to follow up. Rows are appended; the docket page warns when a
follow-up date has passed with no answer. answer-ask closes a row; a saved answer is never overwritten or erased (exit 3).

add-evidence records when the user received the paper (--received-on) beside the date printed on it
(--date); the page warns when a paper is dated later than the day it was received.

add-evidence appends a new chat (C id) or paper (D id) with the next free number; nothing is renumbered.

add-hearing requires a source and a basis for every row. A row taken from someone's message is
"inferred"; "confirmed" needs basis record (the order or cause list itself), otherwise exit 3. It must also cite
a D paper registered with add-evidence --basis record --record-kind order|cause-list (a statute marked record is
not an order); any unregistered id cited is refused, on every row whatever its grade. A confirmed row also needs
every cited paper to be readable (file present, not empty and openable, or, for a voice note only, a transcript held in the record), else exit 3.
The source and owed text must not name a channel (WhatsApp, email, a phone ending), and no free text saved by any add-* or
confirm-date command may hold a phone number or an email address: the page is shared. A docket whose meta.evidence_dir is an
absolute path or climbs out of its own folder is refused up front, as the builder refuses it.
Cite ids (D, C, V); the shared page shows only those ids.

confirm-date never overwrites a date that is already confirmed (exit 3).

The docket record is changed in place. Rows are only appended; nothing is renumbered or deleted.
A JSON summary goes to stdout with run_id, inputs_sha256 and generated_at.
Standard library only; no network. Exit codes: 0 ok; 2 bad input; 3 refused by a check.
"""
import argparse
import calendar
import datetime as dt
import hashlib
import json
import os
import re
import sys

GRADES = ("confirmed", "inferred", "open")
BASES = ("record", "document", "message", "user-stated", "estimate")
WRITTEN_ID = re.compile(r"\b([DC]\d+)\b")
CHANNEL = re.compile(r"(?i)\b(?:whatsapp|telegram|signal|sms|e-?mail|messenger|wechat|viber|instagram|facebook|"
                     r"imessage|text message|mobile|phone|number ending)\b")


class BadInput(Exception):
    pass


class Refused(Exception):
    pass


def iso(s, what):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        raise BadInput(f"{what} must be an ISO date (YYYY-MM-DD), got {s!r}")


def add_period(start, period):
    """start + period, where period is 'N days|weeks|months|years'.

    Known answers (worked by hand): 2033-04-01 + 30 days = 2033-05-01;
    2033-01-31 + 1 month = 2033-02-28; 2028-02-29 + 1 year = 2029-02-28.
    """
    m = re.fullmatch(r"\s*(\d{1,4})\s*(day|days|week|weeks|month|months|year|years)\s*", period or "", re.I)
    if not m:
        raise BadInput(f"period must look like '30 days', '6 weeks', '3 months' or '1 year', got {period!r}")
    n, unit = int(m.group(1)), m.group(2).lower().rstrip("s")
    if unit == "day":
        return start + dt.timedelta(days=n)
    if unit == "week":
        return start + dt.timedelta(weeks=n)
    months = n if unit == "month" else 12 * n
    y, mo = divmod(start.month - 1 + months, 12)
    y += start.year
    mo += 1
    return dt.date(y, mo, min(start.day, calendar.monthrange(y, mo)[1]))


def has_phone(text):
    """Phone-number-shaped text: 7 or more digits, spaces, dashes, brackets or a leading plus allowed.
    ISO dates are not numbers; short figures are left alone."""
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", str(text or ""))
    return any(sum(c.isdigit() for c in m.group()) >= 7 for m in re.finditer(r"\+?\(?\d[\d\s().-]*\d", t))


EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")


def has_contact(text):
    """Phone-number-shaped or email-address-shaped text."""
    return has_phone(text) or bool(EMAIL.search(str(text or "")))


ID_FIELDS = ("case", "court", "event", "what")     # case numbers are digits: an email address is checked, a phone shape is not


def no_contact(**fields):
    """Refuse a number or an address in any free text that is saved: the shared page must not carry one."""
    for label, text in fields.items():
        if (EMAIL.search(str(text or "")) if label in ID_FIELDS else has_contact(text)):
            raise Refused(f"the {label} holds a phone number or an email address; keep it out of the record "
                          "(cite the D, C or V id instead; the shared page must not carry a contact)")


def evidence_dir_problem(rel, home):
    """The builder's rule for meta.evidence_dir, word for word: a relative folder inside the docket's own folder.
    Returns a plain message, or '' when the value is fine."""
    if not str(rel or "").strip():
        return ""
    if os.path.isabs(str(rel)):
        return "meta.evidence_dir must be a folder inside the docket's own folder, not an absolute path"
    p = os.path.realpath(os.path.join(home, str(rel)))
    try:
        inside = os.path.commonpath([home, p]) == home
    except ValueError:
        inside = False
    return "" if inside else "meta.evidence_dir climbs out of the docket's own folder"


LIST_PARTS = ("documents", "chats", "voice", "chronology", "decisions", "hearings", "counsel_dates", "asks",
              "gaps", "drafts", "rulings", "updates")


def docket_shape(d):
    """A plain message when the record is not an object, its meta is not an object, or a part the code walks is not
    a list of objects; '' when the shape is usable."""
    if not isinstance(d, dict):
        return "the docket record must be a JSON object"
    if not isinstance(d.get("meta", {}), dict):
        return "meta must be an object"
    for k in LIST_PARTS:
        v = d.get(k, [])
        if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
            return f"{k} must be a list of objects"
    return ""


def written_ids(d):
    return {str(x.get("id")) for x in d.get("documents", []) + d.get("chats", []) if x.get("id")}


def unregistered(d, text):
    known = {str(x.get("id")) for k in ("documents", "chats", "voice") for x in d.get(k, [])}
    if set(re.findall(r"\b([DCV]\d+)\b", text or "")) - known:
        raise Refused("every id cited must be registered in the record (add it first with add-evidence)")


def evidence_root(d, docket_path):
    """The folder holding the papers: the docket's own folder, or meta.evidence_dir inside it."""
    home = os.path.realpath(os.path.dirname(os.path.abspath(docket_path)))
    rel = (d.get("meta") or {}).get("evidence_dir")
    if not str(rel or "").strip():
        return home
    if evidence_dir_problem(rel, home):
        return None
    return os.path.realpath(os.path.join(home, str(rel)))


def unreadable(d, text, docket_path):
    """The first cited id whose paper cannot be read here, or ''."""
    root = evidence_root(d, docket_path)
    for cid in dict.fromkeys(re.findall(r"\b([DCV]\d+)\b", text or "")):
        item = next((x for k in ("documents", "chats", "voice") for x in d.get(k, []) if str(x.get("id")) == cid), None)
        rel = (item or {}).get("file")
        if not rel:
            if item in d.get("voice", []) and str(item.get("transcript") or "").strip():
                continue
            return cid
        p = os.path.realpath(os.path.join(root, str(rel))) if root and not os.path.isabs(str(rel)) else None
        try:
            if not p or os.path.commonpath([root, p]) != root or not os.path.isfile(p) or os.path.getsize(p) == 0:
                return cid
            with open(p, "rb") as fh:
                fh.read(1)
        except (OSError, ValueError):
            return cid
    return ""


def next_id(d, prefix):
    nums = [int(str(x.get("id"))[1:]) for x in d.get("documents", []) + d.get("chats", []) + d.get("voice", [])
            if str(x.get("id", "")).startswith(prefix) and str(x.get("id"))[1:].isdigit()]
    n = max(nums + [0]) + 1
    return f"{prefix}{n:03d}" if prefix == "D" else f"{prefix}{n}"


def run(d, a):
    if a.cmd == "add-evidence":
        if a.number_last4 and not re.fullmatch(r"\d{4}", a.number_last4):
            raise BadInput("--number-last4 takes exactly four digits")
        if a.record_kind and a.basis != "record":
            raise Refused("--record-kind goes only with --basis record")
        if a.file and os.path.isabs(a.file):
            raise Refused("--file must be a path relative to the docket's own folder, not an absolute path "
                          "(the builder refuses absolute paths)")
        no_contact(title=a.title, **{"received-from": a.received_from})
        key, prefix = ("chats", "C") if a.kind == "chat" else ("documents", "D")
        row = {"id": next_id(d, prefix), "title": a.title, "received_from": a.received_from,
               "number_last4": a.number_last4 or "", "date": iso(a.date, "--date").isoformat() if a.date else "",
               "received_on": iso(a.received_on, "--received-on").isoformat() if a.received_on else "",
               "file": a.file or "",
               "basis": a.basis, "record_kind": a.record_kind or "",
               "read_on": iso(a.read_on, "--read-on").isoformat() if a.read_on else dt.date.today().isoformat()}
        d.setdefault(key, []).append(row)
        return {"added": a.kind, "id": row["id"], "entry": row}
    if a.cmd == "add-hearing":
        if not (a.source or "").strip():
            raise Refused("every hearing-log row needs its source (a lawyer's message ID, an order copy, a cause list)")
        if a.grade == "confirmed" and a.basis != "record":
            raise Refused("a court event is confirmed only from the order copy or the cause list (basis record); "
                          "from a message it stays inferred")
        if not isinstance(d.get("meta", {}), dict):
            raise BadInput("meta must be an object")
        why = evidence_dir_problem((d.get("meta") or {}).get("evidence_dir"),
                                   os.path.realpath(os.path.dirname(os.path.abspath(a.docket_json))))
        if why:
            raise Refused(why + "; the builder would refuse this docket (fix meta.evidence_dir first)")
        for label, text in (("source", a.source), ("owed", a.owed)):
            if CHANNEL.search(text or ""):
                raise Refused(f"the {label} names a channel or a number; cite the D, C or V id instead "
                              "(the shared page must not carry a channel)")
        no_contact(case=a.case, court=a.court, event=a.event, source=a.source, owed=a.owed)
        unregistered(d, a.source)
        orders = {str(x.get("id")) for x in d.get("documents", [])
                  if x.get("basis") == "record" and x.get("record_kind") in ("order", "cause-list")}
        if a.grade == "confirmed" and not set(re.findall(r"\b(D\d+)\b", a.source)) & orders:
            raise Refused("a confirmed court event must cite the order or cause list (a D paper added with "
                          "--basis record --record-kind order|cause-list)")
        if a.grade == "confirmed":
            bad = unreadable(d, a.source, a.docket_json)
            if bad:
                raise Refused(f"{bad}: the paper cannot be read here (no file, an empty file or one outside the "
                              "evidence folder); a confirmed court event rests only on a readable paper")
        row = {"case": a.case, "court": a.court, "event_date": iso(a.event_date, "--event-date").isoformat(),
               "event": a.event, "next_date": iso(a.next_date, "--next-date").isoformat() if a.next_date else "",
               "owed": a.owed or "", "source": a.source, "basis": a.basis, "grade": a.grade,
               "entered_on": iso(a.entered_on, "--entered-on").isoformat() if a.entered_on else
               dt.date.today().isoformat()}
        d.setdefault("hearings", []).append(row)
        return {"added": "hearing", "row": len(d["hearings"]), "entry": row}
    if a.cmd == "add-date":
        if not (a.period or "").strip() or not (a.period_source or "").strip():
            raise Refused("a date for counsel needs a period your own lawyer gave and the source of that period; "
                          "this tool never supplies a deadline from its own knowledge")
        if (a.given_by or "").lower() not in ("lawyer", "court"):
            raise Refused("the period must be given by your lawyer or the court (--given-by lawyer|court); "
                          "never from your own or this tool's knowledge of the law")
        no_contact(what=a.what, event=a.event, **{"period source": a.period_source})
        unregistered(d, a.period_source)
        if not set(WRITTEN_ID.findall(a.period_source)) & written_ids(d):
            raise Refused("--period-source must cite the lawyer's or the court's written word held in the record "
                          "(a D or C id; add it first with add-evidence). A voice note, a ruling or anyone's own "
                          "knowledge is not a source for a period.")
        start = iso(a.event_date, "--event-date")
        row = {"what": a.what, "event": a.event, "event_date": start.isoformat(), "period": a.period.strip(),
               "period_given_by": a.given_by.lower(), "period_source": a.period_source.strip(), "computed": add_period(start, a.period).isoformat(),
               "grade": "open", "confirmed_by": ""}
        d.setdefault("counsel_dates", []).append(row)
        return {"added": "counsel_date", "row": len(d["counsel_dates"]), "entry": row}
    if a.cmd == "add-ask":
        if not (a.ask or "").strip() or not (a.to or "").strip():
            raise Refused("an ask needs its text and who it went to")
        no_contact(ask=a.ask, to=a.to)
        sent, due = iso(a.sent_on, "--sent-on"), iso(a.follow_up_by, "--follow-up-by")
        if due <= sent:
            raise BadInput("--follow-up-by must be after --sent-on")
        row = {"ask": a.ask.strip(), "to": a.to.strip(), "channel": a.channel, "sent_on": sent.isoformat(),
               "follow_up_by": due.isoformat(), "answered_on": "", "answer": ""}
        d.setdefault("asks", []).append(row)
        return {"added": "ask", "row": len(d["asks"]), "status": "saved"}
    if a.cmd == "answer-ask":
        rows = d.get("asks", [])
        if not 1 <= a.row <= len(rows):
            raise BadInput(f"--row must be between 1 and {len(rows)}")
        if not (a.answer or "").strip():
            raise Refused("an answer needs its text (--answer); a date alone records nothing and would switch off "
                          "the follow-up warning")
        if rows[a.row - 1].get("answer"):
            raise Refused("this ask already has a saved answer; it is never overwritten or erased (add a new ask)")
        rows[a.row - 1]["answered_on"] = iso(a.answered_on, "--answered-on").isoformat()
        rows[a.row - 1]["answer"] = a.answer or ""
        return {"answered": a.row, "answer": f"recorded, {len(a.answer or '')} characters, kept in the docket record only"}
    if a.cmd == "confirm-date":
        rows = d.get("counsel_dates", [])
        if not 1 <= a.row <= len(rows):
            raise BadInput(f"--row must be between 1 and {len(rows)}")
        if not (a.confirmed_by or "").strip():
            raise Refused("confirmation must name the lawyer's written confirmation")
        if rows[a.row - 1].get("grade") == "confirmed":
            raise Refused("this date is already confirmed; a confirmation is never overwritten (add a new date row)")
        no_contact(**{"confirmed-by": a.confirmed_by})
        unregistered(d, a.confirmed_by)
        if not set(WRITTEN_ID.findall(a.confirmed_by)) & written_ids(d):
            raise Refused("the written confirmation must cite a D or C paper registered in the record (add it first "
                          "with add-evidence); a voice note alone does not confirm a date")
        rows[a.row - 1]["grade"] = "confirmed"
        rows[a.row - 1]["confirmed_by"] = a.confirmed_by.strip()
        return {"confirmed": a.row, "entry": rows[a.row - 1]}
    if a.cmd == "mark-swept":
        swept, nxt = iso(a.swept, "--swept"), iso(a.next_check_by, "--next-check-by")
        if nxt <= swept:
            raise BadInput("--next-check-by must be after --swept")
        meta = d.setdefault("meta", {})
        meta["last_swept"], meta["next_check_by"] = swept.isoformat(), nxt.isoformat()
        return {"last_swept": meta["last_swept"], "next_check_by": meta["next_check_by"]}
    raise BadInput("unknown command")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docket_json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("add-evidence")
    e.add_argument("--kind", required=True, choices=("chat", "document"))
    e.add_argument("--title", required=True)
    e.add_argument("--received-from", required=True)
    e.add_argument("--number-last4")
    e.add_argument("--date")
    e.add_argument("--received-on")
    e.add_argument("--file")
    e.add_argument("--basis", choices=("record", "document"), default="document",
                   help="record = an official order or cause list")
    e.add_argument("--record-kind", choices=("order", "cause-list"),
                   help="what the official paper is; only an order or cause list confirms a hearing")
    e.add_argument("--read-on")
    h = sub.add_parser("add-hearing")
    for k in ("--case", "--court", "--event-date", "--event"):
        h.add_argument(k, required=True)
    h.add_argument("--source", required=True)
    h.add_argument("--basis", required=True, choices=BASES)
    h.add_argument("--grade", required=True, choices=GRADES)
    h.add_argument("--next-date")
    h.add_argument("--owed")
    h.add_argument("--entered-on")
    c = sub.add_parser("add-date")
    for k in ("--what", "--event", "--event-date"):
        c.add_argument(k, required=True)
    c.add_argument("--period", default="")
    c.add_argument("--period-source", default="")
    c.add_argument("--given-by", default="", help="lawyer or court")
    k = sub.add_parser("add-ask")
    k.add_argument("--ask", required=True)
    k.add_argument("--to", required=True)
    k.add_argument("--channel", required=True)
    k.add_argument("--sent-on", required=True)
    k.add_argument("--follow-up-by", required=True)
    r = sub.add_parser("answer-ask")
    r.add_argument("--row", type=int, required=True)
    r.add_argument("--answered-on", required=True)
    r.add_argument("--answer", default="")
    f = sub.add_parser("confirm-date")
    f.add_argument("--row", type=int, required=True)
    f.add_argument("--confirmed-by", required=True)
    s = sub.add_parser("mark-swept")
    s.add_argument("--swept", required=True)
    s.add_argument("--next-check-by", required=True)
    a = ap.parse_args(argv)
    if not os.path.isfile(a.docket_json):
        print(f"Docket record not found: {a.docket_json}", file=sys.stderr)
        return 2
    try:
        with open(a.docket_json, "rb") as fh:
            raw = fh.read()
        d = json.loads(raw.decode("utf-8-sig"))
        why = docket_shape(d)
        if why:
            raise BadInput(why)
        result = run(d, a)
    except (OSError, ValueError, BadInput) as exc:
        print(f"Bad input: {exc}", file=sys.stderr)
        return 2
    except Refused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 3
    try:
        with open(a.docket_json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
    except OSError as exc:
        print(f"Could not write the record: {exc}", file=sys.stderr)
        return 2
    digest = hashlib.sha256(raw).hexdigest()
    result.update({"run_id": digest[:12], "inputs_sha256": digest,
                   "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

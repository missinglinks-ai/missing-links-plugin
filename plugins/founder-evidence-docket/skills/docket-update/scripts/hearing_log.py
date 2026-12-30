#!/usr/bin/env python3
"""Keep the court side of a docket current: hearing-log rows, dates to check with counsel, sweep dates.

Every name, date and quoted message in the examples below is made up (fictional), including the 2033 dates.

Usage:
  python hearing_log.py DOCKET_JSON add-evidence --kind chat|document --title T --received-from R
         [--number-last4 NNNN] [--date D] [--received-on D] [--file PATH] [--read-on D]
         [--basis record --record-kind order|cause-list]
  python hearing_log.py DOCKET_JSON add-gap --item I --who WHO --settled-by PAPER [--why W] [--priority now|soon|later] [--moves E02 ...]
  python hearing_log.py DOCKET_JSON add-ask --ask TEXT --to WHO --channel C --sent-on D --follow-up-by D [--gap G01 ...]
  python hearing_log.py DOCKET_JSON answer-ask --row N --answered-on D --answer TEXT [--gap G01 ...] [--source C5 ...]
         [--left TEXT [--left-with WHO] [--left-by D] | --nothing-more] [--not-with WHO] [--more]
  python hearing_log.py DOCKET_JSON add-word --from WHO --gap G01 --answered-on D --answer TEXT [the same options]
  python hearing_log.py DOCKET_JSON link-ask --row N --gap G01 ...
  python hearing_log.py DOCKET_JSON mark-read --id D031 --on D
  python hearing_log.py DOCKET_JSON take-back --gap G01 | --row N --on D --why TEXT
  python hearing_log.py DOCKET_JSON close-gap --gap G01 --by D031 ... --on D [--words TEXT | --not-needed]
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

A gap has an id (G01): add-gap gives the next one, and the first command that touches gaps numbers the older ones in their order.
add-ask --gap says which gaps the ask is meant to fill; link-ask says it for an older ask, or adds one. answer-ask --gap says which
of them the answer is about (a message about two gaps is two commands, the second with --more), --source names the registered item
that carries it, --left what is still open (--left-with: who has it, when it is not the person who answered; --left-by: the day it
should be there), --nothing-more that this person does not have it or that their part has come another way, --not-with that somebody
else does not have it after all. add-word is the same for somebody who wrote without being asked. --more adds what comes in later,
such as the paper after a promise. An answer never closes a gap: close-gap does, and only with the registered papers, chats or voice
notes that settle it, each one read, and never with those alone whose own answer left it open (exit 3 otherwise); a message alone closes it only with --words, the words in it that do. With --not-needed
the pages say that it is not needed any more, by the message that says so. take-back opens a gap that was closed by mistake or is
needed after all, and drops an ask that was never sent or an add-word that was wrong; all stay in the record with the reason. A
closed gap leaves the list of what is missing; it raises no grade. where_it_stands.py shows which gap waits for whom.

add-evidence records when the user received the paper (--received-on) beside the date printed on it
(--date); the page warns when a paper is dated later than the day it was received.

add-evidence appends a new chat (C id) or paper (D id) with the next free number; nothing is renumbered. Without --read-on
it counts as not read yet; mark-read says when somebody opened and read it.

add-hearing requires a source and a basis for every row. A row taken from someone's message is
"inferred"; "confirmed" needs basis record (the order or cause list itself), otherwise exit 3. It must also cite
a D paper registered with add-evidence --basis record --record-kind order|cause-list (a statute marked record is
not an order); any unregistered id cited is refused, on every row whatever its grade. A confirmed row also needs
every cited paper to be readable (file present, not empty and openable, or, for a voice note only, a transcript held in the record), else exit 3.
The source and owed text must not name a channel it knows by name (WhatsApp, email, Slack, a phone ending). No free text
saved by any add-* or confirm-date command may hold an email address, or a phone number except in --case, --court, --event
and --what, where figures can be a court's own (the page builder screens what it prints). A docket whose meta.evidence_dir is an
absolute path or climbs out of its own folder is refused up front, as the builder refuses it.
Cite ids (D, C, V); the shared page shows only those ids.

confirm-date never overwrites a date that is already confirmed (exit 3).

Rows are only appended; nothing is renumbered or deleted. One change is saved at a time: a second one started meanwhile is
refused (exit 3) and has to be run again. The record keeps its access rights.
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
                     r"imessage|text message|mobile|phone|number ending|"
                     r"slack|discord|skype|linkedin|snapchat|threema|(?:microsoft|ms) teams)\b")


sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from safe_files import Refused, only_one, put  # noqa: E402


class BadInput(Exception):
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


def number_gaps(d):
    """Give every gap without an id the next free G number, in the order written. An id is never changed."""
    gaps = d.setdefault("gaps", [])
    for g in gaps:
        if g.get("id"):
            g["id"] = str(g["id"])
    ids = [g.get("id") or "" for g in gaps]
    if len(set(filter(None, ids))) != len(list(filter(None, ids))):
        raise BadInput("two gaps carry the same id")
    asked = [str(i) for a in d.get("asks", []) for i in a.get("gaps") or []]       # a gap taken out by hand keeps its number
    n = max([int(i[1:]) for i in ids + asked if re.fullmatch(r"G\d+", i)] + [0])
    for g in gaps:
        if not g.get("id"):
            n += 1
            g["id"] = f"G{n:02d}"
    return {g["id"]: g for g in gaps}, f"G{n + 1:02d}"


def gaps_named(d, ids):
    known, _ = number_gaps(d)
    for i in ids:
        if i not in known:
            raise BadInput(f"there is no gap {i!r} (known: {', '.join(known) or 'none'})")
        by = known[i].get("closed_by") or []
        by = {str(x) for x in (by if isinstance(by, list) else [by])}
        if by and not by - {str(x.get("id")) for k in ("documents", "chats", "voice") for x in d.get(k, []) if x.get("read_on")}:
            raise Refused(f"{i} is already closed; add a new gap if a new question came up")
    return [known[i] for i in ids]


def items_named(d, ids):
    items = {str(x.get("id")): x for k in ("documents", "chats", "voice") for x in d.get(k, [])}
    lost = [i for i in ids if i not in items]
    if not ids or lost:
        raise Refused(f"{', '.join(lost)}: every id cited must be registered in the record (add it first with add-evidence)")
    return [items[i] for i in ids]


def one_spelling(d, *names):
    """Refuse a name that is part of a known one, or the other way round: the pages follow each name on its own."""
    def words(v):
        return set(str(v or "").casefold().split()) - {"the"}
    known = [v for c in d.get("cast", []) if isinstance(c, dict) for v in [c.get("name"), c.get("role"), *(c.get("aliases") or [])]]
    known += [x.get(k) for a in d.get("asks", []) if not a.get("taken_back") for x in [a] + (a.get("later") or []) for k in ("to", "left_with")]
    for name in filter(None, names):
        w = words(name)
        near = sorted({str(k) for k in known if k and (words(k) < w or w < words(k))})
        if near and not any(words(k) == w for k in known):
            raise BadInput(f"if {name} is {' or '.join(near)}, write that name; if it is somebody else, add {name} to the cast first")


def left_open(d, gap):
    """{item: what is left} for the items whose newest answer left this gap open or said that they do not have it."""
    found = []
    for n, ask in enumerate(d.get("asks", [])):
        if gap in (ask.get("gaps") or []) and not ask.get("taken_back"):
            for k, x in enumerate([ask] + (ask.get("later") or [])):
                if gap in (x.get("about") or [gap]):
                    found += [((str(x.get("answered_on")), n, k), i, x.get("left") or x.get("nothing_more") and "they have nothing more")
                              for i in x.get("source") or []]
    newest = {i: left for _, i, left in sorted(found, key=lambda x: x[0])}
    return {i: left for i, left in newest.items() if left}


def run(d, a):
    if a.cmd == "add-gap":
        no_contact(item=a.item, who=a.who, why=a.why, **{"settled-by": a.settled_by})
        _, new = number_gaps(d)
        d["gaps"].append({"id": new, "item": a.item, "why": a.why or "", "who": a.who, "settled_by": a.settled_by,
                          "moves": a.moves or [], "priority": a.priority, "grade": "open"})
        return {"added": "gap", "id": new}
    if a.cmd == "mark-read":
        item = items_named(d, [a.id])[0]
        if item.get("read_on"):
            raise BadInput(f"{a.id} was read on {item['read_on']} already")
        item["read_on"] = iso(a.on, "--on").isoformat()
        return {"read": a.id, "on": a.on}
    if a.cmd == "close-gap":
        gap = gaps_named(d, [a.gap])[0]
        for i, x in zip(a.by, items_named(d, a.by)):
            if not x.get("read_on") or str(x["read_on"]) > iso(a.on, "--on").isoformat():
                raise Refused(f"{i} was not read by {a.on} (read_on: {x.get('read_on') or 'none'}); read it, then mark-read, before it closes a gap")
        rest = left_open(d, a.gap)
        if set(a.by) <= set(rest) and not a.not_needed:
            raise Refused(f"{', '.join(a.by)} left this gap open: {rest[a.by[0]]}. Name what brought the rest too. When it turns "
                          f"out to be enough, say so first, on the row of that ask: answer-ask --row N --more --source {a.by[0]} --answered-on D "
                          "--answer '..'")
        a.words = (a.words or "").strip()
        if not a.words and not a.not_needed and not any(i.startswith("D") for i in a.by):
            raise Refused(f"{', '.join(a.by)} is a message. Only its words can settle this gap: quote them with --words, or wait for the paper")
        no_contact(words=a.words)
        if gap.get("closed_by"):                                      # closed by hand with something nobody registered or read: that stays too
            gap.setdefault("taken_back", []).append({"on": a.on, "why": "closed again", "closed_on": gap.get("closed_on"), "closed_by": gap["closed_by"]})
        if a.words:
            gap["closed_words"] = a.words
        if a.not_needed:
            gap["not_needed"] = True
        gap["closed_on"], gap["closed_by"] = iso(a.on, "--on").isoformat(), a.by
        out = [f"{x.get('to')} ({x.get('sent_on')})" for x in d.get("asks", []) if a.gap in (x.get("gaps") or []) and not x.get("answered_on")]
        return {"closed": a.gap, "by": a.by, **({"still_out_for_it": out} if out else {})}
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
               "read_on": iso(a.read_on, "--read-on").isoformat() if a.read_on else ""}
        d.setdefault(key, []).append(row)
        return {"added": a.kind, "id": row["id"], "entry": row}
    if a.cmd == "add-hearing":
        if not (a.source or "").strip():
            raise Refused("every hearing-log row needs its source (a lawyer's message ID, an order copy, a cause list)")
        if a.grade == "confirmed" and a.basis != "record":
            raise Refused("a court event is confirmed only from the order copy or the cause list (basis record); "
                          "from a message it stays inferred")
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
        no_contact(ask=a.ask, to=a.to, channel=a.channel)
        one_spelling(d, a.to)
        sent, due = iso(a.sent_on, "--sent-on"), iso(a.follow_up_by, "--follow-up-by")
        if due <= sent:
            raise BadInput("--follow-up-by must be after --sent-on")
        row = {"ask": a.ask.strip(), "to": a.to.strip(), "channel": a.channel, "sent_on": sent.isoformat(),
               "follow_up_by": due.isoformat(), "answered_on": "", "answer": ""}
        if a.gap:
            gaps_named(d, a.gap)
            row["gaps"] = a.gap
        d.setdefault("asks", []).append(row)
        return {"added": "ask", "row": len(d["asks"]), "status": "saved"}
    if a.cmd == "link-ask":
        rows = d.get("asks", [])
        if not 1 <= a.row <= len(rows) or rows[a.row - 1].get("taken_back"):
            raise BadInput(f"--row must be between 1 and {len(rows)}, and not an ask that was taken back")
        gaps_named(d, a.gap)
        rows[a.row - 1]["gaps"] = list(dict.fromkeys((rows[a.row - 1].get("gaps") or []) + a.gap))
        return {"linked": a.row, "gaps": rows[a.row - 1]["gaps"]}
    if a.cmd == "take-back":
        no_contact(why=a.why)
        back = {"on": iso(a.on, "--on").isoformat(), "why": a.why}
        if a.gap:
            gap = number_gaps(d)[0].get(a.gap) or {}
            if not gap.get("closed_by"):
                raise BadInput(f"{a.gap} is not a closed gap")
            back.update({k: gap.pop(k) for k in ("closed_on", "closed_by", "closed_words", "not_needed") if k in gap})
            gap.setdefault("taken_back", []).append(back)
            return {"open_again": a.gap}
        ask = d["asks"][a.row - 1] if 1 <= a.row <= len(d.get("asks", [])) else {}
        if not ask or ask.get("taken_back") or ask.get("answered_on") and not ask.get("unasked"):
            raise BadInput("--row is an ask that was never sent or a wrong add-word; what is wrong in an answer to an ask is put right "
                           "with answer-ask --row N --more")
        ask["taken_back"] = back
        return {"taken_back": a.row}
    if a.cmd == "add-word":                                       # their words without an ask; more of them: answer-ask --more
        no_contact(**{"from": a.who})
        gaps_named(d, a.gap)
        d.setdefault("asks", []).append({"to": a.who.strip(), "unasked": True, "gaps": a.gap})
        a.row, a.more = len(d["asks"]), False
    if a.cmd in ("answer-ask", "add-word"):
        rows = d.get("asks", [])
        if not 1 <= a.row <= len(rows):
            raise BadInput(f"--row must be between 1 and {len(rows)}")
        if not (a.answer or "").strip():
            raise Refused("an answer needs its text (--answer); a date alone records nothing and would switch off "
                          "the follow-up warning")
        ask = rows[a.row - 1]
        if ask.get("answer") and not a.more:
            raise Refused("this ask already has a saved answer; it is never overwritten or erased (add what came later with "
                          "--more, or add a new ask)")
        if a.more and not ask.get("answer"):
            raise BadInput("--more is for an ask that already has an answer")
        a.left = (a.left or "").strip()
        no_contact(left=a.left, **{"left-with": a.left_with, "not-with": a.not_with})
        if ask.get("taken_back"):
            raise Refused("this ask was taken back; use add-word for what somebody wrote without being asked")
        if a.gap and not ask.get("gaps"):
            raise BadInput(f"this ask names no gap; say first every gap it was for: link-ask --row {a.row} --gap G01 ..")
        gaps = ask.get("gaps") or []
        if len(gaps) > 1 and not a.gap:
            raise BadInput(f"this ask is for {', '.join(gaps)}: say with --gap which of them this answer is about")
        if set(a.gap or []) - set(gaps):
            raise BadInput(f"--gap names gaps of this ask ({', '.join(gaps)}); for another gap use add-word --from {ask.get('to')!r}")
        about = a.gap or gaps
        if (a.left_with or a.left_by) and not a.left:
            raise BadInput("--left-with and --left-by go with --left: who has what is left, and by when")
        if a.left and a.nothing_more:
            raise BadInput("--left is what they still owe; when they have nothing more, leave it out: the gap stays open")
        if a.left and len(about) > 1:
            raise BadInput("--left is about one gap; use one command for each gap, the next with --more")
        if not (a.left or a.nothing_more or a.source) and any(g.get("id") in about and not g.get("closed_by") for g in d.get("gaps", [])):
            raise BadInput("say what the answer means for the gap: --left with what is still open (a promise too, with --left-by), "
                           "--nothing-more when they do not have it, or --source with what came in")
        if a.left:
            gaps_named(d, about)                                  # what is left of a closed gap is a new gap
        if ask.get("sent_on") and iso(a.answered_on, "--answered-on") < iso(ask["sent_on"], "sent_on"):
            raise BadInput(f"--answered-on is before the day this ask was sent ({ask['sent_on']}); check the date and the row")
        if a.left_by and iso(a.left_by, "--left-by") < iso(a.answered_on, "--answered-on"):
            raise BadInput("--left-by is before --answered-on; it is the day the rest should be there")
        before = {**d, "asks": rows[:-1] if a.cmd == "add-word" else rows}
        one_spelling(before, a.who, a.left_with, a.not_with)
        row = {"answered_on": iso(a.answered_on, "--answered-on").isoformat(), "answer": a.answer}
        if a.source:
            items_named(d, a.source)
            row["source"] = a.source
        for k, v in (("about", about), ("left", a.left), ("left_with", a.left_with), ("left_by", a.left_by), ("nothing_more", a.nothing_more),
                     ("not_with", a.not_with)):
            if v:
                row[k] = v
        if a.more:
            ask.setdefault("later", []).append(row)
        else:
            ask.update(row)
        told = {g for x in [ask] + (ask.get("later") or []) for g in x.get("about") or gaps}
        return {"answered": a.row, "answer": f"recorded, {len(a.answer or '')} characters, kept in the docket record",
                **({"no_answer_yet_for": [g for g in gaps if g not in told]} if set(gaps) - told else {})}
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
    k.add_argument("--gap", nargs="+", help="the gaps this ask is meant to fill")
    g = sub.add_parser("add-gap")
    for x in ("--item", "--who", "--settled-by"):
        g.add_argument(x, required=True)
    g.add_argument("--why")
    g.add_argument("--priority", choices=("now", "soon", "later"), default="soon")
    g.add_argument("--moves", nargs="+")
    g = sub.add_parser("mark-read")
    g.add_argument("--id", required=True, help="the D, C or V id somebody has opened and read")
    g.add_argument("--on", required=True)
    g = sub.add_parser("close-gap")
    g.add_argument("--gap", required=True)
    g.add_argument("--by", required=True, nargs="+", help="the D, C or V ids that settle it")
    g.add_argument("--words", help="the words that settle it, when only a message is named and no paper")
    g.add_argument("--not-needed", action="store_true", help="the message in --by says that it is not needed any more")
    g.add_argument("--on", required=True)
    r, w = sub.add_parser("answer-ask"), sub.add_parser("add-word")
    r.add_argument("--row", type=int, required=True)
    r.add_argument("--gap", nargs="+", help="which gaps of this ask the answer is about; needed when the ask names several")
    r.add_argument("--more", action="store_true", help="something more came in for an ask that has an answer")
    r.set_defaults(who=None)
    w.add_argument("--from", dest="who", required=True, help="who wrote without being asked")
    w.add_argument("--gap", nargs="+", required=True, help="which gaps it is about")
    for r in (r, w):
        r.add_argument("--answered-on", required=True)
        r.add_argument("--answer", default="")
        r.add_argument("--source", nargs="+", help="the D, C or V ids that carry the answer")
        r.add_argument("--left", help="what is still open for that gap")
        r.add_argument("--left-with", help="who has what is left, when it is not the person who answered")
        r.add_argument("--left-by", help="the day it should be there (YYYY-MM-DD); nobody is reminded before")
        r.add_argument("--nothing-more", action="store_true", help="this person does not have it, or their part has come another way")
        r.add_argument("--not-with", help="somebody who turned out not to have it, whoever said before that they do")
    g = sub.add_parser("link-ask")
    g.add_argument("--row", type=int, required=True, help="an older ask, or one that was for more gaps than it names")
    g.add_argument("--gap", nargs="+", required=True, help="the gaps it was meant to fill")
    b = sub.add_parser("take-back")
    which = b.add_mutually_exclusive_group(required=True)
    which.add_argument("--gap", help="a closed gap that is open again")
    which.add_argument("--row", type=int, help="an ask that was never sent, or an add-word that was wrong")
    b.add_argument("--on", required=True)
    b.add_argument("--why", required=True)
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
        with only_one(a.docket_json) as path:
            with open(path, "rb") as fh:
                raw = fh.read()
            d = json.loads(raw.decode("utf-8-sig"))
            why = docket_shape(d)
            if why:
                raise BadInput(why)
            why = evidence_dir_problem(d.get("meta", {}).get("evidence_dir"), os.path.dirname(path))
            if why:
                raise Refused(why + "; the builder would refuse this docket (fix meta.evidence_dir first)")
            result = run(d, a)
            d.setdefault("meta", {}).setdefault("case_id", os.urandom(8).hex())          # tells this case's pages from another's
            put(path, json.dumps(d, indent=1, ensure_ascii=False) + "\n", raw)
    except json.JSONDecodeError as exc:
        print(f"Bad input: the docket record is damaged ({exc}); nothing was changed. Go back to your last good copy of it.", file=sys.stderr)
        return 2
    except (ValueError, BadInput) as exc:
        print(f"Bad input: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Could not read or write the record: {exc}", file=sys.stderr)
        return 2
    except Refused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 3
    digest = hashlib.sha256(raw).hexdigest()
    result.update({"run_id": digest[:12], "inputs_sha256": digest,
                   "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

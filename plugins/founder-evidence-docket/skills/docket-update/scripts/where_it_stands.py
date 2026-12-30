#!/usr/bin/env python3
"""Where each gap stands, what came in and is not used yet, and what to ask each person next.

Usage: python where_it_stands.py DOCKET_JSON OUT_FILE.md [--today 2033-05-04]

This page is one turn of the wheel, read from the record alone (hearing_log.py writes it): something comes in, it answers an
ask, the ask was meant to fill a gap, the gap closes or a smaller one is left, and the next ask goes out. Each person is
followed on their own, by the last thing that happened with them for the gap: an ask to them, an answer from them, or somebody's
word that they have what is left or do not have it. On the same day the row decides, but an ask of the same day does not show
that a paper was looked at. A gap is
  - closed: it names the registered items that settled it, or the message that says it is not needed any more;
  - answer in: something came in that nobody has read, or of which nobody has said what it leaves open. Nobody is chased for the
    gap before that is done; a later ask for the gap says that it was looked at;
  - rest open: somebody said what is left and who has it. That person is asked next, until they were asked or have answered;
  - waiting: an ask is out, or somebody promised something and its day has not passed;
  - late: the day of an ask or of a promise has passed;
  - not asked: nobody was asked yet;
  - unclear: no ask names it, but there is an ask that names no gap and may have been for it (link-ask says which).
Then: papers, chats and voice notes that nobody has read or that nothing in the record uses yet, and one list per person of
what to ask next. It never says that somebody did not answer: it says that no answer is in the record.

The page is private (it names people and asks). It is written only to the .md path given, never over the record or over
a file this script did not write (a page changed by hand counts as such). Nothing is sent. Standard library only; no network.
Exit codes: 0 written; 2 bad input; 3 refused (the reason is printed).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

TITLE = "# Where it stands, as of "
PARTS = ("documents", "chats", "voice", "gaps", "asks", "chronology", "decisions", "hearings", "counsel_dates", "law_claims", "updates")
CITING = ("chronology", "decisions", "hearings", "counsel_dates", "law_claims")
ITEM_ID = re.compile(r"\b[DCV]\d+\b")

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from hearing_log import BadInput, number_gaps  # noqa: E402
from safe_files import Refused, check_name, only_one, own_page, put, signed  # noqa: E402


def text(v):
    return "" if v is None else str(v).strip()


def cell(v):
    return " ".join(text(v).replace("|", "/").split()) or "-"


def day(v, where):
    try:
        return dt.date.fromisoformat(text(v))
    except ValueError:
        raise BadInput(f"{where}: write the date as YYYY-MM-DD, got {text(v)!r}") from None


def ids(v):
    """The gap ids of a row, whether written as a list or as one word."""
    return [text(x) for x in (v if isinstance(v, list) else [v]) if text(x)]


def same(name, cast=None):
    """One key for one person: capitals, spaces and a leading "the" do not count, and a role, an alias or one word of a
    name from the cast table stands for its person when only one person carries it."""
    key = re.sub(r"^the ", "", " ".join(text(name).split()).casefold())
    return (cast or {}).get(key, key)


def cast_keys(d):
    found = {}
    for c in d.get("cast", []) if isinstance(d.get("cast"), list) else []:
        for word in [c.get("name"), c.get("role"), *ids(c.get("aliases")), *text(c.get("name")).split()] if isinstance(c, dict) and text(c.get("name")) else []:
            if text(word):
                found.setdefault(same(word), set()).add(same(c["name"]))
    return {word: names.pop() for word, names in found.items() if len(names) == 1}


def answers_of(ask, n, gap_id=None):
    """Every answer to an ask that is about this gap (an answer that names no gap is about all gaps of its ask)."""
    later = ask.get("later") or []
    if not isinstance(later, list) or not all(isinstance(x, dict) for x in later):
        raise BadInput(f"asks[{n}].later must be a list of objects")
    out = []
    for k, a in enumerate([ask] + later):
        if text(a.get("answered_on")) and (gap_id is None or gap_id in (ids(a.get("about")) or [gap_id])):
            who, left = text(ask.get("to")), text(a.get("left"))
            out.append({"at": (day(a["answered_on"], f"asks[{n}].answered_on"), n, k), "who": who, "source": ids(a.get("source")),
                        "words": text(a.get("answer")), "left": left, "has_it": left and text(a.get("left_with")) or who,
                        "by": day(a["left_by"], f"asks[{n}].left_by") if text(a.get("left_by")) else None,
                        "due": ask["due"], "over": bool(a.get("nothing_more")), "not_with": ids(a.get("not_with"))})      # due is None for somebody who was not asked
    return out


def unread(answer, items):
    return [i for i in answer["source"] if not text((items.get(i) or {}).get("read_on"))]


def said(a, items):
    """Who answered when, with what, and what that left. The words themselves stay in the record."""
    line = f"{cell(a['who'])} answered on {a['at'][0]} ({', '.join(a['source']) or 'words only'})"
    line += f", not read yet: {', '.join(unread(a, items))}" if unread(a, items) else ""
    if a["left"]:
        line += f"; still open: {cell(a['left'])}" + (f" ({cell(a['has_it'])} has it)" if same(a["has_it"]) != same(a["who"]) else "")
    line += f"; not with {cell(', '.join(a['not_with']))}" if a["not_with"] else ""
    return line + ("; nothing more from them" if a["over"] else "")


def state_of(gap, asks, items, today, cast, loose=()):
    """(state, words for the page, [(whom to ask next, for what)])"""
    what = text(gap.get("settled_by")) or text(gap.get("item"))
    by = ids(gap.get("closed_by"))
    if by and all(text((items.get(i) or {}).get("read_on")) for i in by):
        how = "not needed any more since" if gap.get("not_needed") else "closed on"
        return "closed", f"{how} {cell(gap.get('closed_on'))} by {', '.join(by)}", []
    says = [f"closed by {', '.join(by)}, which is not in the register or was not read"] if by else []
    again = (gap.get("taken_back") or [{}])[-1]
    says += [f"opened again on {cell(again.get('on'))}: {cell(again.get('why'))}"] if again else []
    if not asks and loose:
        return "unclear", "; ".join(says + ["no ask names it; see below whether one was for it"]), [
            (text(gap.get("who")) or "nobody named yet", f"{what} (first see below whether an ask was already for it)")]
    if not asks:
        return "not asked", "; ".join(says + ["nobody asked yet"]), [(text(gap.get("who")) or "nobody named yet", what)]
    answers = sorted((x for n, a in asks for x in answers_of(a, n, gap["id"])), key=lambda x: x["at"])
    for x in answers:
        if not (x["source"] or x["left"] or x["over"]):             # hearing_log.py no longer takes words alone for a gap
            x["left"] = what
    sent = sorted(((a["sent"], n, -1), text(a.get("to")), a["due"]) for n, a in asks if a["due"])
    names, left = {}, [x for x in answers if x["left"]]
    for name in [to for _, to, _ in sent] + [x[k] for x in answers for k in ("who", "has_it")]:
        names.setdefault(same(name, cast), name)
    to_do = [x for x in answers if unread(x, items)]
    shown, waits, late, asks_next = list(to_do), [], [], []
    for who, name in names.items():
        ask = max((s for s in sent if same(s[1], cast) == who), default=None)
        mine = [x for x in answers if same(x["who"], cast) == who]
        gone = max((x["at"] for x in answers if who in [same(w, cast) for w in x["not_with"]]), default=(dt.date.min,))
        about = [x for x in left if same(x["has_it"], cast) == who and x["at"] > gone]   # what they have, whoever said so
        rest = (about or left or [{"left": what}])[-1]["left"]
        named = next((x["by"] for x in reversed(about) if x["by"]), None)   # a day stays until another one is named
        last = mine[-1] if mine else None
        shown += mine[-1:] + [x for x in mine if x["source"] and not x["left"]]        # a paper nobody has placed stays in the line
        shown += [x for x in answers if x["at"] == gone]
        came = last and not last["left"] and not last["over"] and not any(at[0] > last["at"][0] for at, _, _ in sent) \
            and str(last["at"][0]) > text(again.get("on"))        # what came before the gap was opened again was looked at then
        if ask and ask[0] > gone and not (last and last["at"] > ask[0]) and not came:
            due = max(ask[2], named or ask[2])
            waits.append(f"asked {cell(name)} on {ask[0][0]}, no answer in the record; follow up by {due}")
            if due < today:
                late.append((name, f"{rest} (asked before, no answer in the record)"))
            continue
        word = next((x for x in reversed(about) if not last or x["at"] > last["at"] or last["left"] and x["at"][0] == last["at"][0]
                     and same(x["who"], cast) == who and (x is last or x["left"] != last["left"])), None)
        if came:                                                  # something came in and nobody has said what it leaves
            to_do += [last] if last not in to_do else []
            shown += about[-1:]
            continue
        if word is None:
            continue
        shown.append(word)
        own, on = same(word["who"], cast) == who, word["at"][0]
        day_named = word["by"] or (named if named and named >= on else None)
        by = day_named or (word["due"] if own and word["due"] and word["due"] >= on else None)
        if by and by >= today and (day_named or not word["source"]):
            waits.append(f"{cell(name)} has until {by}")
        elif by and by < today:
            late.append((name, f"{rest} ({'answered' if own else word['who'] + ' named them'} on {on}, follow up was due by {by})"))
        else:
            asks_next.append((name, rest + (f" ({word['who']} named them on {on})" if not own else
                                            f" (follow up by {by})" if by else f" (answered on {on}, no day was named)")))
    says += [said(x, items) for x in sorted({x["at"]: x for x in shown}.values(), key=lambda x: x["at"])]
    if to_do:
        return "answer in", "; ".join(says + ["read it, then close the gap, or say what is left and who has it"] + waits), []
    if not (late or asks_next or waits):                          # everybody who was asked or named has nothing more
        who = text(gap.get("who"))
        done = {*names, *(same(w, cast) for x in answers for w in x["not_with"])}
        who = "nobody named yet" if not who or same(who, cast) in done else who
        if not sent and not left and who != "nobody named yet":   # only people who were not asked have said that they do not have it
            return "not asked", "; ".join(says), [(who, what)]
        if again and not left:
            return "rest open", "; ".join(says), [(text(gap.get("who")) or who, f"{what} (opened again on {cell(again.get('on'))})")]
        asks_next = [(who, f"{(left or [{'left': what}])[-1]['left']} (who else could have it?)")]
    return "late" if late else "rest open" if asks_next else "waiting", "; ".join(says + waits), asks_next + late


def loose_line(a, items, today):
    """(is it done, its line) for an ask that names no gap. Done: something came for it and nothing is left."""
    got = sorted(answers_of(a, 0), key=lambda x: x["at"])
    done = bool(got) and bool(got[-1]["over"] or got[-1]["source"] and not got[-1]["left"])
    end = said(got[-1], items) + (f" (by {got[-1]['by']})" if got[-1]["by"] else "") if got else \
        f"no answer in the record; follow up by {a['due']}" + (" (passed)" if a["due"] < today else "")
    return done, f"- {cell(a.get('to'))}, {a['sent']}: {cell(a.get('ask'))} - {end} (row {a['row']})"


def build(d, today):
    if not isinstance(d, dict):
        raise BadInput("the docket record must be a JSON object")
    for k in PARTS:
        if not isinstance(d.get(k, []), list) or not all(isinstance(x, dict) for x in d.get(k, [])):
            raise BadInput(f"{k} must be a list of objects")
    items = {text(x.get("id")): x for k in ("documents", "chats", "voice") for x in d.get(k, []) if text(x.get("id"))}
    number_gaps(d)                                                # the numbers the first command will write
    gaps = d["gaps"]
    asks = [dict(a, row=n + 1, **{k: None if a.get("unasked") else day(a.get(v), f"asks[{n}].{v}") for k, v in (("sent", "sent_on"), ("due", "follow_up_by"))})
            for n, a in enumerate(d.get("asks", []))]
    known, cast = {g["id"] for g in gaps}, cast_keys(d)
    named = {i for a in asks if not a.get("taken_back") for i in ids(a.get("gaps"))}
    alone = any(g["id"] not in named and not g.get("closed_by") for g in gaps)      # then an answered ask may have been for it too
    loose = [loose_line(a, items, today) for a in asks if not set(ids(a.get("gaps"))) & known and not a.get("taken_back")]
    loose = [line for done, line in loose if alone or not done]
    rows, next_asks, counts = [], {}, {}
    for g in gaps:
        mine = [(n, a) for n, a in enumerate(asks) if g["id"] in ids(a.get("gaps")) and not a.get("taken_back")]
        state, says, asks_next = state_of(g, mine, items, today, cast, loose)
        counts[state] = counts.get(state, 0) + 1
        rows.append(f"| {cell(g['id'])} | {cell(g.get('item'))} | {state} | {says} |")
        for who, what in asks_next:
            next_asks.setdefault(same(who, cast), (who, []))[1].append(f"{g['id']}: {cell(what)}")
    cited = {i for k in CITING for i in ITEM_ID.findall(json.dumps(d.get(k, []), ensure_ascii=False))} | {i for g in gaps for i in ids(g.get("closed_by"))}
    texts = [{k: v for k, v in g.items() if k != "taken_back"} for g in gaps] + d.get("updates", [])
    named = set(ITEM_ID.findall(json.dumps(texts, ensure_ascii=False))) | {
        i for a in asks if not a.get("taken_back") for x in [a] + (a.get("later") or []) for i in ids(x.get("source"))
        if any(g["id"] in (ids(x.get("about")) or ids(a.get("gaps"))) and text(x.get("answered_on")) < (text(g.get("closed_on")) or "9")
               for g in gaps)}                                    # what comes after the closing is new
    idle = [(i, "Read, not used yet" if text(x.get("read_on")) else "Not read yet") for i, x in items.items() if not text(x.get("read_on")) or i not in cited | named]
    out = [f"{TITLE}{today}", "", "PRIVATE: for you, not for passing around. Nothing here was sent.", ""]
    out += ["| Gap | What is missing | State | Where it stands |", "|---|---|---|---|"] + (rows or ["| - | no gaps recorded | - | - |"])
    out += ["", "## Came in, not read or not used yet", ""]
    out += [f"- {i}: {cell(items[i].get('title') or items[i].get('summary') or items[i].get('speaker'))}. {state}: which gap does it "
            "fill, which line does it change, which new question does it raise?" for i, state in idle] or ["- Nothing."]
    out += ["", "## Ask next, one message per person", ""]
    out += [f"- **{cell(who)}**: " + "; ".join(what) + "." for who, what in next_asks.values()] or ["- Nobody to ask."]
    if loose:
        out += ["", "## Asks that name no gap", "", "Say which gap each was for: `link-ask --row N --gap ID`.", ""]
        out += loose
    page = re.sub(r"[\[\]<>`]|(?<=:)//|(?<=www)\.", " ", "\n".join(out))        # no word in the record becomes a link or a picture
    return page + "\n", {**counts, "not read or not used yet": len(idle), "people to ask": len(next_asks)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docket_json")
    ap.add_argument("out_file")
    ap.add_argument("--today", help="date to check against (YYYY-MM-DD); default: today")
    a = ap.parse_args(argv)
    try:
        check_name(a.out_file)
        with only_one(a.docket_json), only_one(a.out_file) as path:              # not while a change is being saved
            with open(a.docket_json, encoding="utf-8-sig") as fh:
                d = json.load(fh)
            page, counts = build(d, day(a.today, "--today") if a.today else dt.date.today())
            case = [isinstance(d.get("meta"), dict) and text(d["meta"].get("case_id")), os.path.realpath(a.docket_json)]   # the id comes with the first change
            marks = [f"where_it_stands.py {hashlib.sha256(x.encode()).hexdigest()[:12]}" for x in case if x]        # a page of another case stays
            put(path, signed(page, marks[0]), own_page(path, marks, a.docket_json))
    except Refused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 3
    except json.JSONDecodeError as exc:
        print(f"Not written: the docket record is damaged ({exc}). Go back to your last good copy of it.", file=sys.stderr)
        return 2
    except (BadInput, OSError, ValueError) as exc:
        print(f"Not written: {exc}", file=sys.stderr)
        return 2
    print("; ".join(f"{k}: {v}" for k, v in counts.items()) + f"\nPrivate page: {os.path.abspath(a.out_file)}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())

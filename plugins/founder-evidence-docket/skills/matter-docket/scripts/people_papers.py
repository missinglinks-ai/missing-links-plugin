#!/usr/bin/env python3
"""Who holds which paper, and is each person's identity paper fit to use?

Usage (every option: COMMAND --help):
  python people_papers.py DOCKET_JSON PEOPLE_JSON add-person --role sister [--name N] [--needs passport ...] [--died] [--was OLD] ...
  python people_papers.py DOCKET_JSON PEOPLE_JSON add-paper --person WHO --kind passport [--country C] [--doc D007 --opened-on D] ...
  python people_papers.py DOCKET_JSON PEOPLE_JSON add-search --person WHO --for PAPER --where C1 ... --from D --to D ...
  python people_papers.py DOCKET_JSON PEOPLE_JSON remove-paper --person WHO --kind K [--country C] [--doc D007]
  python people_papers.py DOCKET_JSON PEOPLE_JSON remove-person --person WHO
  python people_papers.py DOCKET_JSON PEOPLE_JSON page OUT_FILE.md [--today 2033-05-04] [--soon-days 180]

DOCKET_JSON is only read, for the register of papers and chats. The rows live in PEOPLE_JSON, a file of their own, so that nobody who
may read the docket sees them by that. The first add-person makes it.

--person is whose paper it is; --held-by is who has the original, or promised to send it, and that person is asked for it (for a new
one in place of one that ended, the person whose paper it is). Both must be in the table: add-person first, also for a bank or a
friend. Rows are checked before they are saved. Given again, a row is changed, not doubled: a person is found by name, or by role when
no name is given, and --was brother --name Karl gives the brother without a name his name; a paper by its kind and --doc, or it fills
the promise it answers; a search by the person and the paper. Only what is given changes; --clear empties a field.
page writes one private working page (shape of the rows: ../references/record-shape.md): a table per person, what to look at, and one
short ask per person. It goes only to the .md path given, never over the records or a file this script did not write.

What it checks, each from what was written in the record after opening the paper:
  - a needed paper is held, listed but not opened, promised, not found or not looked for yet. "Not found" needs a search that names
    the paper in full, starts at the first message, covers every chat in the register, is not older than 14 days, and somebody saying
    with --everywhere that no chat, mailbox or folder is left. Nobody is asked before that. A paper somebody promised is not searched
    for: after a week they are reminded.
  - an opened paper past its last valid day, or within --soon-days of it; an address on it that is old, as you say with --address-is
    (there is no field for the address); a name printed in another order or written differently; a side still to come; one file put
    under two people (then nothing is asked about it). A person can hold two passports: one is set aside only by its own
    --replaced-by.
  - a signer with no identity paper written here; and nobody is told to ask somebody who has died or is not in the table.
It says what differs. Whether a difference matters is for the lawyer or the office that will take the paper.

Seven or more digits together are refused in every field (exit 3), also with spaces, dots, dashes or slashes between them. Real dates
and spans of years that stand by themselves are not counted. It is a guard, not a proof: a number with letters between its digits gets
through, so write only the last four of any identity number.
Only one change is saved at a time; a second one started meanwhile is refused and has to be run again. A file that exists is written
into, so its owner and every access right stay; a new file, and FILE.saving with the old text while it is written, is for its owner only on Linux and macOS.
Standard library only; no network. Exit codes: 0 written; 2 bad input; 3 refused (the reason is printed).
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata

# A run of digits, whatever signs are between them, may be long only when all of it is dates (with a time) or spans of years.
RUN = re.compile(r"\d(?:[\W_]*\d)*")
A_DATE = (r"(?:(?:\d{4}[-.]\d\d[-.]\d\d|\d\d?[./-]\d\d?[./-]\d{4})(?:[ T][0-2]\d:[0-5]\d(?::[0-5]\d)?)?" r"|(?:19|20)\d\d ?[-/\u2013] ?(?:(?:19|20)\d\d|\d\d))")
DATES = re.compile(A_DATE + r"(?:(?:[ ,;]+| - )" + A_DATE + ")*")
# One letter typed on different keyboards (Arabic and Urdu forms).
SAME_LETTER = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0647": "\u06c1", "\u06d5": "\u06c1", "\u0640": None})
APOSTROPHES = dict.fromkeys(map(ord, "'`\u2018\u2019\u02bc"))
SEARCH_FRESH_DAYS = 14
OLD_PAGE = "A page made before still shows this until you make it again."
REMIND_AFTER_DAYS = 7
HAS_AN_END = {"passport", "identity", "id", "card", "licence", "license", "permit", "visa"}
IDENTITY = {"passport", "identity", "id"}
TITLE = "# People and papers, as of "
NO_SPACES = ("CJK", "HIRAGANA", "KATAKANA", "HANGUL")
PERSON_CLEAR = ("needs", "must-sign", "lives-in", "died")
PAPER_FIELDS = ("kind", "country", "doc", "opened_on", "valid_to", "no_end_date", "name_as_printed", "address_is", "held_by", "still_to_come", "promised_on", "replaced_by")
PAPER_CLEAR = tuple(k.replace("_", "-") for k in PAPER_FIELDS[1:])


class BadInput(Exception):
    pass


class Refused(Exception):
    pass


def text(v):
    return "" if v is None else str(v).strip()


def day(v, where):
    s = text(v)
    if not s:
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise BadInput(f"{where}: write the date as YYYY-MM-DD, got {s!r}") from None


def script(c):
    return unicodedata.name(c, "").split(" ")[0].split("-")[0]


def words(v):
    """The words of a name or a kind of paper, without case, commas, Latin accents or Arabic vowel signs.
    Marks that are part of a letter elsewhere (Indic vowel signs, the breve of a Cyrillic letter) stay."""
    kept, base = [], ""
    for c in unicodedata.normalize("NFKD", text(v).translate(APOSTROPHES)):
        if unicodedata.combining(c) or unicodedata.category(c).startswith("M"):
            if script(base or " ") in ("LATIN", "GREEK") or "\u0610" <= c <= "\u061a" or "\u064b" <= c <= "\u065f" \
                    or c == "\u0670":
                continue
        else:
            base = c
        kept.append(c)
    s = unicodedata.normalize("NFC", "".join(kept)).translate(SAME_LETTER).casefold()
    out, word = [], ""
    for c in s + " ":
        if script(c) in NO_SPACES and c.isalnum():   # written without spaces: each sign is a word of its own
            out += [word, c]
            word = ""
        elif c.isalnum() or unicodedata.category(c).startswith("M"):
            word += c
        else:
            out.append(word)
            word = ""
    return [w for w in out if w]


def objects(d, key, where):
    v = d.get(key, [])
    if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
        raise BadInput(f"{where}{key} must be a list of objects")
    return v


def is_date(s):
    a, b, c = (int(x) for x in re.split(r"[./-]", s))
    for y, m, d in ((a, b, c),) if s[:4].isdigit() else ((c, b, a), (c, a, b)):
        with contextlib.suppress(ValueError):
            return 1500 <= dt.date(y, m, d).year < 2200
    return False


def long_number(s):
    """2033-05-01 is a date; 2033-00-39 is none, and 12 2033-05-01 is a number of ten digits."""
    return any(sum(c.isdigit() for c in run) >= 7 and not (DATES.fullmatch(run) and all(
        is_date(x) for x in re.findall(r"\d{4}[-.]\d\d[-.]\d\d|\d\d?[./-]\d\d?[./-]\d{4}", run))) for run in RUN.findall(s))


def refuse_numbers(x, path):
    if isinstance(x, dict):
        for k, v in x.items():
            refuse_numbers(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            refuse_numbers(v, f"{path}[{i}]")
    elif x is not None and long_number(str(x)):
        raise Refused(f"{path} holds a long number. Write only its last four digits, never the whole number.")


def label(p):
    """The kind of paper, with its country where the row gives one: 'passport (Norland)'."""
    country = text(p.get("country"))
    return text(p["kind"]) + (f" ({country})" if country else "")


def meets(needed, p):
    """'passport' is met by a passport of any country, 'Norland passport' only by one of Norland. The order of the words
    counts: a transfer from mother to son is not one from son to mother."""
    want, kind, country = words(needed), words(p["kind"]), words(p.get("country"))
    return want == kind or bool(country) and want in (country + kind, kind + country)


def as_written(paper):
    """The ways to write one paper: 'passport (Norland)' is 'Norland passport'."""
    kind, _, country = text(paper).rstrip(")").partition(" (")
    return [words(kind) + words(country), words(country) + words(kind)]


def same_paper(a, b):
    return any(w in as_written(b) for w in as_written(a))


def name_notes(papers, died):
    named = [(p, words(p.get("name_as_printed"))) for p in papers if words(p.get("name_as_printed"))]
    notes = []
    for p, w in named[1:]:
        first, base = named[0]
        if w == base:
            continue
        how = "has the same words in another order" if sorted(w) == sorted(base) else "is written differently"
        notes.append(f"The name on the {label(p)}, {text(p['doc'])}, {how} than on the {label(first)}, {text(first['doc'])}: "
                     f"\"{text(p['name_as_printed'])}\" and \"{text(first['name_as_printed'])}\"."
                     + ("" if died else " Ask which form a paper they are to sign should carry."))
    return notes


def replaced(papers, known, where):
    """Rows whose own replaced_by names an opened, registered paper of the same person, kind and country."""
    usable = [(text(p.get("doc")), words(label(p))) for p in papers if text(p.get("doc")) in known and text(p.get("opened_on"))]
    out, newer = set(), {}
    for i, p in enumerate(papers):
        new = text(p.get("replaced_by"))
        if not new:
            continue
        if new == text(p.get("doc")) or (new, words(label(p))) not in usable:
            raise BadInput(f"{where}.papers[{i}].replaced_by must name another {label(p)} of this person, with the same country, that is "
                           "in the register and has been opened (or --clear replaced-by)")
        out.add(i)
        newer[text(p.get("doc")), str(words(label(p)))] = new
    for doc, kind in newer:
        seen = set()
        while (doc, kind) in newer and doc not in seen:
            seen.add(doc)
            doc = newer[doc, kind]
        if doc in seen:
            raise BadInput(f"{where}: {doc} is replaced by a paper that it replaces itself; --clear replaced-by on the newest one")
    return out


def searched(s, chats, today):
    """What the search for one paper left out. Nothing: "not found" may be said."""
    places = [text(x) for x in s["where"]]
    if s.get("from_first_message") is not True:
        return f"it starts on {s['from']}, not at the first message"
    if not 0 <= (today - s["to"]).days <= SEARCH_FRESH_DAYS:
        return f"it stops on {s['to']}, " + ("which is after today" if s["to"] > today else f"more than {SEARCH_FRESH_DAYS} days ago")
    if [c for c in chats if c not in places]:
        return f"{', '.join(c for c in chats if c not in places)} not searched"
    return "" if s.get("everywhere") is True else \
        f"only {', '.join(places)}; nobody has said that no other chat, mailbox or folder is left"


def check_person(n, person, searches, known, chats, used_by, today, soon):
    where = f"people[{n}]"
    papers = list(objects(person, "papers", where + "."))
    needed = person.get("needed", [])
    if not isinstance(needed, list) or not all(isinstance(x, str) and words(x) for x in needed):
        raise BadInput(f"{where}.needed must be a list of paper names")
    early = []
    for i, p in enumerate(papers):
        if not words(p.get("kind")):
            raise BadInput(f"{where}.papers[{i}] needs a kind, such as passport")
        opened = day(p.get("opened_on"), f"{where}.papers[{i}].opened_on")
        if opened and opened > today:                    # nobody has opened it yet, whatever the row says
            papers[i] = {k: v for k, v in p.items() if k != "opened_on"}
            early.append(f"The {label(p)} is written as opened on {opened}, which is after today: check the date.")
    aside = {i for i in replaced(papers, known, where) if all(m == n for m, _ in used_by[text(papers[i]["replaced_by"])])}
    died = person.get("died") is True
    rows, look, ask, have, holders = [], early, [], [], {}
    for i, p in enumerate(papers):
        kind, pid = label(p), text(p.get("doc"))
        opened = day(p.get("opened_on"), f"{where}.papers[{i}].opened_on")
        end = day(p.get("valid_to"), f"{where}.papers[{i}].valid_to")
        promised = day(p.get("promised_on"), f"{where}.papers[{i}].promised_on")
        address = text(p.get("address_is"))
        if address not in ("", "current", "old", "unknown"):
            raise BadInput(f"{where}.papers[{i}].address_is is current, old or unknown; the address itself is not written")
        if not pid and not promised:
            if words(p.get("country")):          # one of Westria is wanted: "passport" alone, met by any, is not enough
                needed = [x for x in needed if words(x) != words(p["kind"])]
            if not any(meets(x, p) for x in needed):
                needed = needed + [kind]             # a row without a file is a wish: look for it first
            holders.update({x: text(p.get("held_by")) for x in needed if meets(x, p) or x == kind})
            continue
        have.append(p)
        holder = text(p.get("held_by"))
        if not pid:
            rows.append((kind, f"promised on {promised}", "", text(p.get("held_by"))))
            if promised > today:
                look.append(f"The {kind} is written as promised on {promised}, which is after today: check the date.")
            if (today - promised).days >= REMIND_AFTER_DAYS:
                ask.append((holder, f"the {kind} (promised on {promised})"))
            continue
        if pid not in known:
            state = f"{pid} is not in the register"
            look.append(f"{pid} ({kind}) is not in the register: add the file or correct the ID.")
        elif not opened:
            state = f"listed as {pid}, NOT opened"
            look.append(f"Open {pid} before saying whose {kind} it is: a file name proves nothing.")
        others = [w for m, w in used_by.get(pid, []) if m != n]
        if pid in known and opened:
            state = f"{pid}, not settled whose it is" if others else f"held, {pid}"
        if others:
            look.append(f"{pid} is also listed under {', '.join(others)}: open it and see whose it is. A scan of two papers: register each.")
        unsure = others or pid not in known or not opened      # nobody knows yet whose paper this is: no dates, no asks
        if i in aside or unsure:
            rows.append((kind, state + (f", replaced by {text(p['replaced_by'])}" if i in aside else ""), "not checked" if unsure else text(end), holder))
            continue
        if text(p.get("still_to_come")):
            state += f"; still to come: {text(p['still_to_come'])}"
            ask += [] if promised and (today - promised).days < REMIND_AFTER_DAYS else [(holder, f"{text(p['still_to_come'])} of the {kind}")]
        if died:
            pass                                         # their papers stay as they are: no new one, no new address
        elif end and end < today:
            lands = [words(q.get("country")) for q in papers]        # another one, unless it ended too or is of another country
            newer = [q for j, q in enumerate(papers) if j != i and j not in aside and words(q["kind"]) == words(p["kind"])
                     and (lands[j] == lands[i] or not lands[j] or not lands[i]) and (text(q.get("doc")) or text(q.get("promised_on")))
                     and not "" < text(q.get("valid_to")) < str(today)]
            look.append(f"The {kind} ended on {end}. " + ("Another one is here or promised: see that it is opened, with its country and "
                                                          "last day." if newer else "Ask whether a new one is on its way."))
            if not newer:
                ask.append(("", f"the new {kind}, if there is one"))
        elif end and (end - today).days <= soon:
            look.append(f"The {kind} ends on {end}, in {(end - today).days} days. Ask whether it will still be taken.")
        elif end is None and p.get("no_end_date") is not True and HAS_AN_END & set(words(p["kind"])):
            look.append(f"No last valid day written for the {kind}: read it from the paper (--valid-to), or say --no-end-date.")
        if address in ("old", "unknown") and not died:
            look.append(f"The address on the {kind} is not where they live now. Ask whether that matters here." if address == "old" else
                        f"Ask whether the address on the {kind} is where they live now.")
        rows.append((kind, state, text(end) or ("no end date" if p.get("no_end_date") is True else
                                                  "not read" if HAS_AN_END & set(words(p["kind"])) else ""), text(p.get("held_by"))))
    look += name_notes([p for i, p in enumerate(papers) if i not in aside and text(p.get("doc")) in known and text(p.get("opened_on"))
                        and all(m == n for m, _ in used_by[text(p["doc"])])], died)
    if person.get("must_sign") is True and not died and not any(IDENTITY & set(words(p["kind"])) and "application" not in words(p["kind"]) for p in have):
        look.append("Must sign, and no identity paper is written here: which one will they use?")
    for want in needed:
        if any(meets(want, p) for p in have):
            continue
        maybe = [text(p.get("doc")) or "the promised one" for p in have if not words(p.get("country")) and HAS_AN_END & set(words(p["kind"]))
                 and words(p["kind"]) in (words(want)[:len(words(p["kind"]))], words(want)[-len(words(p["kind"])):])]
        if maybe:                                        # only the user knows which country it is
            rows.append((want, f"perhaps {', '.join(maybe)}", "", holders.get(want, "")))
            look.append(f"If {' or '.join(maybe)} is the {want}, write its country (--country); if not, write which country it is.")
            continue
        holder = holders.get(want, "")
        found = [s for s in searches if s["row"] == n and same_paper(want, s["for"])]
        if found:
            short = searched(found[0], chats, today)
            if short:
                rows.append((want, f"looked for in part: {short}", "", holder))
                look.append(f"Finish the search for the {want} before asking for it: {short}.")
            else:
                rows.append((want, f"not found in {', '.join(map(text, found[0]['where']))}, {found[0]['from']} to {found[0]['to']}", "", holder))
                ask.append((holder, f"the {want}"))
        else:
            rows.append((want, "NOT LOOKED FOR yet", "", holder))
            look.append(f"Look for the {want} in every chat, mailbox and folder, over all the years, before asking for it.")
    return rows, look, ask


def names_of(people):
    """One name per row to show, and every way to point at it. Two rows that look the same are refused."""
    shown = [text(p.get("name")) or text(p.get("role")) for p in people]
    for n, who in enumerate(shown):
        if not who:
            raise BadInput(f"people[{n}] needs a role or a name")
        if words(who) in [words(w) for w in shown[:n]]:
            raise BadInput(f"two people are both called {who!r}: give each a name of their own, such as 'older brother'")
    return shown


def read_searches(d, people, shown):
    out = []
    for i, s in enumerate(objects(d, "searches", "")):
        where = s.get("where")
        if not (isinstance(where, list) and where and all(text(x) for x in where)):
            raise BadInput(f"searches[{i}].where must list the chats, mailboxes and folders that were looked through")
        if any(re.search(r"\bC\d+\b", text(x)) and not re.fullmatch(r"C\d+", text(x)) for x in where):
            raise BadInput(f"searches[{i}].where: write each chat that was searched as its ID alone, such as C1")
        start, end = day(s.get("from"), f"searches[{i}].from"), day(s.get("to"), f"searches[{i}].to")
        if not (start and end and words(s.get("for")) and words(s.get("person"))):
            raise BadInput(f"searches[{i}] needs person, for, where, from and to")
        if end < start:
            raise BadInput(f"searches[{i}]: from is later than to")
        m = person_meant(s["person"], people, shown)
        if m is None:
            raise BadInput(f"searches[{i}].person {text(s['person'])!r} fits no one person: write the name used in people")
        if any(x["row"] == m and same_paper(x["for"], s["for"]) for x in out):
            raise BadInput(f"searches[{i}]: one row for each paper of a person; put all the places in it")
        out.append({**s, "row": m, "from": start, "to": end})
    return out


def person_meant(who, people, shown):
    """The one row that a name or a role points at, or None. A part is never enough: "mother" is not the mother in law."""
    fits = [m for m, p in enumerate(people) if words(who) in (words(shown[m]), words(p.get("role")))]
    return fits[0] if len(fits) == 1 else None


def cell(v):
    return text(v).replace("|", "/").replace("\n", " ") or "-"


def build(d, today, soon):
    if not isinstance(d, dict):
        raise BadInput("the rows must be a JSON object")
    people = objects(d, "people", "")
    if not people:
        return f"{TITLE}{today}\n\nPRIVATE. Nobody is in the people file.\n", {"people": 0, "look": 0, "ask": 0}
    refuse_numbers(people, "people")
    refuse_numbers(d.get("searches", []), "searches")
    if any(text(p.get("lives_in")) and not re.fullmatch(r"[A-Za-z]{2}", text(p["lives_in"])) for p in people):
        raise Refused("lives_in is the two letters of a country, such as TH or US; there is no place for an address")
    shown = names_of(people)
    known = {text(x.get("id")) for x in objects(d, "documents", "")} - {""}
    chats = [text(x.get("id")) for x in objects(d, "chats", "") if text(x.get("id"))]
    used_by = {}
    for n, p in enumerate(people):
        for pid in {text(x.get("doc")) for x in objects(p, "papers", f"people[{n}].")} - {""}:
            used_by.setdefault(pid, []).append((n, shown[n]))
    searches = read_searches(d, people, shown)
    done = [check_person(n, p, searches, known, chats, used_by, today, soon) for n, p in enumerate(people)]
    to = {}
    for n, (_, look, ask) in enumerate(done):            # whoever has the original is asked for it, but nobody asks the dead
        for p in people[n].get("papers", []):
            if text(p.get("held_by")) and person_meant(p["held_by"], people, shown) is None:
                look.append(f"{text(p['held_by'])}, who should have the {label(p)}, fits no one person here: add them, or write the name used here.")
        for holder, what in ask:
            m = person_meant(holder, people, shown) if holder else n
            what += "" if m == n else f" of {shown[n]}"
            if m is None:
                continue
            if people[m].get("died") is True:
                look.append(f"Find out who can get: {what}." + (f" {shown[m]} had it and has died." if m != n else ""))
            else:
                to.setdefault(shown[m], []).append(what)
    out = [f"{TITLE}{today}", "", "PRIVATE: for you, not for passing around. It says what differs between papers. Whether that matters is "
           "for your lawyer or the office that will take the paper.", ""]
    for p, who, (rows, look, ask) in zip(people, shown, done):
        extra = [text(p.get("lives_in")) and f"lives in {text(p.get('lives_in'))}", p.get("must_sign") is True and "must sign", p.get("died") is True and "died"]
        out += [f"## {who}" + (f" ({', '.join(x for x in extra if x)})" if any(extra) else ""), "",
                "| Paper | Where it stands | Valid to | Original held by |", "|---|---|---|---|"]
        out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows] or ["| none listed | - | - | - |"]
        out += [""] + ([f"- {x}" for x in look] or ["- Nothing to look at." + (" What to ask for is below." if ask else "")]) + [""]
    asks = [f"- **{who}**: " + "; ".join(dict.fromkeys(ask)) + "." for who, ask in to.items()]
    out += ["## Ask each person once", ""] + (asks or ["- Nothing to ask for."])
    page = re.sub(r"[\[\]<>`]|(?<=:)//|(?<=www)\.", " ", "\n".join(out))       # nothing written in a row becomes a link, a picture or code in the page
    return page + "\n", {"people": len(done), "look": sum(len(x[1]) for x in done), "ask": len(asks)}


@contextlib.contextmanager
def only_one(path):
    """Hold PATH.saving while a file is read, changed and written: two changes never overwrite each other."""
    if os.path.islink(path):
        raise Refused(f"{path} is a link to somewhere else: name the file itself")
    path = os.path.realpath(path)
    try:
        os.close(os.open(path + ".saving", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        raise Refused(f"another change is being saved; run this again. If nothing else runs, a save broke off: see {path}.saving, the old text") from None
    try:
        yield path
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path + ".saving")


def write_whole(fh, data):
    fh.seek(0)
    fh.write(data)
    fh.truncate()
    fh.flush()
    os.fsync(fh.fileno())


def put(path, body, before):
    """Write into the file itself, so that its owner, its group and every access right stay. before is what it held when it was
    read, None for a new file; anything else there now was written by somebody else and stays. When the write fails, the old
    text is put back, and a new file goes away again. Until it is done the old text is in PATH.saving, in case the power goes."""
    data = body.encode("utf-8")
    if before is None:
        try:
            fh = os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600), "r+b")
        except FileExistsError:
            raise Refused(f"{path} was made by something else meanwhile; run this again") from None
    elif not os.access(path, os.W_OK):
        raise Refused(f"{path} is write-protected; take that off, then run this again")
    else:
        fh = open(path, "r+b")
    try:
        with fh:
            if before is not None and fh.read() != before:
                raise Refused(f"{path} was changed by something else meanwhile; run this again")
            if before is not None:
                with open(path + ".saving", "r+b") as kept:
                    write_whole(kept, before)
            try:
                write_whole(fh, data)
            except BaseException:
                try:
                    write_whole(fh, before or b"")
                except OSError:                                   # neither text could be written: keep the old one
                    os.replace(path + ".saving", path + ".before")
                    raise Refused(f"{path} may be damaged; the text as it was is in {path}.before") from None
                raise
    except BaseException:
        if before is None:
            os.remove(path)
        raise


def signed(page):
    """The page with a last line that names this script and the page's own fingerprint."""
    return page + f"\n<!-- people_papers.py {hashlib.sha256(page.encode('utf-8')).hexdigest()} -->\n"


def which(people, who):
    m = person_meant(who, people, names_of(people))
    if m is None:
        raise BadInput(f"{who!r} fits no one person: write the name used in people, or add the person first")
    return people[m]


def cleared(row, a, allowed):
    for f in a.clear or []:
        if f not in allowed or getattr(a, f.replace("-", "_"), None):
            raise BadInput(f"--clear takes, for a field not given in the same command: {', '.join(allowed)}")
        row.pop({"needs": "needed"}.get(f, f.replace("-", "_")), None)


def find_person(people, name, role):
    """The row that add-person means, or None for a new one."""
    if name:
        same = [p for p in people if words(p.get("name")) == words(name)]
        if not same and any(not text(p.get("name")) and words(p.get("role")) == words(role) for p in people):
            raise BadInput(f"there is a {role} without a name: say --was {role!r} if {name} is that person; if not, " "first give that row its own name")
        if same and words(same[0].get("role")) != words(role):   # a father and a son can carry one name
            raise BadInput(f"{name} is here as {text(same[0].get('role'))}: say --was {name!r} if this is the same person; "
                           "if not, give the new one a name of their own, such as 'Omar the elder'")
        return same[0] if same else None
    same = [p for p in people if words(p.get("role")) == words(role)]
    if len(same) > 1:
        raise BadInput(f"{len(same)} people have the role {role!r}: say which with --name")
    return same[0] if same else None


def find_paper(papers, a):
    """The row that add-paper or remove-paper means, or None. One scan can show two passports: the country tells them apart."""
    alike = [p for p in papers if words(p.get("kind")) == words(a.kind)
             and (not words(p.get("country")) or not words(a.country) or words(p.get("country")) == words(a.country))]
    exact = [p for p in alike if words(p.get("country")) == words(a.country)]
    for rows in ([p for p in exact if a.doc and text(p.get("doc")) == a.doc], [p for p in alike if a.doc and text(p.get("doc")) == a.doc],
                 [p for p in exact if not text(p.get("doc"))], [p for p in alike if not text(p.get("doc"))],
                 [] if a.doc or getattr(a, "promised_on", None) else exact or alike):
        if len(rows) > 1:
            raise BadInput(f"{len(rows)} rows fit this {a.kind}: say which with --country and --doc")
        if rows:
            return rows[0]
    return None


def change(d, a):
    """Change the rows in memory and say what was done; build() then checks the whole of it before anything is saved."""
    d.setdefault("people", [])
    d.setdefault("searches", [])
    people, _ = objects(d, "people", ""), objects(d, "searches", "")
    if a.cmd == "add-person":
        person = which(people, a.was) if a.was else find_person(people, a.name, a.role)
        new = person is None
        if new:
            person = {"papers": []}
            people.append(person)
        if new and a.clear:
            raise BadInput("--clear is for a person who is in the record")
        old = text(person.get("name")) or text(person.get("role"))
        cleared(person, a, PERSON_CLEAR)
        row = {"role": a.role, "name": a.name, "lives_in": a.lives_in, "must_sign": a.must_sign, "died": a.died}
        person.update({k: v for k, v in row.items() if v})
        if a.needs:
            if not isinstance(person.get("needed", []), list):
                raise BadInput("needed must be a list of paper names")
            person["needed"] = list(dict.fromkeys(person.get("needed", []) + a.needs))
        for s in d["searches"]:                          # a person who gets a name keeps the searches made under the role
            if not new and words(s.get("person")) == words(old):
                s["person"] = text(person.get("name")) or text(person.get("role"))
        for p in [x for one in people for x in objects(one, "papers", "")]:
            if not new and words(p.get("held_by")) == words(old):
                p["held_by"] = text(person.get("name")) or text(person.get("role"))
        return f"{'New' if new else 'Changed'}: {text(person.get('name')) or text(person.get('role'))}"
    person = which(people, a.person)
    who = text(person.get("name")) or text(person.get("role"))
    if a.cmd == "remove-person":
        held = [f"{label(p)} of {w}" for one, w in zip(people, names_of(people)) for p in objects(one, "papers", "")
                if one is not person and words(p.get("held_by")) == words(who)]
        if held:                                         # else a later namesake would be asked for them
            raise BadInput(f"{who} is written as having: {'; '.join(held)}. Change --held-by there first, or --clear held-by")
        people.remove(person)
        gone = [words(who)] + [words(person.get("role"))] * all(words(p.get("role")) != words(person.get("role")) for p in people)
        d["searches"] = [s for s in d["searches"] if words(s.get("person")) not in gone]
        return f"Removed: {who}, with {len(objects(person, 'papers', ''))} paper row(s) and the searches for them. {OLD_PAGE}"
    if a.cmd == "add-search":
        row = {"person": who, "for": getattr(a, "for"), "where": a.where, "from": getattr(a, "from"), "to": a.to,
               "from_first_message": a.from_first_message, "everywhere": a.everywhere}
        same = [s for s in d["searches"] if words(s.get("person")) == words(who) and same_paper(s.get("for"), row["for"])]
        if same:
            same[0].update(row)
        else:
            d["searches"].append(row)
        return f"{'Changed' if same else 'New'}: a search for the {row['for']} of {who}"
    person.setdefault("papers", [])
    papers = objects(person, "papers", "")
    paper = find_paper(papers, a)
    if a.cmd == "remove-paper":
        if paper is None or text(paper.get("doc")) != (a.doc or "") or a.country and words(paper.get("country")) != words(a.country):
            raise BadInput(f"{who} has no such row")
        papers.remove(paper)
        return f"Removed: {a.kind} of {who}. {OLD_PAGE}"
    new = paper is None
    if a.held_by:
        shown = names_of(people)
        m = person_meant(a.held_by, people, shown)
        if m is None:
            raise BadInput(f"--held-by {a.held_by!r} fits no one person: use a name as it is in the table, or add-person first")
        a.held_by = shown[m]
    if new and a.clear:
        raise BadInput(f"{who} has no such row to clear")
    if not new and a.country and not a.doc and text(paper.get("doc")) and not words(paper.get("country")):
        raise BadInput(f"{paper['doc']} has no country yet: say --doc {paper['doc']} if this is it; if not, write its own country first")
    if not new and a.doc and not a.country and not text(paper.get("doc")) and words(paper.get("country")):
        raise BadInput(f"the {label(paper)} was expected: say --country {paper['country']} if this is it; if not, write its own country")
    if new:
        paper = {}
        papers.append(paper)
    cleared(paper, a, PAPER_CLEAR)
    paper.pop("valid_to" if a.no_end_date else "no_end_date" if a.valid_to else "", None)
    paper.update({k: getattr(a, k) for k in PAPER_FIELDS if getattr(a, k)})
    return f"{'New' if new else 'Changed'}: {label(paper)} of {who}"


def check_name(out):
    if not os.path.isdir(os.path.dirname(os.path.abspath(out))):
        raise BadInput(f"there is no folder {os.path.dirname(os.path.abspath(out))}")
    if not out.lower().endswith(".md"):
        raise Refused("the page is written only to a file that ends in .md")


def own_page(path, *records):
    """What the file holds when it is this script's own page as it was written; None when there is no file yet."""
    if not os.path.exists(path):
        return None
    if any(os.path.exists(r) and os.path.samefile(path, r) for r in records):
        raise Refused("that is a record itself; name another file for the page")
    with open(path, "rb") as fh:
        old = fh.read()
    page = old.decode("utf-8", "replace")
    if signed(page.rpartition("\n<!-- ")[0]) != page:
        raise Refused("that file exists and is not a page of this script as it was written (another file, or changed by hand); name another")
    return old


def load(path):
    """(the bytes, what they say) of a JSON file."""
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        return raw, json.loads(raw.decode("utf-8-sig"))
    except ValueError as exc:
        raise BadInput(f"{path} is damaged or not JSON ({exc}); go back to your last good copy of it") from None


def rows_of(path, docket, new=False):
    """(the bytes, the rows) of the people file; with new, nothing yet when it is not there."""
    if not path.lower().endswith(".json") or os.path.exists(path) and os.path.samefile(path, docket):
        raise Refused("PEOPLE_JSON is a .json file of its own, not the docket record")
    if not os.path.exists(path):
        if new:
            return None, {}
        raise BadInput(f"there is no people file {path} yet; the first add-person makes it")
    raw, d = load(path)
    if not isinstance(d, dict) or set(d) != {"people", "searches"}:
        raise Refused(f"{path} is not a people file of this script; name another one")
    return raw, d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docket_json", help="only read, for the register of papers and chats")
    ap.add_argument("people_json", help="the private file with the rows; the first add-person makes it")
    sub = ap.add_subparsers(dest="cmd", required=True)
    def options(q, **given):
        for name, words_of in given.items():
            q.add_argument("--" + name.replace("_", "-"), help=words_of)
    q = sub.add_parser("add-person")
    q.add_argument("--role", required=True, help="sister, lawyer, late father")
    options(q, name="their name, when two people share a role", lives_in="the two letters of the country they live in, such as TH or US")
    q.add_argument("--must-sign", action="store_true")
    q.add_argument("--was", help="the name or role this row has now, to give it a new one")
    q.add_argument("--died", action="store_true", help="nobody is told to ask this person for anything")
    q.add_argument("--needs", nargs="+", help="papers this person must have, by their full names")
    q.add_argument("--clear", nargs="+", help=", ".join(PERSON_CLEAR))
    q = sub.add_parser("add-paper")
    q.add_argument("--person", required=True, help="whose paper it is, by name or role")
    q.add_argument("--kind", required=True, help="passport, identity card, birth certificate")
    options(q, country="whose passport or card it is", doc="its D id in the register", opened_on="the day somebody opened and read it",
            valid_to="its last valid day", name_as_printed="the name as the paper writes it",
            held_by="who has the original or promised to send it; somebody in the table", still_to_come="a side or page that is not here yet", promised_on="the day it was promised",
            replaced_by="the D id of the newer paper")
    q.add_argument("--no-end-date", action="store_true")
    q.add_argument("--address-is", choices=("current", "old", "unknown"), help="is the address on it where they live now?")
    q.add_argument("--clear", nargs="+", help=", ".join(PAPER_CLEAR))
    q = sub.add_parser("add-search")
    for k, h in (("person", "whose paper was looked for"), ("for", "the paper, by its full name"), ("from", "first day searched"), ("to", "last day searched")):
        q.add_argument("--" + k, required=True, help=h)
    q.add_argument("--where", required=True, nargs="+", help="each chat ID alone, each mailbox, each folder")
    q.add_argument("--from-first-message", action="store_true", help="the search began at the first message")
    q.add_argument("--everywhere", action="store_true", help="said by whoever searched: no chat, mailbox or folder is left")
    q = sub.add_parser("remove-paper")
    q.add_argument("--person", required=True)
    q.add_argument("--kind", required=True)
    options(q, country="whose passport or card it is", doc="its D id; leave out for a promise")
    q = sub.add_parser("remove-person")
    q.add_argument("--person", required=True)
    q = sub.add_parser("page")
    q.add_argument("out_file")
    q.add_argument("--today", help="date to check against (YYYY-MM-DD); default: today")
    q.add_argument("--soon-days", type=int, default=180)
    a = ap.parse_args(argv)
    if not os.path.isfile(a.docket_json):
        print(f"Docket record not found: {a.docket_json}. Make the record first (matter-docket, first build).", file=sys.stderr)
        return 2
    try:
        docket = load(a.docket_json)[1]
        if not isinstance(docket, dict):
            raise BadInput("the docket record must be a JSON object")
        register = {k: docket.get(k, []) for k in ("documents", "chats")}
        if a.cmd == "page":
            check_name(a.out_file)
            with only_one(a.people_json), only_one(a.out_file) as path:      # not while somebody is being taken out
                before = own_page(path, a.docket_json, a.people_json)
                page, counts = build({**rows_of(a.people_json, a.docket_json)[1], **register}, day(a.today, "--today") or dt.date.today(), a.soon_days)
                put(path, signed(page), before)
            done = (f"People: {counts['people']}; points to look at: {counts['look']}; people to ask: {counts['ask']}\n" f"Private page: {os.path.abspath(a.out_file)}")
        else:
            with only_one(a.people_json) as path:
                raw, d = rows_of(path, a.docket_json, new=a.cmd == "add-person")
                done = change(d, a)
                build({**d, **register}, dt.date.today(), 180)
                put(path, json.dumps(d, indent=1, ensure_ascii=False) + "\n", raw)
    except Refused as exc:
        print(f"Refused, nothing saved: {exc}", file=sys.stderr)
        return 3
    except (BadInput, OSError, ValueError) as exc:
        print(f"Not written: {exc}", file=sys.stderr)
        return 2
    print(done)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())

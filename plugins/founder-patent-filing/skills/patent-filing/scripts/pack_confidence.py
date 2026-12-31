#!/usr/bin/env python3
"""Say how sure we are that the filing pack is complete and current, and what would make it real.

Reads REGISTER (JSON, the working folder's dated register of every reading; template in
assets/register.json) and prints a confidence block plus a ranked "what would make this real"
list.

The register has an optional "conditions" object (for example {"priority_claimed": false,
"uk": true, "sg": false}). Each item has: id, label, kind (pack | office_fact | user_step),
required (true/false), required_when (optional: the name of a condition; the item is required
only when that condition is true, and when the condition is missing it is required), grade
(confirmed | inferred | open), basis (live | document | official-page | ledger | user-stated |
estimate), source, checked (ISO date or null, never in the future), limit_days (staleness
limit or null), impact (3 blocks filing, 2 changes a fee, date or count, 1 polish), settles_with
(the exact paper or detail that settles it), hand_over (upload, paste, or connect), changes (what
it moves).

The rule (stated, never by feel):
  1. Effective grade. A reading the user only stated, or one Claude estimated, is at most
     inferred: only a document, an official page or a live reading confirms. An office_fact with
     no source or no checked date is open. Any item whose checked date is older than its
     limit_days on the as-of date is stale, and stale counts as open.
  2. Level, over required items: any open -> low; else any inferred -> medium; else high.
     Two caps, applied after that and never lifted by anything else:
       a. No dated evidence -> low. Evidence is a paper or office fact: an item whose effective
          grade is confirmed, with a checked date, a basis of document, official-page, live or
          ledger, and a kind other than user_step (a sign-in check is never evidence). An empty
          register, or one holding only stated or estimated readings or sign-in checks, is low
          whatever the counts say.
       b. A filing claim ("filed:uk" or "filed:sg", from --claim or the register's "claims" list)
          is established only by that office's own receipt: an item of kind filing_receipt whose
          office and issued_by are that office, receipt_type filing_receipt or acknowledgement,
          with application_number and filing_date, confirmed with basis document and a checked
          date. A draft, another office's receipt or a payment confirmation does not count. Until
          then the status reads "not established", the level is low, and that office's receipt is
          first in the ranked list. Status is always reported; the claim only applies the cap.
  3. Weight by grade (shown, not used for the level): confirmed 1, inferred 0.5, open 0.
  4. Ranking of gaps (every item not effectively confirmed): required before optional, then higher
     impact first, then open before inferred, then id. Two things override that order: a confirmed
     item that only lacks a basis or date comes after every open or inferred one, and with no dated
     evidence a sign-in check comes after the other open or inferred items. The first gap is the one
     to settle first; settling it alone may not change the level. Scoring and the ranked list share
     one definition: the same items count as evidence, and a filing_receipt item of an office whose
     filing is not claimed is neither scored nor asked for. So a level below high always comes with a
     non-empty list, and an empty list means the level is the top one reachable.

  --as-of DATE      the date to judge freshness on (default: today, UTC). Use it for repeatable runs.
  --before FILE     an earlier output of this script; adds a "moved" block (level before and
                    after, gaps closed, gaps new) for showing what a new paper changed. The page says it in words.
  --claim CLAIM     filed:uk or filed:sg (repeatable): the filing claim being made; see cap b.
  --min-level LVL   exit 3 if the level is below LVL (use high as the gate before freezing).
  --page            draw the answer as one page (HTML) for the person instead, beside REGISTER as a new file (register-1.html),
                    and print its number and no JSON (on Windows none is drawn). It takes --agreed. On it: what the filing rests on, the one missing
                    thing first, and every item with its state and its day. It is in this plugin's own words: no text of the
                    register is on it, and an item that is not in assets/register.json is counted, not named. An error then
                    goes to stderr. It is a status page: never part of the filing pack.
  --agreed          the person was told who can open REGISTER's folder, and so the page, or that it cannot be told, and said yes
                    to this page.
  --tokens FILE     the person's own colours for that page: a CSS file that sets colours, nothing else.

Standard library only. No network. Writes nothing but the page.
Exit codes: 0 ok, 2 bad input (including a checked date after the as-of date), 3 level below
--min-level.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import sys
import zlib

GRADES = ("confirmed", "inferred", "open")
BASES = ("live", "document", "official-page", "ledger", "user-stated", "estimate")
UNCONFIRMING = ("user-stated", "estimate")
WEIGHT = {"confirmed": 1.0, "inferred": 0.5, "open": 0.0}
LEVELS = ("low", "medium", "high")
EVIDENCE_BASES = ("document", "official-page", "live", "ledger")
OFFICES = ("uk", "sg")
OFFICE_NAMES = {"uk": "UK IPO", "sg": "IPOS Singapore"}
OWN_RECEIPT_TYPES = ("filing_receipt", "acknowledgement")
KINDS_NEEDING_SOURCE = ("office_fact", "filing_receipt")


class BadInput(ValueError):
    pass


def parse_date(s, what):
    try:
        return datetime.date.fromisoformat(s)
    except (TypeError, ValueError):
        raise BadInput("%s is not an ISO date: %r" % (what, s))


def checked_age(item, as_of):
    checked = item.get("checked")
    if not checked:
        return None
    age = (as_of - parse_date(checked, "item %s checked" % item.get("id"))).days
    if age < 0:
        raise BadInput("item %s: checked date %s is after the as-of date" % (item.get("id"), checked))
    return age


def effective(item, as_of):
    """Return (grade, note) after the basis, source and staleness rules."""
    g = item.get("grade")
    if g not in GRADES:
        raise BadInput("item %s: grade must be one of %s" % (item.get("id"), ", ".join(GRADES)))
    basis = item.get("basis")
    if basis is not None and basis not in BASES:
        raise BadInput("item %s: basis must be one of %s" % (item.get("id"), ", ".join(BASES)))
    age = checked_age(item, as_of)
    if item.get("kind") in KINDS_NEEDING_SOURCE:
        kind = item["kind"].replace("_", " ")
        sourced = isinstance(item.get("source"), str) and item["source"].strip()
        if sourced and age is None:
            return "open", "%s needs a checked date" % kind
        if not sourced or age is None:
            return "open", "%s without a source and checked date" % kind
    limit = item.get("limit_days")
    if age is not None and limit is not None and age > int(limit):
        return "open", "stale: checked %d days ago, limit %d" % (age, int(limit))
    if g == "confirmed" and basis in UNCONFIRMING:
        return "inferred", "%s: only a document confirms it" % basis
    return g, ""


def is_required(item, conditions):
    when = item.get("required_when")
    if when:
        return bool(conditions.get(when, True))
    return bool(item.get("required", True))


def is_evidence(r):
    """A dated, confirmed paper or office fact. A user_step (for example a sign-in check) never counts.

    The one definition of evidence, used by the cap and by the ranked asks."""
    it = r["item"]
    return bool(r["grade"] == "confirmed" and it.get("checked") and it.get("kind") != "user_step"
                and it.get("basis") in EVIDENCE_BASES)


def in_scope(r, claimed):
    """The one definition of which items can be gaps, for scoring and for the ranked asks alike:
    a filing_receipt of an office whose filing is not claimed is out of scope."""
    it = r["item"]
    return not (it.get("kind") == "filing_receipt" and it.get("office") not in claimed)


def has_evidence(rows, claimed):
    """Evidence counts only rows that are evidence and in scope: scoring and the asks share this."""
    return any(is_evidence(r) and in_scope(r, claimed) for r in rows)


def filing_status(rows, as_of):
    """Per office: established only by that office's own receipt (see cap b in the module doc)."""
    out = {}
    for office in OFFICES:
        found = None
        for r in rows:
            it = r["item"]
            if it.get("kind") != "filing_receipt" or it.get("office") != office:
                continue
            num = it.get("application_number")
            # only text (or a whole number) names an application; JSON true/null must not become "True"/"None"
            number = num.strip() if isinstance(num, str) else (str(num) if type(num) is int else "")
            if (r["grade"] == "confirmed" and it.get("basis") == "document"
                    and isinstance(it.get("issued_by"), str) and it["issued_by"].strip() == office
                    and it.get("receipt_type") in OWN_RECEIPT_TYPES
                    and number and it.get("filing_date")):
                filed = parse_date(it["filing_date"], "item %s filing_date" % it.get("id"))
                checked = it.get("checked")
                # a receipt cannot show a filing dated after the day it was read, or after the assessment date
                if filed > as_of or (checked and filed > parse_date(checked, "item %s checked" % it.get("id"))):
                    continue
                found = dict(it, application_number=number)
                break
        out[office] = ({"status": "established", "item": found["id"],
                        "application_number": found["application_number"],
                        "filing_date": found["filing_date"]} if found else
                       {"status": "not established",
                        "why": "no %s receipt or acknowledgement with application number and filing date"
                               % OFFICE_NAMES[office]})
    return out


def assess(items, as_of, conditions=None, claims=None):
    conditions = conditions or {}
    claims = list(claims or [])
    for c in claims:
        if c not in ("filed:" + o for o in OFFICES):
            raise BadInput("claim must be filed:uk or filed:sg, not %r" % (c,))
    claimed = {c.split(":")[1] for c in claims}
    rows = []
    ages = []
    for it in items:
        if "id" not in it:
            raise BadInput("every item needs an id")
        g, note = effective(it, as_of)
        age = checked_age(it, as_of)
        if age is not None:
            ages.append(age)
        rows.append({"item": it, "grade": g, "note": note, "required": is_required(it, conditions)})
    req = [r for r in rows if r["required"] and in_scope(r, claimed)]
    counts = {g: sum(1 for r in req if r["grade"] == g) for g in GRADES}
    level = "low" if counts["open"] else ("medium" if counts["inferred"] else "high")
    status = filing_status(rows, as_of)
    caps = []
    if not has_evidence(rows, claimed):
        caps.append("no dated paper or office fact in scope in the register"
                    if any(is_evidence(r) for r in rows) else "no dated paper or office fact in the register")
    missing = [c.split(":")[1] for c in claims if status[c.split(":")[1]]["status"] != "established"]
    for o in missing:
        caps.append("%s filing not established by its own receipt" % OFFICE_NAMES[o])
    if caps:
        level = "low"
    weight = round(sum(WEIGHT[r["grade"]] for r in req) / len(req), 3) if req else 0.0
    stale = [r["item"]["id"] for r in rows if r["note"] and in_scope(r, claimed)]
    reason = "%d of %d required items confirmed, %d inferred, %d open" % (
        counts["confirmed"], len(req), counts["inferred"], counts["open"])
    if stale:
        reason += " (open by rule: %s)" % ", ".join(stale)
    if caps:
        reason += "; capped at low: " + "; ".join(caps)
    # a confirmed item that cannot count as dated evidence is still a gap: record its basis or date
    capped = not has_evidence(rows, claimed)

    def lacks(r):
        if r["grade"] != "confirmed":
            return None
        it = r["item"]
        if it.get("basis") not in EVIDENCE_BASES:
            base = "record the evidence basis (%s)" % ", ".join(EVIDENCE_BASES)
            if it.get("kind") == "user_step":
                # a sign-in check never counts as evidence, so recording its basis cannot lift the cap
                return base + " for the record only; it will not lift the cap, which needs a dated paper " \
                    "or office fact" if capped else base
            if capped:
                return base + (" to lift the cap" if it.get("checked") else " and a checked date to lift the cap")
            return base
        if it.get("checked"):
            return None
        if it.get("kind") == "user_step" and capped:
            return "needs a checked date, for the record only; it will not lift the cap, " \
                   "which needs a dated paper or office fact"
        return "needs a checked date"
    # a receipt row is asked for only when that office filing is claimed (the claim block adds it below)
    gaps = [r for r in rows if in_scope(r, claimed) and (r["grade"] != "confirmed" or lacks(r))]
    # a confirmed item that only lacks a basis or date ranks after every real gap, whatever its impact
    # every open or inferred item (a sign-in check included) ranks before every confirmed item that only
    # lacks a basis or date; with no evidence, a sign-in check ranks after the open items that can lift the cap
    gaps.sort(key=lambda r: (1 if r["grade"] == "confirmed" else 0,
                             1 if capped and r["item"].get("kind") == "user_step" else 0,
                             0 if r["required"] else 1,
                             -int(r["item"].get("impact", 2)),
                             0 if r["grade"] == "open" else 1,
                             str(r["item"]["id"])))
    ranked = [{
        "rank": i + 1,
        "id": r["item"]["id"],
        "label": r["item"].get("label", ""),
        "grade": r["grade"],
        "why": r["note"] or lacks(r) or ("not yet confirmed" if r["grade"] == "inferred" else "missing"),
        "settles_with": r["item"].get("settles_with", ""),
        "hand_over": r["item"].get("hand_over", ""),
        "changes": r["item"].get("changes", ""),
        "required": r["required"],
    } for i, r in enumerate(gaps)]
    # with no evidence the first ask must be able to supply it: a first gap that is not a sign-in check
    # (settling it gives a dated paper or office fact), else a first dated evidence item
    if capped and not missing and (not gaps or gaps[0]["item"].get("kind") == "user_step"):
        ranked.insert(0, {"rank": 0, "id": "first-dated-evidence", "label": "a first dated paper or office fact",
                       "grade": "open", "why": "the register holds no evidence items that count",
                       "settles_with": "one document, official page, live reading or ledger entry, with its checked date",
                       "hand_over": "upload, paste, or connect", "changes": "whether any reading can be trusted",
                       "required": True})
    for o in reversed(missing):
        rid = o + "-filing-receipt"
        ranked = [g for g in ranked if g["id"] != rid]
        ranked.insert(0, {"rank": 0, "id": rid,
                          "label": "%s filing receipt or acknowledgement" % OFFICE_NAMES[o],
                          "grade": "open", "why": status[o]["why"],
                          "settles_with": "the %s's own receipt or acknowledgement showing the "
                                          "application number and filing date" % OFFICE_NAMES[o],
                          "hand_over": "upload the receipt", "changes": "whether the filing is real",
                          "required": True})
    for i, g in enumerate(ranked):
        g["rank"] = i + 1
    confidence = {
        "level": level,
        "filing_status": status,
        "reason": reason,
        "caps": caps,
        "rule": ("required items: any open -> low; any inferred -> medium; else high; "
                 "low when there is no dated evidence or a claimed filing lacks that office's own receipt"),
        "weight_by_grade": weight,
        "counts": counts,
        "oldest_reading_days": max(ages) if ages else None,
        "moves_most": ranked[0]["id"] if ranked else None,
    }
    return confidence, ranked


KIND_NAMES = {"pack": "What goes in the pack", "office_fact": "The office's fees and rules",
              "user_step": "Your own sign-in", "filing_receipt": "The office's receipt"}
BASIS_NAMES = {"live": "a live reading", "document": "a document", "official-page": "the office's own page",
               "ledger": "an earlier record", "user-stated": "your word", "estimate": "worked out here"}


WORDS = ("id", "label", "settles_with", "hand_over", "changes")  # what a page takes from an item of the list this plugin ships with
OUR_WORDS = 0xE30E5E78  # zlib.crc32 of these words, as they ship: it shows that they were changed


def own_words():
    """The list this plugin ships with, by id: what the page calls an item, how to settle it, and what it changes. Refused once somebody
    has written other words into it: they may be the person's own, and a page shows only this plugin's."""
    ours = json.loads((pathlib.Path(__file__).resolve().parent.parent / "assets" / "register.json").read_text(encoding="utf-8"))["items"]
    if zlib.crc32(json.dumps([[it[k] for k in WORDS] for it in ours]).encode()) != OUR_WORDS:
        raise BadInput("the list in the plugin's own folder (assets/register.json) has other words in it than it came with. "
                       "Keep your register in a folder of your own, and install the plugin again")
    return {it["id"]: it for it in ours}


def the_look():
    """look.py, which lies beside this file and draws every plugin page. Without a page nobody needs it."""
    sys.dont_write_bytecode = True  # never leave compiled files in the plugin folder
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # python -I leaves this folder off the path
    import look
    return look


def draw(out, data, claims, register, agreed, tokens=None):
    """The answer in `out` as one page, in the look every plugin page has (look.py). The page may be read by somebody else, so it
    has none of the register's own text: an item of this plugin's list goes by the words of that list, any other is only counted."""
    look = the_look()
    as_of, conf, ranked = parse_date(out["as_of"], "as-of"), out["confidence"], out["what_would_make_this_real"]
    claimed = {c.split(":")[1] for c in claims}
    rows = [{"item": it, "grade": g, "note": note, "required": is_required(it, data.get("conditions") or {})}
            for it in data["items"] for g, note in [effective(it, as_of)]]
    needed = [r for r in rows if r["required"] and in_scope(r, claimed)]
    spare = [r for r in rows if not (r["required"] and in_scope(r, claimed))]
    # a gap that is no item of the register was made in assess(), so its words are ours too
    ours = {**{g["id"]: g for g in ranked if g["id"] not in {it["id"] for it in data["items"]}}, **own_words()}
    named = [g for g in ranked if g["id"] in ours][:5]
    kinds = [k for k in KIND_NAMES if any(r["item"].get("kind") == k for r in needed)]
    done = [r for r in needed if r["grade"] == "confirmed"]
    status, left, rest = conf["filing_status"], len(needed) - len(done), ""
    # an office's own receipt says filed whether or not the claim was made: never ask someone to submit and pay twice
    filed = [(OFFICE_NAMES[o], s) for o, s in status.items() if s["status"] == "established"]
    unseen = [OFFICE_NAMES[o] for o, s in status.items() if o in claimed and s["status"] != "established"]
    said = []  # one office's receipt never hides that the other one's is missing
    if filed:
        said.append("Filed at %s." % " and ".join(
            "%s on %s" % (n, look.day(s["filing_date"])) for n, s in filed))
    if unseen:
        said.append("Not shown as filed yet at %s: the office's own receipt is missing or not complete." % " and ".join(unseen))
    if said:
        title = " ".join(said)
    elif conf["level"] == "high" and needed:
        title = "Every needed item in the register is confirmed."
        rest = "Not on this page: the 24-rule grade of your text. File only when that grade says ready to lodge."
    elif left:
        title = "Not ready to file yet: %d of %d needed items %s not confirmed." % (left, len(needed), "is" if left == 1 else "are")
    elif needed:
        title = "Not ready to file yet: no dated paper or office fact backs the list."
    else:
        title = "Nothing that is needed is on the list yet." if spare else "Nothing is on the list yet."
    of_kind = lambda k, some: [r for r in some if r["item"].get("kind") == k]  # noqa: E731
    links = [{"t": KIND_NAMES[k], "s": "%d of %d confirmed" % (len(of_kind(k, done)), len(of_kind(k, needed)))} for k in kinds]
    top, say = ranked[0] if ranked and conf["level"] != "high" else None, ""  # a ready pack has no missing link, only what could be firmer
    if top:
        why, first = top["why"], ours.get(top["id"], {"label": "An item of your own", "settles_with": ""})
        links.append({"t": first["label"], "s": why if why.startswith("missing") else "missing: " + why, "missing": True})
        say = "To settle it: %s." % first["settles_with"] if 0 < len(first["settles_with"]) <= 140 else ""

    def lines(tails):
        """One line for each (id, what is said of it). Items of the person's own are counted at the end."""
        own = sum(i not in ours for i, _ in tails)
        return [ours[i]["label"] + (": " + tail if tail else "") for i, tail in tails if i in ours] + (["%d of your own" % own] if own else [])

    def rests(r, state=""):
        """An item's id and what it rests on; `state` names its grade where the heading above it does not."""
        it = r["item"]
        return it["id"], ", ".join(x for x in (state, r["note"] if r["grade"] == "open" else BASIS_NAMES.get(it.get("basis"), ""),
                                               it.get("checked") and look.day(it["checked"])) if x)
    lists = [{"t": name, "list": lines([rests(r) for r in needed if r["grade"] == grade])} for grade, name in (
        ("open", "Still open"), ("inferred", "Said or worked out, not shown on paper yet"), ("confirmed", "Confirmed"))]
    if "moved" in out:
        moved = out["moved"]
        was, now = moved["level_before"], moved["level_after"]
        lists.insert(0, {"t": "Since the check before", "list": ["The level was %s, %s" % (was, "as now" if was == now else "now it is " + now)] + [
            "%s: %s" % (word, x) for word, ids in (("Off the list", moved["gaps_closed"]), ("New on the list", moved["gaps_new"]))
            for x in lines([(i, "") for i in ids])]})
    lists.append({"t": "Also in the register, not counted above",
                  "list": lines([rests(r, "said or worked out" if r["grade"] == "inferred" else r["grade"]) for r in spare])})
    sure = "%d of %d needed items confirmed, %d said or worked out, %d open." % (
        len(done), len(needed), conf["counts"]["inferred"], conf["counts"]["open"]) if needed else ""
    seen = data.get("attorney_reviewed_on")
    try:
        seen = None if seen in (None, "") else datetime.date.fromisoformat(seen)
        if seen and seen > as_of:
            raise ValueError
    except (TypeError, ValueError):
        raise BadInput("attorney_reviewed_on has to be a day, YYYY-MM-DD, and not after the as-of date") from None
    sure += " Held at low: %s." % "; ".join(conf["caps"]) if conf["caps"] else ""
    apart = "The 24-rule grade of your text is not counted here%s." % ("" if conf["level"] == "low" else " and can hold this lower")
    apart += " Reviewed by an attorney on %s, by your own record. What changed since is not reviewed." % look.day(seen) if seen else (
        " Not reviewed by an attorney, as far as this register shows.")
    how_sure = needed or conf["level"] != "high"  # with nothing needed there is nothing to be sure of
    look.show(look.page({
        "tool": "Patent Filing", "meta": look.day(as_of), "title": title,
        "lede": "Next: %s." % (first["label"][:1].lower() + first["label"][1:] if first["label"][1:2].islower() else first["label"]) if top else rest,
        "chain": {"links": links, "say": say} if len(links) > 1 else None,
        "tiles": [{"k": "Confirmed", "v": len(done), "d": "of %d needed" % len(needed)},
                  {"k": "Said or worked out", "v": conf["counts"]["inferred"], "d": "a paper settles it"},
                  {"k": "Open", "v": conf["counts"]["open"], "d": "not known yet, or read too long ago"}] if needed else [],
        "sections": [x for x in lists if x["list"]], "sure": {"level": conf["level"], "why": ("%s %s" % (sure, apart)).strip()} if how_sure else None,
        "real": [{"what": "%s: %s" % (o["label"][:1].upper() + o["label"][1:], g["why"]), "paper": "Settled by: %s." % o["settles_with"],
                  "how": "To hand it over: %s." % o["hand_over"], "moves": "It changes: %s." % o["changes"]} for g in named for o in [ours[g["id"]]]],
        "note": ("" if how_sure else apart + " ") + (
                    "The list above ends after %d of %d: ask for the rest. " % (len(named), len(ranked)) if 0 < len(named) < len(ranked) else "")
                + ("What you added to the list yourself is counted here and named in the register. " if any(it["id"] not in ours for it in data["items"]) else "")
                + "From check %s. The age of each reading was counted to %s. This page is no part of the "
                "filing pack. Signing in, submitting and paying are your own steps. This is not legal advice."
                % (out["run_id"], look.day(as_of)),
    }, tokens), register, agreed)


def fail(text, page, e=None):
    """Say what is wrong: where every answer goes, or on stderr when a page was asked for. Others may read along there, so what an error says
    in its own words stays out: it can hold the name of an item, or where a file lies. Returns the exit code."""
    if e is not None:
        text += ": the same command without --page says what is wrong with it" if page else ": %s" % e
    print(json.dumps({"error": text}), file=sys.stderr if page else sys.stdout)
    return 2


def main(argv=None):
    page = any(x.startswith("--p") for x in (sys.argv[1:] if argv is None else argv))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=not page)  # a yes is typed whole
    ap.add_argument("register")
    ap.add_argument("--as-of")
    ap.add_argument("--before")
    ap.add_argument("--claim", action="append", default=[])
    ap.add_argument("--min-level", choices=LEVELS)
    ap.add_argument("--page", action="store_true")
    ap.add_argument("--agreed", action="store_true")
    ap.add_argument("--tokens")
    if page:  # see fail(): argparse would say back what was typed
        ap.error = lambda _: ap.exit(fail("that is not how this command goes, and --help shows it", True))
    a = ap.parse_args(argv)
    if (a.tokens is not None or a.agreed) and not a.page:
        return fail("--tokens and --agreed are for the page, so they go with --page", a.page)
    if a.page:  # first: where no page may go, not a word of the register is read for one
        look = the_look()
        try:
            look.place(a.register, a.agreed)
        except look.BadInput as e:
            return fail("the page was not drawn: %s" % e, True)

    p = pathlib.Path(a.register)
    try:
        if not p.is_file():
            return fail("register not found", a.page)
        raw = p.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        items = data["items"]
        as_of = parse_date(a.as_of, "--as-of") if a.as_of else datetime.datetime.now(datetime.timezone.utc).date()
        confidence, ranked = assess(items, as_of, data.get("conditions"),
                                     list(data.get("claims") or []) + a.claim)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return fail("bad register", a.page, e)
    digest = hashlib.sha256(raw).hexdigest()
    out = {
        "run_id": "conf-" + digest[:12],
        "inputs_sha256": digest,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "as_of": as_of.isoformat(),
        "confidence": confidence,
        "what_would_make_this_real": ranked,
    }
    if a.before:
        try:
            prev = json.loads(pathlib.Path(a.before).read_text(encoding="utf-8"))
            pids, was = {g["id"] for g in prev["what_would_make_this_real"]}, prev["confidence"]["level"]
            if not isinstance(prev["what_would_make_this_real"], list):
                raise ValueError("its gaps are not a list")
            if was not in LEVELS:
                raise ValueError("its level is not low, medium or high")
        except (OSError, ValueError, KeyError, TypeError) as e:
            return fail("bad --before file", a.page, e)
        nids = {g["id"] for g in ranked}
        out["moved"] = {"level_before": was, "level_after": confidence["level"],
                        "gaps_closed": sorted(pids - nids, key=str), "gaps_new": sorted(nids - pids, key=str)}
    if a.page:
        try:
            draw(out, data, list(data.get("claims") or []) + a.claim, a.register, a.agreed, a.tokens)
        except OSError:
            return fail("the page was not drawn: the file with the colours or this plugin's own list cannot be read", a.page)
        except (ValueError, KeyError, TypeError, AttributeError) as e:  # only a refusal of our own says why: see fail()
            return fail("the page was not drawn: %s" % (e if type(e).__name__ == "BadInput" else "something in the register does not fit it"), a.page)
    else:
        print(json.dumps(out, indent=1))
    if a.min_level and LEVELS.index(confidence["level"]) < LEVELS.index(a.min_level):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

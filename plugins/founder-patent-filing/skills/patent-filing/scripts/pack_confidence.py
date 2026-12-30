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
                    after, gaps closed, gaps new) for showing what a new paper changed.
  --claim CLAIM     filed:uk or filed:sg (repeatable): the filing claim being made; see cap b.
  --min-level LVL   exit 3 if the level is below LVL (use high as the gate before freezing).

Standard library only. No network. Writes nothing.
Exit codes: 0 ok, 2 bad input (including a checked date after the as-of date), 3 level below
--min-level.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import sys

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
        "rule": ("required items: any open -> low; any inferred -> medium; else high; "
                 "low when there is no dated evidence or a claimed filing lacks that office's own receipt"),
        "weight_by_grade": weight,
        "counts": counts,
        "oldest_reading_days": max(ages) if ages else None,
        "moves_most": ranked[0]["id"] if ranked else None,
    }
    return confidence, ranked


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("register")
    ap.add_argument("--as-of")
    ap.add_argument("--before")
    ap.add_argument("--claim", action="append", default=[])
    ap.add_argument("--min-level", choices=LEVELS)
    a = ap.parse_args(argv)

    p = pathlib.Path(a.register)
    if not p.is_file():
        print(json.dumps({"error": "register not found"}))
        return 2
    raw = p.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
        items = data["items"]
        as_of = parse_date(a.as_of, "--as-of") if a.as_of else datetime.datetime.now(datetime.timezone.utc).date()
        confidence, ranked = assess(items, as_of, data.get("conditions"),
                                     list(data.get("claims") or []) + a.claim)
    except (ValueError, KeyError, TypeError) as e:
        print(json.dumps({"error": "bad register: %s" % e}))
        return 2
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
            pids = {g["id"] for g in prev["what_would_make_this_real"]}
        except (OSError, ValueError, KeyError) as e:
            print(json.dumps({"error": "bad --before file: %s" % e}))
            return 2
        nids = {g["id"] for g in ranked}
        out["moved"] = {"level_before": prev["confidence"]["level"], "level_after": confidence["level"],
                        "gaps_closed": sorted(pids - nids), "gaps_new": sorted(nids - pids)}
    print(json.dumps(out, indent=1))
    if a.min_level and LEVELS.index(confidence["level"]) < LEVELS.index(a.min_level):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

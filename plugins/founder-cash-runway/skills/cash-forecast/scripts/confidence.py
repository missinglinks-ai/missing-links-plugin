"""Confidence, the sharpen list and the reading register for cashplan.

Used by cashplan.py; not run on its own.

The confidence rule (stated, never by feel), over the accounts:
  weight of each account = its absolute value in the plan currency (wealth net of sale cost)
  fresh confirmed share  = weight of accounts graded confirmed and within their staleness limit
                           / weight of all accounts with a balance
  low    if any account has no balance (open), or the fresh confirmed share is under 0.60
  high   if the fresh confirmed share is 0.90 or more
  medium otherwise
The block also reports the oldest reading's age and the input that moves a runs-out date most.

The sharpen list: one row per inferred, open or stale input (accounts, lines, inflows), with a
low and a high value. Each row is run through the plan case at both values; rows are ranked
open first (effect unknown), then by days the runs-out date of its pot moves, largest first.
"""
from __future__ import annotations

import copy
import json
from decimal import Decimal
from pathlib import Path

import cashplan as cp

BAND = {"inferred": Decimal("0.10"), "stale": Decimal("0.05"), "open": Decimal("0.25")}
HAND_OVER = "upload or paste it, or connect the source it comes from"


def limit(plan, acc) -> int:
    return plan.limit(acc)


def _age(plan, acc):
    return None if not acc.get("as_of") else (plan.today - cp.day(acc["as_of"], "as_of")).days


def confidence(plan, items=None) -> dict:
    total = fresh = weak = Decimal(0)
    opens, oldest = [], 0
    for acc in plan.accounts:
        v = plan.value(acc)
        if v is None:
            opens.append(str(acc["id"]))
            continue
        if acc.get("kind", "cash") == "wealth":
            v = v * (1 - cp.money(acc.get("haircut", 0), "haircut"))
        w, age = abs(v), _age(plan, acc) or 0
        oldest = max(oldest, age)
        total += w
        if acc.get("grade") == "confirmed" and age <= limit(plan, acc):
            fresh += w
        else:
            weak += w
    share = fresh / total if total else Decimal(0)
    if opens or share < Decimal("0.60"):
        level = "low"
    elif share >= Decimal("0.90"):
        level = "high"
    else:
        level = "medium"
    pct = f"{(share * 100).quantize(Decimal('1'))}%"
    reason = (f"{len(opens)} account(s) with no balance: {', '.join(opens)}" if opens else
              f"{pct} of the money rests on fresh confirmed balances")
    top = next((i for i in (items or []) if i.get("days_moved") or i.get("effect") == "unknown"), None)
    return {"level": level, "reason": reason,
            "rule": "low if any account is open or under 60% fresh confirmed; high at 90% or more; else medium",
            "weight_by_grade": {"confirmed_fresh": str((fresh / total).quantize(Decimal("0.001"))) if total else "0",
                                "inferred_or_stale": str((weak / total).quantize(Decimal("0.001"))) if total else "0",
                                "open_accounts": opens},
            "oldest_reading_days": oldest,
            "moves_answer_most": None if top is None else {k: top.get(k) for k in
                                                          ("id", "name", "days_moved", "settles_it")}}


def _first_short(doc, today, pot):
    plan = cp.Plan(doc, today)
    res = cp.walk(plan, cp.events_for(cp.compile_scenario(plan, plan.scenarios[0]), plan))
    return res["first_cash"][pot], plan.end


def _settles(row, kind, plan):
    if row.get("settled_by"):
        return row["settled_by"]
    name = row.get("name", row.get("id"))
    if kind == "account" and row.get("kind", "cash") == "wealth":
        return f"the latest statement or valuation for {name}, dated within {limit(plan, row)} days"
    if kind == "account" and acc_words(row):
        return (f"a statement, export or balance screenshot for {name}: the figure now is the user's own "
                f"words ({acc_words(row)}), and only a document confirms it")
    if kind == "account":
        since = row.get("as_of") or "the last statement"
        return (f"a statement or export for {name} covering {since} to today, "
                f"or a screenshot of its balance screen today")
    if kind == "inflow":
        return f"written confirmation for {name}: an award letter, signed order or invoice with a pay date"
    if kind == "obligation":
        return f"the bill or invoice for {name}, showing amount and due date"
    return f"at least three months of records for {name}: invoices or the bank lines that pay it"


def acc_words(row):
    return row.get("words") if row.get("basis") == "user-stated" or row.get("words") else None


def _variant(doc, section, rid, field, value):
    d = copy.deepcopy(doc)
    for row in d.get(section, []):
        if str(row.get("id")) == rid:
            row[field] = value
    return d


def sharpen(plan) -> list:
    doc, today, items = plan.doc, plan.today, []

    def effect(section, row, field, lo, hi, kind, why):
        pot = row.get("pot")
        a, end = _first_short(_variant(doc, section, str(row["id"]), field, lo), today, pot)
        b, _ = _first_short(_variant(doc, section, str(row["id"]), field, hi), today, pot)
        days = 0 if a == b else (abs((a - b).days) if a and b else ((end - (a or b)).days))
        items.append({"id": str(row["id"]), "kind": kind, "name": row.get("name", row["id"]), "pot": pot,
                      "why": why, "grade": row.get("grade"), "field": field,
                      "low": str(lo), "high": str(hi), "runs_out_at_low": cp.ym(a), "runs_out_at_high": cp.ym(b),
                      "days_moved": days, "settles_it": _settles(row, kind, plan), "hand_over": HAND_OVER})

    for acc in plan.accounts:
        age = _age(plan, acc)
        if acc.get("balance") is None:
            items.append({"id": str(acc["id"]), "kind": "account", "name": acc.get("name", acc["id"]),
                          "pot": acc.get("pot"), "why": "open: no balance", "grade": "open", "effect": "unknown",
                          "days_moved": None, "settles_it": _settles(acc, "account", plan), "hand_over": HAND_OVER})
            continue
        stale = age is not None and age > limit(plan, acc)
        if acc.get("grade") == "confirmed" and not stale:
            continue
        band = BAND["stale" if acc.get("grade") == "confirmed" else acc.get("grade", "open")]
        v = cp.money(acc["balance"], "balance")
        lo, hi = (cp.money(x, "range") for x in acc["range"]) if acc.get("range") else (v * (1 - band), v * (1 + band))
        why = (f"{acc.get('grade')}" + (f", stale: {age} days old, limit {limit(plan, acc)}" if stale else ""))
        effect("accounts", acc, "balance", lo.quantize(cp.CENT), hi.quantize(cp.CENT), "account", why)
    for section, kind in (("recurring", "line"), ("obligations", "obligation")):
        for row in doc.get(section, []):
            if row.get("grade") == "confirmed" or row.get("to_pot"):
                continue
            v = cp.money(row["amount"], "amount")
            band = cp.money(row.get("spread", 0), "spread") or BAND.get(row.get("grade"), BAND["open"])
            effect(section, row, "amount", (v * (1 - band)).quantize(cp.CENT), (v * (1 + band)).quantize(cp.CENT),
                   kind, f"{row.get('grade')}, +/-{band * 100:.0f}%")
    for row in doc.get("inflows", []):
        p = cp.money(row.get("likelihood", 1), "likelihood")
        if row.get("grade") == "confirmed" and p == 1:
            continue
        effect("inflows", row, "likelihood", "0", "1", "inflow", f"{row.get('grade')}, likelihood {p}")
    items.sort(key=lambda i: (i.get("effect") != "unknown", -(i["days_moved"] or 0), i["id"]))
    for n, i in enumerate(items, start=1):
        i["rank"] = n
    return items


def coverage_rows(plan, start_rank):
    """Statement-coverage gaps from the document store beside the plan, as document asks."""
    path = getattr(plan, "path", None)
    if not path:
        return []
    import intake
    store, rows = Path(path).parent / "documents", []
    for acc in plan.accounts:
        for g in intake.coverage_gaps(store, str(acc["id"]), plan.today):
            rows.append({"id": f"coverage:{acc['id']}:{g['from']}", "kind": "coverage",
                         "name": acc.get("name", acc["id"]), "pot": acc.get("pot"), "why": g["ask"],
                         "effect": "coverage", "days_moved": None,
                         "settles_it": f"the statement for {acc.get('name', acc['id'])} covering {g['from']} to {g['to']}",
                         "hand_over": HAND_OVER, "rank": start_rank + len(rows)})
    return rows


def attach(plan, result) -> dict:
    items = sharpen(plan)
    items += coverage_rows(plan, len(items) + 1)
    result["confidence"] = confidence(plan, items)
    result["sharpen"] = items
    return result


def _rank(basis, grade):
    """Lower is more trusted. A reading with no basis takes one from its grade."""
    basis = basis or ("statement" if grade == "confirmed" else "user-stated" if grade == "inferred" else "estimate")
    return cp.BASES.index(basis), basis


def record(plan, args, findings) -> dict:
    """Record one reading: append it to the register, write the updated plan, show before and after.

    A reading from a lower source (or a weaker grade) never silently replaces a confirmed one:
    both are kept, the gap is shown, and the plan is left as it was unless --replace is given.
    """
    acc = next((a for a in plan.accounts if str(a.get("id")) == args.account), None)
    if acc is None:
        raise cp.BadInput(f"no account {args.account!r} in the plan")
    as_of = cp.day(args.as_of, "--as-of")
    if as_of > plan.today:
        raise cp.BadInput("--as-of cannot be after the date of read")
    if args.grade not in cp.GRADES or not args.source:
        raise cp.BadInput("--grade must be confirmed, inferred or open, and --source names the document")
    new_rank, basis = _rank(getattr(args, "basis", None), args.grade)
    if basis in ("user-stated", "estimate") and args.grade == "confirmed":
        raise cp.BadInput("a figure stated from memory or estimated is graded inferred; only a document confirms it")
    reconciled = getattr(args, "reconciled_on", None)
    if basis == "ledger":
        if not reconciled:
            raise cp.BadInput("a ledger reading needs --reconciled-on; its as-of date is that date")
        as_of = cp.day(reconciled, "--reconciled-on")
    value = cp.money(args.balance, "--balance")

    def snapshot(p):
        res = cp.walk(p, cp.events_for(cp.compile_scenario(p, p.scenarios[0]), p))
        c = confidence(p, sharpen(p))
        return {"confidence": c["level"], "reason": c["reason"],
                "runs_out_plan_case": {k: cp.ym(v) for k, v in res["first_cash"].items()}}

    before = snapshot(plan)
    previous = {k: acc.get(k) for k in ("balance", "as_of", "grade", "source", "basis")}
    old_rank, _ = _rank(acc.get("basis"), acc.get("grade"))
    gap = None
    if acc.get("balance") is not None:
        gap = str((value - cp.money(acc["balance"], "balance")).quantize(cp.CENT))
    weaker = acc.get("grade") == "confirmed" and (new_rank > old_rank or args.grade != "confirmed")
    held = weaker and not getattr(args, "replace", False)
    reading = {"recorded_on": plan.today.isoformat(), "kind": acc.get("kind", "cash"), "id": args.account,
               "value": str(value), "as_of": as_of.isoformat(), "grade": args.grade, "basis": basis,
               "words": getattr(args, "words", None), "source": args.source,
               "limit_days": limit(plan, acc), "previous": previous, "gap_to_previous": gap,
               "status": "held: kept beside the confirmed reading" if held else "applied"}
    for path in (args.out, args.register):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(args.register, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(reading, default=str) + "\n")
    if held:
        return {"held": True, "reading": reading, "kept": previous, "gap": gap, "before": before,
                "why": ("a confirmed reading from a better source stands; this one is kept in the register "
                        "beside it. Show both and the gap; rerun with --replace only if the user says the "
                        "newer figure is right."), "register": args.register}
    doc = copy.deepcopy(plan.doc)
    for a in doc["accounts"]:
        if str(a.get("id")) == args.account:
            a.update({"balance": str(value), "as_of": as_of.isoformat(), "grade": args.grade,
                      "source": args.source, "basis": basis})
            if basis == "ledger":
                a["reconciled_on"] = as_of.isoformat()
            if getattr(args, "words", None):
                a["words"] = args.words
    after_plan = cp.Plan(doc, plan.today)
    after = snapshot(after_plan)
    Path(args.out).write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    return {"reading": reading, "gap": gap, "before": before, "after": after, "plan_written": args.out,
            "register": args.register}


def status(plan, register_path) -> dict:
    """The mirror: every account's latest reading, its age against its limit, and the confidence."""
    latest = {}
    if register_path and Path(register_path).exists():
        for line in Path(register_path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                latest[r["id"]] = r
    rows = []
    for acc in plan.accounts:
        age = _age(plan, acc)
        rows.append({"id": acc["id"], "name": acc.get("name"), "kind": acc.get("kind", "cash"),
                     "balance": acc.get("balance"), "as_of": acc.get("as_of"), "age_days": age,
                     "basis": _rank(acc.get("basis"), acc.get("grade"))[1],
                     "limit_days": limit(plan, acc), "grade": acc.get("grade"),
                     "stale": age is not None and age > limit(plan, acc),
                     "last_recorded": (latest.get(str(acc["id"])) or {}).get("recorded_on")})
    items = sharpen(plan)
    return {"readings": rows, "confidence": confidence(plan, items), "sharpen": items[:5]}

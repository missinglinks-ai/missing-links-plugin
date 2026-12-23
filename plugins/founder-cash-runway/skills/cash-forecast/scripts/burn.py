"""Burn against plan for cashplan: freeze a baseline, read actual spending, compare, re-forecast.

Used by cashplan.py; not run on its own.
"""
from __future__ import annotations

import csv
from decimal import Decimal

from cashplan import (RUNS, SEED, ZERO, BadInput, add_months, cents, cmd_project, compile_scenario, day,  # noqa: F401
                      events_for, finding, money, months_apart, opening, refusals, simulate_one, ym)


def cmd_baseline(plan: Plan, runs, seed):
    proj = cmd_project(plan, str(plan.scenarios[0].get("id")), weeks=13)
    compiled = compile_scenario(plan, plan.scenarios[0])
    spend = {}
    planned = []
    for d, _, pot, amt, lid, cls, _to in events_for(compiled, plan):
        if amt < 0 and cls != "transfer":
            k = spend.setdefault(ym(d), {}).setdefault(pot, {})
            k[cls] = k.get(cls, ZERO) - amt
            planned.append({"date": d.isoformat(), "pot": pot, "class": cls, "line": lid, "amount": cents(-amt)})
    sim = simulate_one(plan, plan.scenarios[0], runs, seed)
    cash, _, _, _ = opening(plan)
    return {"kind": "cash-baseline/1", "start": plan.today.isoformat(), "scenario": compiled["id"],
            "opening_cash": {p: cents(v) for p, v in cash.items()},
            "month_end_cash": proj["month_end_cash"],
            "spend_by_month": {m: {p: {c: cents(v) for c, v in cl.items()} for p, cl in pots.items()}
                               for m, pots in sorted(spend.items())},
            "planned_spend_lines": planned, "runs": runs, "seed": seed,
            "first_short": {p: v["first_short_cash"] for p, v in sim["pots"].items()}}


def read_actuals(plan: Plan, path, findings):
    accounts = {str(a["id"]): a for a in plan.accounts}
    used, internal, held = [], [], []
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as exc:
        raise BadInput(f"{path}: {exc}") from None
    for n, r in enumerate(rows, start=2):
        if not {"date", "amount", "account", "class"} <= set(r):
            raise BadInput(f"{path}: columns must include date, amount, account, class")
        if any(v is None for v in r.values()):  # a cut-off row: DictReader fills missing trailing fields with None
            raise BadInput(f"{path}: line {n} has fewer fields than the header")
        d, amt = day(r["date"], f"line {n} date"), money(r["amount"], f"line {n} amount")
        acc = accounts.get((r["account"] or "").strip())
        if acc is None:
            findings.append(finding("UNKNOWN_ACCOUNT", f"line {n}", "add this account to the plan", False))
            continue
        cls = (r["class"] or "").strip()
        if cls == "transfer":
            internal.append({"line": n, "date": d.isoformat(), "amount": cents(amt)})
            continue
        if plan.is_own(r.get("counterparty")):
            # a name match only suggests an own transfer: the line stays counted (the cautious side for
            # runway) and is listed until the founder confirms it, then they set its class to transfer
            held.append({"line": n, "date": d.isoformat(), "amount": cents(amt),
                         "counterparty": (r.get("counterparty") or "").strip()})
            findings.append(finding("POSSIBLE_OWN_TRANSFER", f"line {n}",
                                    "the counterparty matches one of your own entities: still counted as spending "
                                    "until you confirm it is your own transfer; then set its class to transfer", False))
        if amt < 0 and cls not in plan.classes:
            findings.append(finding("UNMAPPED_LINE", f"line {n}", f"class {cls!r} is not in the plan", False))
            cls = "unmapped"
        used.append((d, acc["pot"], cls, amt * plan.fx(acc)))
    return used, internal, held


def cmd_actuals(plan: Plan, path, findings):
    used, internal, held = read_actuals(plan, path, findings)
    spend, inflow = {}, {}
    for d, pot, cls, amt in used:
        if amt < 0:
            k = spend.setdefault(ym(d), {}).setdefault(pot, {})
            k[cls] = k.get(cls, ZERO) - amt
        else:
            k = inflow.setdefault(ym(d), {})
            k[pot] = k.get(pot, ZERO) + amt
    return {"spend_by_month": {m: {p: {c: cents(v) for c, v in cl.items()} for p, cl in ps.items()}
                               for m, ps in sorted(spend.items())},
            "inflow_by_month": {m: {p: cents(v) for p, v in ps.items()} for m, ps in sorted(inflow.items())},
            "own_moves_excluded": internal, "held_for_review": held, "rows_used": len(used)}


def month_pace(baseline: dict, actual: dict, today, tolerance):
    """The month so far, like a cloud bill: spent to date, the bills still dated this month,
    the projected month end against the month's plan, by pot."""
    key, out = ym(today), {}
    for row in baseline["planned_spend_lines"]:
        d = day(row["date"], "planned date")
        if ym(d) != key:
            continue
        o = out.setdefault(row["pot"], {"planned_month": ZERO, "still_due": ZERO, "spent_to_date": ZERO})
        o["planned_month"] += money(row["amount"], "planned amount")
        if d > today:
            o["still_due"] += money(row["amount"], "planned amount")
    for (m, pot, _), a in actual.items():
        if m == key:
            out.setdefault(pot, {"planned_month": ZERO, "still_due": ZERO, "spent_to_date": ZERO})["spent_to_date"] += a
    res = {}
    for pot, o in out.items():
        proj = o["spent_to_date"] + o["still_due"]
        over = o["planned_month"] > 0 and proj > o["planned_month"] * (1 + tolerance)
        res[pot] = {"month": key, "spent_to_date": cents(o["spent_to_date"]), "still_due": cents(o["still_due"]),
                    "projected_month_end": cents(proj), "planned_month": cents(o["planned_month"]),
                    "pace": "OVER PACE" if over else "ON PACE"}
    return res


def cmd_variance(plan: Plan, baseline: dict, actuals_path, findings, tolerance, runs=None, seed=None):
    if baseline.get("kind") != "cash-baseline/1":
        raise BadInput("baseline must be the output of the baseline subcommand")
    start, today = day(baseline["start"], "baseline start"), plan.today
    used, internal, held = read_actuals(plan, actuals_path, findings)
    planned, actual = {}, {}
    for row in baseline["planned_spend_lines"]:
        d = day(row["date"], "planned date")
        if start <= d <= today:
            k = (ym(d), row["pot"], row["class"])
            planned[k] = planned.get(k, ZERO) + money(row["amount"], "planned amount")
    for d, pot, cls, amt in used:
        if start <= d <= today and amt < 0:
            k = (ym(d), pot, cls)
            actual[k] = actual.get(k, ZERO) - amt
    lines = []
    for k in sorted(set(planned) | set(actual)):
        p, a = planned.get(k, ZERO), actual.get(k, ZERO)
        lines.append({"month": k[0], "pot": k[1], "class": k[2], "planned": cents(p), "actual": cents(a),
                      "over_by": cents(a - p), "pct": None if p == 0 else str(((a - p) / p * 100).quantize(Decimal("0.1")))})
    by_class = {}
    for row in lines:
        key = (row["pot"], row["class"])
        by_class[key] = by_class.get(key, ZERO) + money(row["over_by"], "over")
    tp, ta = sum(planned.values(), ZERO), sum(actual.values(), ZERO)
    off = tp > 0 and abs(ta - tp) > tp * tolerance or (tp == 0 and ta > 0)
    drivers = [{"pot": p, "class": c, "over_by": cents(v)}
               for (p, c), v in sorted(by_class.items(), key=lambda kv: -abs(kv[1])) if v != 0][:3]
    result = {"window": [start.isoformat(), today.isoformat()], "tolerance": str(tolerance),
              "planned_spend": cents(tp), "actual_spend": cents(ta), "over_by": cents(ta - tp),
              "status": "OFF TARGET" if off else "ON TARGET", "drivers": drivers, "lines": lines,
              "own_moves_excluded": internal, "held_for_review": held,
              "this_month": month_pace(baseline, actual, today, tolerance)}
    blocked = sorted({f["code"] + ":" + f["id"] for f in refusals(findings)})
    old = []
    for acc in plan.accounts:  # balances read before the window's end lose the spending already compared
        if acc.get("kind", "cash") == "cash" and acc.get("as_of"):
            as_of = day(acc["as_of"], "as_of")
            if as_of < start or (today - as_of).days > plan.limit(acc):
                old.append(f"{acc['id']} (as of {as_of.isoformat()})")
    if old:
        result["reforecast"] = {"withheld": ["STALE_FOR_REFORECAST:" + o for o in old],
                                "fix": "refresh these balances to a date inside the window "
                                       f"({start.isoformat()} to {today.isoformat()}), then rerun"}
        return result
    if blocked:
        result["reforecast"] = {"withheld": blocked, "fix": "update the plan (balances, paid items), then rerun"}
        return result
    sim = simulate_one(plan, plan.scenarios[0], runs or int(baseline.get("runs", RUNS)),
                       seed if seed is not None else int(baseline.get("seed", SEED)))
    moves = {}
    for p, v in sim["pots"].items():
        b = baseline.get("first_short", {}).get(p, {})
        now = v["first_short_cash"]
        moves[p] = {k: {"baseline": b.get(k), "now": now[k], "months": months_apart(b[k], now[k]) if b.get(k) else None}
                    for k in ("early_p10", "even_odds_p50")}
    result["reforecast"] = moves
    return result

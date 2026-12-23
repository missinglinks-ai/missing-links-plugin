"""Roll a balance forward from payment notices, and say how far to trust the result.

Used by cashplan.py (`cashplan.py rollforward ...`); not run on its own.

Notices (a bank's alert mails or messages) show transfers and payments; they usually do NOT
show card spending, fees, interest or money arriving that no notice was sent for. A balance
rolled forward from them is therefore `inferred`, and it can overstate what is left (card spending and
fees left out) or understate it (a credit left out). This command:

- reads a CSV with the columns `date, ref, amount, direction` (direction `out` or `in`;
  amounts positive; one row per notice),
- removes true duplicates only: a notice is a duplicate when it has a non-blank reference AND
  the same amount AND day. A reference alone is not enough, because merchants reuse references
  (a shop's "REF001" on three different days is three payments). Notices with a blank
  reference are never merged: look-alikes are all kept and listed as possible duplicates to check,
- rolls the opening balance forward and reports what was removed and what was kept,
- adds an optional measured card-spending term (`--card-per-day`, from the last statement) so
  the date is shown both with it (plan against this) and without it (an estimate with card spending left out).

Nothing here reads a bank. The opening balance is the user's last confirmed reading.
"""
from __future__ import annotations

import csv
import datetime as dt
from decimal import Decimal
from pathlib import Path

import cashplan as cp

REQUIRED = ("date", "ref", "amount", "direction")


def add_parser(sub):
    p = sub.add_parser("rollforward", help="Roll a confirmed balance forward from payment notices "
                                           "(inferred), de-duplicated by reference, amount and day",
                       description=__doc__.split("\n\n")[0])
    p.add_argument("--csv", required=True, help="notices: date, ref, amount, direction")
    p.add_argument("--opening", required=True, help="the last confirmed balance")
    p.add_argument("--opening-as-of", required=True, help="the day that balance was true (ISO)")
    p.add_argument("--card-per-day", default=None,
                   help="measured card spending per day not visible in notices (from the last statement)")
    p.add_argument("--today", default=dt.date.today().isoformat())
    p.add_argument("--table", action="store_true")
    p.add_argument("--out")


def run(args):
    today = cp.day(args.today, "--today")
    opening_day = cp.day(args.opening_as_of, "--opening-as-of")
    if opening_day > today:
        raise cp.BadInput("--opening-as-of is after --today")
    opening = cp.money(args.opening, "--opening")
    card_given = args.card_per_day is not None  # an explicit measured 0 is a measurement; a missing flag is not
    card = cp.money(args.card_per_day if card_given else "0", "--card-per-day")
    if card < 0:
        raise cp.BadInput("--card-per-day: must not be negative (card spending is money out); got " + str(card))
    path = Path(args.csv)
    if not path.exists():
        raise cp.BadInput(f"no such file: {args.csv}")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise cp.BadInput("the notices CSV needs columns " + ", ".join(REQUIRED) + "; missing " + ", ".join(missing))
        rows = list(reader)
    kept, dropped, seen, possible = [], [], set(), []
    blank_seen = {}
    out_total = in_total = cp.ZERO
    for n, row in enumerate(rows, start=2):
        d = cp.day(row["date"], f"row {n} date")
        amt = cp.money(row["amount"], f"row {n} amount")
        if amt < 0 or row["direction"] not in ("in", "out"):
            raise cp.BadInput(f"row {n}: amount must be positive and direction in or out")
        if d <= opening_day or d > today:
            dropped.append({"row": n, "why": "outside the window after the opening day", "date": d.isoformat()})
            continue
        ref = (row["ref"] or "").strip()
        key = (ref, amt, d, row["direction"])
        if not ref:
            if key in blank_seen:
                possible.append({"row": n, "same_as_row": blank_seen[key], "date": d.isoformat(),
                                 "amount": cp.cents(amt), "why": "possible duplicate, check: blank reference, "
                                 "same amount, day and direction as an earlier notice; kept"})
            else:
                blank_seen[key] = n
        elif key in seen:
            dropped.append({"row": n, "why": "same reference, amount and day as an earlier notice",
                            "date": d.isoformat()})
            continue
        seen.add(key)
        kept.append({"date": d.isoformat(), "ref": ref, "amount": cp.cents(amt),
                     "direction": row["direction"]})
        if row["direction"] == "out":
            out_total += amt
        else:
            in_total += amt
    days = (today - opening_day).days
    without_card = opening + in_total - out_total
    card_term = card * days
    with_card = without_card - card_term
    findings = [cp.finding("ROLLFORWARD_INFERRED", "rollforward",
                           "notices omit card spending, fees, interest and unannounced credits: read the next "
                           "statement or a balance screen to confirm", False)]
    if not card_given:
        findings.append(cp.finding("NO_CARD_TERM", "rollforward",
                                   "no card-spending term given: the figure is an estimate that unannounced "
                                   "credits or debits can move either way", False))
    if possible:
        findings.append(cp.finding("POSSIBLE_DUPLICATE", "rollforward",
                                   f"{len(possible)} notice(s) with a blank reference look like an earlier one: "
                                   "both are kept; check them against the statement", False))
    result = {"opening": cp.cents(opening), "opening_as_of": opening_day.isoformat(), "rolled_to": today.isoformat(),
              "days": days, "notices_kept": len(kept), "notices_dropped": len(dropped),
              "dropped": dropped, "possible_duplicates": possible, "in_total": cp.cents(in_total), "out_total": cp.cents(out_total),
              "card_term": cp.cents(card_term),
              "balance_without_card_spending": cp.cents(without_card),
              "balance_with_card_spending": cp.cents(with_card),
              "grade": "inferred", "plan_against": "balance_with_card_spending" if card_given else "none: add --card-per-day"}
    return result, findings, 0, [str(path)]

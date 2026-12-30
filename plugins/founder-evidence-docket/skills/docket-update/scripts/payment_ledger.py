#!/usr/bin/env python3
"""Money-owed ledger: what was due, what was received, what was banked, what is still outstanding.

Usage:
  python payment_ledger.py LEDGER_CSV --as-of YYYY-MM-DD [--docket DOCKET_JSON] [--json]

LEDGER_CSV columns (header row required; see assets/payment-ledger.csv, a made-up example):
  date, kind (due | received), amount (a plain number, no currency symbol), banked_on, source
  banked_on is blank when the item has not been cashed or banked (listed, not counted as paid).
  source is the D/C/V id(s) of the paper or message that shows the row, ids only (D2 or D2, C4); any other
  text is refused. A row with more fields than the header is refused. With --docket, every id must also be
  registered in that docket record (a document, chat or voice note), else exit 3; without it the ids are not
  checked: check each one exists in the docket yourself (the output says so too).

The tool adds up; it supplies no rate, no increase and no interest. A statutory increase is entered as its
own `due` row, with the lawyer's written message as the source. Rows dated after --as-of are ignored.
All example figures are made up.

Exit 0 ok, 2 bad input (including an amount that is not a finite number), 3 refused (a row whose source is
not a D, C or V id or is not registered in --docket, a row with extra fields, or a row with entries but no date).
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys
from decimal import Decimal, InvalidOperation


class BadInput(Exception):
    pass


class Refused(Exception):
    pass


def day(s, label):
    try:
        return dt.date.fromisoformat(s.strip())
    except ValueError:
        raise BadInput(f"{label} is not a date written YYYY-MM-DD")


def load(path):
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as e:
        raise BadInput(f"cannot read {path}: {e.strerror}")
    with f:
        rd = csv.DictReader(f)
        rows, cols = list(rd), set(rd.fieldnames or [])
    need = {"date", "kind", "amount", "banked_on", "source"}
    if not need <= cols:
        raise BadInput("the ledger needs the columns: " + ", ".join(sorted(need)))
    return rows


def summarise(rows, as_of, known=None):
    due = paid = Decimal(0)
    uncashed = []
    lines = 0
    for n, r in enumerate(rows, 2):
        if r.get(None):
            raise Refused(f"line {n}: the row has {len(r[None])} more field(s) than the header "
                          f"(the header has {len(r) - 1}); the source column holds only D, C or V ids")
        if not (r["date"] or "").strip():
            if any(str(v or "").strip() for k, v in r.items() if k is not None):
                raise Refused(f"line {n}: the row has entries but no date; give it a date or delete the row "
                              "(it is never skipped silently)")
            continue
        d = day(r["date"], f"line {n} date")
        if d > as_of:
            continue
        kind = (r["kind"] or "").strip().lower()
        if kind not in ("due", "received"):
            raise BadInput(f"line {n}: kind must be due or received")
        if not re.fullmatch(r"[DCV]\d+(?:\s*[,;]\s*[DCV]\d+)*", (r["source"] or "").strip()):
            raise Refused(f"line {n}: the source must be only the D, C or V id of the paper or message")
        if known is not None:
            missing = [i for i in re.findall(r"[DCV]\d+", r["source"]) if i not in known]
            if missing:
                raise Refused(f"line {n}: a source id in the source column is not registered in the docket record")
        try:
            amt = Decimal((r["amount"] or "").strip())
        except InvalidOperation:
            raise BadInput(f"line {n}: the amount column is not a number")
        if not amt.is_finite():
            raise BadInput(f"line {n}: the amount column is not a finite number (NaN and infinity are refused)")
        lines += 1
        if kind == "due":
            due += amt
            continue
        b = (r["banked_on"] or "").strip()
        if b and day(b, f"line {n} banked_on") <= as_of:
            paid += amt
        else:
            uncashed.append({"date": d.isoformat(), "amount": str(amt), "source": r["source"].strip()})
    left = due - paid
    return {"as_of": as_of.isoformat(), "ids_checked_against_docket": known is not None, "rows_counted": lines, "total_due": str(due), "total_banked": str(paid),
            "outstanding": str(left), "uncashed": uncashed,
            "uncashed_total": str(sum((Decimal(u["amount"]) for u in uncashed), Decimal(0))),
            "note": "Uncashed items are not counted as paid. Any increase must be a due row sourced to your lawyer's written word."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ledger")
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--docket", help="docket record (docket.json): check every source id is registered in it")
    a = ap.parse_args(argv)
    try:
        known = None
        if a.docket:
            try:
                with open(a.docket, "rb") as fh:
                    rec = json.loads(fh.read().decode("utf-8-sig"))
            except (OSError, ValueError) as e:
                raise BadInput(f"cannot read the docket record {a.docket}: {e}")
            if not isinstance(rec, dict):
                raise BadInput("the docket record must be a JSON object")
            known = set()
            for k in ("documents", "chats", "voice"):
                part = rec.get(k, [])
                if not isinstance(part, list) or not all(isinstance(x, dict) for x in part):
                    raise BadInput(f"the docket record's {k} must be a list of objects")
                known |= {str(x.get("id")) for x in part if x.get("id")}
        s = summarise(load(a.ledger), day(a.as_of, "--as-of"), known)
    except BadInput as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 2
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    if a.json:
        print(json.dumps(s, indent=2))
    else:
        print(f"As of {s['as_of']}: due {s['total_due']}, banked {s['total_banked']}, outstanding {s['outstanding']}")
        for u in s["uncashed"]:
            print(f"  not cashed: {u['date']} {u['amount']} ({u['source']})")
        print(s["note"])
        if not s["ids_checked_against_docket"]:
            print("Source ids were NOT checked against the docket: check each one exists in the docket yourself, "
                  "or pass --docket DOCKET_JSON.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
